"""Plan an offline, frame-indexed camera from author-supplied source rectangles."""
from bisect import bisect_right
import math


def source_edit(board):
    """Identify the native windows behind a tracked path, independent of later layers."""
    return dict(fps=board["fps"], shots=[
        {k: s[k] for k in ("shot_id", "src_clip_id", "src_start_frame", "duration_frames")}
        for s in board["shots"]
    ])


def _number(value, label):
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    return value


def _vector(values, size, label):
    if not isinstance(values, (list, tuple)) or len(values) != size:
        raise ValueError(f"{label} expects {size} values")
    return [_number(v, label) for v in values]


def _clamp(x, low, high):
    return min(high, max(low, x))


def _frame_inputs(spec):
    """Expand each visible segment independently, preserving the dense subject schema."""
    frames = spec.get("frames")
    if "frames" in spec:
        if "tracks" in spec or "frame_count" in spec:
            raise ValueError("use either frames or frame_count with tracks")
        if not isinstance(frames, list) or not frames:
            raise ValueError("frames must be a nonempty list")
        count = len(frames)
    else:
        count, tracks = spec.get("frame_count"), spec.get("tracks")
        if type(count) is not int or count <= 0:
            raise ValueError("frame_count must be a positive integer")
        if not isinstance(tracks, list) or not tracks:
            raise ValueError("tracks must be a nonempty list")
    cuts = spec.get("cuts", [])
    if (not isinstance(cuts, list) or any(type(c) is not int or not 0<c<count for c in cuts)
            or cuts != sorted(set(cuts))):
        raise ValueError("cuts must be increasing interior frame indices")
    if frames is not None:
        return frames, cuts

    frames = [[] for _ in range(count)]
    for i, track in enumerate(tracks):
        keys = track.get("keys") if isinstance(track, dict) else None
        if not isinstance(keys, list) or not keys:
            raise ValueError(f"tracks[{i}] needs a nonempty keys list")
        subject = {k: v for k, v in track.items() if k != "keys"}
        previous, last_rect = -1, None
        for j, key in enumerate(keys):
            label = f"tracks[{i}].keys[{j}]"
            if not isinstance(key, dict) or set(key) != {"frame", "box"}:
                raise ValueError(f"{label} expects frame and box")
            f = key["frame"]
            if type(f) is not int or not previous < f < count:
                raise ValueError(f"{label} needs an increasing in-range frame index")
            rect = _vector(key["box"], 4, f"{label}.box")
            if last_rect is not None:
                cut = bisect_right(cuts, previous)
                if cut < len(cuts) and cuts[cut] <= f:
                    raise ValueError(f"{label} crosses cut {cuts[cut]}, split the track")
                for t in range(previous+1, f):
                    u = (t-previous)/(f-previous)
                    box = [a+(b-a)*u for a, b in zip(last_rect, rect)]
                    frames[t].append(dict(subject, box=box))
            frames[f].append(dict(subject, box=rect))
            previous, last_rect = f, rect
    return frames, cuts


def _bands(rows, z, dimension, output, speed, extra=None):
    """Backward reachability. Each interval admits a continuation through the last frame."""
    if extra is None:  # No constraint on whether the camera sees the source's outer edge.
        left, right = -math.inf, math.inf
    else:
        left = (output / 2 - extra) / z
        right = dimension - left
    result = [None] * len(rows)
    lo, hi = left, right
    for i in reversed(range(len(rows))):
        lo, hi = max(left, lo-speed), min(right, hi+speed)
        # For every box, left_safe <= output/2 + z*(box - center) <= right_safe.
        for a, b, l, r, *_ in rows[i]:
            lo = max(lo, b-r/z)
            hi = min(hi, a-l/z)
        if lo > hi + 1e-9:
            return None, i
        result[i] = (lo, max(lo, hi))
    return result, None


def _largest(upper, possible, lower=0.0):
    """Find the largest feasible value of a monotonically bounded scalar."""
    if possible(upper):
        return upper
    for _ in range(48):
        mid = (lower + upper) / 2
        if possible(mid):
            lower = mid
        else:
            upper = mid
    return lower


def _path(rows, dimension, output, z, speed):
    def feasible(extra, cap):
        return _bands(rows, z, dimension, output, cap, extra)[0] is not None

    # Permit only as much matte as the worst frame needs. At most one entire
    # output width/height suffices because all source boxes are inside the image.
    extra = 0.0
    if not feasible(0, speed):
        extra = output - _largest(output, lambda t: feasible(output-t, speed))
    static = feasible(extra, 0)
    if not static:
        # Minimise the maximum velocity, independently on each axis.
        speed -= _largest(speed, lambda t: feasible(extra, speed-t))
    else:
        speed = 0.0
    bands, _ = _bands(rows, z, dimension, output, speed, extra)
    # Prefix sums allow a symmetric preference window, including future frames.
    sums, weights = [0.0], [0.0]
    for row in rows:
        sums.append(sums[-1] + sum(((a+b)/2-anchor/z)*w for a,b,_,_,anchor,w in row))
        weights.append(weights[-1] + sum(item[-1] for item in row))
    path = []
    for i, (lo, hi) in enumerate(bands):
        start, end = (0, len(rows)) if static else (max(0, i-6), min(len(rows), i+7))
        mass = weights[end]-weights[start]
        ideal = ((sums[end]-sums[start])/mass if mass else (path[-1] if path else dimension/2))
        if path:
            lo, hi = max(lo, path[-1]-speed), min(hi, path[-1]+speed)
        path.append(_clamp(ideal, lo, hi))
    return path


def plan_framing(spec):
    """Return one {cx,cy,z} per frame, or indexed conflicts with no partial transforms."""
    if not isinstance(spec, dict):
        raise ValueError("expected a framing object")
    source = _vector(spec.get("source"), 2, "source")
    target = _vector(spec.get("target"), 2, "target")
    if any(type(d) is not int or d <= 0 for d in source+target):
        raise ValueError("source and target need positive integer dimensions")
    safe = _vector(spec.get("safe", [0,0,1,1]), 4, "safe")
    if not all(0 <= safe[k] < safe[k+2] <= 1 for k in (0,1)):
        raise ValueError("safe must be a normalised [left,top,right,bottom] rectangle")
    frames, cuts = _frame_inputs(spec)
    speed = _number(spec.get("max_pan", .02*max(source)), "max_pan")
    zoom = _number(spec.get("zoom", 1), "zoom")
    allow = spec.get("allow_padding", True)
    if speed < 0 or zoom <= 0 or type(allow) is not bool:
        raise ValueError("max_pan >= 0, zoom > 0, allow_padding boolean required")
    cover = max(t/s for t,s in zip(target,source))
    preferred = cover * zoom
    fallback = [(safe[k]+safe[k+2])/2 for k in (0,1)]
    errors, views, shots = [], [], []
    marks = [0,*cuts,len(frames)]
    for start, end in zip(marks, marks[1:]):
        axes = [[], []]
        minimum = 0 if allow else cover
        bad = len(errors)
        for f in range(start, end):
            if not isinstance(frames[f], list):
                raise ValueError(f"frames[{f}] must be a list")
            for axis in axes:
                axis.append([])
            seen = set()
            for item in frames[f]:
                if not isinstance(item, dict):
                    raise ValueError(f"invalid subject at frame {f}")
                name = item.get("id")
                if not isinstance(name, str) or not name.strip() or name in seen:
                    raise ValueError(f"missing or duplicate subject id at frame {f}")
                seen.add(name)
                rect = _vector(item.get("box"), 4, "box")
                anchor = _vector(item.get("anchor", fallback), 2, "anchor")
                w = _number(item.get("weight", 1), "weight")
                pad = _number(item.get("padding", 0), "padding")
                height = _number(item.get("min_height", 0), "min_height")
                if (min(w,pad,height)<0 or not all(0<=v<=1 for v in anchor)
                        or any(rect[k]>=rect[k+2] for k in (0,1))):
                    raise ValueError(f"invalid box or preference at {f} for {name}")
                minimum = max(minimum, height/(rect[3]-rect[1]))
                for k, (size, out) in enumerate(zip(source,target)):
                    a, b = rect[k], rect[k+2]
                    left, right = safe[k]*out+pad, safe[k+2]*out-pad
                    reason = None
                    if a<0 or b>size:
                        reason = 'outside_source'
                    elif left>=right:
                        reason = 'padding_exhausts_safe'
                    elif not allow:
                        # Intersection with a fixed no-matte camera interval gives a
                        # lower zoom bound. Clamping to that interval never adds speed.
                        for gap, margin in ((a,left),(size-b,out-right)):
                            if gap:
                                minimum = max(minimum, margin/gap)
                            elif margin:
                                reason = 'edge_needs_padding'
                    if reason:
                        errors.append(dict(frame=f, subject=name, axis='xy'[k], reason=reason))
                    axes[k][-1].append((a,b,left-out/2,right-out/2,(anchor[k]-.5)*out,w))
        if len(errors)>bad:
            continue

        def conflicts(z):
            for k in (0,1):
                _, index = _bands(axes[k], z, source[k], target[k], speed)
                if index is not None:
                    return dict(frame=start+index, axis='xy'[k], reason='scale_or_pan_conflict',
                                min_scale=minimum, end=end)
            return None

        if minimum and (problem := conflicts(minimum)):
            errors.append(problem)
            continue
        z = _largest(max(preferred,minimum), lambda scale: not conflicts(scale), minimum)
        if z <= 0:
            errors.append(dict(frame=start,reason='no_positive_scale'))
            continue
        paths = [_path(axes[k], source[k], target[k], z, speed) for k in (0,1)]
        max_matte = [0.0,0.0]
        for cx,cy in zip(*paths):
            views.append(dict(cx=cx,cy=cy,z=z))
            for k,c in enumerate((cx,cy)):
                max_matte[k] = max(max_matte[k],target[k]/2-z*min(c,source[k]-c))
        shots.append(dict(start=start,end=end,z=z,preferred_z=preferred,
                          max_padding=[round(m,6) for m in max_matte]))
    return dict(ok=not errors,source=source,target=target,safe=safe,errors=errors,
                shots=shots if not errors else [],views=views if not errors else [])
