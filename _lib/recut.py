"""Non-destructive paper edits on an existing display timeline."""
from __future__ import annotations

import math

from captions import webvtt
from edit_map import compile_edit, normalize_timeline
from insert_edit import picture_plan, rows as insert_rows
from media_tools import stage_outputs
from production_spec import local, read
from vibe_preview import digest, encoded, fingerprint


def _lines(doc, edit, *, clip=True):
    tracks = [doc[key] for key in ("dialogue", "subtitles", "cues") if doc.get(key)]
    if not tracks:
        return []
    if len(tracks) > 1:
        raise ValueError("choose a single dialogue or subtitle track")
    lines, ids = [], set()
    # Decimal durations can differ by half a frame from the displayed end.
    end = edit["frames"] / edit["fps"]
    for i, cue in enumerate(tracks[0], 1):
        name = cue.get("id", cue.get("cueId", f"cue-{i}"))
        if not isinstance(name, str) or not name.strip() or name in ids:
            raise ValueError(f"invalid or duplicate cue ID: {name}")
        ids.add(name)
        a, b = cue.get("t0", cue.get("start_s")), cue.get("t1", cue.get("end_s"))
        if a >= end or b > end + 0.500001 / edit["fps"] or (lines and a < lines[-1]["t0"]):
            raise ValueError(f"{name}: caption out of order or outside edit")
        line = dict(id=name, text=cue["text"], t0=a, t1=min(end, b) if clip else b)
        for key in ("speaker", "keywords"):
            if key in cue:
                line[key] = cue[key]
        lines.append(line)
    return lines


def _groups(rows, order):
    """Keep pauses between consecutive selections. A jump starts a new run."""
    index = {r["id"]: i for i, r in enumerate(rows)}
    if not order or len(set(order)) != len(order):
        raise ValueError("select distinct IDs")
    groups = []
    previous = None
    for name in order:
        if name not in index:
            raise ValueError(f"unknown selection: {name}")
        i = index[name]
        if previous is None or i != previous + 1:
            groups.append([])
        groups[-1].append(rows[i])
        previous = i
    return groups


def _ranges(edit, lines, cues, shots):
    hz = edit["fps"]
    spans, cursor = [], 0
    for group in _groups(lines if cues else edit["shots"], cues or shots):
        if cues:
            # Enclose the entire utterance. Mute sub-frame margins in the audio.
            left, right = group[0]["t0"], max(row["t1"] for row in group)
            a = math.floor(left * hz + 1e-9)
            b = math.ceil(right * hz - 1e-9)
        else:
            a, b = group[0]["start"], group[-1]["end"]
            left, right = a / hz, b / hz
        if b <= a or any(a < s["end"] and s["start"] < b for s in spans):
            raise ValueError("selected ranges share a frame, keep adjacent cues together")
        ids = [r["id"] for r in group]
        for line in lines:
            if line["t1"] <= left + 1e-9 or line["t0"] >= right - 1e-9:
                continue
            if ((cues and line["id"] not in ids) or line["t0"] < left - 1e-9
                    or line["t1"] > right + 1e-9):
                raise ValueError(f"{line['id']}: cut splits or overlaps speech, include the entire line")
        spans.append(dict(ids=ids, start=a, end=b, output=cursor, audio_in=left, audio_out=right))
        cursor += b - a
    return spans


def _audio_marks(doc, timeline, spans):
    """Keep sub-frame audio timings, including overlapping layers and pre-laps."""
    hz = timeline["fps"]
    peaks, drops = [], []
    # A mark just before a cut can sound on A while the nearest display frame
    # belongs to B. Preserve the two projections even if only one survives.
    raw = doc.get("sound_events", doc.get("events", {}))
    if (not isinstance(raw, dict) or any(not key.strip() or type(t) not in (float,int)
                                         or not math.isfinite(t) or t < 0 for key,t in raw.items())):
        raise ValueError("expected nonnegative named sound events")
    sounds = {}
    for region in spans:
        left, right = region["audio_in"], region["audio_out"]
        delta = (region["output"] - region["start"]) / hz
        shot_ids = {s["origin"]["shot"]: s["id"] for s in timeline["shots"]
                    if region["start"] <= s["origin"]["start"] < region["end"]}
        # Sound captions consume named seconds. Do not round an onset into the
        # next shot or keep it in the muted margins of a dialogue selection.
        for key, t in raw.items():
            if left <= t < right:
                sounds[key] = t + delta
        for row in doc.get("foleyEvents", []):
            t = row.get("targetPeakSec")
            if type(t) not in (int, float) or not math.isfinite(t) or t < 0:
                raise ValueError("invalid foley peak")
            if left <= t < right:
                mark = dict(row, targetPeakSec=t + delta)
                if "shotId" in mark:
                    sid = mark["shotId"]
                    if sid in shot_ids:
                        mark["shotId"] = shot_ids[sid]
                    else:
                        # A sound can lead a picture that was cut away.
                        mark["originShotId"] = mark.pop("shotId")
                peaks.append(mark)
        for row in doc.get("audioDrops", []):
            a, b = row["t0"], row.get("t1")
            if type(b) not in (int, float) or not math.isfinite(b) or b <= a:
                raise ValueError("invalid audio drop end")
            a, b = max(left, a), min(right, b)
            if a < b:
                drops.append(dict(row, t0=a + delta, t1=b + delta))
    if raw or "sound_events" in doc:
        timeline["sound_events"] = sounds
    if peaks:
        timeline["foleyEvents"] = peaks
    if drops:
        timeline["audioDrops"] = drops


def _project(doc, edit, lines, spans):
    """Map source shots, dialogue and point events onto a fresh zero-based clock."""
    hz = edit["fps"]
    frames = sum(s["end"] - s["start"] for s in spans)
    shots, cues, events = [], [], {}
    reserved = set(doc.get("events", {})) | set(doc.get("sound_events", {}))
    for region in spans:
        start, end = region["start"], region["end"]
        offset = region["output"] - start
        for key, t in doc.get("events", {}).items():
            f = min(edit["frames"]-1, round(t*hz))
            if start <= f < end:
                events[key] = (f+offset)/hz
        for line in lines:
            if line["t0"] >= region["audio_in"] - 1e-9 and line["t1"] <= region["audio_out"] + 1e-9:
                cues.append(dict(line, t0=max(0, line["t0"] + offset / hz),
                                 t1=min(frames / hz, line["t1"] + offset / hz)))
        for shot in edit["shots"]:
            a, b = max(shot["start"], start), min(shot["end"], end)
            if a >= b:
                continue
            shots.append(dict(id=shot["id"], label=shot["description"],
                              start_frame=a+offset, end_frame=b+offset,
                              origin=dict(shot=shot["id"], start=a, end=b)))
            for event in shot["events"]:
                if a <= event["frame"] < b:
                    key = event["name"]
                    if key in events or key in reserved:
                        key = f"{key}@{event['frame']}"
                        while key in events or key in reserved:
                            key += "+"
                    events[key] = (event["frame"] + offset) / hz
    # Multiple non-contiguous utterances can originate in the very same shot.
    taken = {s["id"] for s in shots}
    seen = set()
    for shot in shots:
        key = shot["id"]
        if key in seen:
            key = f"{key}@{shot['origin']['start']}"
            while key in taken:
                key += "+"
            taken.add(key)
            shot["id"] = key
        seen.add(key)
    timeline = dict(fps=hz, durationFrames=frames, durationSec=frames / hz,
                    shots=shots, cues=cues, events=events)
    _audio_marks(doc, timeline, spans)
    compile_edit(timeline)
    return timeline


def _insert_plan(doc, edit, spec, **sources):
    n, hz = edit["frames"], edit["fps"]
    picture = picture_plan(edit, spec, **sources)
    # Keep the authored timeline verbatim, including sub-frame marks and word timings.
    span = dict(start=0, end=n, output=0, audio_in=0, audio_out=n/hz)
    return dict(mode="inserts", timeline_sha256=edit["timeline_sha256"], timeline=doc,
                frames=n, source_frames=n, fps=hz, spans=[span], needs_review=True, **picture)


def plan(doc, *, cues=None, shots=None, inserts=None):
    edit = compile_edit(doc)
    lines = _lines(normalize_timeline(doc), edit)
    if inserts is not None:
        if cues or shots:
            raise ValueError("inserts require the full timeline")
        return _insert_plan(doc, edit, inserts)
    if not cues and not shots:
        return dict(timeline_sha256=edit["timeline_sha256"], fps=edit["fps"], frames=edit["frames"],
                    cues=lines, shots=[{k: s[k] for k in ("id", "description", "start", "end")}
                                      for s in edit["shots"]])
    if cues and shots:
        raise ValueError("select either shots or cues")
    spans = _ranges(edit, lines, cues, shots)
    # Derive drop onsets from intervals. Preserve raw event seconds separately.
    visual = compile_edit(dict(doc, events={}, audioDrops=[])) if doc.get("audioDrops") or doc.get("events") else edit
    timeline = _project(doc, visual, lines, spans)
    return dict(timeline_sha256=edit["timeline_sha256"], source_frames=edit["frames"],
                mode="cues" if cues else "shots", spans=spans, timeline=timeline,
                needs_review=True)


def add_arguments(parser):
    parser.add_argument("--timeline", default="src/timeline.json")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--cues", nargs="+", help="Dialogue IDs in desired order")
    selection.add_argument("--shots", nargs="+", help="Shot IDs in desired order")
    selection.add_argument("--inserts", metavar="SPEC.json", help="Replace picture while keeping the full clock")
    parser.add_argument("--expect", help="Require this source timeline_sha256")
    parser.add_argument("--expect-plan", help="Require this insert plan_sha256 including inputs")
    parser.add_argument("--out", help="Separate directory for the new version")
    parser.add_argument("--video", help="Optional CFR master aligned to the entire timeline")
    sound = parser.add_mutually_exclusive_group()
    sound.add_argument("--mix", help="Separate stereo 48 kHz WAV instead of embedded audio")
    sound.add_argument("--silent", action="store_true", help="Explicitly discard audio")


def _media():
    try:
        import recut_media
    except ImportError as exc:
        raise ValueError(f"install the extended media dependencies for video recuts: {exc}") from exc
    return recut_media


def _bind_inserts(root, args, doc, spec, inputs):
    """Bind every used path before decoding. Paper edits may precede media arrival."""
    edit = compile_edit(doc)
    lines = _lines(normalize_timeline(doc), edit, clip=False)
    items = insert_rows(spec)
    for row in items:
        name = row["file"]
        path = local(root, name)
        if name not in inputs and (args.video or path.exists() or "sha256" in row):
            inputs[name] = digest(path)
    counts = {}
    if args.video:
        # The planner needs actual handles. Explicit trims are checked by
        # render_picture itself on export, so avoid another full decode there.
        aspect = None
        if not args.out:
            (w, h), _ = _media().inspect_master(root, args, edit["frames"], edit["fps"])
            aspect = f"{w}:{h}"
        for row in items:
            name = row["file"]
            if name not in counts and ("reveal" in spec or not args.out or "source_frames" in row):
                counts[name], _ = _media().inspect_video(local(root, name), edit["fps"], aspect)
    report = _insert_plan(doc, edit, spec, video=args.video, hashes=inputs, counts=counts)
    report.update(inputs=inputs, video=args.video, audio=None if args.silent else args.mix or args.video)
    report["plan_sha256"] = fingerprint(report)
    # A decimal cue end may extend a fraction of a frame past the rounded clock.
    duration = max([edit["frames"]/edit["fps"], *(line["t1"] for line in lines)])
    return report, dict(durationSec=duration, cues=lines)


def command(root, args):
    spec_name = getattr(args, "inserts", None)
    pin = getattr(args, "expect_plan", None)
    if ((args.mix or args.silent) and not args.video) or (args.video and not args.out and not spec_name):
        raise ValueError("media export requires --video and --out")
    if args.out and not (args.cues or args.shots or spec_name):
        raise ValueError("select --cues, --shots or --inserts before exporting")
    if pin is not None and not spec_name:
        raise ValueError("--expect-plan requires --inserts")

    def snapshot(names):
        return {n: digest(local(root, n)) for n in names if n}

    before = snapshot([args.timeline, args.video, args.mix, spec_name])
    doc = read(root, args.timeline)
    if spec_name:
        report, captions = _bind_inserts(root, args, doc, read(root, spec_name), before)
        if pin is not None and pin != report["plan_sha256"]:
            raise ValueError("insert plan or inputs changed")
    else:
        report = plan(doc, cues=args.cues, shots=args.shots)
    if args.expect is not None and args.expect != report["timeline_sha256"]:
        raise ValueError("source timeline changed, review the selection again")
    if not args.out:
        if spec_name and before != snapshot(before):
            raise ValueError("source changed during recut")
        return report

    folder = local(root, args.out)
    timeline = report.pop("timeline")
    if not spec_name:
        captions = timeline
        report.update(frames=timeline["durationFrames"], fps=timeline["fps"])
    files = [folder/"timeline.json"]
    if captions["cues"]:
        files.append(folder/"captions.vtt")
    if args.video:
        files.append(folder/"recut.mp4")
    receipt = folder/"recut.json"
    with stage_outputs([*files, receipt]) as staged:
        staged[files[0]].write_bytes(encoded(timeline))
        if captions["cues"]:
            staged[folder/"captions.vtt"].write_text(webvtt(captions), encoding="utf-8", newline="\n")
        if args.video:
            report["media"] = _media().assemble(root, args, report, timeline, staged[folder/"recut.mp4"])
        if before != snapshot(before):
            raise ValueError("source changed during recut")
        report.update(inputs=before, outputs={p.name: digest(staged[p]) for p in files})
        staged[receipt].write_bytes(encoded(report))
    return report
