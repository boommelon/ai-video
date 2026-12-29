"""Plan cuts between static perspective cameras on one world-space clock."""

from dataclasses import dataclass
from heapq import nsmallest
from math import asin, atan2, degrees, dist, hypot, isfinite, radians, tan

__all__ = ["plan", "project"]


def _number(x):
    return type(x) in (float, int) and isfinite(x)


def _point(p):
    if not isinstance(p, (list, tuple)) or len(p) != 3 or not all(map(_number, p)):
        raise ValueError("expected three finite coordinates")
    return p


def _sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def _unit(v):
    length = hypot(*v)
    if not length:
        raise ValueError("camera eye and look must differ")
    return tuple(x / length for x in v)


class _Lens:
    def __init__(self, camera, aspect):
        if not isinstance(camera, dict) or set(camera) != {"eye", "look", "fov"}:
            raise ValueError("camera requires eye, look and fov")
        if not _number(aspect) or aspect <= 0:
            raise ValueError("aspect must be positive")
        fov = camera["fov"]
        if not _number(fov) or not 0 < fov < 180:
            raise ValueError("vertical fov must be between 0 and 180 degrees")
        self.eye = _point(camera["eye"])
        self.forward = _unit(_sub(_point(camera["look"]), self.eye))
        right = _cross(self.forward, (0, 1, 0))
        self.right = _unit(right) if any(right) else (1, 0, 0)
        self.up = _cross(self.right, self.forward)
        self.y = tan(radians(fov) / 2)
        self.x = self.y * aspect

    def coordinates(self, p):
        v = _sub(p, self.eye)
        return _dot(v, self.right), _dot(v, self.up), _dot(v, self.forward)

    def uv(self, x, y, depth):
        if depth == 0:
            raise ValueError("point on the eye plane has no projection")
        return 0.5 + x / (2 * self.x * depth), 0.5 - y / (2 * self.y * depth)


def project(point, camera, aspect):
    """Return unclipped top-left UV and signed forward depth in metres."""
    lens = _Lens(camera, aspect)
    xyz = lens.coordinates(_point(point))
    return *lens.uv(*xyz), xyz[2]


def _point_gap(p, a, ab):
    ap = _sub(p, a)
    length2 = _dot(ab, ab)
    t = min(1, max(0, _dot(ap, ab) / length2)) if length2 else 0
    return hypot(*(v - t * w for v, w in zip(ap, ab)))


def _gap(a, b, c, d):
    """Distance between two finite segments, including parallel and point cases."""
    u, v = _sub(b, a), _sub(d, c)
    n = _cross(u, v)
    den = _dot(n, n)
    if den:
        w = _sub(c, a)
        if 0 <= _dot(_cross(w, v), n) <= den and 0 <= _dot(_cross(w, u), n) <= den:
            return abs(_dot(w, n)) / den**0.5
    return min(_point_gap(a, c, v), _point_gap(b, c, v), _point_gap(c, a, u), _point_gap(d, a, u))


def _names(values, valid):
    if (
        not isinstance(values, (list, tuple))
        or not values
        or not all(isinstance(k, str) and k in valid for k in values)
        or len(set(values)) != len(values)
    ):
        raise ValueError(f"expected distinct known names, got {values!r}")
    return tuple(values)


def _windows(frames, beats):
    guards = [{} for _ in frames]
    protected = set()
    for beat in beats:
        if not isinstance(beat, dict) or beat.keys() - {"frame", "before", "after", "radius", "points"}:
            raise ValueError("invalid beat fields")
        t, pre, post = beat.get("frame"), beat.get("before", 0), beat.get("after", 0)
        radius = beat.get("radius", 0)
        if (
            not all(type(x) is int and x >= 0 for x in (t, pre, post))
            or not 0 <= t - pre <= t + post < len(frames)
            or not _number(radius)
            or radius < 0
        ):
            raise ValueError("invalid beat window or radius")
        protected.update(range(t - pre + 1, t + post + 1))
        for i in range(t - pre, t + post + 1):
            for k in _names(beat.get("points"), frames[i]):
                guards[i][k] = max(radius, guards[i].get(k, 0))
    return guards, protected


def _clearances(frames, rules):
    by_frame = {}
    if not isinstance(rules, (list, tuple)):
        raise TypeError("expected a list of clearances")
    fields = {"frame", "a", "b", "ra", "rb", "min_deg"}
    for rule in rules:
        if not isinstance(rule, dict) or rule.keys() - fields:
            raise ValueError("invalid clearance fields")
        t = rule.get("frame")
        ra, rb, minimum = rule.get("ra"), rule.get("rb"), rule.get("min_deg", 0)
        if (
            type(t) is not int
            or not 0 <= t < len(frames)
            or not all(_number(r) and r > 0 for r in (ra, rb))
            or not _number(minimum)
            or not 0 <= minimum < 180
        ):
            raise ValueError("invalid clearance frame, radii or min_deg")
        a, b = _names((rule.get("a"), rule.get("b")), frames[t])
        by_frame.setdefault(t, []).append((a, b, ra, rb, minimum))
    return by_frame


def _schedule(n, cameras, shots):
    if shots is None:
        return [tuple(sorted(cameras))] * n, set()
    allowed, required = [], set()
    for shot in shots:
        if not isinstance(shot, dict) or shot.keys() - {"end", "cameras"}:
            raise ValueError("invalid shot fields")
        end = shot.get("end")
        if type(end) is not int or not len(allowed) < end <= n:
            raise ValueError("shot ends must increase within the scene")
        choices = _names(shot.get("cameras", sorted(cameras)), cameras)
        allowed.extend([tuple(sorted(choices))] * (end - len(allowed)))
        required.add(end)
    if len(allowed) != n:
        raise ValueError("shots must cover all frames")
    return allowed, required


@dataclass
class _View:
    costs: dict
    center: tuple


def blocker(eye, frame, key, bodies):
    """First authored capsule intersecting this centre sightline, if any."""
    for a, b, radius in bodies:
        if key not in (a, b) and _gap(eye, frame[key], frame[a], frame[b]) <= radius:
            return a, b
    return None


def _view(lens, frame, focus, contacts, bodies, axis, size, checks):
    guard = contacts.copy() if checks else contacts
    for a, b, ra, rb, minimum in checks:
        u, v = _sub(frame[a], lens.eye), _sub(frame[b], lens.eye)
        if _dot(u, lens.forward) <= ra or _dot(v, lens.forward) <= rb:
            return f"clearance {a}/{b}: sphere reaches or lies behind eye plane"
        # Each sphere covers a cone of rays with half-angle asin(radius / distance).
        angle = atan2(hypot(*_cross(u, v)), _dot(u, v))
        gap = degrees(angle - asin(ra / hypot(*u)) - asin(rb / hypot(*v)))
        if gap <= 1e-10 or gap < minimum:
            return f"clearance {a}/{b}: projected gap {gap:.9g} deg (need > 1e-10 and >= {minimum:g} deg)"
        guard[a] = max(guard.get(a, 0), ra)
        guard[b] = max(guard.get(b, 0), rb)

    points = {}
    hidden = 0
    for k in dict.fromkeys((*focus, *guard)):
        p = frame[k]
        x, y, z = lens.coordinates(p)
        r = guard.get(k, 0)
        if z <= 0:
            return f"{k} behind or on eye plane"
        # Signed distances from the four planes must contain the entire guard ball.
        if (
            z * lens.x * (1 + 1e-12) < abs(x) + r * hypot(1, lens.x)
            or z * lens.y * (1 + 1e-12) < abs(y) + r * hypot(1, lens.y)
        ):
            return f"{k} outside frame or insufficient margin"
        points[k] = lens.uv(x, y, z)
        if blocked := blocker(lens.eye, frame, k, bodies):
            if k in guard:
                return f"{k} blocked by {blocked[0]}/{blocked[1]}"
            hidden += 1

    us, vs = zip(*(points[k] for k in focus))
    center = ((max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2)
    span = max(max(us) - min(us), max(vs) - min(vs))
    margin = min(min(us), min(vs), 1 - max(us), 1 - max(vs))
    costs = {
        "scale": abs(span - size) if len(focus) > 1 else 0,
        "edge": max(0, 1 - margin / 0.10),
        "occlusion": 2 * hidden / len(focus),
        "framing": dist(center, (0.5, 0.5)),
        "contact": sum(dist(points[k], (0.5, 0.5)) for k in contacts) / max(1, len(contacts)),
    }
    if axis:
        a, b = (frame[k] for k in axis)
        p, q = lens.coordinates(a), lens.coordinates(b)
        gap = abs(lens.uv(*p)[0] - lens.uv(*q)[0]) if min(p[2], q[2]) > 0 else 0
        costs["overlap"] = max(0, 1 - gap / 0.18)
    return _View(costs, center)


@dataclass
class _Path:
    cost: float
    name: str
    costs: dict
    center: tuple
    prev: "_Path | None"


def _advance(paths, views, sides, minimum, cut_cost, can_cut, must_cut):
    pool = {}

    def add(name, age, costs, prefixes):
        rows = pool.setdefault((name, age), [])
        local = sum(costs.values())
        for p in prefixes:
            total = local if p is None else p.cost + local
            rows.append(_Path(total, name, costs, views[name].center, p))

    if not paths:
        for name, view in views.items():
            add(name, 1, view.costs, [None])
    for (old, age), prefixes in paths.items():
        # Above minimum age all continuations have identical constraints.
        if not must_cut and old in views:
            add(old, min(age + 1, minimum), views[old].costs, prefixes)
        if not can_cut or age < minimum:
            continue
        for name, view in views.items():
            if name == old:
                continue
            crossing = sides.get(old, 0) * sides.get(name, 0) < 0
            costs = dict(
                view.costs,
                cut=cut_cost,
                crossing=3.0 if crossing else 0,
                shift=dist(prefixes[0].center, view.center),
            )
            add(name, 1, costs, prefixes)
    return {key: nsmallest(2, rows, key=lambda p: p.cost) for key, rows in pool.items()}


def _result(path, cameras, n):
    total = path.cost
    shots = []
    for t in reversed(range(n)):
        if not shots or path.name != shots[-1]["name"]:
            shots.append({"name": path.name, "camera": cameras[path.name], "end": t + 1, "costs": {}})
        shot = shots[-1]
        shot["start"] = t
        for k, v in path.costs.items():
            shot["costs"][k] = shot["costs"].get(k, 0) + v
        path = path.prev
    return {"cost": total, "shots": shots[::-1]}


def plan(
    frames,
    cameras,
    aspect,
    *,
    focus,
    axis=None,
    bodies=(),
    beats=(),
    clearances=(),
    shots=None,
    size=0.65,
    min_frames=1,
    cut_cost=1.5,
):
    """Find the two cheapest feasible edits. See docs/STAGE_CAMERA.md for the schema."""
    if not isinstance(frames, list) or not frames or not all(isinstance(f, dict) for f in frames):
        raise ValueError("expected a nonempty list of frame dictionaries")
    if not isinstance(cameras, dict) or not cameras or not all(isinstance(k, str) for k in cameras):
        raise ValueError("expected named cameras")
    if (
        not _number(size)
        or not 0 < size <= 1
        or type(min_frames) is not int
        or min_frames < 1
        or not _number(cut_cost)
        or cut_cost < 0
    ):
        raise ValueError("invalid size, minimum duration or cut cost")
    lenses = {k: _Lens(c, aspect) for k, c in cameras.items()}
    focus = _names(focus, frames[0])
    needed = set(focus)
    if axis is not None:
        if len(_names(axis, frames[0])) != 2:
            raise ValueError("axis requires two names")
        needed.update(axis)
    bodies = tuple(bodies)
    for a, b, r in bodies:
        if not _number(r) or r <= 0 or not isinstance(a, str) or not isinstance(b, str):
            raise ValueError("expected body endpoints and a positive radius")
        needed.update((a, b))
    for t, frame in enumerate(frames):
        if not needed <= frame.keys() or not all(isinstance(k, str) for k in frame):
            raise ValueError(f"missing or invalid point names at frame {t}")
        for p in frame.values():
            _point(p)
    guards, protected = _windows(frames, beats)
    checks = _clearances(frames, clearances)
    allowed, required = _schedule(len(frames), cameras, shots)
    rejected = []
    paths = {}
    for t, frame in enumerate(frames):
        current = {}
        for name in allowed[t]:
            view = _view(lenses[name], frame, focus, guards[t], bodies, axis, size, checks.get(t, ()))
            if isinstance(view, str):
                rejected.append({"frame": t, "name": name, "reason": view})
            else:
                current[name] = view

        must_cut = t in required
        can_cut = t not in protected and (shots is None or must_cut)
        if must_cut and not can_cut:
            return {"plans": [], "rejected": rejected, "failure": f"cut inside beat at frame {t}"}
        sides = {}
        if axis and can_cut:
            # Evaluate both cameras on the same axis, even if the actors just swapped.
            a, b = (frame[k] for k in axis)
            sides = {k: _cross(_sub(b, a), _sub(lens.eye, a))[1] for k, lens in lenses.items()}
        paths = _advance(paths, current, sides, min_frames, cut_cost, can_cut, must_cut)
        if not paths:
            return {"plans": [], "rejected": rejected, "failure": f"no feasible path at frame {t}"}
    final = nsmallest(
        2, (p for (_, age), rows in paths.items() if age == min_frames for p in rows), key=lambda p: p.cost
    )
    return {
        "plans": [_result(p, cameras, len(frames)) for p in final],
        "rejected": rejected,
        "failure": None if final else "last shot shorter than min_frames",
    }
