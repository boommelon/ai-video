"""Conservative WebVTT envelopes for horizontal Chinese text, without font dependencies."""
from math import ceil

from caption_layout import PROFILES, _width, timed_pages
from edit_map import compile_edit
from screen_layout import Page, place_pages, project_regions


def _advance(char):
    """Half cells for wrapping with extra space for proportional Latin text."""
    cells = _width(char)
    if cells != 1:
        return cells
    if char in "MWmw@%" or not char.isascii():
        return 2
    if char.isupper():
        return 1.6
    return 1.25


def _check_clock(regions, timeline):
    edit = compile_edit(timeline, fps=regions.get("fps"))
    fps, count = edit["fps"], edit["frames"]
    frames = regions.get("frames")
    if (len(frames) if isinstance(frames, list) else regions.get("frame_count")) != count:
        raise ValueError(f"expected {count} frames of protected regions")
    if "source_edit" in regions:
        tracked = regions["source_edit"]
        shots = tracked.get("shots") if isinstance(tracked, dict) else None
        if not isinstance(shots, list) or tracked.get("fps") != fps or len(shots) != len(edit["shots"]):
            raise ValueError("source_edit differs from timeline")
        source = timeline.get("shots") or timeline.get("cuts") or timeline.get("segments")
        if not source and timeline.get("beats") and "shot_id" in timeline["beats"][0]:
            source = timeline["beats"]
        for i, (shot, cut) in enumerate(zip(shots, edit["shots"])):
            if (not isinstance(shot, dict) or shot.get("shot_id") != cut["id"]
                    or shot.get("duration_frames") != cut["end"] - cut["start"]):
                raise ValueError(f"source_edit differs at shot {i}")
            if source:
                row = source[i]
                if any(k in row and row[k] != shot.get(k) for k in ("src_clip_id", "src_start_frame")):
                    raise ValueError(f"source_edit media differs at shot {i}")
        if regions.get("cuts", []) != [s["start"] for s in edit["shots"][1:]]:
            raise ValueError("tracked cuts differ from timeline")
    return fps


def _candidates(text, slot, profile, w, h):
    portrait = profile == "portrait"
    center = 45 if portrait else 50
    lines = text.splitlines()
    cells = max(sum(map(_advance, line)) for line in lines) / 2
    # Reserve a 6% short-edge em and extra insets. Use even cue widths so
    # anchors and the exact percentages sent to the player stay integral.
    half = ceil((6*cells + 4)*min(w, h)/(2*w))
    height = ceil(9*len(lines)*min(w, h)/h)
    lanes = PROFILES[profile][2]
    extra = (22, 51, 59) if portrait else (24, 59)
    rows = (lanes[slot], *lanes, *extra)
    edge = 6
    for line in dict.fromkeys(rows):
        for x in dict.fromkeys((center, edge+half, 2*center-edge-half)):
            box = ((x-half-1)*w/100, (line-1)*h/100, (x+half+1)*w/100, (line+height+1)*h/100)
            yield box, f" line:{line}% position:{x}% size:{2*half}% align:center"


def place_captions(rows, profile, stamps, regions, timeline):
    if not isinstance(regions, dict) or "views" in regions:
        raise ValueError("use --avoid with framing regions (frames or tracks), not views")
    pages, report = timed_pages(rows, profile, stamps, width=_advance)
    fps = _check_clock(regions, timeline)
    if "obstacles" in regions:
        obstacles = regions["obstacles"]
        if not isinstance(obstacles, list) or len(obstacles) != regions["frame_count"]:
            raise ValueError("invalid picture obstacle count")
    else:
        obstacles = project_regions(regions)
    w, h = regions["target"]
    portrait = profile == "portrait"
    if w == h or portrait != (w < h):
        raise ValueError("regions target must match --layout")
    safe = (5*w/100, 4*h/100, (85 if portrait else 95)*w/100, (80 if portrait else 96)*h/100)
    requests, options = [], []
    for start, end, text, source, slot in pages:
        boxes, settings = zip(*_candidates(text, slot, profile, w, h))
        requests.append(Page(source, start, end, boxes, str(slot)))
        options.append(settings)
    picks = place_pages(requests, obstacles, safe, fps=fps)
    out, placements = [], []
    for (start, end, text, source, _), page, settings, i in zip(pages, requests, options, picks, strict=True):
        out.append((start, end, text, settings[i]))
        placements.append(dict(source=source, start_ms=start, end_ms=end, box=page.boxes[i]))
    report.update(target=[w, h], fps=fps, placements=placements)
    return out, report
