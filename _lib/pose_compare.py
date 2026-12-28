"""Compare projected COCO18 rehearsals with unordered detections on one shot."""
from cmath import phase
from math import degrees, fsum, isfinite, sqrt

_TORSO = (1, 2, 5, 8, 11)
_MIN_CONF = 0.3


def _read(sequence):
    frames = []
    for people in sequence:
        if len(people) > 2:
            raise ValueError("expected at most two people per frame")
        frame = []
        for person in people:
            if len(person) != 18:
                raise ValueError("expected COCO18")
            joints = {}
            for j, point in enumerate(person):
                x, y, c = point
                if not all(type(v) in (int, float) and isfinite(v) for v in point) or not 0 <= c <= 1:
                    raise ValueError("expected finite coordinates and confidence in [0, 1]")
                if c >= _MIN_CONF:
                    joints[j] = complex(x, y), c
            frame.append(joints)
        frames.append(frame)
    return frames


def _torso(a, b, shift=0):
    common = [j for j in _TORSO if j in a and j in b]
    if len(common) < 2:
        return None
    weights = [min(a[j][1], b[j][1]) for j in common]
    return sqrt(sum(w * abs(a[j][0] + shift - b[j][0]) ** 2
                    for w, j in zip(weights, common)) / sum(weights))


def _offset(a, b):
    common = [j for j in _TORSO if j in a and j in b]
    return sum(b[j][0] - a[j][0] for j in common) / len(common)


def _supports_pair(ref, obs, shift):
    """A nearby frame must support the same shift for two distinct torsos."""
    if len(ref) != 2 or len(obs) != 2:
        return False
    return any(all((d := _torso(a, b, shift)) is not None and d < .05
                   for a, b in zip(ref, order)) for order in (obs, obs[::-1]))


def _match(ref, obs, crossing, neighbors):
    """Compare torso hypotheses only. Never use a striking wrist to pick its owner."""
    unknown = [None] * len(ref)
    if not ref or not obs:
        return unknown, "missing_frame"
    if crossing or any(len(f) == 2 and (d := _torso(*f)) is not None and d < .05
                       for f in (ref, obs)):
        return unknown, "ambiguous"
    costs = {(i, k): d for i, a in enumerate(ref) for k, b in enumerate(obs)
             if (d := _torso(a, b)) is not None}
    if not costs:
        return unknown, "insufficient_torso"
    # Reject implausible edges before trying full assignments. Otherwise an
    # outlier can force the one good detection into the wrong role.
    costs = {pair: d for pair, d in costs.items() if d <= .25}
    if not costs:
        return unknown, "too_far"
    singles = sorted((d, i, k) for (i, k), d in costs.items())
    choices = []
    if len(ref) == len(obs) == 2:
        for order in ([0, 1], [1, 0]):
            if all(pair in costs for pair in enumerate(order)):
                choices.append((sqrt(sum(costs[p] ** 2 for p in enumerate(order)) / 2), order))
    d, i, k = singles[0]
    if choices:
        choices.sort()
        if len(choices) > 1 and choices[1][0] - choices[0][0] < .02:
            return unknown, "ambiguous"
        _, order = choices[0]
        # Allow one missing role if its cost (the .02 margin) still leaves
        # a single edge better than BOTH edges of the best bijection.
        if d + .02 >= min(costs[p] for p in enumerate(order)):
            return order, None
        shift = sum(_offset(a, obs[j]) for a, j in zip(ref, order)) / 2
        if _supports_pair(ref, obs, shift) and any(
                _supports_pair(a, b, shift) for a, b in neighbors):
            return order, None
        local = _offset(ref[i], obs[k])
        if not any(_supports_pair(a, b, local) for a, b in neighbors):
            return unknown, "ambiguous"
    if len(singles) > 1 and singles[1][0] - d < .02:
        return unknown, "ambiguous"
    order = unknown.copy()
    order[i] = k
    return order, None if len(ref) == len(obs) == 1 else "partial"


def _crossing(prev, frame):
    if len(prev) != 2 or len(frame) != 2:
        return False
    # Test the closest approach on the relative path. A change in horizontal
    # order alone is harmless if the two people pass well above one another.
    common = [j for j in _TORSO if all(j in p for p in prev + frame)]
    if len(common) < 2:
        return False
    a, b = (sum(f[1][j][0] - f[0][j][0] for j in common) / len(common)
            for f in (prev, frame))
    return (a.conjugate() * b).real <= 0 and abs((a.conjugate() * b).imag) <= .10 * abs(b-a)


def _steps(frames):
    return {(t, i, j): (b[j][0] - a[j][0], min(a[j][1], b[j][1]))
            for t in range(1, len(frames))
            for i, (a, b) in enumerate(zip(frames[t-1], frames[t]))
            for j in a.keys() & b.keys()}


def _timing(plan, trials, endpoint=None, frame=None):
    """Fit signed inter-frame displacement. Charge missing motion to the candidate."""
    if endpoint is not None:
        keys = [(t, *endpoint) for t in range(frame - 2, frame + 4)]
        plan = {k: plan[k] for k in keys if k in plan}
    # A crowd of jittering stationary joints can overwhelm one moving wrist.
    active = {k[1:] for k, (v, _) in plan.items() if abs(v) >= .005}
    plan = {k: v for k, v in plan.items() if k[1:] in active}
    motion = fsum(abs(v) * c for v, c in plan.values())
    scores = []
    for lag, trial in trials.items():
        shared = plan.keys() & trial.keys()
        error = mass = 0.
        covered = fsum(abs(plan[k][0]) * plan[k][1] for k in shared)
        for k in shared:
            a, c = plan[k]
            b, d = trial[k]
            weight = min(c, d)
            mass += (abs(a) + abs(b)) * weight
            error += abs(a - b) * weight
        missing = max(0., motion - covered)
        cost = (missing + error) / (missing + mass) if missing + mass else None
        scores.append(dict(lag=lag, steps=len(shared), intervals=len({k[0] for k in shared}),
                           error=cost, fit=error / mass if mass else None,
                           motion_coverage=covered / motion if motion else None))
    result = dict(lag=None, reference_steps=len(plan), candidates=scores)
    if len(trials) == 1:
        return dict(result, reason="no_search")
    if motion < .015:
        return dict(result, reason="little_motion")
    ranked = sorted((s for s in scores if s["intervals"] >= 3 and s["steps"] >= len(plan) / 2
                     and s["motion_coverage"] >= .65), key=lambda s: s["error"])
    if not ranked or ranked[0]["error"] > .45:
        return dict(result, reason="insufficient_overlap" if not ranked else "poor_fit")
    best = ranked[0]
    # Two consecutive steps can challenge a lone winner, never establish a lag.
    for s in scores:
        if s in ranked or s["intervals"] < 2 or s["fit"] is None:
            continue
        near = len(ranked) == 1 and s["motion_coverage"] >= .65 and s["fit"] <= best["fit"] + .05
        if near or s["fit"] + .05 < best["fit"]:
            shared = plan.keys() & trials[s["lag"]].keys()
            if any((t-1, i, j) in shared for t, i, j in shared):
                return dict(result, reason="insufficient_overlap", competing_lag=s["lag"])
    # Do not break a periodic tie just because one offset crops fewer frames.
    if any(s["fit"] - best["fit"] < .05 for s in ranked[1:]):
        return dict(result, reason="ambiguous")
    # A uniform drift has no timing landmark, even if trimming breaks the tie.
    trial = trials[best["lag"]]
    if endpoint is not None and not any((t, *endpoint) in plan and (t, *endpoint) in trial
                                        for t in (frame, frame + 1)):
        return dict(result, reason="missing_center")
    for source in (plan, trial):
        if not any((prev := (t-1, i, j)) in plan and prev in trial
                   and abs(source[t, i, j][0] - source[prev][0]) >= .005
                   for t, i, j in plan.keys() & trial.keys()):
            return dict(result, reason="no_landmark")
    return dict(result, lag=best["lag"], reason=None)


def _xy(z):
    return [z.real, z.imag]


def _arm(a, b, shoulder):
    wrist = shoulder + 2
    if any(j not in p for j in (shoulder, wrist) for p in (a, b)):
        return None
    u, v = (p[wrist][0] - p[shoulder][0] for p in (a, b))
    return dict(delta=_xy(v - u), degrees=degrees(phase(v / u)) if min(abs(u), abs(v)) >= .01 else None,
                confidence=min(p[j][1] for p in (a, b) for j in (shoulder, wrist)))


def _person(a, b):
    shared = sorted(a.keys() & b.keys())
    errors = {j: b[j][0] - a[j][0] for j in shared}
    weights = {j: min(a[j][1], b[j][1]) for j in shared}
    mean = worst = None
    if shared:
        mean = sum(abs(errors[j]) * weights[j] for j in shared) / sum(weights.values())
        j = max(shared, key=lambda j: abs(errors[j]))
        worst = dict(joint=j, delta=_xy(errors[j]), confidence=weights[j])
    return dict(joints=shared, mean_error=mean, worst=worst,
                right=_arm(a, b, 2), left=_arm(a, b, 5))


def _event(event, ref, aligned, lag, plan, trials):
    center = event["frame"]
    ends = event["a"], event["b"]

    def sample(t, offset):
        row = dict(frame=t, observed_frame=t + offset)
        pairs = []
        for side, (i, j) in zip("ab", ends):
            if i >= len(ref[t]) or j not in ref[t][i]:
                return dict(row, unknown="reference_" + side)
            if j not in aligned[offset][t][i]:
                return dict(row, unknown="observed_" + side)
            pairs.append((ref[t][i][j], aligned[offset][t][i][j]))
        (a, x), (b, y) = pairs
        da, db = x[0] - a[0], y[0] - b[0]
        return dict(row, unknown=None, confidence=min(p[1] for pair in pairs for p in pair),
                    reference_gap=abs(b[0] - a[0]), observed_gap=abs(y[0] - x[0]),
                    relative_delta=_xy(db - da), translation=_xy((da + db) / 2),
                    residual=abs(db - da) / 2)

    a, b = (_timing(plan, trials, end, center) for end in ends)
    delay = None if None in (a["lag"], b["lag"]) else b["lag"] - a["lag"]
    return dict(id=event["id"], a=list(ends[0]), b=list(ends[1]), original=sample(center, 0),
                window=[sample(t, lag) for t in range(max(0, center-2), min(len(ref), center+3))],
                timing_a=a, timing_b=b, relative_lag=delay, shared_lag=a["lag"] if delay == 0 else None)


def compare(reference, observed, *, events=(), max_lag=3):
    """Return JSON-ready evidence. Positive lag means later in observed."""
    if type(max_lag) is not int or max_lag < 0:
        raise ValueError("expected nonnegative integer max_lag")
    ref, obs = _read(reference), _read(observed)
    events = list(events)
    for e in events:
        if (not isinstance(e.get("id"), str) or type(e.get("frame")) is not int
                or not 0 <= e["frame"] < len(ref)):
            raise ValueError("invalid event id or frame")
        for side in "ab":
            i, j = e[side]
            if type(i) is not int or type(j) is not int or i not in (0, 1) or not 0 <= j < 18:
                raise ValueError("invalid event endpoint")

    crossings = [False] * len(ref)
    # Two plausible reference times for one detection can straddle a close
    # pass even when every adjacent pair of relative vectors turns < 90°.
    for t in range(len(ref)):
        for u in range(max(0, t-max(1, max_lag)), t):
            if _crossing(ref[u], ref[t]):
                crossings[u:t+1] = [True] * (t+1-u)
                break
    matches, aligned, trials = {}, {}, {}
    for lag in range(-min(max_lag, len(ref)), min(max_lag, len(obs)) + 1):
        matches[lag], aligned[lag] = [], []
        for t, people in enumerate(ref):
            seen = obs[t + lag] if 0 <= t + lag < len(obs) else []
            neighbors = [(ref[u], obs[u+lag]) for u in (t-1, t+1)
                         if 0 <= u < len(ref) and not crossings[u] and 0 <= u+lag < len(obs)]
            order, reason = _match(people, seen, crossings[t], neighbors)
            matches[lag].append((order, reason))
            aligned[lag].append([seen[k] if k is not None else {} for k in order])
        trials[lag] = _steps(aligned[lag])

    plan = _steps(ref)
    timing = _timing(plan, trials)
    # One full-body recoil must not shift a well-timed, single-joint strike.
    if any(len(f) == 2 for f in ref):
        roles = [_timing({k: v for k, v in plan.items() if k[1] == i}, trials)
                 for i in (0, 1)]
        timing["role_lags"] = [r["lag"] for r in roles]
        if len(set(timing["role_lags"] + [timing["lag"]]) - {None}) > 1:
            timing.update(lag=None, reason="conflicting_motion")
        elif any("competing_lag" in r for r in roles):
            timing.update(lag=None, reason="insufficient_overlap")
    lag = timing["lag"] or 0
    frames = []
    for t, (order, reason) in enumerate(matches[lag]):
        people = [_person(a, b) for a, b in zip(ref[t], aligned[lag][t])]
        frames.append(dict(frame=t, observed_frame=t+lag, mapping=order, reason=reason, people=people))
    return dict(reference_frames=len(ref), observed_frames=len(obs), timing=timing, applied_lag=lag,
                frames=frames, events=[_event(e, ref, aligned, lag, plan, trials) for e in events])
