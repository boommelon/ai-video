#!/usr/bin/env python3
"""Renderer Timeline Hard-Assertion Guard.

Prevents slow-motion stretching (< 0.92x), ping-pong / rewind looping (> 0.40s),
and accidental runtime padding when assembling AI-generated or live-action clips.

Can be embedded directly inside any Python / OpenCV / Skia / FFmpeg renderer:

    from timeline_guard import TimelineGuard, assert_shot_segments

    guard = TimelineGuard(fps=30.0)
    for fi in range(total_frames):
        guard.record(out_t=fi / fps, src_clip_id="shot_02", src_t=src_t)
        ...
    report = guard.assert_valid()  # raises TimelineGuardError on any violation

Or invoked from CLI to audit a shotlist.json or exported frame trace JSON.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
from dataclasses import dataclass, field
from itertools import chain
from typing import Any

MIN_PLAYBACK_RATE: float = 0.92
MAX_REWIND_OR_LOOP_S: float = 0.40
MAX_INTENTIONAL_FREEZE_S: float = 0.40
_EPS: float = 1e-4


class TimelineGuardError(ValueError):
    """Raised when a video timeline violates physical playback invariants."""

    def __init__(self, violations: list[str], report: dict[str, Any] | None = None):
        self.violations = violations
        self.report = report or {}
        bullet = "\n  - ".join(violations)
        super().__init__(f"[TimelineGuard BLOCKED] {len(violations)} violation(s):\n  - {bullet}")


def _merge_intervals(intervals: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if not intervals:
        return []
    ordered = sorted((min(a, b), max(a, b)) for a, b in intervals if abs(b - a) > _EPS)
    if not ordered:
        return []
    merged: list[tuple[float, float]] = [ordered[0]]
    for a, b in ordered[1:]:
        pa, pb = merged[-1]
        if a <= pb + _EPS:
            merged[-1] = (pa, max(pb, b))
        else:
            merged.append((a, b))
    return merged


def _interval_overlap_len(a: float, b: float, seen: list[tuple[float, float]]) -> float:
    lo, hi = min(a, b), max(a, b)
    if hi - lo <= _EPS or not seen:
        return 0.0
    ov = 0.0
    for sa, sb in seen:
        x0 = max(lo, sa)
        x1 = min(hi, sb)
        if x1 > x0:
            ov += x1 - x0
    return ov


def _time(value: Any) -> float:
    if isinstance(value, bool):
        raise ValueError("expected seconds, got boolean")
    t = float(value)
    if not math.isfinite(t) or t < 0:
        raise ValueError("timestamps must be finite, non-negative seconds")
    return t


def _limits(min_rate: float, max_loop: float, max_freeze: float) -> tuple[float, float, float]:
    min_rate, max_loop, max_freeze = map(_time, (min_rate, max_loop, max_freeze))
    if min_rate < MIN_PLAYBACK_RATE or max_loop > MAX_REWIND_OR_LOOP_S or max_freeze > MAX_INTENTIONAL_FREEZE_S:
        raise ValueError("playback limits cannot weaken the project floor")
    return min_rate, max_loop, max_freeze


def output_interval(seg: dict[str, Any], cursor: float) -> tuple[float, float]:
    spans = []
    for start, end in (("out_t0", "out_t1"), ("t0", "t1")):
        if start in seg or end in seg:
            spans.append((_time(seg[start]), _time(seg[end])))
    if "duration_s" in seg:
        start = spans[0][0] if spans else cursor
        spans.append((start, start + _time(seg["duration_s"])))
    if not spans:
        raise ValueError("missing t0/t1, out_t0/out_t1 or duration_s")
    t0, t1 = spans[0]
    if any(abs(a - t0) > _EPS or abs(b - t1) > _EPS for a, b in spans[1:]):
        raise ValueError("conflicting output time fields")
    if not math.isfinite(t1) or t1 - t0 <= _EPS:
        raise ValueError("invalid non-positive output duration")
    return t0, t1


_output_interval = output_interval  # Existing callers of the original private helper.


def assert_shot_segments(
    segments: list[dict[str, Any]],
    *,
    fps: float | None = None,
    audio_plan: dict[str, Any] | None = None,
    min_rate: float = MIN_PLAYBACK_RATE,
    max_rewind_or_loop_s: float = MAX_REWIND_OR_LOOP_S,
    max_freeze_s: float = MAX_INTENTIONAL_FREEZE_S,
    raise_on_fail: bool = True,
) -> dict[str, Any]:
    """Validate declared shot-to-source time mappings BEFORE rendering frames.

    Expected keys per segment dict:
      - shot_id (str): identifier
      - out_t0/out_t1, t0/t1 OR duration_s (float): timeline span in output video
      - src_clip_id (str, optional): source media ID (required for video clips)
      - src_t0, src_t1 (float, optional): source clip start/end seconds
      - src_clip_duration_s (float, optional): shorthand when src_t0=0, src_t1=src_clip_duration_s
      - is_still_image (bool, optional): True for intentional still cutaway / keyframe card
      - intentional_impact_freeze (bool, optional): True for <= 0.40s beat-drop impact freeze
    """
    violations: list[str] = []
    stats: list[dict[str, Any]] = []
    seen_by_clip: dict[str, list[tuple[float, float]]] = {}
    repeated_by_clip: dict[str, float] = {}
    rewind_by_clip: dict[str, float] = {}

    if not isinstance(segments, list) or not segments:
        violations.append("segments must be a non-empty list")
        segments = []
    try:
        min_rate, max_rewind_or_loop_s, max_freeze_s = _limits(min_rate, max_rewind_or_loop_s, max_freeze_s)
        if fps is not None:
            fps = _time(fps)
            if fps <= 0:
                raise ValueError("fps must be positive")
    except (TypeError, ValueError, OverflowError) as e:
        violations.append(f"invalid timing configuration ({e})")
        report = {"ok": False, "violations": violations, "segments": [], "total_duration_s": 0.0}
        if raise_on_fail:
            raise TimelineGuardError(violations, report) from e
        return report
    boundaries_frames = audio_plan.get("boundaries_frames") if isinstance(audio_plan, dict) else None
    if boundaries_frames is not None and (
        not fps or not isinstance(boundaries_frames, list) or len(boundaries_frames) != len(segments) + 1
        or any(type(f) is not int for f in boundaries_frames) or boundaries_frames[0] != 0
        or any(b <= a for a, b in zip(boundaries_frames, boundaries_frames[1:]))
    ):
        violations.append("boundaries_frames requires fps and a strictly increasing frame grid starting at zero")
        boundaries_frames = None
    if boundaries_frames and "cuts" in audio_plan:
        try:
            cuts = audio_plan["cuts"]
            if not isinstance(cuts, list) or len(cuts) != len(segments) - 1:
                raise ValueError("expected one audio cut for each internal boundary")
            for cut, frame in zip(cuts, boundaries_frames[1:-1]):
                if cut["snapped"] is not True or round(_time(cut["snapped_s"]) * fps) != frame:
                    raise ValueError(f"audio cut does not match frame {frame}")
        except (KeyError, TypeError, ValueError, OverflowError) as e:
            violations.append(f"invalid audio cut metadata ({e})")
    cursor = total = 0.0
    for idx, seg in enumerate(segments):
        if not isinstance(seg, dict):
            violations.append(f"segments[{idx}] must be an object")
            continue
        sid = str(seg.get("shot_id") or f"seg_{idx:02d}")
        try:
            t0, t1 = output_interval(seg, cursor)
        except (KeyError, TypeError, ValueError, OverflowError) as e:
            violations.append(f"{sid}: invalid output time ({e})")
            continue
        if idx and abs(t0 - cursor) > _EPS:
            violations.append(f"{sid}: timeline gap/overlap (t0={t0:.3f}s vs previous t1={cursor:.3f}s)")
        cursor = t1
        out_dur = t1 - t0
        total += out_dur
        info = {"index": idx, "shot_id": sid, "out_dur_s": round(out_dur, 4)}

        if "duration_frames" in seg:
            frames = seg["duration_frames"]
            if type(frames) is not int or frames < 1 or (fps and round(out_dur * fps) != frames):
                violations.append(f"{sid}: invalid or inconsistent duration_frames")
            if boundaries_frames and frames != boundaries_frames[idx + 1] - boundaries_frames[idx]:
                violations.append(f"{sid}: duration_frames conflicts with audio cut boundaries")
        if boundaries_frames and [round(t0 * fps), round(t1 * fps)] != boundaries_frames[idx:idx + 2]:
            violations.append(f"{sid}: output time conflicts with audio cut boundaries")

        has_src_bounds = "src_t0" in seg or "src_t1" in seg
        has_src_dur = seg.get("src_clip_duration_s") is not None
        try:
            src_t0 = _time(seg["src_t0"]) if has_src_bounds else 0.0
            src_t1 = _time(seg["src_t1"]) if has_src_bounds else 0.0
            if has_src_dur:
                clip_duration = _time(seg["src_clip_duration_s"])
                if max(src_t0, src_t1) > clip_duration + _EPS:
                    raise ValueError("source bounds exceed clip duration")
                if not has_src_bounds:
                    src_t1 = clip_duration
        except (KeyError, TypeError, ValueError, OverflowError) as e:
            violations.append(f"{sid}: invalid source time ({e})")
            continue
        is_still = seg.get("is_still_image") or seg.get("video_model") == "still_cutaway"
        intentional_freeze = bool(seg.get("intentional_impact_freeze", False))
        if (is_still or intentional_freeze) and has_src_bounds and abs(src_t1 - src_t0) > _EPS:
            violations.append(f"{sid}: a still or freeze cannot have moving source timecodes")
            continue
        if is_still and not intentional_freeze:
            stats.append({**info, "mode": "still_cutaway", "ok": True})
            continue

        if intentional_freeze:
            if out_dur > max_freeze_s + _EPS:
                violations.append(
                    f"{sid}: intentional_impact_freeze={out_dur:.3f}s exceeds max {max_freeze_s:.2f}s"
                )
            stats.append({**info, "mode": "impact_freeze", "ok": out_dur <= max_freeze_s + _EPS})
            continue

        if not has_src_bounds and not has_src_dur:
            # No source clip bound yet (pre-generation planning stage)
            stats.append({**info, "mode": "planned_unrendered", "ok": True})
            continue

        clip_id = str(seg.get("src_clip_id") or seg.get("src_clip") or sid)
        src_delta = src_t1 - src_t0
        rate = src_delta / out_dur

        seg_ok = True
        if src_delta < -_EPS:
            rew = abs(src_delta)
            rewind_by_clip[clip_id] = rewind_by_clip.get(clip_id, 0.0) + rew
            violations.append(
                f"{sid} (clip={clip_id}): REVERSE/REWIND playback detected ({src_t0:.2f}s -> {src_t1:.2f}s, -{rew:.2f}s). "
                "Rewinding to pad duration is forbidden; generate or shoot a new shot instead."
            )
            seg_ok = False
        elif rate < min_rate - 1e-9:
            violations.append(
                f"{sid} (clip={clip_id}): SLOW-MO rate={rate:.5f}x < floor {min_rate:.2f}x "
                f"(src={src_delta:.2f}s stretched into out={out_dur:.2f}s). "
                "Cut audio to match real-time picture or generate an additional real shot."
            )
            seg_ok = False

        # Track repeated source coverage across segments referencing the same clip
        seen = seen_by_clip.get(clip_id, [])
        if src_delta > _EPS:
            ov = _interval_overlap_len(src_t0, src_t1, seen)
            if ov > _EPS:
                repeated_by_clip[clip_id] = repeated_by_clip.get(clip_id, 0.0) + ov
            seen_by_clip[clip_id] = _merge_intervals(seen + [(src_t0, src_t1)])

        stats.append({
            **info,
            "clip_id": clip_id,
            "src_t0": round(src_t0, 4),
            "src_t1": round(src_t1, 4),
            "rate": round(rate, 4),
            "ok": seg_ok,
        })

    for clip_id, rep_s in repeated_by_clip.items():
        if rep_s > max_rewind_or_loop_s + _EPS:
            violations.append(
                f"clip={clip_id}: LOOPING/REPEATED source footage totals {rep_s:.2f}s > max {max_rewind_or_loop_s:.2f}s. "
                "Do not loop short clips to hit target duration."
            )

    report = {
        "ok": len(violations) == 0,
        "min_rate_floor": min_rate,
        "max_rewind_or_loop_s": max_rewind_or_loop_s,
        "segments": stats,
        "total_duration_s": round(total, 3),
        "repeated_by_clip_s": {k: round(v, 4) for k, v in repeated_by_clip.items()},
        "rewind_by_clip_s": {k: round(v, 4) for k, v in rewind_by_clip.items()},
        "violations": violations,
    }
    if violations and raise_on_fail:
        raise TimelineGuardError(violations, report)
    return report


@dataclass
class FrameRecord:
    out_t: float
    src_clip_id: str
    src_t: float
    is_still: bool = False
    intentional_freeze: bool = False


@dataclass
class TimelineGuard:
    """Frame-level runtime guard embedded inside render loops."""

    fps: float = 30.0
    min_rate: float = MIN_PLAYBACK_RATE
    max_rewind_or_loop_s: float = MAX_REWIND_OR_LOOP_S
    max_freeze_s: float = MAX_INTENTIONAL_FREEZE_S
    window_s: float = 0.50
    records: list[FrameRecord] = field(default_factory=list)

    def record(
        self,
        out_t: float,
        src_clip_id: str,
        src_t: float,
        *,
        is_still: bool = False,
        intentional_freeze: bool = False,
    ) -> None:
        self.records.append(
            FrameRecord(
                out_t=float(out_t),
                src_clip_id=str(src_clip_id),
                src_t=float(src_t),
                is_still=bool(is_still),
                intentional_freeze=bool(intentional_freeze),
            )
        )

    def save_trace(self, path: str | pathlib.Path) -> pathlib.Path:
        p = pathlib.Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "fps": self.fps,
            "min_rate": self.min_rate,
            "max_rewind_or_loop_s": self.max_rewind_or_loop_s,
            "frames": [
                {
                    "out_t": round(r.out_t, 5),
                    "src_clip_id": r.src_clip_id,
                    "src_t": round(r.src_t, 5),
                    "is_still": r.is_still,
                    "intentional_freeze": r.intentional_freeze,
                }
                for r in self.records
            ],
        }
        p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return p

    def assert_valid(self, raise_on_fail: bool = True) -> dict[str, Any]:
        return assert_frame_trace(
            self.records,
            fps=self.fps,
            min_rate=self.min_rate,
            max_rewind_or_loop_s=self.max_rewind_or_loop_s,
            max_freeze_s=self.max_freeze_s,
            window_s=self.window_s,
            raise_on_fail=raise_on_fail,
        )


def assert_frame_trace(
    records: list[FrameRecord | dict[str, Any]],
    *,
    fps: float = 30.0,
    min_rate: float = MIN_PLAYBACK_RATE,
    max_rewind_or_loop_s: float = MAX_REWIND_OR_LOOP_S,
    max_freeze_s: float = MAX_INTENTIONAL_FREEZE_S,
    window_s: float = 0.50,
    raise_on_fail: bool = True,
) -> dict[str, Any]:
    """Audit a per-frame (out_t, src_clip_id, src_t) trace for slow-mo, rewind, and loops."""
    violations: list[str] = []
    recs: list[FrameRecord] = []
    try:
        min_rate, max_rewind_or_loop_s, max_freeze_s = _limits(min_rate, max_rewind_or_loop_s, max_freeze_s)
        if not isinstance(records, list) or len(records) < 2:
            raise ValueError("frame trace must contain at least two samples")
        fps, window_s = _time(fps), _time(window_s)
        if fps <= 0 or window_s <= 0 or not math.isfinite(fps * window_s):
            raise ValueError("fps and window_s must be positive")
        for idx, record in enumerate(records):
            r = vars(record) if isinstance(record, FrameRecord) else record
            if not isinstance(r, dict) or not str(r.get("src_clip_id") or "").strip():
                raise ValueError(f"frame {idx}: missing src_clip_id")
            out_t = _time(r["out_t"])
            if recs and out_t <= recs[-1].out_t:
                raise ValueError(f"frame {idx}: output timestamps must increase")
            if recs and abs((out_t - recs[-1].out_t) - 1 / fps) > .001001:
                raise ValueError(f"frame {idx}: missing frame or timestamp inconsistent with fps")
            recs.append(FrameRecord(out_t, str(r["src_clip_id"]), _time(r["src_t"]),
                                    bool(r.get("is_still")), bool(r.get("intentional_freeze"))))
    except (KeyError, TypeError, ValueError, OverflowError) as e:
        violations.append(f"invalid frame trace ({e})")
        report = {"ok": False, "frame_count": len(records) if isinstance(records, list) else 0,
                  "violations": violations, "runs": []}
        if raise_on_fail:
            raise TimelineGuardError(violations, report) from e
        return report
    runs: list[dict[str, Any]] = []
    seen_by_clip: dict[str, list[tuple[float, float]]] = {}
    rewind_s_by_clip: dict[str, float] = {}
    loop_s_by_clip: dict[str, float] = {}
    frame_dt = 1.0 / fps

    # Split into contiguous runs by (src_clip_id, is_still, intentional_freeze)
    i = 0
    n = len(recs)
    while i < n:
        j = i + 1
        while (
            j < n
            and recs[j].src_clip_id == recs[i].src_clip_id
            and recs[j].is_still == recs[i].is_still
            and recs[j].intentional_freeze == recs[i].intentional_freeze
        ):
            j += 1
        chunk = recs[i:j]
        clip_id = chunk[0].src_clip_id
        out_dur = (chunk[-1].out_t - chunk[0].out_t) + frame_dt

        if chunk[0].is_still or chunk[0].intentional_freeze:
            mode = "impact_freeze" if chunk[0].intentional_freeze else "still"
            ok = mode == "still" or out_dur <= max_freeze_s + _EPS
            if not ok:
                violations.append(
                    f"clip={clip_id} @ {chunk[0].out_t:.2f}s: intentional_freeze={out_dur:.2f}s exceeds {max_freeze_s:.2f}s"
                )
            if any(abs(r.src_t - chunk[0].src_t) > _EPS for r in chunk):
                violations.append(f"clip={clip_id}: moving source timecodes in {mode}")
                ok = False
            runs.append({"clip_id": clip_id, "mode": mode, "out_dur_s": round(out_dur, 4), "ok": ok})
            i = j
            continue

        # A jump back can start a loop. Check every forward span, including
        # bursts shorter than the sliding window, and total the reused footage.
        jumps = [k for k in range(1, len(chunk)) if chunk[k].src_t < chunk[k - 1].src_t - _EPS]
        run_rew_s = sum(max(chunk[k].out_t - chunk[k - 1].out_t, frame_dt) for k in jumps)
        run_loop_s = 0.0
        min_window_rate = math.inf
        win_frames = max(2, int(round(window_s * fps)))
        run_ok = True
        for start, end in zip([0, *jumps], [*jumps, len(chunk)]):
            if end - start < 2:
                if run_ok:
                    problem = "REVERSE/REWIND playback" if jumps else "insufficient forward samples"
                    violations.append(f"clip={clip_id}: {problem} @ {chunk[start].out_t:.3f}s")
                run_ok = False
                continue
            a, b = chunk[start].src_t, chunk[end - 1].src_t
            # Records mark frame starts. Include the last frame's estimated
            # source span even when a cutaway separates two uses of a clip.
            b += (b - a) / (end - start - 1)
            seen = seen_by_clip.get(clip_id, [])
            run_loop_s += _interval_overlap_len(a, b, seen)
            seen_by_clip[clip_id] = _merge_intervals(seen + [(a, b)])

            # Include the whole span and each full sliding window. Trace export
            # rounds to 5 decimal places, so allow 1 tick of error per time axis.
            windows = ((k, k + win_frames) for k in range(start, end - win_frames))
            for left, right in chain([(start, end - 1)], windows):
                first, last = chunk[left], chunk[right]
                src_delta = last.src_t - first.src_t
                out_delta = last.out_t - first.out_t
                rate = src_delta / out_delta
                min_window_rate = min(min_window_rate, rate)
                if run_ok and src_delta + 1e-5 * (1 + min_rate) < min_rate * out_delta:
                    violations.append(
                        f"clip={clip_id} @ {first.out_t:.3f}s: SLOW-MO window rate={rate:.5f}x < floor {min_rate:.2f}x"
                    )
                    run_ok = False

        if run_rew_s > _EPS:
            rewind_s_by_clip[clip_id] = rewind_s_by_clip.get(clip_id, 0.0) + run_rew_s
        if run_loop_s > _EPS:
            loop_s_by_clip[clip_id] = loop_s_by_clip.get(clip_id, 0.0) + run_loop_s

        runs.append({
            "clip_id": clip_id,
            "mode": "video",
            "out_t0": round(chunk[0].out_t, 4),
            "out_dur_s": round(out_dur, 4),
            "min_window_rate": None if min_window_rate == math.inf else round(min_window_rate, 4),
            "rewind_s": round(run_rew_s, 4),
            "loop_overlap_s": round(run_loop_s, 4),
            "ok": run_ok,
        })
        i = j

    for clip_id, lp_s in loop_s_by_clip.items():
        # A wrap is already covered by the repeated source interval. Counting
        # the backwards jump as another displayed frame double-counts it.
        if lp_s > max_rewind_or_loop_s + _EPS:
            violations.append(
                f"clip={clip_id}: REWIND/LOOP repeated source totals {lp_s:.2f}s > max {max_rewind_or_loop_s:.2f}s"
            )

    report = {
        "ok": len(violations) == 0,
        "frame_count": len(recs),
        "min_rate_floor": min_rate,
        "max_rewind_or_loop_s": max_rewind_or_loop_s,
        "runs": runs,
        "rewind_by_clip_s": {k: round(v, 4) for k, v in rewind_s_by_clip.items()},
        "loop_by_clip_s": {k: round(v, 4) for k, v in loop_s_by_clip.items()},
        "violations": violations,
    }
    if violations and raise_on_fail:
        raise TimelineGuardError(violations, report)
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description="Renderer Timeline Audit")
    ap.add_argument("input_json", help="Path to a frame trace JSON or shotlist.json")
    ap.add_argument("--min-rate", type=float, default=MIN_PLAYBACK_RATE)
    ap.add_argument("--max-loop", type=float, default=MAX_REWIND_OR_LOOP_S)
    ap.add_argument("--strict", action="store_true", help="Exit 2 on any violation")
    args = ap.parse_args()

    data = json.loads(pathlib.Path(args.input_json).read_text(encoding="utf-8"))
    if isinstance(data, dict) and "frames" in data:
        rep = assert_frame_trace(
            data["frames"],
            fps=data.get("fps", 30.0),
            min_rate=args.min_rate,
            max_rewind_or_loop_s=args.max_loop,
            raise_on_fail=False,
        )
    elif isinstance(data, dict) and "shots" in data:
        rep = assert_shot_segments(
            data["shots"],
            fps=data.get("fps"),
            audio_plan=data.get("audio_plan"),
            min_rate=args.min_rate,
            max_rewind_or_loop_s=args.max_loop,
            raise_on_fail=False,
        )
    elif isinstance(data, list):
        rep = assert_shot_segments(
            data,
            min_rate=args.min_rate,
            max_rewind_or_loop_s=args.max_loop,
            raise_on_fail=False,
        )
    else:
        raise SystemExit("Unsupported JSON format: expected 'frames', 'shots', or segment list.")

    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if args.strict and not rep["ok"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
