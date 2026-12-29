"""Sparse pose tracks -> a shared 3D coordinate system for rehearsal and controls."""
from __future__ import annotations

from dataclasses import replace
from math import cos, dist, hypot, isclose, isfinite, radians, sin
from re import fullmatch

if __package__:
    from .gesture_timing import phase
    from .pair_motion import Limb, solve_contact, solve_limb
    from .stage_acting import Performance
else:
    from gesture_timing import phase
    from pair_motion import Limb, solve_contact, solve_limb
    from stage_acting import Performance

# COCO-18 joint order. No estimated eyes or ears in this rig.
JOINTS = ("Nose", "Neck", "RShoulder", "RElbow", "RWrist", "LShoulder", "LElbow", "LWrist",
          "RHip", "RKnee", "RAnkle", "LHip", "LKnee", "LAnkle")
SIDES = (("R", -1), ("L", 1))
HAND = .08


def actor_order(bundle):
    """Keep pose indices, map labels and mask filenames in the same order."""
    # Legacy bundles only recorded the insertion order of the actor object.
    profiles = bundle["actors"]
    names = bundle.get("actor_order", list(profiles))
    if (not isinstance(names, list) or not all(isinstance(name, str) for name in names)
            or len(names) != len(profiles) or set(names) != set(profiles)):
        raise ValueError("invalid actor_order in rehearsal")
    return names


def _positive(x, key):
    if type(x) not in (int, float) or not isfinite(x) or x <= 0:
        raise ValueError(f"expected positive {key}")
    return x


def _vec(v):
    if not (isinstance(v, (tuple, list)) and len(v) == 3
            and all(type(x) in (int, float) and isfinite(x) for x in v)):
        raise ValueError(f"expected finite xyz triple, got {v!r}")
    return tuple(v)


def _add(a, b, t=1.):
    return tuple(x+t*y for x, y in zip(a, b, strict=True))


def _mix(a, b, t):
    return tuple(x*(1-t)+t*y for x, y in zip(a, b, strict=True))


def track(values, n):
    """Constant xyz, or [frame, xyz, optional easing *into* this key]."""
    if not isinstance(values, list) or not values:
        raise ValueError("missing position or keys")
    if not isinstance(values[0], list):
        return [_vec(values)] * n
    result = []
    for row in values:
        if not isinstance(row, list) or len(row) not in (2, 3):
            raise ValueError(f"invalid key: {row!r}")
        f, p = row[0], _vec(row[1])
        if type(f) is not int or not len(result) <= f < n:
            raise ValueError(f"invalid or non-increasing key time: {f}")
        if not result:
            if len(row) == 3:
                raise ValueError("first key cannot specify incoming timing")
            result.extend([p] * (f+1))
        else:
            a, start = result[-1], len(result)-1
            curve = row[2] if len(row) == 3 else "smooth"
            for i in range(start+1, f+1):
                result.append(_mix(a, p, phase((i-start)/(f-start), curve)))
    return result + [result[-1]]*(n-len(result))


def _rotate(angles):
    yaw, pitch, roll = map(radians, angles)
    def rotate(x, y, z):
        x, y = x*cos(roll) - y*sin(roll), y*cos(roll) + x*sin(roll)
        y, z = y*cos(pitch) - z*sin(pitch), z*cos(pitch) + y*sin(pitch)
        return (x*cos(yaw)+z*sin(yaw), y, z*cos(yaw)-x*sin(yaw))
    return rotate


def _body(name, actor, frames, arms, limits, acting):
    n = len(frames)
    size = _positive(actor.get("size", 1), "actor size")
    if not fullmatch(r"[^.\s]+", name) or not fullmatch("#[0-9a-fA-F]{6}", actor["color"]):
        raise ValueError("use distinct actor names without dots and #RRGGBB colours")
    keys = {"root", "body", "RWrist", "LWrist", "RAnkle", "LAnkle"}
    if unknown := actor.keys() - keys - {"size", "color", "face", "stance"}:
        raise ValueError(f"{name}: unknown rig fields {sorted(unknown)}")
    tracks = {k: track(actor[k], n) for k in keys}
    tracks["face"] = track(actor.get("face", actor["body"]), n)
    tracks["stance"] = track(actor.get("stance", actor["body"]), n)
    if acting:
        acting.apply(name, tracks, size)
    for f, row in enumerate(frames):
        p = {k: t[f] for k,t in tracks.items()}
        body, head, hips = (_rotate(p[k]) for k in ("body", "face", "stance"))
        root = p["root"]
        neck = _add(root, body(0,.52,0), size)
        skull = _add(neck, head(0,.155,.02), size)
        joints = dict(Hip=root, Chest=_mix(root,neck,.82), Neck=neck, Head=skull, Nose=_add(skull, head(0,-.01,.125), size))
        for side, sign in SIDES:
            wrist, ankle = side+"Wrist", side+"Ankle"
            shoulder = _add(root, body(sign*.183,.463,0), size)
            hip = _add(root, hips(sign*.102,0,0), size)
            elbow_pole = _add(shoulder, body(sign*.48,-1.,-.58), size)
            knee_pole = _add(hip, hips(sign*.14,-.28,1.), size)
            arm = Limb(shoulder, elbow_pole, .318*size, .303*size)
            arms[f][name+"."+wrist] = arm
            for label, limb, middle in [(wrist, arm, "Elbow"),
                    (ankle, Limb(hip, knee_pole, .452*size, .445*size), "Knee")]:
                pose = solve_limb(limb.root, p[label], limb.pole, limb.upper, limb.lower)
                gap = dist(pose.end, p[label])
                if gap > .0001:
                    limits.append(dict(frame=f, joint=f"{name}.{label}", gap_m=gap))
                joints[side+middle], joints[label] = pose
            joints[side+"Shoulder"] = shoulder
            joints[side+"Hip"] = hip
            joints[side+"Toe"] = _add(joints[ankle], hips(0,-.035,.144), size)
        row.update({name+"."+k: v for k,v in joints.items()})


def _closest_gap(previous, relative):
    """Minimum centre separation over one linear relative 3D sweep."""
    delta = _add(relative, previous, -1)
    length2 = sum(x*x for x in delta)
    if not length2:
        return hypot(*relative)
    u = -sum(p*d for p,d in zip(previous,delta)) / length2
    return hypot(*_add(previous,delta,max(0.,min(1.,u))))


def validate_misses(frames, events, actors, exposure):
    """Check final wrist paths, including the jumps between held drawings."""
    for event in events:
        if event["kind"] != "miss":
            continue
        a, b = event["a"], event["b"]
        clearance = HAND * sum(actors[k.split(".")[0]].get("size", 1) for k in (a, b))
        start = event["start"]
        previous = frames[exposure[max(0, start-1)]]
        last = _add(previous[a], previous[b], -1)
        for f in range(start, event["end"]):
            row = frames[exposure[f]]
            delta = _add(row[a], row[b], -1)
            # At a shared boundary, a touching pair can separate only if
            # squared distance is nondecreasing from the start of the sweep.
            if (f == start and not event.get("show_approach")
                    and isclose(hypot(*last), clearance, abs_tol=1e-10)
                    and sum(x * (y-x) for x, y in zip(last, delta)) >= 0):
                last = delta
            if _closest_gap(last, delta) <= clearance:
                raise ValueError(f"{event['id']}: intended miss touches on the path to F{f}")
            last = delta


def validate_release(frames, events, actors, exposure, acting):
    """A blocked hand must separate, and a released object cannot cross the empty hand."""
    event = next(e for e in events if e["id"] == acting["event"])
    a, b = event["a"], event["b"]
    ra, rb = (HAND * actors[k.split(".")[0]].get("size", 1) for k in (a, b))
    pairs = [(a, b, ra + rb)]
    if empty := acting.get("empty_wrist"):
        pairs.append((empty, "prop."+event["id"], (ra if empty == a else rb) + event["width"]/2))
    for left, right, clearance in pairs:
        previous = frames[exposure[event["end"]-1]]
        last = _add(previous[left], previous[right], -1)
        for f in range(event["end"], max(acting["ready"].values())+1):
            row = frames[exposure[f]]
            delta = _add(row[left], row[right], -1)
            if hypot(*delta) <= clearance or _closest_gap(last, delta) < clearance-1e-9:
                raise ValueError(f"{event['id']}: release intersects {left}/{right} on path to F{f}")
            last = delta


def _reserve(busy, wrists, n, start, end, blend, performance):
    def reserve(k, first, stop):
        for f in range(first, stop):
            if (f,k) in busy:
                raise ValueError(f"overlap at {k} F{f}, reduce blend or move the gesture")
            busy.add((f,k))

    for k in wrists:
        stop = min(n, end+blend)
        if performance:
            name = k.split(".")[0]
            ready = performance.ready[name]
            stop = ready if performance.exchange else max(stop, ready)
            # Another contact may not override the interrupted free-arm gesture.
            reserve(name+"."+performance.free[name], start, ready)
        reserve(k, max(0,start-blend), stop)


def _apply(e, actors, arms, frames, busy, attachments, performance):
    """Constrain the two surfaces. Blend *corrections* on approach and release."""
    n = len(frames)
    start, end, blend = e["start"], e["end"], e.get("blend", 2)
    if not all(type(x) is int for x in (start,end,blend)) or not (0 <= start < end <= n and 0 <= blend <= n):
        raise ValueError("event needs [start,end) inside clip and nonnegative blend")
    if e["kind"] not in ("block","hit","miss","slide","handoff"):
        raise ValueError("unrecognised interaction")
    a,b = e["a"],e["b"]
    if a not in arms[0] or b not in arms[0] or a == b:
        raise ValueError(f"expected two distinct wrists, got {a}, {b}")
    normal = _vec(e["normal"])
    axis = tuple(x/_positive(hypot(*normal), "normal length") for x in normal)
    prop = _positive(e["width"], "prop width") if e["kind"] == "handoff" else 0.
    offsets = [tuple(s*x*(HAND*actors[k.split(".")[0]].get("size",1)+prop/2) for x in axis)
               for k,s in [(a,1),(b,-1)]]
    points = track(e["point"], n) if e["kind"] != "miss" else None
    _reserve(busy, (a,b), n, start, end, blend, performance)
    exchange = performance if performance and performance.exchange else None
    if exchange:
        exchange.trial(points)
    corrections = []
    last = None
    for f in range(start, end):
        row = frames[f]
        pa,pb = (_add(row[k],v) for k,v in zip((a,b), offsets, strict=True))
        gap = dist(pa,pb)
        if points is None:
            corrections.append(dict(frame=f, before_m=gap, after_m=gap, shift_m=0.))
            continue
        limbs = [replace(arms[f][k], offset=v) for k,v in zip((a,b), offsets, strict=True)]
        last = solve_contact(*limbs, points[f], previous=last)
        if last.point is None:
            raise ValueError(f"{e['id']} F{f}: unreachable, gap {last.gap:.4f} m")
        shift = dist(last.point, points[f])
        if shift > _positive(e.get("max_shift", .05), "max_shift"):
            raise ValueError(f"{e['id']} F{f}: shared point moves {shift:.4f} m; restage")
        for k,pose in [(a,last.a),(b,last.b)]:
            row[k[:-5]+"Elbow"], row[k] = pose
        residual = dist(_add(row[a],offsets[0]), _add(row[b],offsets[1]))
        corrections.append(dict(frame=f, before_m=gap, after_m=residual, shift_m=shift,
                                point=last.point, da=_add(row[a], _add(pa,offsets[0],-1), -1),
                                db=_add(row[b], _add(pb,offsets[1],-1), -1)))
    def move_wrist(f, k, target):
        limb = arms[f][k]
        pose = solve_limb(limb.root, target, limb.pole, limb.upper, limb.lower)
        if performance and f >= end and dist(pose.end, target) > .0001:
            raise ValueError(f"{e['id']} F{f}: unreachable release at {k}")
        frames[f][k[:-5]+"Elbow"], frames[f][k] = pose

    if points is not None:
        for step in range(1,blend+1):
            weight = phase(1-step/(blend+1), "smooth")
            for f, edge in [(start-step, corrections[0]),(end-1+step, corrections[-1])]:
                if exchange and f >= end:
                    continue
                if 0 <= f < n:
                    for k,dk in [(a,"da"),(b,"db")]:
                        target = _add(frames[f][k], edge[dk], weight)
                        move_wrist(f, k, target)
    if exchange:
        for k in (a, b):
            name = k.split(".")[0]
            for f in range(end, exchange.ready[name]):
                target = exchange.separate(k, f, frames[end-1][k], frames[f][k],
                                           actors[name].get("size", 1))
                move_wrist(f, k, target)
    if prop:
        transfer = e.get("transfer", end)
        attachments.append(("prop."+e["id"], (a,b), offsets, transfer))
    return dict(id=e["id"], normal=axis, samples=corrections)


def pose(scene):
    """Preserve the original four-item pose API, including for acted scenes."""
    return solve(scene)[:4]


def solve(scene):
    """Include the effective event clock and branch for the bundle compiler."""
    n = scene["frames"]
    if type(n) is not int or n < 1 or type(scene["fps"]) is not int or scene["fps"] <= 0:
        raise ValueError("positive integer fps and frames required")
    frames,arms = [{} for _ in range(n)], [{} for _ in range(n)]
    limits = []
    actors = scene["actors"]
    if not actors or "prop" in actors:
        raise ValueError("need actors; 'prop' is reserved")
    if any("transfer" in e for e in scene["events"] if e["kind"] == "handoff"):
        raise ValueError("transfer is a solved result, use acting to choose a handoff")
    acting = Performance(scene) if "acting" in scene else None
    events = scene["events"]
    if acting:
        events = [acting.event if e["id"] == acting.event["id"] else e for e in events]
    for name, actor in actors.items():
        _body(name,actor,frames,arms,limits,acting)
    if acting:
        for item in limits:
            name = item["joint"].split(".")[0]
            if acting.affected(name, item["frame"]):
                raise ValueError(f"acting unreachable at {item['joint']} F{item['frame']}")
    before = [row.copy() for row in frames]
    reports, busy, ids, attachments = [], set(), set(), []
    for event in events:
        if not isinstance(event["id"], str) or not event["id"] or event["id"] in ids:
            raise ValueError("empty or duplicate event name")
        ids.add(event["id"])
        performance = acting if acting and event is acting.event else None
        reports.append(_apply(event,actors,arms,frames,busy,attachments,performance))
    validate_misses(frames, events, actors, range(n))
    # Bind after all final wrist paths are known, including subsequent events
    # and their blend windows, independently of the order in the source file.
    for name, wrists, offsets, transfer in attachments:
        for f,row in enumerate(frames):
            owner = int(transfer is not None and f >= transfer)
            row[name] = _add(row[wrists[owner]],offsets[owner])
    if acting:
        validate_release(frames, events, actors, range(n), acting.info)
    # Compare the constraint on the same object path. The "before" viewer
    # should show the original grip error, not remove the prop entirely.
    for src,dst in zip(frames,before,strict=True):
        dst.update({k:p for k,p in src.items() if k.startswith("prop.")})
    return frames, before, reports, limits, events, acting.info if acting else None
