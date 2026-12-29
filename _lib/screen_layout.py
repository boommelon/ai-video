"""Offline screen-space placement. Rectangles use target pixel edges, time is half-open."""
from dataclasses import dataclass
from math import isfinite

if __package__:
    from .framing import _frame_inputs, plan_framing
else:
    from framing import _frame_inputs, plan_framing


def project_regions(regions, *, plan=None):
    """Return one {id: (left, top, right, bottom)} per frame, including target padding."""
    if not isinstance(regions, dict) or "views" in regions:
        raise ValueError("expected framing regions with frames or tracks, not camera views")
    frames, _ = _frame_inputs(regions)
    # Expand tracks once. Solve the same dense constraints as frame-plan.
    spec = {k: v for k, v in regions.items() if k not in ("tracks", "frame_count")}
    if plan is None:
        plan = plan_framing(dict(spec, frames=frames))
    if not plan["ok"]:
        raise ValueError(f"framing conflict: {plan['errors'][:3]}")
    w, h = plan["target"]
    result = []
    for subjects, view in zip(frames, plan["views"], strict=True):
        cx, cy, z = view["cx"], view["cy"], view["z"]
        boxes = {}
        for subject in subjects:
            l, t, r, b = subject["box"]
            p = subject.get("padding", 0)
            boxes[subject["id"]] = (w/2 + (l-cx)*z - p, h/2 + (t-cy)*z - p,
                                    w/2 + (r-cx)*z + p, h/2 + (b-cy)*z + p)
        result.append(boxes)
    return result


@dataclass(frozen=True)
class Page:
    label: str
    start: int
    end: int
    boxes: tuple  # Ordered alternatives, including the full plate and margins.
    track: str = ""  # Consecutive pages on a named track prefer a stable anchor.


def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _valid(box):
    return (len(box) == 4 and all(type(x) in (int, float) and isfinite(x) for x in box)
            and box[0] < box[2] and box[1] < box[3])


def _choices(page, obstacles, safe, fps):
    # A VTT transition can fall inside the exposure of a frame. Protect that
    # frame on both pages, but keep their mutual exclusion on the exact clock.
    a, b = page.start, page.end
    if not all(type(x) is int for x in (a, b)) or not 0 <= a < b:
        raise ValueError(f"{page.label}: invalid page interval")
    if fps is not None:
        if b*fps > len(obstacles)*1000 + 500 + fps/2:
            raise ValueError(f"{page.label}: page outside picture")
        a, b = a*fps//1000, (b*fps + 999)//1000
        # Decimal edit durations can round to a fraction beyond the last frame.
        b = min(b, len(obstacles))
    if not a < b <= len(obstacles):
        raise ValueError(f"{page.label}: page outside picture")
    choices = []
    blocked = set()
    for i, box in enumerate(page.boxes):
        if not _valid(box):
            raise ValueError(f"{page.label}: invalid candidate box")
        if any(box[k] < safe[k] or box[k+2] > safe[k+2] for k in (0, 1)):
            continue
        hit = next(((f, name) for f in range(a, b) for name, rect in obstacles[f].items()
                    if _overlap(box, rect)), None)
        if hit is None:
            choices.append(i)
        else:
            blocked.add(hit)
    if not choices:
        detail = ", ".join(f"{name} at F{f}" for f, name in sorted(blocked)[:4])
        raise ValueError(f"{page.label} F{a}..{b-1}: no safe placement ({detail or 'safe area'})")
    return choices


def _movement(a, b, safe):
    # Compare top-centre anchors so a second text line alone incurs no jump.
    dx = abs((a[0]+a[2]) - (b[0]+b[2])) / (2*(safe[2]-safe[0]))
    dy = abs(a[1]-b[1]) / (safe[3]-safe[1])
    return 0 if dx+dy < 1e-8 else 4 + 8*(dx+dy)


def place_pages(pages, obstacles, safe, *, fps=None):
    """Return candidate indices for start-ordered pages, or fail without dropping any.

    Times are frame numbers by default, milliseconds with an integer fps.
    For small simultaneous groups. Keep only active assignments and the last
    anchor on each continuing track in the dynamic programming frontier.
    """
    if not _valid(safe) or (fps is not None and (type(fps) is not int or fps < 1)):
        raise ValueError("invalid safe rectangle or fps")
    previous = {}
    follows = {}
    for i, page in enumerate(pages):
        if i and page.start < pages[i-1].start:
            raise ValueError("pages must be in start order")
        if page.track:
            j = previous.get(page.track)
            if j is not None and 0 <= page.start - pages[j].end <= (500 if fps else 0):
                follows[j] = i
            previous[page.track] = i

    states = {(): (0, ())}
    live = []
    for i, page in enumerate(pages):
        choices = _choices(page, obstacles, safe, fps)
        keep = [j for j in live if pages[j].end > page.start or follows.get(j, -1) > i]
        updated = {}
        for key, (cost, path) in states.items():
            placed = dict(zip(live, key))
            prefix = tuple(placed[j] for j in keep)
            for index in choices:
                box = page.boxes[index]
                score = cost + index
                for j, pick in placed.items():
                    other = pages[j].boxes[pick]
                    if pages[j].end > page.start and _overlap(other, box):
                        break
                    if follows.get(j) == i:
                        score += _movement(other, box, safe)
                else:
                    state = (*prefix, index)
                    if state not in updated or score < updated[state][0]:
                        updated[state] = score, (path, index)
        if not updated:
            names = [pages[j].label for j in live if pages[j].end > page.start]
            raise ValueError(f"{page.label} at {page.start}: no safe placement with {', '.join(names)}")
        states, live = updated, [*keep, i]
    _, path = min(states.values(), key=lambda s: s[0])
    picks = []
    while path:
        path, index = path
        picks.append(index)
    return picks[::-1]
