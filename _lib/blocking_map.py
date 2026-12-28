"""Top-down rehearsal card and shot-local, exposure-aware Hip travel log."""
from functools import lru_cache
from math import ceil, dist, floor, hypot, log10, radians, tan

from PIL import Image, ImageColor, ImageDraw, ImageFont


if __package__:
    from .stage_pose import actor_order
else:
    from stage_pose import actor_order


def _xz(p):
    return p[0], p[2]


def _frustum(camera, aspect):
    """Signed distances (unnormalized) to the five perspective half-spaces."""
    ex, ey, ez = camera["eye"]
    x, y, z = camera["look"]
    x, y, z = x-ex, y-ey, z-ez
    run, length = hypot(x, z), hypot(x, y, z)
    if not length or not 0 < camera["fov"] < 180 or aspect <= 0:
        raise ValueError("invalid perspective camera or aspect")
    sx, sz = (x/run, z/run) if run else (0, -1)
    rise, level = y/length, run/length
    vertical = tan(radians(camera["fov"])/2)

    def planes(point):
        x, y, z = point
        x, y, z = x-ex, y-ey, z-ez
        along, right = sx*x + sz*z, sx*z - sz*x
        depth, up = level*along + rise*y, level*y - rise*along
        h = vertical * depth
        w = h * aspect
        return depth, w+right, w-right, h-up, h+up

    return planes


def _outside(planes, point):
    depth, *margins = planes(point)
    if depth <= 0:
        return "behind"
    for side, value in zip(("left", "right", "top", "bottom"), margins):
        if value < -1e-10 * depth:
            return side
    return None


def _slice(planes, height, box):
    """Clip an XZ rectangle to the frustum at a specified world height."""
    x, z, u, v = box
    poly = [(x, z), (u, z), (u, v), (x, v)]
    for i in range(5):
        clipped = []
        for a, b in zip(poly, poly[1:] + poly[:1]):
            da, db = (planes((p, height, q))[i] for p, q in (a, b))
            if da >= 0:
                clipped.append(a)
            if (da < 0) != (db < 0):
                t = da / (da-db)
                clipped.append(tuple(l + t*(r-l) for l, r in zip(a, b)))
        poly = clipped
    return poly


def _travel(hips, sides, start, fps):
    # Keep both conventions explicit. A one-sample excursion has no internal step.
    path = [0.]
    for a, b in zip(hips, hips[1:]):
        path.append(path[-1] + dist(_xz(a), _xz(b)))
    spans = []
    i = 0
    while i < len(sides):
        if not sides[i]:
            i += 1
            continue
        a = i
        while i < len(sides) and sides[i]:
            i += 1
        returns = i < len(sides)
        spans.append(dict(start=start+a, end=start+i, side=sides[a],
                          return_frame=start+i if returns else None,
                          seconds=(i-a)/fps, path_m=path[i-1]-path[a],
                          to_return_m=path[i]-path[a] if returns else None))
    return path[-1], spans


def _facing(row, name):
    for tip, base in (("Nose", "Head"), ("LShoulder", "RShoulder")):
        a, b = row.get(name+"."+tip), row.get(name+"."+base)
        if a and b:
            x, z = a[0]-b[0], a[2]-b[2]
            if tip == "LShoulder":
                x, z = -z, x
            if length := hypot(x, z):
                return [x/length, z/length]
    return None


def layout(bundle, frame):
    """Return an RGB card and a JSON-ready report for the shot containing frame."""
    frames, fps = bundle["frames"], bundle["fps"]
    shots = [s for s in bundle["shots"] if s["start"] <= frame < s["end"]]
    if type(frame) is not int or not 0 <= frame < len(frames) or len(shots) != 1:
        raise ValueError("frame must belong to exactly one shot")
    shot, names = shots[0], actor_order(bundle)
    start, end, camera = shot["start"], shot["end"], shot["camera"]
    if not 0 <= start < end <= len(frames) or not 1 <= len(names) <= 2:
        raise ValueError("expected a valid shot with one or two actors")
    exposure = bundle.get("exposure", range(len(frames)))
    if len(exposure) != len(frames) or any(type(i) is not int or not 0 <= i < len(frames)
                                           for i in exposure[start:end]):
        raise ValueError("invalid exposure")
    rows = [frames[i] for i in exposure[start:end]]
    now = rows[frame-start]
    planes = _frustum(camera, bundle["width"]/bundle["height"])
    actors = {}
    for label, name in zip("AB", names):
        hips = [row[name+".Hip"] for row in rows]
        sides = [_outside(planes, p) for p in hips]
        path, spans = _travel(hips, sides, start, fps)
        hands = {side: _outside(planes, now[key]) for side in "LR"
                 if (key := name+"."+side+"Wrist") in now}
        actors[name] = dict(label=label, hip=list(hips[frame-start]), facing_xz=_facing(now, name),
                            hands_outside=hands,
                            outside=sides[frame-start], path_m=path, offscreen=spans)
    actions = []
    for event in bundle.get("events", []):
        if event["start"] <= exposure[frame] < event["end"]:
            joints = {event[k]: _outside(planes, now[event[k]]) for k in ("a", "b")}
            actions.append(dict(id=event["id"], kind=event["kind"], outside=joints))
    height = sum(a["hip"][1] for a in actors.values()) / len(actors)
    report = dict(frame=frame, source_frame=exposure[frame], seconds=frame/fps,
                  shot=shot.get("name", "camera"), start=start, end=end,
                  slice_y=height, actors=actors, actions=actions)
    return _draw(bundle, rows, camera, planes, report), report


INK, PANEL, PAPER, MUTE = "#08111d", "#132334", "#f3f6ff", "#a9bdd0"
SKY, GOLD, GRID = "#79caff", "#ffce72", "#294158"


@lru_cache(maxsize=12)
def _font(size, bold):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def _text(d, x, y, value, size=18, color=PAPER, bold=False, anchor="lm"):
    d.text((x, y), str(value), font=_font(size, bold), fill=color, anchor=anchor)


def _tag(value, limit=12):
    clean = str(value).strip().upper()
    return (clean[:limit] if clean.isascii() else "")


def _fit(points, rect, pad):
    l, t, r, b = rect
    xs, zs = zip(*points)
    scale = min((r-l-2*pad)/max(.1, max(xs)-min(xs)),
                (b-t-2*pad)/max(.1, max(zs)-min(zs)), 600)
    ox = (l+r - scale*(min(xs)+max(xs)))/2
    oz = (t+b - scale*(min(zs)+max(zs)))/2

    def pixel(p):
        return ox + scale*p[0], oz + scale*p[1]

    return pixel, scale, ((l-ox)/scale, (t-oz)/scale, (r-ox)/scale, (b-oz)/scale)


def _map(d, points, rect, planes, height, small=False):
    pixel, scale, box = _fit(points, rect, 25 if small else 94)
    d.rectangle(rect, PANEL)
    poly = [pixel(p) for p in _slice(planes, height, box)]
    if len(poly) >= 3:
        d.polygon(poly, "#1b3d59")
    if not small:
        step = 10**floor(log10(100/scale))
        step *= next(i for i in (1, 2, 5, 10) if step*i*scale >= 58)
        x, z, u, v = box
        for a, b, c, e, swap in ((x, u, z, v, False), (z, v, x, u, True)):
            for k in range(ceil(a/step), ceil(b/step)):
                line = [pixel((i, k*step) if swap else (k*step, i)) for i in (c, e)]
                d.line(line, GRID if k else "#42617a", 1)
        d.line((68, 720, 68, 728, 68+step*scale, 728, 68+step*scale, 720), PAPER, 3)
        _text(d, 68, 701, f"{step:g} m", 17, bold=True)
        d.rectangle((57, 138, 305, 172), INK)
        _text(d, 68, 155, "+X RIGHT    /    +Z DOWN", 16, MUTE, True)
    for a, b in zip(poly, poly[1:] + poly[:1]):
        # The panel edges are crops, not optical boundaries.
        if not any(round(a[i % 2]) == round(b[i % 2]) == edge for i, edge in enumerate(rect)):
            d.line([a, b], SKY, 2)
    return pixel, scale


def _trail(d, points, index, color):
    d.line(points[:index+1], INK, 10)
    d.line(points[:index+1], color, 6)
    # Even spacing in pixels, independent of sampling rate or speed.
    offset = 0
    for a, b in zip(points[index:], points[index+1:]):
        length = dist(a, b)
        while offset < length:
            x, y = (l + (r-l)*offset/length for l, r in zip(a, b))
            d.ellipse((x-4, y-4, x+4, y+4), color, INK)
            offset += 13
        offset -= length
    x, y = points[0]
    d.rectangle((x-7, y-7, x+7, y+7), INK, color, 3)
    x, y = points[-1]
    d.ellipse((x-7, y-7, x+7, y+7), INK, color, 3)


def _body(d, row, name, pixel, scale, color, size, facing):
    def joint(key):
        return pixel(_xz(row[name+"."+key]))

    hip = joint("Hip")
    shade = tuple((a+2*b)//3 for a, b in zip(color, (20, 40, 62)))
    for side in "LR":
        for chain in (("Hip", side+"Knee", side+"Ankle", side+"Toe"),
                      ("Hip", "Neck", side+"Shoulder", side+"Elbow", side+"Wrist")):
            line = [joint(k) for k in chain if name+"."+k in row]
            if len(line) > 1:
                d.line(line, INK, 14, joint="curve")
                d.line(line, shade if chain[1] == "Neck" else "#50677e", 10, joint="curve")
            if name+"."+chain[-1] in row:
                x, y = line[-1]
                if chain[-1].endswith("Wrist"):
                    r = max(5, .08*size*scale)
                    d.ellipse((x-r, y-r, x+r, y+r), shade, color, 3)
                    if r >= 11:
                        _text(d, x, y, side, 16, PAPER, True, "mm")
                else:
                    d.ellipse((x-5, y-5, x+5, y+5), MUTE)
    x, y = joint("Head") if name+".Head" in row else hip
    r = max(10, .105*size*scale)
    if name+".Head" in row:
        d.ellipse((x-r, y-r, x+r, y+r), INK, shade, 4)
    if facing:
        a, b = facing
        arrow = [(x+a*u-b*v, y+b*u+a*v) for u, v in ((r+19, 0), (r-10, 12), (r-10, -12))]
        d.polygon(arrow, PAPER, INK, 2)


def _marker(d, point, actor, color, offset):
    x, y = point
    u, v = x+offset, y+69 if y < 265 else y-69
    d.line([(u, v), point], INK, 5)
    d.line([(u, v), point], color, 2)
    d.ellipse((x-9, y-9, x+9, y+9), PAPER, INK, 3)
    d.ellipse((u-19, v-19, u+19, v+19), color, INK, 3)
    _text(d, u, v-1, actor["label"], 20, INK, True, "mm")


def _ledger(d, y, name, actor, color, report):
    start, end, frame = report["start"], report["end"], report["frame"]
    d.rectangle((1032, y, 1560, y+244), PANEL)
    d.rectangle((1032, y, 1038, y+244), color)
    _text(d, 1060, y+31, actor["label"]+"   "+_tag(name, 9), 23, color, True)
    side = actor["outside"]
    _text(d, 1534, y+31, "HIP OUT / "+side.upper() if side else "HIP IN",
          18, GOLD if side else PAPER, True, "rm")
    for i, (hand, out) in enumerate(actor["hands_outside"].items()):
        _text(d, 1060+143*i, y+64, hand+" hand  "+("OUT" if out else "IN"),
              17, GOLD if out else MUTE)
    _text(d, 1534, y+64, f'{actor["path_m"]:.2f} m  total', 17, MUTE, anchor="rm")

    def tick(f):
        return 1060+474*(f-start)/(end-start)

    spans = actor["offscreen"]
    d.rectangle((1060, y+90, 1534, y+103), GRID)
    for span in spans:
        d.rectangle((tick(span["start"]), y+90, tick(span["end"]), y+103), GOLD)
    x = tick(frame+.5)
    d.line((x, y+82, x, y+111), PAPER, 4)
    label = "OUT    /    BACK" + (f"   ({len(spans)} runs)" if len(spans) > 3 else "")
    _text(d, 1060, y+132, label, 15, MUTE, True)
    _text(d, 1300, y+132, "TIME", 15, MUTE, True)
    _text(d, 1534, y+132, "OUTSIDE", 15, MUTE, True, "rm")
    if not spans:
        _text(d, 1060, y+174, "Hip in frame throughout", 19)
    first = max(0, min(sum(s["end"] <= frame for s in spans)-1, len(spans)-3))
    for i, span in enumerate(spans[first:first+3]):
        cy = y+162+29*i
        back = span["return_frame"]
        tint = GOLD if span["start"] <= frame < span["end"] else PAPER
        _text(d, 1060, cy, f'F{span["start"]:03}    /    '+(f"F{back:03}" if back else "CUT"), 18, tint)
        _text(d, 1300, cy, f'{span["seconds"]:.2f} s', 18, tint)
        _text(d, 1534, cy, f'{span["path_m"]:.3f} m', 18, tint, True, "rm")


def _draw(bundle, rows, camera, planes, report):
    card = Image.new("RGB", (1600, 900), INK)
    d = ImageDraw.Draw(card)
    f, start, end = report["frame"], report["start"], report["end"]
    actors, now = report["actors"], rows[f-start]
    colors = {}
    for n in actors:
        rgb = ImageColor.getrgb(bundle["actors"][n]["color"])
        colors[n] = rgb if sum(rgb) >= 280 else tuple(100+c*3//5 for c in rgb)
    landmarks = bundle.get("landmarks", {})
    marks = {k: _xz(p) if len(p) == 3 else p for k, p in landmarks.items()}
    points = [_xz(p) for row in rows for key, p in row.items() if not key.startswith("prop.")]
    points.extend(marks.values())
    eye, look = _xz(camera["eye"]), _xz(camera["look"])
    h = report["slice_y"]
    pixel, scale = _map(d, points, (40, 120, 1008, 758), planes, h)
    mini, _ = _map(d, points+[eye, look], (1032, 120, 1308, 332), planes, h, True)
    d.line([mini(eye), mini(look)], SKY, 2)
    x, y = mini(eye)
    d.rectangle((x-8, y-8, x+8, y+8), SKY, INK, 2)
    for i, (key, p) in enumerate(marks.items()):
        x, y = pixel(p)
        d.polygon([(x-8, y), (x, y-8), (x+8, y), (x, y+8)], GOLD)
        _text(d, x, y-24, _tag(key, 10) or f"M{i+1}", 15, GOLD, True, "mm")
    for name, actor in actors.items():
        x, y = mini(_xz(actor["hip"]))
        d.ellipse((x-6, y-6, x+6, y+6), colors[name], INK)
        _body(d, now, name, pixel, scale, colors[name],
              bundle["actors"][name].get("size", 1), actor["facing_xz"])
    for name in actors:
        _trail(d, [pixel(_xz(row[name+".Hip"])) for row in rows], f-start, colors[name])
    order = sorted(actors, key=lambda n: actors[n]["hip"][0])
    for i, (name, actor) in enumerate(actors.items()):
        _marker(d, pixel(_xz(actor["hip"])), actor, colors[name],
                -40 if name == order[0] else 40)
        _ledger(d, 350+266*i, name, actor, colors[name], report)

    _text(d, 40, 61, "BLOCKING", 44, PAPER, True)
    _text(d, 349, 63, f'F{f:03}    /    {report["seconds"]:.2f} s', 28, SKY, True)
    _text(d, 690, 61, f'SHOT   [{start}, {end})     {bundle["fps"]} fps', 20, MUTE)
    if report["actions"]:
        event = report["actions"][0]
        _text(d, 1560, 61, _tag(event["id"])+"   /   "+_tag(event["kind"]), 24, GOLD, True, "rm")
    _text(d, 1330, 145, "CAMERA", 16, SKY, True)
    _text(d, 1330, 182, _tag(report["shot"], 9) or f"F{start:03}", 24, PAPER, True)
    for i, line in enumerate((f'{bundle["width"]} x {bundle["height"]}',
                              f'Vertical  {camera["fov"]:g} deg', f'Eye  {camera["eye"][1]:.2f} m',
                              f'Slice  {h:.2f} m')):
        _text(d, 1330, 221+30*i, line, 18, MUTE)
    d.rectangle((40, 780, 1008, 860), PANEL)
    _trail(d, [(72, 820), (121, 820), (180, 820)], 1, PAPER)
    _text(d, 206, 820, "Past  /  Next", 18)
    d.polygon([(388, 810), (410, 820), (388, 830)], PAPER)
    _text(d, 425, 820, "Facing", 18)
    d.rectangle((565, 811, 589, 829), "#1b3d59", SKY, 2)
    _text(d, 603, 820, "Camera slice", 18)
    d.rectangle((800, 814, 826, 826), GOLD)
    _text(d, 840, 820, "Hip outside", 18)
    return card
