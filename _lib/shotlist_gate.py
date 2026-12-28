#!/usr/bin/env python3
"""Check shot metadata and delegate timing to timeline_guard.

No default shot length or style. Existing per-shot rhythm tags and explicit
min/max options still activate the corresponding constraints.

Usage:
  python _lib/shotlist_gate.py --init shotlist.json
  python _lib/shotlist_gate.py --validate shotlist.json --strict
  python _lib/shotlist_gate.py --action-brief shotlist.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import math
import sys
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import action_board  # noqa: E402
import timeline_guard  # noqa: E402

STANDARD_MIN_SHOT_S = 2.0
STANDARD_MAX_SHOT_S = 4.0
ACCENT_MIN_SHOT_S = 0.6
ACCENT_MAX_SHOT_S = 4.5

VALID_SHOT_SIZES = {
    "ECU",   # Extreme Close-Up (eyes, fingers, sunglasses, clock)
    "CU",    # Close-Up (face reaction, dialogue/rap)
    "MCU",   # Medium Close-Up (chest up)
    "MS",    # Medium Shot (waist up / 2-3 person interaction)
    "WS",    # Wide Shot (full environment / stage)
    "EWS",   # Extreme Wide / Establishing
    "POV",   # First-person / Over-the-shoulder
    "OTS",   # Over-the-shoulder
    "TOP",   # Overhead / Top-down flatlay
}

AI_VIDEO_MODELS = {
    "wan_3_0",
    "wan_3_0_prime",
    "happywan_prime",
    "seedance_2_5",
    "seedance_2_5_flash",
    "seedance_2_0",
    "kling_3_0_pro",
    "minimax_h3",
    "veo_3_1",
    "runway_gen4_5",
    "clico_director",
}

ALL_VIDEO_MODELS = AI_VIDEO_MODELS | {
    "live_action",
    "skia_vector",
    "remotion_screen",
    "three_cuda_sim",
    "still_cutaway",
}

def build_shotlist_template(project_id: str = "demo_multishot_01") -> dict[str, Any]:
    """An original example for callers that deliberately request it."""
    example = HERE.parent / "reference/MultiShot_VideoAgent/shotlist_example.json"
    return {**json.loads(example.read_text(encoding="utf-8")), "project_id": project_id}


def validate_shotlist(
    shotlist: dict[str, Any],
    *,
    min_shot_s: float | None = None,
    max_shot_s: float | None = None,
    min_playback_rate: float = timeline_guard.MIN_PLAYBACK_RATE,
    max_rewind_or_loop_s: float = timeline_guard.MAX_REWIND_OR_LOOP_S,
) -> dict[str, Any]:
    """Check timing, metadata and explicitly requested rhythm limits."""
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(shotlist, dict):
        return {"ok": False, "errors": ["shotlist root must be a JSON object"], "warnings": []}

    for req_k in ("project_id", "aspect_ratio", "shots"):
        if not shotlist.get(req_k):
            errors.append(f"missing required top-level field: '{req_k}'")

    shots = shotlist.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("shots must be a non-empty list")
        return {"ok": False, "errors": errors, "warnings": warnings}

    uses_ai_video = any(str(s.get("video_model") or "") in AI_VIDEO_MODELS for s in shots if isinstance(s, dict))
    anchor = shotlist.get("consistency_anchor") or {}
    if uses_ai_video:
        if not isinstance(anchor, dict) or not (anchor.get("subject_sheet") or anchor.get("reference_images") or anchor.get("style_bible")):
            errors.append(
                "AI video shots detected but 'consistency_anchor' (subject_sheet / reference_images / style_bible) is missing; "
                "all shots must derive keyframes from a unified reference anchor."
            )

    audio_plan = shotlist.get("audio_plan") or {}
    if isinstance(audio_plan, dict) and audio_plan.get("cut_to_picture") is False:
        errors.append("audio_plan.cut_to_picture cannot be False")

    is_swap_tpl = bool(shotlist.get("is_faceswap_template", False))
    distinct_scenes: set[str] = set()
    distinct_sizes: set[str] = set()
    tg_report = timeline_guard.assert_shot_segments(
        shots, fps=shotlist.get("fps"), audio_plan=audio_plan,
        min_rate=min_playback_rate, max_rewind_or_loop_s=max_rewind_or_loop_s, raise_on_fail=False,
    )
    errors.extend(tg_report["violations"])
    if any(x is not None and (not math.isfinite(x) or x < 0) for x in (min_shot_s, max_shot_s)):
        errors.append("shot limits must be finite, non-negative seconds")
    if min_shot_s is not None and max_shot_s is not None and min_shot_s > max_shot_s:
        errors.append("min_shot_s exceeds max_shot_s")

    for segment in tg_report["segments"]:
        idx = segment["index"]
        s = shots[idx]
        sid = segment["shot_id"]
        dur = segment["out_dur_s"]
        lo, hi = min_shot_s, max_shot_s
        shot_mode = str(s.get("shot_mode") or "").lower()
        if shot_mode == "burst" or s.get("montage_burst"):
            lo, hi = 0.4, 2.0
        elif shot_mode == "long_take" or s.get("long_take"):
            lo, hi = 2.0, 10.0
        elif s.get("beat_accent"):
            lo, hi = ACCENT_MIN_SHOT_S, ACCENT_MAX_SHOT_S
        if (lo is not None and dur < lo - 1e-6) or (hi is not None and dur > hi + 1e-6):
            errors.append(f"{sid}: duration {dur:.3f}s outside allowed [{lo}, {hi}] seconds")

        shot_size = str(s.get("shot_size") or "").upper()
        if shot_size:
            distinct_sizes.add(shot_size)
            if shot_size not in VALID_SHOT_SIZES:
                warnings.append(f"{sid}: unrecognized shot_size '{shot_size}'")

        scene_id = str(s.get("scene_id") or f"scene_{idx}")
        distinct_scenes.add(scene_id)
        prev = shots[idx - 1] if idx else None
        if (shot_size and isinstance(prev, dict) and scene_id == str(prev.get("scene_id") or "")
                and shot_size == str(prev.get("shot_size") or "").upper() and not s.get("scene_contrast")):
            warnings.append(f"{sid}: consecutive shot repeats scene_id and shot_size")

        if not str(s.get("subject_action") or "").strip():
            warnings.append(f"{sid}: missing 'subject_action'")

        # Video model & keyframe anchor
        vmodel = str(s.get("video_model") or "")
        if vmodel and vmodel not in ALL_VIDEO_MODELS:
            warnings.append(f"{sid}: unrecognized video_model '{vmodel}' (verify routing)")
        if vmodel in AI_VIDEO_MODELS and not str(s.get("keyframe_ref") or "").strip():
            errors.append(f"{sid}: AI video model '{vmodel}' requires 'keyframe_ref' anchored from consistency_anchor")

        # Face-swap intro safety check
        if is_swap_tpl and idx == 0 and s.get("no_stranger_face") is False:
            errors.append(f"{sid}: face-swap template opener must not include unrelated stranger faces (no_stranger_face)")

        if segment.get("mode") == "planned_unrendered" and vmodel in AI_VIDEO_MODELS | {"live_action"}:
            warnings.append(f"{sid}: missing source times, playback rate unverified")

    board = None
    if not errors:
        try:
            board = action_board.compile_board(shotlist, tg_report["segments"])
        except (ValueError, OverflowError) as exc:
            errors.append(str(exc))
    return {
        "ok": len(errors) == 0,
        "project_id": shotlist.get("project_id"),
        "shot_count": len(shots),
        "total_duration_s": tg_report["total_duration_s"],
        "distinct_shot_sizes": sorted(distinct_sizes),
        "distinct_scenes": sorted(distinct_scenes),
        "uses_ai_video_models": uses_ai_video,
        "timeline_guard": tg_report,
        **({"action_board": board} if board is not None else {}),
        "errors": errors,
        "warnings": warnings,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Shotlist and playback checks")
    tasks = ap.add_mutually_exclusive_group()
    tasks.add_argument("--init", metavar="OUT_JSON", help="Write a blank shotlist.json scaffold")
    ap.add_argument("--example", action="store_true", help="Use the example with --init")
    ap.add_argument("--project-id", default="demo_multishot_01", help="Project ID when using --init")
    tasks.add_argument("--validate", metavar="SHOTLIST_JSON", help="Validate an existing shotlist.json")
    tasks.add_argument("--action-brief", metavar="SHOTLIST_JSON",
                       help="Validate, then print planned action prompts and review frames as JSON")
    ap.add_argument("--strict", action="store_true", help="Exit 2 when validation fails")
    ap.add_argument("--min-shot", type=float, help="Opt into a minimum shot duration (s)")
    ap.add_argument("--max-shot", type=float, help="Opt into a maximum shot duration (s)")
    args = ap.parse_args()

    if args.init:
        out_p = pathlib.Path(args.init)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        tpl = build_shotlist_template(project_id=args.project_id) if args.example else {
            "schema_version": "1.0", "project_id": args.project_id, "aspect_ratio": "",
            "audio_plan": {"cut_to_picture": True}, "shots": [],
        }
        out_p.write_text(json.dumps(tpl, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote shotlist template -> {out_p}")
        return

    if args.validate or args.action_brief:
        try:
            data = json.loads(pathlib.Path(args.validate or args.action_brief).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            ap.error(str(exc))
        rep = validate_shotlist(data, min_shot_s=args.min_shot, max_shot_s=args.max_shot)
        if args.action_brief:
            if not rep["ok"]:
                ap.error("\n".join(rep["errors"]))
            if "action_board" not in rep:
                ap.error("no structured action shots in this plan")
            print(json.dumps({**rep["action_board"], "warnings": rep["warnings"]}, ensure_ascii=False, indent=2))
            return
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        if args.strict and not rep["ok"]:
            sys.exit(2)
        return

    ap.print_help()


if __name__ == "__main__":
    main()
