"""Optional screen-space ink from solved world-space animation."""
from math import ceil, cos, dist, floor, radians, sin, tan

from PIL import Image, ImageColor, ImageDraw

try:
    from stage_camera import project
except ModuleNotFoundError:
    from .stage_camera import project

__all__ = ["overlay"]


def _unit(z):
    # Complex coordinates in image space. Multiplication by 1j turns clockwise.
    return z / abs(z) if z else 1


def _stroke(ink, path, width, color, offset=0):
    """Fit a tapered brush to a polyline, broadest near the moving end."""
    lengths = [abs(b-a) for a, b in zip(path, path[1:])]
    total = sum(lengths)
    if total < 1 or color[3] < 2:
        return
    left, right = [], []
    i = 0
    start = 0
    for k in range(25):
        t = k / 24
        s = t * total
        while i < len(lengths)-1 and s >= start + lengths[i]:
            start += lengths[i]
            i += 1
        along = _unit(path[i+1] - path[i])
        normal = 1j * along
        center = path[i] + (s-start)*along + offset*(1-t*t)*normal
        edge = normal * width * t**1.5 * (1-t)**.5 * 1.54
        left.append(center+edge)
        right.append(center-edge)
    ink.append((left + right[::-1], color))


def _trail(ink, history, key, size, color, fps, screen):
    if key not in history[0]:
        return
    head, scale = screen(history[0][key])
    if not scale:
        return
    unit = scale * size
    path = [head]
    speeds = []
    for newer, older in zip(history, history[1:]):
        if key not in older:
            break
        speed = dist(newer[key], older[key]) * fps / size
        point, visible = screen(older[key])
        delta = point - path[-1]
        if not visible or speed < .35 or abs(delta)*fps < .3*unit:
            break
        # End a stroke on reversal, before it can double back through the hand.
        if speeds and ((path[-1]-path[-2]).conjugate()*delta).real <= 0:
            break
        speeds.append(speed)
        path.append(point)
    if not speeds:
        return
    power = min(1., (.6*speeds[0] + .4*max(speeds) - .8) / 3)
    if power <= 0:
        return
    budget = (.13 + .58*power)*unit
    line = [head]
    for p in path[1:]:
        step = p - line[-1]
        if abs(step) >= budget:
            line.append(line[-1]+budget*_unit(step))
            break
        line.append(p)
        budget -= abs(step)
    if abs(line[-1]-head) < .10*unit:
        return
    line.reverse()
    # Cut corners inside the actual sweep, preserving both endpoints.
    for _ in range(2):
        line = [line[0], *(a+(b-a)*t for a,b in zip(line,line[1:]) for t in (.25,.75)), line[-1]]
    rgb = ImageColor.getrgb(color)
    light = tuple(round(c + (255-c)*.76) for c in rgb)
    w = (.023 + .055*power)*unit
    alpha = round(200*power**.6)
    _stroke(ink, line, w, (*rgb, alpha))
    _stroke(ink, line, w*.22, (*light, alpha), -.38*w)
    if power > .35:
        _stroke(ink, line[2:], w*.17, (*rgb, round(alpha*.8)), w*1.18)
    if power > .68:
        _stroke(ink, line[4:], w*.10, (*light, alpha), -w*1.3)


def _echo(ink, event, bundle, first, source, screen):
    start = event["start"]
    age = (source-start) / (.15*bundle["fps"])
    if event["kind"] not in ("hit", "block") or start <= first or not 0 <= age < 1:
        return
    a, b = event["a"], event["b"]
    frames = bundle["frames"]
    p, q = frames[start][a], frames[start][b]
    ra, rb = (.08*bundle["actors"][k.split(".")[0]].get("size", 1) for k in (a,b))
    gap = dist(p, q)
    previous = frames[start-1]
    if abs(gap-ra-rb) > .002 or dist(previous[a], previous[b]) <= gap+.001:
        return
    # The solver can move the requested contact. Use the two glove surfaces.
    contact = tuple(x+(y-x)*ra/(ra+rb) for x,y in zip(p,q))
    center, scale = screen(contact)
    if not scale:
        return
    axis = _unit(screen(q)[0]-screen(p)[0])
    radius = scale * (ra+rb) * (.78 + age*.5)
    alpha = round(240*(1-age)**1.45)
    gold = (255, 171, 66, alpha)
    pearl = (255, 246, 203, alpha)
    for sign in (1, -1):
        tangent = axis * 1j * sign * radius
        arc = [center + tangent*complex(cos(t),sin(t)) for t in
               (i*.1 for i in range(-8,6))]
        _stroke(ink, arc, .10*radius, gold)
        for tilt, reach in ((-.28,1.15), (.08,1.65), (.39,.82)):
            ray = tangent * complex(1,tilt)
            _stroke(ink, [center+ray*reach, center+ray*(.04+.72*age)],
                    radius*(.12 if tilt == .08 else .075), pearl if tilt == .08 else gold)


def _paint(layer, strokes, gloves, echoes, faces):
    if not strokes and not echoes:
        return
    # Supersample only the occupied rectangle, with padding for the filter.
    points = [p for polygon, _ in strokes+echoes for p in polygon]
    x = max(0, floor(min(p.real for p in points))-3)
    y = max(0, floor(min(p.imag for p in points))-3)
    w = min(layer.width, ceil(max(p.real for p in points))+4)-x
    h = min(layer.height, ceil(max(p.imag for p in points))+4)-y
    if w <= 0 or h <= 0:
        return
    tile = Image.new("RGBA", (3*w, 3*h))
    draw = ImageDraw.Draw(tile)
    for ink, masks in ((strokes, gloves), (echoes, faces)):
        for polygon, color in ink:
            draw.polygon([(round(p.real*3)-x*3, round(p.imag*3)-y*3) for p in polygon], color)
        for p, radius in masks:
            u, v, r = round(p.real*3)-x*3, round(p.imag*3)-y*3, round(radius*3)
            draw.ellipse((u-r,v-r,u+r,v+r), fill=(0,0,0,0))
    layer.paste(tile.resize((w,h), Image.Resampling.LANCZOS), (x,y))


def overlay(bundle, frame):
    """Return a fresh transparent RGBA layer at a zero-based output frame."""
    frames, fps = bundle["frames"], bundle["fps"]
    if not 0 <= frame < len(frames):
        raise IndexError(frame)
    w, h = bundle["width"], bundle["height"]
    layer = Image.new("RGBA", (w,h))
    shot = next(s for s in bundle["shots"] if s["start"] <= frame < s["end"])
    first = shot["start"]
    source = bundle["exposure"][frame]
    if frame == first or source <= first:
        return layer
    camera = shot["camera"]
    focal = h / (2*tan(radians(camera["fov"])/2))

    def screen(point, *, mask=False):
        try:
            u, v, depth = project(point, camera, w/h)
        except ValueError:
            return 0j, 0
        if depth <= .05:
            return 0j, 0
        scale = focal/depth
        return complex(u*w, v*h), scale if mask else min(scale, w, h)

    # Reproject raw samples in ONE lens. Held drawings keep the same ink.
    history = frames[max(first, source-ceil(.16*fps)):source+1][::-1]
    strokes, gloves, echoes, faces = [], [], [], []
    for actor, style in bundle["actors"].items():
        size = style.get("size", 1.)
        for joint in ("RWrist", "LWrist", "RAnkle", "LAnkle"):
            _trail(strokes, history, actor+"."+joint, size, style["color"], fps, screen)
        for joint, radius, padding, masks in (("Head", .16, 2, faces), ("Nose", .075, 2, faces),
                                              ("RWrist", .08, 0, gloves), ("LWrist", .08, 0, gloves)):
            key = actor+"."+joint
            if key in history[0]:
                p, scale = screen(history[0][key], mask=True)
                if scale:
                    masks.append((p, radius*size*scale + padding))
    for event in bundle["events"]:
        _echo(echoes, event, bundle, first, source, screen)
    _paint(layer, strokes, gloves, echoes, faces)
    return layer
