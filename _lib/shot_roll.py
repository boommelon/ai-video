"""Plan a single multi-shot take without treating the requested cut points as evidence."""
from __future__ import annotations

import json

from generation_plan import check_capabilities
from capture import capture_length
from vibe_preview import fingerprint


def layout(rows, ids, spec):
    """Use one continuous provider clock. Leave the original edit and job keys intact."""
    positions = {r["shot_id"]:i for i,r in enumerate(rows)}
    first = positions.get(ids[0], -1) if ids else -1
    selected = rows[first:first+len(ids)]
    if len(ids) < 2 or [r["shot_id"] for r in selected] != ids:
        raise ValueError("select at least two consecutive shots in edit order")
    for row in selected:
        if not row["ready"]:
            raise ValueError(f"{row['shot_id']}: {row['status']} {row['issues']}")
    requests = [r["request"] for r in selected]
    base = requests[0]
    if any(req["backend"] != base["backend"] for req in requests):
        raise ValueError("all shots in a roll must use the same backend")
    profile = spec["backends"][base["backend"]]
    if len(ids) > profile.get("max_shots", 1):
        raise ValueError("declare a verified max_shots covering this roll in the backend profile")

    references, segments, controls = {}, [], {}
    cursor = separate = 0
    for i, req in enumerate(requests):
        sid = req["shot_id"]
        if "capture" not in req:
            raise ValueError(f"{sid}: explicitly enable handles before grouping")
        for ref in req["references"]:
            if (ref["role"] == "first" and i) or (ref["role"] == "last" and i != len(ids)-1):
                raise ValueError(f"{sid}: first / last reference inside a roll")
            if references.setdefault(ref["id"], ref) != ref:
                raise ValueError(f"{sid}: use distinct named assets for conflicting {ref['id']}")
        controls.update(req["controls"])  # Only the union of names is used to check capability.
        head, tail = spec["shots"][sid]["handles"]
        start = cursor + head
        stop = start + req["duration_frames"]
        segments.append(dict(shot_id=sid, start=start, stop_exclusive=stop, prompt=req["prompt"],
                             controls=req["controls"], refs=[ref["id"] for ref in req["references"]],
                             upstream=req["upstream"], shot=req["shot"]))
        cursor = stop + tail
        separate += req["capture"]["duration_frames"]

    # Validate reference union, limits, mode incompatibilities and discrete durations again.
    combined = dict(backend=base["backend"], shot={}, fps=base["fps"], aspect_ratio=base["aspect_ratio"],
                    references=list(references.values()), controls=controls, overlays=[],
                    duration_frames=cursor, prompt="")
    issues = []
    durations = check_capabilities(profile, combined, issues)
    count = capture_length(cursor, base["fps"], durations, issues)
    if issues:
        raise ValueError(" / ".join(issues))
    roles = {ref["role"] for ref in references.values()}
    slack = count - cursor
    offset = 0 if "first" in roles else slack if "last" in roles else slack // 2
    lines = []
    for i, (segment, req) in enumerate(zip(segments, requests, strict=True)):
        # With both physical edges pinned, distribute slack across inner edits.
        if {"first","last"} <= roles:
            offset = i * slack // (len(ids)-1)
        a = segment["start"] + offset
        b = segment["stop_exclusive"] + offset
        segment.update(start=a, stop_exclusive=b,
                       events=[dict(e,frame=a+e["frame"]) for e in req["shot"].get("local_events",[])],
                       overlays=[dict(layer,frame=a+layer["frame"],end_frame_exclusive=a+layer["end_frame_exclusive"])
                                 for layer in req["overlays"]])
        lines.append(f"[{a},{b}) {segment['shot_id']} {segment['prompt']}")
    intro = (f"连续制作 {count} 帧，{base['fps']:g} fps。按下列原片区间切镜。"
             "每镜内的秒数从该区间起点算。额外帧只延续动作，不插入新事件。")
    packet = dict(backend=base["backend"], revision=base["revision"], model=base["model"],
                  aspect_ratio=base["aspect_ratio"], fps=base["fps"], duration_frames=count,
                  duration_s=count/base["fps"], references=combined["references"], shots=segments,
                  consistency_anchor=base["consistency_anchor"], prompt="\n".join([intro,*lines]))
    return selected, dict(request=packet, plan_sha256=fingerprint([profile,packet]),
                          separate_frames=separate, grouped_frames=count, needs_visual_review=True)


def check_media(db, job, request, media):
    """One returned roll, forward disjoint windows, independent review of each member."""
    roll = request.get("roll")
    if not roll:
        return
    ids = roll["jobs"]
    for i, other in enumerate(ids):
        if job == other:
            continue
        row = db.execute("SELECT media FROM jobs WHERE id=? AND status='accepted'", (other,)).fetchone()
        if row is None:
            continue
        saved = json.loads(row["media"])
        if media["sha256"] != saved["sha256"]:
            raise ValueError("use the same returned file for every accepted shot of a roll")
        left, right = (saved,media) if i < roll["index"] else (media,saved)
        if left["stop_exclusive"] > right["start"]:
            raise ValueError("overlapping or reversed roll windows, inspect the actual cut points")
