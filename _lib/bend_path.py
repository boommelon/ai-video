"""Offline elbow swivel optimization for solved world-space poses (metres)."""

from math import cos, dist, hypot, sin, tau

_DIVISIONS = 32


def _sub(a, b):
    return a[0]-b[0], a[1]-b[1], a[2]-b[2]


def _add(a, b, t):
    return a[0]+t*b[0], a[1]+t*b[1], a[2]+t*b[2]


def _dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def _unit(v):
    r = hypot(*v)
    return tuple(x/r for x in v) if r > 1e-10 else None


def _gap(a, b):
    """Distance from the origin to segment ab."""
    v = _sub(b, a)
    t = min(1., max(0., -_dot(a, v)/(_dot(v, v) or 1.)))
    return hypot(*_add(a, v, t))


def _guard(row, name, shoulder, wrist, size):
    hip, neck = row.get(name+'.Hip'), row.get(name+'.Neck')
    up = hip and neck and _unit(_sub(neck, hip))
    if not up:
        return lambda p: True

    def flat(p):
        d = _sub(p, hip)
        return _add(d, up, -_dot(d, up))

    a, b = flat(shoulder), flat(wrist)
    radius = .15*size
    upper, lower = min(radius, hypot(*a)), min(radius, hypot(*b))

    def allowed(p):
        e = flat(p)
        return (_dot(a, e) >= 0 and hypot(*e) >= radius
                and _gap(a, e) >= upper-1e-10 and _gap(e, b) >= lower-1e-10)
    return allowed


class _Circle:
    def __init__(self, row, name, arm, size):
        s, e, w = (row[arm+k] for k in ('Shoulder', 'Elbow', 'Wrist'))
        self.s, self.e, self.w = s, e, w
        self.allowed = _guard(row, name, s, w, size)
        self.bend = None
        axis = _unit(_sub(w, s))
        if axis is None:
            return
        # Rotate the measured elbow about SW. No nominal lengths or IK re-solve.
        self.c = _add(s, axis, _dot(_sub(e, s), axis))
        self.u = _sub(e, self.c)
        if hypot(*self.u) < 1e-8*size:
            return
        self.bend = _unit(self.u)
        x, y, z = axis
        a, b, d = self.u
        self.v = (y*d-z*b, z*a-x*d, x*b-y*a)

    def sample(self, angle):
        if not angle:
            return self.e
        return _add(_add(self.c, self.u, cos(angle)), self.v, sin(angle))


def _active(track, rate, size):
    # Keep deliberate gestures intact outside a short lead-in and follow-through.
    pad = max(2, round(5*rate))
    active = set()
    for i, p in enumerate(track):
        jump = False
        if i and p.bend and track[i-1].bend:
            q = track[i-1]
            turn = _dot(p.bend, q.bend)
            excess = dist(p.e, q.e) - max(dist(p.s, q.s), dist(p.w, q.w))
            jump = turn < 0 or (turn <= cos(min(tau/4, .55/rate)) and excess >= .045*size/rate)
        if jump or not p.allowed(p.e):
            active.update(range(i-pad, i+pad+1))
    return active


def _seed(track, active, rate):
    """Shortest path across coarse samples, including antipodal flips."""
    steps, blocked = [], set()
    speed = 4*rate**2
    for i, circle in enumerate(track):
        count = _DIVISIONS if i in active and circle.bend else 1
        choices = {}
        for n in (count, 8*count):
            for k in range(n):
                t = k*tau/n
                p = circle.sample(t)
                if circle.allowed(p):
                    choices[t] = p
            if choices or count == 1:
                break
        if not choices:
            blocked.add(i)
            choices[0.] = circle.e
        step = {}
        for t, p in choices.items():
            cost, parent = (0., None)
            if steps:
                cost, parent = min((cost + speed*dist(q, p)**2, angle)
                                   for angle, (cost, _, q) in steps[-1].items())
            step[t] = (cost + dist(circle.e, p)**2, parent, p)
        steps.append(step)
    t = min(steps[-1], key=lambda a: steps[-1][a][0])
    angles, path = [], []
    for step in reversed(steps):
        angles.append(t)
        _, t, p = step[t]
        path.append(p)
    return angles[::-1], path[::-1], blocked


def _target(path, i, original, weight):
    # Complete the square in p[i] for fidelity + squared second differences.
    target, mass = original, 1.
    for j in range(max(1, i-1), min(len(path)-1, i+2)):
        b = -2 if i == j else 1
        mass += weight*b*b
        for k, a in ((j-1, 1), (j, -2), (j+1, 1)):
            if i != k:
                target = _add(target, path[k], -weight*a*b)
    return tuple(x/mass for x in target)


def _solve(track, rate, size):
    active = _active(track, rate, size)
    if not active:
        return [c.e for c in track], []
    angles, path, blocked = _seed(track, active, rate)
    free = [i for i, c in enumerate(track) if i in active and c.bend and i not in blocked]
    for sweep in range(24 if len(path) > 2 else 0):
        delta = tau/_DIVISIONS * .5**(sweep//3)
        for i in (free if sweep % 2 else reversed(free)):
            circle = track[i]
            center = _target(path, i, circle.e, 8*rate**4)
            best = dist(center, path[i])
            for t in (angles[i]-delta, angles[i]+delta, 0.):
                p = circle.sample(t)
                if dist(center, p) < best and circle.allowed(p):
                    angles[i], path[i], best = t, p, dist(center, p)
    return path, sorted(blocked)


def _peak(path):
    return max(map(dist, path, path[1:]), default=0.)


def relax(frames, actors, fps, *, enabled=True):
    """Replace elbow points in place. Return per-arm diagnostics in metres."""
    if not enabled:
        return {}
    if type(fps) is not int or fps <= 0:
        raise ValueError("expected positive integer fps")
    report = {}
    for name, actor in actors.items():
        size = actor.get('size', 1.)
        for side in 'RL':
            arm = name+'.'+side
            key = arm+'Elbow'
            if not frames or key not in frames[0]:
                continue
            track = [_Circle(row, name, arm, size) for row in frames]
            original = [c.e for c in track]
            path, blocked = _solve(track, fps/24., size)
            for row, p in zip(frames, path):
                if p is not row[key]:
                    row[key] = list(p) if isinstance(row[key], list) else p
            report[arm] = dict(peak_before_m=_peak(original), peak_after_m=_peak(path),
                               max_change_m=max(map(dist, original, path)), blocked=blocked)
    return report
