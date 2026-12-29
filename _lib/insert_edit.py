"""Picture-only edits on the display clock. No decoding or timeline rewriting."""
from __future__ import annotations

from itertools import accumulate
from pathlib import Path
import re


def _integer(value, field, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field}: expected integer >= {minimum}")
    return value


def _frame(value, fps, field):
    if isinstance(value, str):
        if re.fullmatch(r"[0-9]{2,}:[0-5][0-9]:[0-5][0-9]:[0-9]{2,}", value):
            h, m, s, f = map(int, value.split(":"))
            if f < fps:
                return ((h * 60 + m) * 60 + s) * fps + f
        raise ValueError(f"{field}: invalid HH:MM:SS:FF at {fps} fps")
    return _integer(value, field)


def _timecode(frame, fps):
    seconds, f = divmod(frame, fps)
    minutes, s = divmod(seconds, 60)
    h, m = divmod(minutes, 60)
    return f"{h:02}:{m:02}:{s:02}:{f:02}"


def _anchor(edit, row):
    hz = edit["fps"]
    if "event" in row:
        name = row["event"]
        matches = [e["frame"] for s in edit["shots"] if row.get("shot", s["id"]) == s["id"]
                   for e in s["events"] if e["name"] == name]
        if not isinstance(name, str) or not name or len(matches) != 1:
            raise ValueError(f"unknown or ambiguous event {name!r}, specify shot or use frame")
        at = matches[0]
        if "frame" in row and _frame(row["frame"], hz, "frame") != at:
            raise ValueError(f"{name}: event moved to F{at}")
    else:
        if "shot" in row:
            raise ValueError("shot requires event")
        at = _frame(row.get("frame"), hz, "frame")
    if at >= edit["frames"]:
        raise ValueError(f"anchor F{at} outside timeline")
    native = _frame(row.get("source_frame"), hz, "source_frame")
    return dict(frame=at, source_frame=native, timecode=_timecode(at, hz),
                source_timecode=_timecode(native, hz),
                **{k: row[k] for k in ("event", "shot") if k in row})


def rows(spec):
    if not isinstance(spec, dict) or spec.keys() - {"inserts", "reveal", "fps", "timeline_sha256"}:
        raise ValueError("expected inserts or reveal specification")
    if ("inserts" in spec) == ("reveal" in spec):
        raise ValueError("choose exactly one of inserts or reveal")
    items = [spec["reveal"]] if "reveal" in spec else spec["inserts"]
    if not isinstance(items, list) or not items:
        raise ValueError("expected non-empty inserts")
    options = ({"mode", "window", "bad", "min_insert", "min_gap", "visible", "min_delay"}
               if "reveal" in spec else {"before", "after"})
    for row in items:
        if not isinstance(row, dict) or row.keys() - options - {
                "file", "sha256", "source_frames", "source_frame", "event", "shot", "frame"}:
            raise ValueError("invalid insert fields")
        name = row.get("file")
        if not isinstance(name, str) or not name.strip() or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("expected project-relative insert file")
        if "sha256" in row and (not isinstance(row["sha256"], str)
                                or not re.fullmatch("[a-f0-9]{64}", row["sha256"])):
            raise ValueError(f"{name}: invalid sha256")
    return items


def _interval(pair, left, right, field):
    if (not isinstance(pair, list) or len(pair) != 2 or not all(type(f) is int for f in pair)
            or not left <= pair[0] < pair[1] <= right):
        raise ValueError(f"{field}: expected frame range inside [{left},{right})")
    return pair


def _reveal(row, at, total, available):
    """Shortest path over run boundaries. A jump pays the minimum hold once.

    States ready at f can extend one frame or switch. Keep a separate state
    for the insert hiding the event until its first return to the master.
    """
    left, right = _interval(row.get("window"), 0, total, "window")
    mode = row.get("mode")
    if mode not in ("sync", "delay") or not left <= at < right:
        raise ValueError("expected sync or delay with anchor inside window")
    length = _integer(row.get("min_insert", 1), "min_insert", 1)
    gap = _integer(row.get("min_gap", 1), "min_gap", 1)
    hold = _integer(row.get("visible"), "visible", 1)
    delay = _integer(row.get("min_delay", 1 if mode == "delay" else 0), "min_delay")
    if (mode == "delay") != (delay > 0):
        raise ValueError("only delay mode takes a positive min_delay")
    if at + delay + hold > right:
        raise ValueError(f"need {at+delay+hold-right} more frames for reveal before F{right}")
    bad = row.get("bad", [])
    if not isinstance(bad, list):
        raise ValueError("expected list of bad frame ranges")
    # Prefix counts make every proposed return to the master a constant-time check.
    changes = [0] * (right - left + 1)
    if delay:
        bad = bad + [[at, at+delay]]
    for pair in bad:
        a, b = _interval(pair, left, right, "bad")
        if not delay and a < at + hold and b > at:
            raise ValueError(f"sync needs clean master [{at},{at+hold}), blocked at F{max(a, at)}")
        if a < available[0] or b > available[1]:
            raise ValueError(f"need cover [{a},{b}), aligned source covers {available}")
        changes[a-left] += 1
        changes[b-left] -= 1
    blocked = list(accumulate(map(bool, accumulate(changes[:-1])), initial=0))

    def clean(a, b):
        return blocked[a-left] == blocked[b-left]

    def allowed(a, b):
        return (available[0] <= a and b <= available[1]
                and (delay > 0 or b <= at or a >= at + hold))

    # Cost is (replaced frames, switches, first visible frame). Linked ranges
    # avoid copying an ever longer cut list on each transition.
    def offer(track, f, cost, path):
        i = f - left
        if track[i] is None or cost < track[i][0]:
            track[i] = cost, path

    base, cover, hidden = ([None] * len(blocked) for _ in range(3))
    offer(base, left, (0, 0, at), None)
    for i, f in enumerate(range(left, right + 1)):
        if base[i] and f < right:
            (used, cuts, first), path = base[i]
            if clean(f, f+1):
                offer(base, f+1, (used, cuts, first), path)
            if f + length <= right and allowed(f, f+length):
                track = hidden if delay and f <= at else cover
                offer(track, f+length, (used+length, cuts+(f > 0), first), (f, None, path))
        for track in (cover, hidden):
            if not track[i]:
                continue
            (used, cuts, first), (start, _, prev) = track[i]
            if f < right and allowed(f, f+1):
                offer(track, f+1, (used+1, cuts, first), (start, None, prev))
            revealing = track is hidden and f > at
            end = min(right, f + max(gap, hold if revealing else 0))
            if revealing and f + hold > right:
                continue
            if clean(f, end):
                offer(base, end, (used, cuts+(f < total), f if revealing else first), (start, f, prev))

    if not base[-1]:
        raise ValueError(f"no {mode} reveal in [{left},{right}) with {length} insert, "
                         f"{gap} gap, {hold} visible and aligned source {available}")
    (used, cuts, first), path = base[-1]
    ranges = []
    while path:
        a, b, path = path
        ranges.append((a, b))
    return ranges[::-1], dict(mode=mode, first_visible=first, visible_until=first+hold,
                              replaced_frames=used, switches=cuts)


def picture_plan(edit, spec, *, hashes=None, counts=None, video=None):
    """Partition the whole output, checking source order by content when bound."""
    items = rows(spec)
    hz, total = edit["fps"], edit["frames"]
    if _integer(spec.get("fps", hz), "fps") != hz:
        raise ValueError("insert fps mismatch")
    if spec.get("timeline_sha256", edit["timeline_sha256"]) != edit["timeline_sha256"]:
        raise ValueError("source timeline changed")
    hashes, counts = dict(hashes or {}), dict(counts or {})
    for row in items:
        name = row["file"]
        if "source_frames" in row:
            n = _integer(row["source_frames"], "source_frames", 1)
            if counts.setdefault(name, n) != n:
                raise ValueError(f"{name}: source frame count changed")
        if "sha256" in row and hashes.setdefault(name, row["sha256"]) != row["sha256"]:
            raise ValueError(f"{name}: sha256 mismatch")
    replacements, result = [], {}
    for row in items:
        name = row["file"]
        anchor = _anchor(edit, row)
        at, native = anchor["frame"], anchor["source_frame"]
        offset = native - at
        count = counts.get(name)
        if count is not None and native >= count:
            raise ValueError(f"{name}: anchor outside source")
        if "reveal" in spec:
            available = [max(0, -offset), total if count is None else min(total, count-offset)]
            runs, result["reveal"] = _reveal(row, at, total, available)
        else:
            a = at - _integer(row.get("before"), "before")
            b = at + _integer(row.get("after"), "after") + 1
            runs = [_interval([a, b], 0, total, "insert")]
        for a, b in runs:
            if a+offset < 0 or (count is not None and b+offset > count):
                raise ValueError(f"{name}: need source [{a+offset},{b+offset}), available {count}")
            replacements.append(dict(start=a, end=b, file=name, source_start=a+offset,
                                     source_end=b+offset, anchor=anchor))

    track, last = [], {}
    cursor = 0
    for item in sorted(replacements, key=lambda r: r["start"]):
        a, b, name = item["start"], item["end"], item["file"]
        if a < cursor:
            raise ValueError(f"overlapping inserts at F{a}")
        key = hashes.get(name, Path(name))
        if video and key == hashes.get(video, Path(video)):
            raise ValueError("insert source matches master")
        if item["source_start"] < last.get(key, 0):
            raise ValueError(f"{name}: source replay or reversal at F{a}")
        last[key] = item["source_end"]
        if cursor < a:
            track.append(dict(start=cursor, end=a, file=video, source_start=cursor, source_end=a))
        track.append(item)
        cursor = b
    if cursor < total:
        track.append(dict(start=cursor, end=total, file=video, source_start=cursor, source_end=total))
    return dict(picture=track, **result)
