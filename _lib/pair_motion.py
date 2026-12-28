"""Fixed-length two-bone IK and nearest mutual contact in world metres."""

from dataclasses import dataclass, field
from math import dist, hypot, isfinite, sqrt
from typing import NamedTuple

Vec3 = tuple[float, float, float]
_ZERO = (0.0, 0.0, 0.0)
_AXES = ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))


def _number(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x):
        raise ValueError("expected a finite number")
    return float(x)


def _xyz(v):
    if not isinstance(v, (tuple, list)) or len(v) != 3:
        raise ValueError("expected three world coordinates")
    return _number(v[0]), _number(v[1]), _number(v[2])


def _sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _along(p, axis, t):
    return p[0] + t * axis[0], p[1] + t * axis[1], p[2] + t * axis[2]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _unit(v):
    length = hypot(*v)
    if not length:
        return _AXES[0]
    return v[0] / length, v[1] / length, v[2] / length


def _perpendicular(axis, hint, previous=None):
    # Project twice to remove axial residue before normalizing a tiny vector.
    side = _along(hint, axis, -_dot(hint, axis))
    if hypot(*side) <= 1e-10 * hypot(*hint):
        if previous is not None:
            return _perpendicular(axis, previous)
        side = min(_AXES, key=lambda v: abs(_dot(v, axis)))
    side = _unit(_along(side, axis, -_dot(side, axis)))
    if previous is not None and _dot(side, previous) < 0:
        return _sub(_ZERO, side)
    return side


def _circle(a, b, d):
    """Axial offset and radius of two intersecting spheres, d > 0."""
    total, diff = a + b, abs(a - b)
    if d >= total:
        return a, 0.0
    if d <= diff:
        return (a if a >= b else -a), 0.0
    x = 0.5 * (d + (a - b) / d * total)
    # Factored Heron formula stays useful near full fold and extension.
    h = 0.5 * sqrt((total - d) * (total + d) * ((d - diff) / d) * ((d + diff) / d))
    return x, h


@dataclass(frozen=True)
class Limb:
    """World points, segment lengths and world vector from end to shared marker."""

    root: Vec3
    pole: Vec3
    upper: float
    lower: float
    offset: Vec3 = _ZERO

    def __post_init__(self):
        for name in ("root", "pole", "offset"):
            object.__setattr__(self, name, _xyz(getattr(self, name)))
        for name in ("upper", "lower"):
            length = _number(getattr(self, name))
            if length <= 0:
                raise ValueError("bone lengths must be positive")
            object.__setattr__(self, name, length)

    @property
    def _reach(self):
        return abs(self.upper - self.lower), self.upper + self.lower

    @property
    def _center(self):
        return _along(self.root, self.offset, 1.0)


class Pose(NamedTuple):
    joint: Vec3
    end: Vec3


@dataclass(frozen=True)
class Contact:
    """Both corrected poses. A missing point denotes disjoint workspaces."""

    a: Pose
    b: Pose
    point: Vec3 | None
    gap: float
    _bends: tuple[Vec3, Vec3] = field(repr=False)


def _pose(limb, end, previous=None):
    delta = _sub(end, limb.root)
    pole = _sub(limb.pole, limb.root)
    d = hypot(*delta)
    if d == 0:
        bend = previous or _unit(pole)
        return Pose(_along(limb.root, bend, limb.upper), end), bend
    axis = _unit(delta)
    bend = _perpendicular(axis, pole, previous)
    x, h = _circle(limb.upper, limb.lower, d)
    joint = _along(_along(limb.root, axis, x), bend, h)
    return Pose(joint, end), bend


def solve_limb(root: Vec3, target: Vec3, pole: Vec3, upper: float, lower: float) -> Pose:
    """Return (joint, end). Clamp only the radial reach, never stretch a bone."""
    limb = Limb(root, pole, upper, lower)
    target = _xyz(target)
    delta = _sub(target, limb.root)
    d = hypot(*delta)
    near, far = limb._reach
    if d == 0 and near > 0:
        # At the root every radial direction ties. Aim the joint at the pole.
        target = _along(limb.root, _unit(_sub(limb.pole, limb.root)), upper - lower)
    elif not near <= d <= far:
        target = _along(limb.root, _unit(delta), min(far, max(near, d)))
    return _pose(limb, target)[0]


def _markers(a, b, target, last):
    """Closest shared marker, or the closest distinct markers on disjoint shells."""
    ca, cb = a._center, b._center
    amin, amax = a._reach
    bmin, bmax = b._reach
    d = dist(ca, cb)
    if not d:
        # The two allowed radius intervals might themselves be disjoint.
        axis = _unit(_sub(target if target != ca else last, ca))
        r = dist(ca, target)
        if amin > bmax:
            return _along(ca, axis, amin), _along(cb, axis, bmax), False
        if bmin > amax:
            return _along(ca, axis, amax), _along(cb, axis, bmin), False
        lo, hi = max(amin, bmin), min(amax, bmax)
        point = target if lo <= r <= hi else _along(ca, axis, min(hi, max(lo, r)))
        return point, point, True

    axis = _unit(_sub(cb, ca))
    # Use exactly the same comparisons as in the circle test below.
    if d > amax + bmax:
        return _along(ca, axis, amax), _along(cb, axis, -bmax), False
    if d < amin - bmax:
        return _along(ca, axis, amin), _along(cb, axis, bmax), False
    if d < bmin - amax:
        return _along(ca, axis, -amax), _along(cb, axis, -bmin), False

    # A feasible single-shell projection is already globally optimal.
    for center, lo, hi, other, low, high in (
        (ca, amin, amax, cb, bmin, bmax),
        (cb, bmin, bmax, ca, amin, amax),
    ):
        r = dist(center, target)
        p = target
        if not lo <= r <= hi:
            direction = _unit(_sub(target if r else last, center))
            p = _along(center, direction, min(hi, max(lo, r)))
        if low <= dist(p, other) <= high:
            return p, p, True

    # Both bounds active. On each intersection circle only the point nearest
    # the target matters. A target on the axis leaves the azimuth free.
    hint = _sub(target, ca)
    if hypot(*_along(hint, axis, -_dot(hint, axis))) <= 1e-10 * hypot(*hint):
        hint = _sub(last, ca)
    side = _perpendicular(axis, hint)
    candidates = []
    for ra in (amin, amax):
        for rb in (bmin, bmax):
            if abs(ra - rb) <= d <= ra + rb:
                x, h = _circle(ra, rb, d)
                candidates.append(_along(_along(ca, axis, x), side, h))
    best = min(candidates, key=lambda p: (dist(p, target), dist(p, last)))
    return best, best, True


def solve_contact(a: Limb, b: Limb, target: Vec3, *, previous: Contact | None = None) -> Contact:
    """Project target onto both reaches. Pass the last result to track bend sides."""
    target = _xyz(target)
    last = previous.point if previous and previous.point is not None else target
    pa, pb, reached = _markers(a, b, target, last)
    old_a, old_b = previous._bends if previous else (None, None)
    pose_a, bend_a = _pose(a, _sub(pa, a.offset), old_a)
    pose_b, bend_b = _pose(b, _sub(pb, b.offset), old_b)
    return Contact(pose_a, pose_b, pa if reached else None, dist(pa, pb), (bend_a, bend_b))
