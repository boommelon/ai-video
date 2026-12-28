"""Follow a fixed-size visual detail, then let framing solve the camera independently."""
import numpy as np
from scipy.signal import correlate

from action_select_media import count_frames
from camera_engine import frames_at_rate
from framing import plan_framing, source_edit
from production_spec import local


def _match(image, template, origin, radius):
    """Search integer translations using RGB RMS error against the anchor patch."""
    w, h = template.shape[1], template.shape[0]
    x, y = origin
    left, top = max(0, x-radius), max(0, y-radius)
    area = image[top:y+h+radius, left:x+w+radius].astype(np.float64)
    # Expand sum((I-T)^2) so the search never materializes one patch per candidate.
    power = np.pad((area*area).sum(axis=2), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    cost = power[h:, w:] - power[:-h, w:] - power[h:, :-w] + power[:-h, :-w]
    patch = template.astype(np.float64)
    cost += (patch*patch).sum()
    for channel in range(3):
        cost -= 2 * correlate(area[:, :, channel], patch[:, :, channel], mode="valid", method="fft")
    error = np.sqrt(np.maximum(0, cost.round()) / patch.size)
    index = error.argmin()
    best = error.flat[index]
    if best > 24:
        raise ValueError(f"lost detail (RGB error {best:.2f})")
    error.flat[index] = np.inf
    if error.min() - best < 1:
        raise ValueError("ambiguous detail, mark a more distinctive feature or split the track")
    dy, dx = np.unravel_index(index, error.shape)
    return left + int(dx), top + int(dy)


def _checked_box(box, bounds, label):
    if (not isinstance(box, list) or len(box) != 4 or any(type(v) is not int for v in box)
            or not all(bounds[k] <= box[k] < box[k+2] <= bounds[k+2] for k in (0, 1))):
        raise ValueError(f"{label}: expected integer pixel edges inside {bounds}")
    return box


def _patch(image, origin, size):
    x, y = origin
    w, h = size
    return image[y:y+h, x:x+w]


class _Segment:
    """One contiguous appearance. Visibility and identity are author's decisions."""

    def __init__(self, seed, source, length):
        prefs = {"id", "anchor", "weight", "padding", "min_height"}
        if not isinstance(seed, dict) or seed.keys() - prefs - {
                "frame", "end_frame_exclusive", "box", "feature", "radius"}:
            raise ValueError("invalid subject or unknown tracking options")
        if not isinstance(seed.get("id"), str) or not seed["id"].strip():
            raise ValueError("tracking needs a subject id")
        self.first = seed.get("frame", 0)
        self.end = seed.get("end_frame_exclusive", length)
        self.radius = seed.get("radius", max(8, round(.04 * max(source))))
        if (any(type(n) is not int for n in (self.first, self.end, self.radius))
                or not 0 <= self.first < self.end <= length or self.radius < 0):
            raise ValueError(f"expected a local interval within [0, {length}) and radius >= 0")
        self.bounds = [0, 0, *source]
        self.box = _checked_box(seed.get("box"), self.bounds, "box")
        detail = _checked_box(seed.get("feature", self.box), self.box, "feature")
        self.origin = self.position = tuple(detail[:2])
        self.size = (detail[2]-detail[0], detail[3]-detail[1])
        self.track = {k: seed[k] for k in prefs if k in seed}
        self.track["keys"] = []

    def sample(self, image, previous, frame, offset):
        if frame == self.first:
            self.template = _patch(image, self.origin, self.size).copy()
        else:
            position = _match(image, self.template, self.position, self.radius)
            # Check the new observation against the previous frame. The anchor
            # itself never adapts, so small errors cannot rewrite its appearance.
            observed = _patch(image, position, self.size)
            back = _match(previous, observed, position, self.radius)
            if max(abs(a-b) for a, b in zip(back, self.position)) > 1:
                raise ValueError("inconsistent forward/backward match, check occlusion")
            self.position = position
        dx, dy = [v-u for u, v in zip(self.origin, self.position)]
        box = [a+d for a, d in zip(self.box, (dx, dy, dx, dy))]
        _checked_box(box, self.bounds, "translated box")
        keys = self.track["keys"]
        # Drop only interior samples that the linear interpolator reproduces.
        if len(keys) >= 2:
            a, b = keys[-2:]
            span = b["frame"] - a["frame"]
            if all((z-y)*span == y-x for x, y, z in zip(a["box"], b["box"], box)):
                keys.pop()
        keys.append(dict(frame=offset+frame, box=box))


def _trace_shot(path, fps, source, shot, offset, subjects):
    moving = []
    for subject in subjects:
        if subject.radius and subject.end - subject.first > 1:
            moving.append(subject)
        else:
            # A hold or a one-frame insert has no unknown positions.
            for f in sorted({subject.first, subject.end-1}):
                subject.track["keys"].append(dict(frame=offset+f, box=subject.box))
    if not moving:
        return
    sid, start = shot["shot_id"], shot["src_start_frame"]
    first = min(s.first for s in moving)
    end = max(s.end for s in moving)
    previous = None
    with frames_at_rate(path, source, fps, count=end-first, native_start=start+first) as read:
        for f in range(first, end):
            image = read()
            if image is None:
                raise ValueError(f"{sid}: missing native frame {start+f}")
            image = np.asarray(image)
            for subject in moving:
                if subject.first <= f < subject.end:
                    try:
                        subject.sample(image, previous, f, offset)
                    except ValueError as exc:
                        raise ValueError(f"{sid}/{subject.track['id']} at local F{f} "
                                         f"(source F{start+f}, edit F{offset+f}): {exc}") from exc
            previous = image
        if read() is not None:
            raise ValueError(f"{sid}: extra decoded frame")


def track_regions(root, board, seeds):
    """Expand shot-local marks from a conformed production board into editable tracks."""
    options = {"source", "target", "max_pan", "zoom", "safe", "allow_padding", "by_shot"}
    if not isinstance(seeds, dict) or seeds.keys() - options:
        raise ValueError("expected camera options and by_shot seeds")
    source, groups = seeds.get("source"), seeds.get("by_shot")
    if (not isinstance(source, list) or len(source) != 2
            or any(type(n) is not int or n <= 0 for n in source)):
        raise ValueError("expected positive integer source dimensions")
    if (not isinstance(groups, dict) or set(groups) != {s["shot_id"] for s in board["shots"]}
            or not all(isinstance(rows, list) for rows in groups.values()) or not any(groups.values())):
        raise ValueError("by_shot needs one list per shot ID and at least one seed")

    result = {k: v for k, v in seeds.items() if k != "by_shot"}
    plan_framing(dict(result, frames=[[]]))  # Validate camera options before opening any media.
    result.update(source_edit=source_edit(board), cuts=[], tracks=[])
    offset, checked = 0, {}
    for shot in board["shots"]:
        sid, start, length = (shot[k] for k in ("shot_id", "src_start_frame", "duration_frames"))
        if offset:
            result["cuts"].append(offset)
        path = local(root, shot["src_clip"])
        if path not in checked:
            checked[path] = count_frames(path, board["fps"], board["aspect_ratio"], size=source)
        if start + length > checked[path]:
            raise ValueError(f"{sid}: selected interval exceeds the source")
        subjects = [_Segment(seed, source, length) for seed in groups[sid]]
        _trace_shot(path, board["fps"], source, shot, offset, subjects)
        result["tracks"].extend(s.track for s in subjects)
        offset += length
    result["frame_count"] = offset
    plan = plan_framing(result)
    if not plan["ok"]:
        raise ValueError(f"framing conflict: {plan['errors'][:3]}")
    return result
