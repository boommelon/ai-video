"""Optional action choreography for shotlists. No rendering, inference or media I/O."""

from __future__ import annotations

import math
import re
from itertools import pairwise

if __package__:
    from . import timeline_guard
    from .vibe_preview import fingerprint
else:
    import timeline_guard
    from vibe_preview import fingerprint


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
        previous = round(cursor * fps)
        t0, cursor = timeline_guard.output_interval(shot, cursor)
        start, stop = round(t0 * fps), round(cursor * fps)
        if i and start != previous:
            raise ValueError(f"shots[{i}]: rounded output starts at F{start}, expected F{previous}")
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


def check_review(row):
    if not all(isinstance(row.get(k), str) and row[k].strip() for k in ("reviewer", "note")):
        raise ValueError("请记录复看人和画面依据")
    score = row.get("readability")
    if type(score) is not int or not 0 <= score <= 5:
        raise ValueError("请填写动作可读性 1–5 分，弃用填 0")
    if score == 0:
        raise ValueError(f"复看弃用，{row['note']}")


def review_edges(row, boundaries, start, stop):
    """Use the same actual cut points when selecting and reopening a take."""
    match = {}
    for key, fields in boundaries.items():
        edge = row.get(key)
        f = start if key == "entry" else stop - 1
        state = edge.get("state") if isinstance(edge, dict) else None
        if (
            not isinstance(state, dict)
            or state.keys() != set(fields)
            or type(edge.get("frame")) is not int
            or edge["frame"] != f
            or not all(isinstance(v, str) and v.strip() for v in state.values())
        ):
            raise ValueError(f"请在 {key} 实际切点 F{f} 复核并填写 {'、'.join(fields)}")
        match[key] = {k: v.strip() for k, v in state.items()}
    return match


def _bound_edges(shot, planned, fps):
    """Reconcile the selected source, the original review and the output frames."""
    review = shot["take_review"]
    if not isinstance(review, dict) or review.get("shot_id") != planned["shot_id"]:
        raise ValueError("take_review does not belong to this shot")
    check_review(review)
    _text(review.get("file"), "take_review.file")
    if (
        review["file"] != shot.get("src_clip")
        or not isinstance(review.get("sha256"), str)
        or not re.fullmatch("[0-9a-f]{64}", review["sha256"])
        or review["sha256"] != shot.get("src_clip_id")
    ):
        raise ValueError("take_review source file or digest changed")

    def frame(key):
        value = shot.get(key)
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"take_review missing or invalid {key}")
        pos = value * fps
        if abs(pos - round(pos)) > 1e-6:
            raise ValueError(f"take_review {key} must align to a source frame")
        return round(pos)

    start, stop, n = map(frame, ("src_t0", "src_t1", "src_clip_duration_s"))
    if not 0 <= start < stop <= n or stop - start != planned["end_frame_exclusive"] - planned["start_frame"]:
        raise ValueError("take_review source range must cover the shot at native speed")
    marks = review.get("beats")
    if not isinstance(marks, dict) or marks.keys() != PHASES.keys():
        raise ValueError("take_review needs all four source poses")
    for beat in planned["beats"]:
        phase = beat["phase"]
        expected = start + beat["local_frame"]
        if type(marks[phase]) is not int or marks[phase] != expected:
            raise ValueError(f"take_review {phase} must map to source F{expected}")
    return review_edges(review, planned["boundaries"], start, stop)


def selection_id(shotlist):
    """Bind the edit, timing, roles and reviews. Exclude the receipt itself."""
    return fingerprint({k: v for k, v in shotlist.items() if k != "action_selection_sha256"})


def compile_board(shotlist, segments):
    """Use validated timeline segments. Plain-text legacy actions remain untouched."""
    shots = shotlist["shots"]
    indices = {
        i
        for i, s in enumerate(shots)
        if s.get("action") is not None and not isinstance(s["action"], str)
    }
    for i, shot in enumerate(shots):
        if "take_review" in shot and i not in indices:
            raise ValueError(f"shots[{i}]: take_review requires a structured action")
    if not indices:
        if "action_selection_sha256" in shotlist:
            raise ValueError("选片记录缺少动作镜，请重新选片")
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
        planned.append(dict(shot_id=segment["shot_id"], index=idx, boundaries={}, **row))
    for left, right in pairwise(planned):
        if left["index"] + 1 == right["index"]:
            action = shots[left["index"]]["action"]
            keys = action.get("match_next", ["接续姿势"])
            left["boundaries"]["exit"] = right["boundaries"]["entry"] = keys

    previous = {}
    for item in planned:
        shot = shots[item["index"]]
        try:
            current = _bound_edges(shot, item, float(shotlist["fps"])) if "take_review" in shot else {}
            if "entry" in current and "exit" in previous and current["entry"] != previous["exit"]:
                raise ValueError("take_review entry does not match the preceding exit")
        except ValueError as exc:
            raise ValueError(f"{item['shot_id']}.action: {exc}") from exc
        previous = current

    if "action_selection_sha256" in shotlist:
        if shotlist["action_selection_sha256"] != selection_id(shotlist):
            raise ValueError("选片后分镜或审片记录已变化，请按新计划核对动作和切点后重新选片")
    elif any("take_review" in shot for shot in shots):
        raise ValueError("旧选片记录未绑定全片时钟，请用原分镜和已复核的候选表重新选片")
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
