"""Select a continuous sequence of reviewed action takes at the original speed.

Decoding verifies file identity, timing and coverage. All judgements of what
happened on screen come from reviewers. This never approves a final render.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from . import action_select_media as media
    from .action_board import PHASES, check_beat_frame, check_review, review_edges, selection_id
    from .shotlist_gate import validate_shotlist
    from .vibe_preview import digest, fingerprint, read
else:
    import action_select_media as media
    from action_board import PHASES, check_beat_frame, check_review, review_edges, selection_id
    from shotlist_gate import validate_shotlist
    from vibe_preview import digest, fingerprint, read


def _board(plan):
    report = validate_shotlist(plan)
    if not report["ok"]:
        raise ValueError("\n".join(report["errors"]))
    if "action_board" not in report:
        raise ValueError("no structured action shots")
    if not re.fullmatch(r"[1-9]\d*:[1-9]\d*", str(plan["aspect_ratio"])):
        raise ValueError("aspect_ratio must be width:height")
    shots = report["action_board"]["shots"]
    ids = [s["shot_id"] for s in report["timeline_guard"]["segments"]]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate shot_id")
    for shot in shots:
        if report["timeline_guard"]["segments"][shot["index"]].get("mode") in (
            "impact_freeze",
            "still_cutaway",
        ):
            raise ValueError("action selection expects moving shots")
    return shots


def draft(plan, takes, root):
    """Bind a blank review to actual files. Never copy planned poses as observations."""
    shots = {s["shot_id"]: s for s in _board(plan)}
    rows = []
    for sid, path in takes:
        if sid not in shots:
            raise ValueError(f"{sid}: not an action shot")
        path = Path(path).resolve()
        row = {
            "shot_id": sid,
            "file": os.path.relpath(path, root),
            "sha256": digest(path),
            "reviewer": "",
            "note": "",
            "readability": None,
            "beats": dict.fromkeys(PHASES),
        }
        for side, keys in shots[sid]["boundaries"].items():
            row[side] = {"frame": None, "state": dict.fromkeys(keys)}
        rows.append(row)
    return {"plan_sha256": fingerprint(plan), "takes": rows}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _inspect(plan, shot, row, root, sheet):
    if not _text(row.get("file")):
        raise ValueError("缺少原片")
    path = root / row["file"]
    if not path.is_file() or digest(path) != row.get("sha256"):
        raise ValueError("原片缺失或版本改变，请重新登记并复看")
    check_review(row)
    fps = float(plan["fps"])
    n = media.count_frames(path, fps, plan["aspect_ratio"])
    beats = row.get("beats")
    if not isinstance(beats, dict) or beats.keys() != PHASES.keys():
        raise ValueError("请逐项标记四个姿势")
    prev = -1
    targets = {}
    for target in shot["beats"]:
        phase = target["phase"]
        targets[phase] = target["local_frame"]
        f = beats[phase]
        try:
            check_beat_frame(f, phase, prev, n)
        except ValueError as exc:
            raise ValueError(
                f"{PHASES[phase]} F{f} 缺失、越界或顺序不符，请核对或补拍「{target['visible']}」"
            ) from exc
        prev = f
    start = beats["contact"] - targets["contact"]
    stop = start + shot["end_frame_exclusive"] - shot["start_frame"]
    if start < 0 or stop > n:
        raise ValueError(
            f"接触对齐后片头缺 {max(0, -start)} 帧，片尾缺 {max(0, stop - n)} 帧，请调整分镜或补足原片"
        )
    if beats["anticipation"] < start or beats["recovery"] >= stop:
        raise ValueError(
            f"截取 [{start}, {stop}) 会丢掉起势 F{beats['anticipation']} 或收势 F{beats['recovery']}，请重排剪点"
        )
    if sheet:
        try:
            media.source_strip(path, start, stop, beats, sheet, fps)
        except (ValueError, OSError) as exc:
            # An optional sheet failure must never silently change the chosen edit.
            raise RuntimeError(f"{sheet}: {exc}") from exc
    match = review_edges(row, shot["boundaries"], start, stop)
    drift = sum(abs(beats[k] - start - targets[k]) for k in PHASES)
    return {"review": row, "start": start, "stop": stop, "frames": n, "match": match, "drift": drift}


def _choose(groups, conflicts):
    """Best prefix per last take. A higher-rated isolated take cannot break a cut."""
    frontier = [(0, 0, [])]
    for group in groups:
        next_layer = []
        for take in group:
            paths = []
            for score, timing, path in frontier:
                if "entry" in take["match"]:
                    prev = path[-1]
                    old, new = prev["match"]["exit"], take["match"]["entry"]
                    diff = {k: [old[k], new[k]] for k in old if old[k] != new[k]}
                    if diff:
                        conflicts.append(
                            {
                                "left": [prev["review"]["file"], prev["stop"] - 1],
                                "right": [take["review"]["file"], take["start"]],
                                "mismatch": diff,
                                "repair": "复核两侧切点。保留前镜末帧作参考，换候选或重拍后镜起势",
                            }
                        )
                        continue
                paths.append(
                    (score + take["review"]["readability"], timing - take["drift"], path + [take])
                )
            if paths:
                next_layer.append(max(paths, key=lambda p: p[:2]))
        if not next_layer:
            return []
        frontier = next_layer
    return max(frontier, key=lambda p: p[:2])[2]


def select(plan, reviews, root, sheets=None, *, roll_windows=None):
    shots = _board(plan)
    if not isinstance(reviews, dict) or reviews.get("plan_sha256") != fingerprint(plan):
        raise ValueError("分镜版本不符，请按新计划核对动作和切点")
    rows = reviews.get("takes")
    if not isinstance(rows, list) or not rows:
        raise ValueError("takes must be a non-empty list")
    by_id = {s["shot_id"]: s for s in shots}
    groups = {k: [] for k in by_id}
    rejected, conflicts, seen = [], [], {}
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not _text(row.get("shot_id")) or row["shot_id"] not in groups:
            raise ValueError(f"takes[{i - 1}]: unknown action shot")
        sid = row["shot_id"]
        sheet = sheets / f"take_{i:03d}.jpg" if sheets else None
        try:
            candidate = _inspect(plan, by_id[sid], row, root, sheet)
        except (ValueError, OSError) as exc:
            rejected.append({"shot_id": sid, "file": row.get("file"), "reason": str(exc)})
            continue
        # Only the production ledger can attest that distinct members of a
        # single roll share one file. A repeated candidate is still an error.
        prior = seen.setdefault(row["sha256"], [])
        for old_id, old in prior:
            if sid == old_id or not roll_windows or not {sid, old_id} <= roll_windows.keys():
                raise ValueError("每条候选请用独立原片，重复文件需先按镜头拆开")
            if roll_windows[sid][0] != roll_windows[old_id][0]:
                raise ValueError("重复文件不属于同一次多镜拍摄")
            for key, take in ((sid, candidate), (old_id, old)):
                locked = roll_windows[key][1]
                if (locked["sha256"], locked["start"], locked["stop_exclusive"]) != (
                        row["sha256"], take["start"], take["stop"]):
                    raise ValueError(f"{key}: reviewed roll window differs from its accepted frames")
            left, right = (old, candidate) if by_id[old_id]["index"] < by_id[sid]["index"] else (candidate, old)
            if left["stop"] > right["start"]:
                raise ValueError("overlapping or reversed roll windows")
        prior.append((sid, candidate))
        groups[sid].append(candidate)

    path = _choose(groups.values(), conflicts)
    result = {
        "kind": "action_selection",
        "needs_visual_review": True,
        "complete": bool(path),
        "rejected": rejected,
        "conflicts": conflicts,
        "missing": [k for k, v in groups.items() if not v],
    }
    if not path:
        result["missing_prompts"] = {sid: by_id[sid]["prompt"] for sid in result["missing"]}
        return result, None
    bound = deepcopy(plan)
    fps = float(plan["fps"])
    for shot, take in zip(shots, path, strict=True):
        dst = bound["shots"][shot["index"]]
        row, start = take["review"], take["start"]
        dst.update(
            src_clip_id=row["sha256"],
            src_clip=row["file"],
            src_t0=start / fps,
            src_t1=take["stop"] / fps,
            src_clip_duration_s=take["frames"] / fps,
            take_review=deepcopy(row),
        )
        for k, beat in dst["action"]["beats"].items():
            beat["frame"] = row["beats"][k] - start
    bound["action_selection_sha256"] = selection_id(bound)
    measured = _board(bound)
    selected = _ranges(bound, measured)
    _verify_sources(selected, root, "selection")
    result.update(
        selected=selected,
        review_frames=sorted({beat["output_frame"] for shot in measured for beat in shot["beats"]}),
    )
    return result, bound


def _ranges(bound, shots):
    """Read back the actual declared source intervals, also used by timeline_guard."""
    fps = float(bound["fps"])
    ranges = []
    for shot in shots:
        row = bound["shots"][shot["index"]]
        if "take_review" not in row:
            raise ValueError(f"{shot['shot_id']}: select a reviewed take before rehearsal")
        ranges.append(
            {
                "shot_id": shot["shot_id"],
                "file": row["src_clip"],
                "sha256": row["src_clip_id"],
                "start": round(row["src_t0"] * fps),
                "stop_exclusive": round(row["src_t1"] * fps),
                "readability": row["take_review"]["readability"],
            }
        )
    return ranges


def _verify_sources(selected, root, stage):
    for take in selected:
        path = root / take["file"]
        if not path.is_file() or digest(path) != take["sha256"]:
            raise ValueError(f"{take['file']} changed during {stage}")


def _write(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def rehearse(bound, root, out):
    """Keep cutaways as gaps. Map every selected range back to the plan clock."""
    shots = _board(bound)
    fps = float(bound["fps"])
    selected = _ranges(bound, shots)
    _verify_sources(selected, root, "rehearsal")
    groups = []
    prev = -2
    for shot, take in zip(shots, selected, strict=True):
        if shot["index"] != prev + 1:
            groups.append([])
        groups[-1].append(take)
        prev = shot["index"]
    out.mkdir(parents=True)
    runs = []
    with TemporaryDirectory(dir=out) as stage:
        cursor = 0
        for i, group in enumerate(groups, 1):
            target = Path(stage) / f"action_{i:03d}.mp4"
            frames = media.encode_run(group, root, target, fps, bound["aspect_ratio"])
            start = shots[cursor]["start_frame"]
            marks = {}
            for _ in group:
                shot = shots[cursor]
                marks[shot["shot_id"]] = {b["phase"]: b["output_frame"] - start for b in shot["beats"]}
                cursor += 1
            if frames != shots[cursor - 1]["end_frame_exclusive"] - start:
                raise ValueError("rehearsal and planned frame counts differ")
            runs.append(
                {
                    "file": target.name,
                    "frames": frames,
                    "output_start": start,
                    "shots": group,
                    "local_beats": marks,
                }
            )
        # A source in an earlier run can change while a later run renders.
        _verify_sources(selected, root, "rehearsal")
        for run in runs:
            (Path(stage) / run["file"]).replace(out / run["file"])
    skipped = len(bound["shots"]) - len(shots)
    manifest = {"fps": fps, "silent": True, "runs": runs, "non_action_shots_omitted": skipped}
    if skipped:
        manifest["notice"] = "非动作镜头没有选片记录，已跳过并在此处分段。不能据此验收全片"
    _write(out / "rehearsal.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    task = parser.add_mutually_exclusive_group(required=True)
    task.add_argument("--draft", type=Path, help="create a blank review file")
    task.add_argument("--reviews", type=Path, help="verify reviewed takes and suggest an edit")
    parser.add_argument("--take", nargs=2, action="append", metavar=("SHOT", "FILE"))
    parser.add_argument("--out", type=Path, help="write a new bound shotlist alongside reviews")
    parser.add_argument("--sheets", type=Path, help="new directory for six-frame source strips")
    parser.add_argument("--rehearsal", type=Path, help="new directory for silent action runs")
    args = parser.parse_args()
    try:
        plan = read(args.plan)
        if args.draft:
            if not args.take or args.out or args.sheets or args.rehearsal:
                parser.error("--draft needs --take and cannot write assembly outputs")
            _write(args.draft, draft(plan, args.take, args.draft.parent))
            return 0
        root = args.reviews.resolve().parent
        if args.take or (args.out and args.out.resolve().parent != root):
            parser.error("use --take only with --draft, keep --out next to --reviews")
        for target in (args.out, args.sheets, args.rehearsal):
            if target and target.exists():
                parser.error(f"{target} already exists")
        if args.sheets:
            args.sheets.mkdir(parents=True)
        report, bound = select(plan, read(args.reviews), root, args.sheets)
        if bound and args.rehearsal:
            report["rehearsal"] = rehearse(bound, root, args.rehearsal)
        if bound and args.out:
            _write(args.out, bound)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if bound else 2
    except (ValueError, OSError, OverflowError, ImportError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
