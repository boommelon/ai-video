"""A hanging strip driven by swept contact with world-space tracks."""

from math import ceil, cos, exp, isfinite, pi, sin, sqrt


def _number(value, name, *, positive=False):
    if (type(value) not in (int, float) or not isfinite(value)
            or value < 0 or (positive and value == 0)):
        raise ValueError(f"invalid {name}")
    return value


def _xyz(p, name):
    if not (isinstance(p, (tuple, list)) and len(p) == 3
            and all(type(x) in (int, float) and isfinite(x) for x in p)):
        raise ValueError(f"expected xyz for {name}")
    return list(p)


def _mix(a, b, t):
    return [x*(1-t) + y*t for x, y in zip(a, b)]


def _clamp(x, low, high):
    return max(low, min(high, x))


def _local(point, top, angle):
    x, y, z = (a - b for a, b in zip(point, top))
    c, s = cos(angle), sin(angle)
    return x*c + y*s, x*s - y*c, z


def _world(top, angle, across, down, depth=0.):
    c, s = cos(angle), sin(angle)
    return [top[0] + across*c + down*s, top[1] + across*s - down*c, top[2] + depth]


def _sweep(a, b, bounds, radius):
    """Closed contact interval of a sphere against a box, in local segment time."""
    for x, y, (low, high) in zip(a, b, bounds):
        if min(x, y) > high + radius + 1e-12 or max(x, y) < low - radius - 1e-12:
            return None
    # Each face crossing changes which coordinates contribute to squared distance.
    # Between crossings that distance is quadratic, including near rounded corners.
    delta = [y - x for x, y in zip(a, b)]
    cuts = {0., 1.}
    for x, v, faces in zip(a, delta, bounds):
        if v:
            cuts.update(t for edge in faces if 0 < (t := (edge - x) / v) < 1)
    cuts = sorted(cuts)
    first, last = None, None
    for lo, hi in zip(cuts, cuts[1:]):
        mid = (lo + hi) / 2
        offsets = []
        for x, v, (low, high) in zip(a, delta, bounds):
            p = x + mid*v
            if p < low or p > high:
                offsets.append((p - _clamp(p, low, high), v))
        speed2 = sum(v*v for _, v in offsets)
        center = -sum(d*v for d, v in offsets) / speed2 if speed2 else 0.
        gap = radius**2 - sum((d + center*v)**2 for d, v in offsets)
        if gap < -1e-12 * radius**2:
            continue
        span = sqrt(max(0., gap) / speed2) if speed2 else 1.
        start, stop = max(lo, mid + center - span), min(hi, mid + center + span)
        if start <= stop + 1e-12:
            if first is None:
                first = min(start, hi)
            last = max(stop, lo)
    if first is not None:
        return first, last


def _advance(angle, speed, dt, omega, damping):
    """Exact free decay with damped angular frequency omega."""
    decay = exp(-damping * dt)
    c, s = cos(omega * dt), sin(omega * dt)
    v = (speed + damping * angle) / omega
    new = decay * (angle*c + v*s)
    return new, decay * omega * (v*c - angle*s) - damping * new


def _sign(x):
    return (x > 0) - (x < 0)


def _crossings(tracks, radii, top, length):
    """Track side changes at the fixed vertical plane, even far below the strip."""
    events = []
    for name, points in tracks.items():
        home = side = 0
        for i, p in enumerate(points):
            direction = _sign(p[0] - top[0])
            if not direction:
                continue
            if side and direction != side:
                a = points[i-1]
                t = (top[0] - a[0]) / (p[0] - a[0])
                center = _mix(a, p, t)
                events.append(dict(frame=i, time=i-1+t, wrist=name, direction=direction,
                                   kind="return" if direction == home else "cross",
                                   center=center, below=center[1]+radii[name] < top[1]-length))
            home = home or direction
            side = direction
    return sorted(events, key=lambda e: e["time"])


def solve(bundle, item):
    """Return world frames, contact episodes, plane crossings and source-frame pins.

    Use the corrected tracks before exposure selection. Each wrist drives the
    strip only on entry. An optional radii map admits other spherical tracks.
    """
    fps, frames = bundle["fps"], bundle["frames"]
    if type(fps) is not int or fps <= 0 or not frames:
        raise ValueError("expected positive integer fps and nonempty frames")
    top = _xyz(item.get("top"), "top")
    length = _number(item.get("length"), "length", positive=True)
    half = _number(item.get("width"), "width", positive=True) / 2
    depth = _number(item.get("depth", 0.), "depth")
    bounds = ((-half, half), (0., length), (-depth, depth))
    gain = _number(item.get("gain", .85), "gain")
    damping = _number(item.get("damping", 3.5), "damping")
    omega = 2*pi * _number(item.get("frequency", 1.35), "frequency", positive=True)
    names = item.get("wrists")
    if not (isinstance(names, (list, tuple)) and 1 <= len(names) <= 2
            and all(isinstance(k, str) and k for k in names) and len(set(names)) == len(names)):
        raise ValueError("expected one or two distinct wrists")
    tracks, radii = {}, {}
    for name in names:
        radius = item.get("radii", {}).get(name)
        if radius is None:
            actor = bundle["actors"][name.split(".")[0]]
            radius = .08 * _number(actor.get("size", 1.), "size", positive=True)
        radii[name] = _number(radius, "radius", positive=True)
        tracks[name] = [_xyz(row.get(name), name) for row in frames]

    crossings = _crossings(tracks, radii, top, length)
    hits, active, result = [], {}, []
    angle = speed = 0.
    # Subdivide rotation only. Each linear sweep is continuous at any wrist speed.
    steps = max(1, ceil(240 / fps))
    for i, row in enumerate(frames):
        for j in range(steps if i else 1):
            end, speed = _advance(angle, speed, 1 / (steps*fps), omega, damping)
            kick = 0.
            for name, points in tracks.items():
                p, q = points[max(0, i-1)], points[i]
                a = _local(_mix(p, q, j/steps), top, angle)
                b = _local(_mix(p, q, (j+1)/steps), top, end)
                interval = _sweep(a, b, bounds, radii[name])
                if interval is None:
                    if name in active:
                        active.pop(name).update(leave=i, leave_time=i-1+j/steps)
                    continue
                enter, leave = interval
                if name not in active:
                    local = [_clamp(x, *edges) for x, edges in zip(_mix(a, b, enter), bounds)]
                    theta = angle + enter * (end - angle)
                    velocity = [(y-x)*fps for x, y in zip(p, q)]
                    tangent = velocity[0]*cos(theta) + velocity[1]*sin(theta)
                    kick += gain * tangent * local[1] / length**2
                    hit = dict(frame=i, time=i-1+(j+enter)/steps if i else 0.,
                               wrist=name, direction=_sign(tangent), velocity=velocity,
                               point=_world(top, theta, *local), leave=None, leave_time=None)
                    active[name] = hit
                    hits.append(hit)
                if leave < 1 - 1e-10:
                    active.pop(name).update(leave=i, leave_time=i-1+(j+leave)/steps)
            angle = end
            if kick:
                speed = _clamp(speed + kick, -omega, omega)
        result.append(dict(top=top.copy(), bottom=_world(top, angle, 0., length),
                           angle=angle, touching=sorted(active),
                           distance={k: row[k][0] - top[0] for k in names}))

    pins = set()
    for event in hits + crossings:
        for i in (event["frame"], event.get("leave")):
            if i is not None:
                pins.update((max(0, i-1), i))
    exposure = bundle.get("exposure", range(len(frames)))
    return dict(frames=result, hits=sorted(hits, key=lambda e: e["time"]),
                crossings=crossings, pins=sorted(pins),
                missing_pins=sorted(i for i in pins if exposure[i] != i))
