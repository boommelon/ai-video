"""Project an edit onto its display clock. No media, model or account required."""
from __future__ import annotations

from bisect import bisect_right
import hashlib
import json
import math

if __package__:
    from .timeline_guard import output_interval
else:
    from timeline_guard import output_interval


def _number(x, field):
    if type(x) not in (int, float) or not math.isfinite(x) or x < 0:
        raise ValueError(f"invalid {field}: {x}")
    return x


def _integer(x, field):
    if type(x) is not int or x < 0:
        raise ValueError(f"invalid {field}: {x}")
    return x


def _signature(doc):
    data = json.dumps(doc, sort_keys=True, allow_nan=False, ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()


def normalize_timeline(doc):
    """Adapt the original word-timed narration schema (003/src/tl.ts).

    Only this format has a fixed 30 fps, 250 ms scene lead and 2.5 s tail.
    Use full spoken lines as cues, independent of on-screen word effects.
    """
    if not (isinstance(doc, dict) and {"voice", "rate", "total", "chars", "segments"} <= doc.keys()
            and not doc.keys() & {"shots", "cuts", "durationSec", "durationFrames", "total_frames",
                                  "total_duration_s", "fps", "cues", "subtitles", "dialogue"}):
        return doc
    rows = doc["segments"]
    if not isinstance(rows, list) or not rows or not all(isinstance(s, dict)
            and {"i", "scene", "text", "start", "end", "words"} <= s.keys() for s in rows):
        return doc
    total = _number(doc["total"], "narration duration")
    scenes, cues = [], []
    for i, row in enumerate(rows):
        start = _number(row["start"], "line start")
        end = _number(row["end"], "line end")
        if (row["i"] != i or not start < end <= total or cues and start < cues[-1]["t1"]):
            raise ValueError(f"invalid word-timed line {i}")
        if not scenes or scenes[-1]["scene"] != row["scene"]:
            scenes.append(dict(id=row["scene"], scene=row["scene"], t=max(0, start - .25)))
        cues.append(dict(id=f"line-{i}", t0=start, t1=end, text=row["text"]))
    frames = math.ceil((total + 2.5) * 30)
    return dict(doc, segments=scenes, cues=cues, durationFrames=frames, fps=30)


def _cuts(doc, fps, total):
    """Prefer actual B-line frame boundaries. DirectorDsl switches at t >= start."""
    is_draft = "shots" not in doc and not any(k in doc for k in ("segments", "cuts")) and (
        isinstance(doc.get("beats"), list) and doc["beats"] and "shot_id" in doc["beats"][0])
    rows = doc["beats"] if is_draft else doc.get("shots") or doc.get("cuts") or doc.get("segments")
    if not rows:
        if total:
            return [("full", 0, total, {})]
        raise ValueError("missing timeline duration or shots")
    if not isinstance(rows, list):
        raise ValueError("expected ordered shots")
    starts, ends, ids = [], [], []
    cursor = 0.0
    for i, row in enumerate(rows):
        sid = row.get("shot_id", row.get("id", f"segment-{i+1}"))
        if not isinstance(sid, str) or not sid.strip() or sid in ids:
            raise ValueError(f"invalid or duplicate shot id: {sid}")
        ids.append(sid)
        if "start_frame" in row:
            a = _integer(row["start_frame"], "start_frame")
            b = _integer(row.get("end_frame", a + _integer(row.get("duration_frames", 0),
                                                          "duration_frames")), "end_frame")
            if _integer(row.get("duration_frames", b-a), "duration_frames") != b-a:
                raise ValueError(f"{sid}: inconsistent duration_frames")
        elif is_draft:
            # Match vibe_preview.inspect_run, which rounds each shot independently.
            start = _number(row.get("start_s"), "start_s")
            end = _number(row.get("end_s"), "end_s")
            a = ends[-1] if i else 0
            if start != (rows[i-1]["end_s"] if i else 0):
                raise ValueError(f"{sid}: non-contiguous storyboard")
            b = a + round((end-start)*fps)
        elif "shot_id" in row or "duration_s" in row or "out_t0" in row:
            start, cursor = output_interval(row, cursor)
            a, b = round(start * fps), round(cursor * fps)
        else:
            # DirectorDsl shows the first scene even during the lead-in.
            a = math.ceil(_number(row.get("t", row.get("t0")), "cut time") * fps - 1e-9)
            if i == 0 and "t" in row:
                a = 0
            b = math.ceil(_number(row["t1"], "end time")*fps - 1e-9) if "t1" in row else None
        starts.append(a)
        ends.append(b)
    total = total if total is not None else ends[-1]
    if starts[0] != 0 or not total:
        raise ValueError("timeline must start at frame 0 and have a duration")
    result = []
    for i, (sid, a, b, row) in enumerate(zip(ids, starts, ends, rows)):
        stop = starts[i+1] if i+1 < len(starts) else total
        if b is not None and b != stop:
            # Remotion rounds duration while switching internal shots on the first
            # displayed frame at/after the cut. Reconcile only the final endpoint.
            if not (i == len(rows)-1 and "t1" in row and abs(row["t1"]*fps-stop) <= .500001):
                raise ValueError(f"{sid}: gap or overlap at frame {b}, expected {stop}")
        if stop <= a:
            raise ValueError(f"{sid}: empty or reversed shot")
        result.append((sid, a, stop, row))
    return result


def _points(doc, cuts):
    events = doc.get("events", {})
    if not isinstance(events, dict):
        raise ValueError("events must map names to seconds")
    for name, t in events.items():
        yield name, t, {}
    for key, time, label, default in (("beats", "t", "kind", "beat"),
                                      ("audioDrops", "t0", "purpose", "silence")):
        rows = doc.get(key, [])
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise ValueError(f"expected {key} list of objects")
        for row in rows:
            if key == "beats" and time not in row:  # Vibe storyboard rows
                continue
            yield row.get(label, default), row.get(time), dict(source=key)
    for _, _, _, row in cuts:
        if "stampT" in row:
            yield "stamp", row["stampT"], dict(source="stampT")


def _event_grid(doc, hz, ranges):
    """Respect a board's rounded frame ranges or the native edit's cut rules."""
    total = ranges[-1][1] if ranges else None
    for key in ("total_frames", "durationFrames"):
        if key in doc:
            frames = _integer(doc[key], key)
            if total is not None and total != frames:
                raise ValueError(f"{key} disagrees with frame count")
            total = frames
    durations = {_number(doc[k], k) for k in ("durationSec", "total_duration_s") if k in doc}
    if len(durations) > 1:
        raise ValueError("conflicting durations")
    seconds = next(iter(durations), None)
    if seconds is not None:
        length = seconds * hz
        if total is None:
            total = math.floor(length + .5)
        elif abs(total - length) > .500001:
            raise ValueError("duration disagrees with frame count")
    if total == 0:
        raise ValueError("empty timeline")
    if ranges is None:
        cuts = _cuts(doc, hz, total)
    else:
        cuts = [(row["shot_id"], a, b, row) for row, (a, b) in zip(doc["shots"], ranges, strict=True)]
        for sid, a, b, row in cuts:
            for key, boundary in (("start_frame", a), ("end_frame", b)):
                if key in row and _integer(row[key], key) != boundary:
                    raise ValueError(f"{sid}: {key} disagrees with shot clock")
    return cuts, seconds if seconds is not None else cuts[-1][2] / hz


def project_events(doc, hz, ranges=None):
    """Project global seconds once, keeping existing frame marks on their own shot."""
    cuts, end = _event_grid(doc, hz, ranges)
    stops = [b for _, _, b, _ in cuts]
    marks = [[] for _ in cuts]
    for name, t, extra in _points(doc, cuts):
        t = _number(t, name)
        if t >= end:
            raise ValueError(f"{name}: event outside edit at {t}s")
        # DirectorDsl.beatPulse starts when t >= beat.t. An onset just after
        # a display sample must not be attached to the preceding shot.
        at = math.ceil(t*hz - 1e-9) if extra.get("source") == "beats" else round(t*hz)
        f = min(stops[-1]-1, at)
        i = bisect_right(stops, f)
        marks[i].append(dict(name=name, frame=f - cuts[i][1], **extra))
    for (sid, a, b, row), local in zip(cuts, marks, strict=True):
        supplied = row.get("local_events", [])
        if not isinstance(supplied, list):
            raise ValueError(f"{sid}: expected local_events list")
        local.extend(supplied)
        action = row.get("action")
        if isinstance(action, dict):
            beats = action.get("beats", {})
            if not isinstance(beats, dict) or not all(isinstance(b, dict) for b in beats.values()):
                raise ValueError(f"{sid}: expected named action beats")
            for name, beat in beats.items():
                local.append(dict(name=name, frame=beat.get("frame"), visible=beat.get("visible"),
                                  source="action.beats"))
        for event in local:
            name = event.get("name") if isinstance(event, dict) else None
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"{sid}: expected nonempty event name")
            if _integer(event.get("frame"), name) >= b - a:
                raise ValueError(f"{sid}: {name} outside shot")
        local.sort(key=lambda e: (e["frame"], e["name"], json.dumps(e, sort_keys=True)))
        yield sid, a, b, row, local


def compile_edit(doc, *, fps=None):
    """Return half-open frame ranges, visible text and editorial marks by shot."""
    original = doc
    doc = normalize_timeline(doc)
    hz = _integer(doc.get("fps", fps if fps is not None else 30), "fps")
    if hz < 1 or (fps is not None and hz != fps):
        raise ValueError("timeline and episode fps disagree")
    cues = []
    for c in doc.get("cues") or doc.get("subtitles") or doc.get("dialogue") or []:
        start = _number(c.get("t0", c.get("start_s")), "cue start")
        end = _number(c.get("t1", c.get("end_s")), "cue end")
        if end <= start:
            raise ValueError("reversed or empty cue")
        cues.append((math.ceil(start*hz-1e-9), math.ceil(end*hz-1e-9), c["text"], c.get("speaker")))
    shots = []
    for sid, a, b, row, local in project_events(doc, hz):
        action = row.get("action")
        shots.append(dict(id=sid, start=a, end=b, description=row.get("subject_action")
                          or row.get("label") or row.get("scene") or (action if isinstance(action, str) else ""),
                          cues=[dict(text=text, speaker=speaker, start=max(x,a)-a, end=min(y,b)-a)
                                for x, y, text, speaker in cues if x < b and y > a],
                          events=[dict(e, frame=a + e["frame"]) for e in local]))
    total = shots[-1]["end"]
    return {"fps": hz, "frames": total, "timeline_sha256": _signature([hz, total, original]), "shots": shots}


def samples(total, shots=(), count=8):
    """Cover both endpoints. Spread remaining slots over shots, then fill long gaps."""
    if total < 1 or count < 2:
        raise ValueError("invalid frame/sample count")
    wanted = min(total, count)
    points = {0, total-1}
    candidates = [(s["start"] + s["end"]-1)//2 for s in shots if 0 <= s["start"] < s["end"] <= total]
    if len(candidates) > wanted-2:
        candidates = [candidates[math.floor((i+.5)*len(candidates)/(wanted-2))]
                      for i in range(max(0, wanted-2))]
    points.update(candidates)
    while len(points) < wanted:
        ordered = sorted(points)
        a, b = max(zip(ordered, ordered[1:]), key=lambda pair: pair[1]-pair[0])
        points.add((a+b)//2)
    return sorted(points)


def compare(old, new):
    """Align by author shot ID, distinguishing a shifted cut from a changed duration."""
    if old["fps"] != new["fps"]:
        raise ValueError("cannot compare different frame rates")
    prior = {row["id"]: row for row in old["shots"]}
    changes = []
    for row in new["shots"]:
        sid = row["id"]
        prev = prior.pop(sid, None)
        if not prev:
            changes.append(dict(id=sid, change="added"))
            continue
        offset = row["start"] - prev["start"]
        delta = row["end"] - prev["end"] - offset
        def local(s):
            return [(e["name"], e["frame"]-s["start"], e.get("visible")) for e in s["events"]]
        marks = local(row) != local(prev)
        text = prev["description"] != row["description"] or [
            (c["text"], c["speaker"]) for c in prev["cues"]
        ] != [(c["text"], c["speaker"]) for c in row["cues"]]
        timing = [(c["start"], c["end"]) for c in prev["cues"]] != [
            (c["start"], c["end"]) for c in row["cues"]]
        if offset or delta or marks or text or timing:
            changes.append(dict(id=sid, shift=offset, duration_delta=delta,
                                local_events_changed=marks, text_changed=text, cue_timing_changed=timing))
    changes.extend(dict(id=sid, change="removed") for sid in prior)
    return changes


def continuity(edit, annotations):
    """Compare only declared observable states, including returns after a cutaway."""
    index = {s["id"]: s for s in edit["shots"]}
    unknown = set(annotations) - index.keys()
    if unknown:
        raise ValueError(f"unknown shot IDs: {sorted(unknown)}")
    last, findings = {}, []
    for sid, shot in index.items():
        for key, obs in annotations.get(sid, {}).items():
            start, end = obs["in"], obs.get("out", obs["in"])
            if any(not isinstance(x, str) or not x.strip() for x in (key, start, end)):
                raise ValueError("expected explicit non-empty state labels")
            if key in last:
                prev, value = last[key]
                if start != value:
                    reason = obs.get("reason", "")
                    if not isinstance(reason, str):
                        raise ValueError("expected a transition explanation")
                    findings.append(dict(entity=key, previous=prev, current=sid, before=value,
                                         after=start, reason=reason, needs_review=not reason.strip(),
                                         frames=[index[prev]["end"]-1, shot["start"]]))
            last[key] = (sid, end)
    return findings


def retention(edit, data):
    """Attach measured playback ratios to explicit frame buckets, never infer causes."""
    if data.get("timeline_sha256") != edit["timeline_sha256"]:
        raise ValueError("audience data belongs to another edit")
    previous, result = None, []
    for bucket in data["buckets"]:
        a, b = (_integer(bucket[k], k) for k in ("start", "end"))
        ratio = _number(bucket["ratio"], "playback ratio")  # repeat viewing may exceed one
        if a >= b or b > edit["frames"] or previous and a < previous["end"]:
            raise ValueError("out-of-order, overlapping or out-of-range audience buckets")
        delta = ratio-previous["ratio"] if previous and a == previous["end"] else None
        affected = [s["id"] for s in edit["shots"] if s["start"] < b and s["end"] > a]
        previous = dict(start=a, end=b, ratio=ratio, delta=delta, shots=affected)
        result.append(previous)
    return result
