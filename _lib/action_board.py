"""Optional action choreography for shotlists. No rendering, inference or media I/O."""

from __future__ import annotations

if __package__:
    from . import timeline_guard
else:
    import timeline_guard


PHASES = {
    "anticipation": "起势",
    "contact": "接触",
    "reaction": "受力",
    "recovery": "收势",
}
SHOT_SIZES = {
    "ECU": "大特写",
    "CU": "特写",
    "MCU": "近景",
    "MS": "中景",
    "WS": "全景",
    "EWS": "远景",
    "POV": "主观镜头",
    "OTS": "过肩镜头",
    "TOP": "俯拍",
}


def frame_ranges(shotlist):
    """Use the timeline guard's time aliases and the audio planner's absolute rounding.

    Called after timeline validation. Rounding per-shot durations would accumulate
    drift. A nonzero initial time is an intentional offset on the output clock.
    """
    if shotlist.get("fps") is None:
        raise ValueError("action or frame planning requires fps")
    fps = float(shotlist["fps"])
    cursor = 0.0
    for i, shot in enumerate(shotlist["shots"]):
        t0, cursor = timeline_guard.output_interval(shot, cursor)
        start, stop = round(t0 * fps), round(cursor * fps)
        if stop <= start or shot.get("duration_frames", stop - start) != stop - start:
            raise ValueError(f"shots[{i}]: duration_frames conflicts with rounded output boundaries")
        yield start, stop


def _text(value, key):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} requires a visible description or name")
    return value.strip()


def check_beat_frame(frame, phase, previous, count):
    """The same ordering applies to planned and observed poses."""
    if type(frame) is not int or not 0 <= frame < count:
        raise ValueError(f"beats.{phase}.frame must be an integer in [0, {count})")
    # A block can react on the exact contact frame.
    if frame < previous or (frame == previous and phase != "reaction"):
        raise ValueError(f"beats.{phase}.frame out of order")


def _shot(shot, start, stop, fps, style):
    action = shot["action"]
    if not isinstance(action, dict):
        raise ValueError("expected an object")
    attacker = _text(action.get("attacker"), "attacker")
    defender = _text(action.get("defender"), "defender")
    if attacker.casefold() == defender.casefold():
        raise ValueError("attacker and defender must be distinct")
    camera = _text(action.get("camera"), "camera")
    lines = []
    if isinstance(style, str) and style.strip():
        lines.append(style.strip())
    if shot.get("shot_size"):
        size = str(shot["shot_size"]).upper()
        camera = f"{SHOT_SIZES.get(size, size)}，{camera}"
    lines.append(f"{camera}，镜长{(stop - start) / fps:.3f}秒")
    lines.append(f"攻方为{attacker}，守方为{defender}")
    if shot.get("subject_action"):
        lines.append(str(shot["subject_action"]))
    beats = action.get("beats")
    if not isinstance(beats, dict) or beats.keys() != PHASES.keys():
        raise ValueError(f"beats must contain {', '.join(PHASES)}")

    targets = []
    previous = -1
    for phase, label in PHASES.items():
        beat = beats[phase]
        key = f"beats.{phase}"
        if not isinstance(beat, dict):
            raise ValueError(f"{key} must contain frame and visible")
        frame = beat.get("frame")
        check_beat_frame(frame, phase, previous, stop - start)
        previous = frame
        visible = _text(beat.get("visible"), f"{key}.visible")
        lines.append(f"约{frame / fps:.3f}秒{label}，{visible}")
        targets.append(dict(phase=phase, local_frame=frame, output_frame=start + frame, visible=visible))

    if "continuity" in action:
        lines.append(_text(action["continuity"], "continuity"))
    if "match_next" in action:
        keys = action["match_next"]
        if (
            not isinstance(keys, list)
            or not keys
            or any(not isinstance(k, str) or not k or k.strip() != k for k in keys)
            or len(set(keys)) != len(keys)
        ):
            raise ValueError("match_next needs distinct, non-empty continuity labels")
        lines.append(f"末帧与下镜保持{'、'.join(keys)}一致")
    if shot.get("keyframe_ref"):
        lines.append(f"关键帧参照{shot['keyframe_ref']}")
    refs = action.get("references", {})
    if not isinstance(refs, dict):
        raise ValueError("references must map each role to its reference")
    for role, ref in refs.items():
        lines.append(f"{_text(role, 'reference role')}参照{_text(ref, 'reference')}")
    prompt = "。".join(line.rstrip("。") for line in lines) + "。"
    return dict(start_frame=start, end_frame_exclusive=stop, prompt=prompt, beats=targets)


def compile_board(shotlist, segments):
    """Use validated timeline segments. Plain-text legacy actions remain untouched."""
    shots = shotlist["shots"]
    indices = {
        i
        for i, s in enumerate(shots)
        if s.get("action") is not None and not isinstance(s["action"], str)
    }
    if not indices:
        return None
    anchor = shotlist.get("consistency_anchor")
    style = anchor.get("style_bible") if isinstance(anchor, dict) else None
    planned = []
    for segment, (start, stop) in zip(segments, frame_ranges(shotlist), strict=True):
        idx = segment["index"]
        if idx not in indices:
            continue
        try:
            row = _shot(shots[idx], start, stop, float(shotlist["fps"]), style)
        except ValueError as exc:
            raise ValueError(f"{segment['shot_id']}.action: {exc}") from exc
        planned.append(dict(shot_id=segment["shot_id"], index=idx, **row))
    targets = sorted({beat["output_frame"] for row in planned for beat in row["beats"]})
    return dict(
        project_id=shotlist["project_id"],
        aspect_ratio=shotlist["aspect_ratio"],
        kind="plan",
        measured=False,
        fps=float(shotlist["fps"]),
        shots=planned,
        review_frames=targets,
    )
