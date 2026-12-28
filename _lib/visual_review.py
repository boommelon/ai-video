#!/usr/bin/env python3
"""
visual_review.py — 视觉审片与反机械轮播（Anti-Carousel）检测器

职责（补齐 GAN 闭环中缺失的“视觉审片”层）：
1. 从成片等距抽取 N 帧（默认 16 帧），拼成带时间码的审片大图（qa_16frames.jpg）；
2. 计算非相邻帧（间隔 >= 2 帧）的视觉相似度（缩略灰度相关性 + RGB 直方图相关性），
   专门抓出“为刷 audit_v3 多样性而反复轮播同一张静态卡片/背景”的作弊行为；
3. 结合 timeline.json 字幕，生成结构化审片报告（JSON + Markdown），
   供视觉模型或人工直接按时间码给出原生 Remotion 代码修改意见。
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import subprocess
import sys
import tempfile
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageOps


if __package__:
    from .media_tools import find_ffmpeg as _ffmpeg_bin, stage_outputs
    from .vibe_preview import digest
else:
    from media_tools import find_ffmpeg as _ffmpeg_bin, stage_outputs
    from vibe_preview import digest


def _extract_frames(mp4: pathlib.Path, n_frames: int, tmp_dir: pathlib.Path) -> list[tuple[float, Image.Image]]:
    # The container duration can extend past the last picture (e.g. audio
    # trailing the video). Select actual frame ordinals and label decoded PTS.
    log = subprocess.check_output([
        _ffmpeg_bin(), "-nostdin", "-v", "error", "-xerror", "-threads", "1",
        "-i", str(mp4), "-map", "0:v:0", "-fps_mode", "passthrough",
        "-threads", "1", "-f", "null", "-progress", "pipe:1", "-",
    ])
    counts = re.findall(rb"^frame=(\d+)", log, re.M)
    if not counts or int(counts[-1]) < n_frames:
        raise ValueError(f"not enough decoded frames for {n_frames} samples")
    total = int(counts[-1])
    targets = [round(i*(total-1)/max(1, n_frames-1)) for i in range(n_frames)]
    images, stamps = _extract_samples(mp4, tmp_dir/"frames", targets)
    return [(stamp/1e6, _tile(path)) for stamp, path in zip(stamps, images, strict=True)]


def _frame_signature(im: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    # 剥离底部 18% 字幕区，聚焦主舞台内容
    w, h = im.size
    stage = im.crop((0, 0, w, int(h * 0.82)))
    gray_small = np.asarray(stage.convert("L").resize((64, 36), Image.Resampling.BILINEAR), dtype=np.float32)
    gray_small = (gray_small - gray_small.mean()) / (gray_small.std() + 1e-6)
    rgb = np.asarray(stage.resize((128, 72), Image.Resampling.BILINEAR), dtype=np.uint8)
    hist_parts = [np.histogram(rgb[:, :, ch], bins=16, range=(0, 256))[0].astype(np.float32) for ch in range(3)]
    hist = np.concatenate(hist_parts)
    hist = hist / (np.linalg.norm(hist) + 1e-6)
    return gray_small, hist


def _detect_carousel_repeats(
    frames: list[tuple[float, Image.Image]],
    sim_threshold: float = 0.86,
    min_gap: int = 2,
) -> dict[str, Any]:
    sigs = [_frame_signature(im) for _, im in frames]
    n = len(sigs)
    repeat_pairs: list[dict[str, Any]] = []
    involved = set()
    for i in range(n):
        for j in range(i + min_gap, n):
            g1, h1 = sigs[i]
            g2, h2 = sigs[j]
            struct_sim = float(np.mean(g1 * g2))
            color_sim = float(np.dot(h1, h2))
            combined = 0.65 * struct_sim + 0.35 * color_sim
            if combined >= sim_threshold:
                repeat_pairs.append({
                    "frame_a": i,
                    "time_a": round(frames[i][0], 2),
                    "frame_b": j,
                    "time_b": round(frames[j][0], 2),
                    "similarity": round(combined, 3),
                })
                involved.add(i)
                involved.add(j)

    repeat_ratio = len(involved) / max(1, n)
    return {
        "n_frames": n,
        "sim_threshold": sim_threshold,
        "repeat_pair_count": len(repeat_pairs),
        "involved_frame_count": len(involved),
        "carousel_repeat_ratio": round(repeat_ratio, 3),
        "is_carousel_suspect": repeat_ratio >= 0.25 or len(repeat_pairs) >= 3,
        "repeat_pairs": repeat_pairs[:12],
    }


def _build_contact_sheet(frames: list[tuple[float, Image.Image]], out_jpg: pathlib.Path, cols: int = 4,
                         *, labels: list[str] | None = None) -> None:
    if not frames:
        raise ValueError("no frames for review sheet")
    rows = math.ceil(len(frames) / cols)
    w, h = frames[0][1].size
    tw, th = (270, 480) if h > w else (480, 270)
    # Keep labels outside the image. A staff or hand may be right at the edge.
    canvas = Image.new("RGB", (cols * tw, rows * (th+24)), (12, 14, 20))
    draw = ImageDraw.Draw(canvas)
    for idx, (t, im) in enumerate(frames):
        r, c = divmod(idx, cols)
        tile = ImageOps.contain(im, (tw, th), Image.Resampling.LANCZOS)
        x, y = c * tw, r * (th + 24)
        canvas.paste(tile, (x + (tw-tile.width)//2, y + (th-tile.height)//2))
        label = labels[idx] if labels else f"#{idx+1:02d} {t:05.1f}s"
        draw.text((x+8, y+th+5), label, fill=(240, 245, 255))
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_jpg, quality=88)


def _extract_samples(mp4, folder, targets):
    # Check original presentation times after ordinal selection, never resample.
    folder.mkdir()
    expr = "+".join(f"eq(n,{frame})" for frame in targets)
    graph = f"select='{expr}',settb=AVTB,showinfo,scale=640:640:force_original_aspect_ratio=decrease:flags=area"
    result = subprocess.run([
        _ffmpeg_bin(), "-nostdin", "-hide_banner", "-nostats", "-xerror", "-copyts",
        "-threads", "1", "-i", str(mp4), "-map", "0:v:0", "-vf", graph, "-fps_mode", "passthrough",
        "-threads", "1", "-frames:v", str(len(targets)), str(folder/"%06d.png"),
    ], capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr[-1200:].decode(errors="replace"))
    stamps = re.findall(rb"showinfo[^\n]+?\bn:\s*\d+\s+pts:\s*(-?\d+)", result.stderr)
    paths = sorted(folder.glob("*.png"))
    if len(paths) != len(targets) or len(stamps) != len(targets):
        raise ValueError(f"missing planned frames: got {len(paths)} of {len(targets)}")
    return paths, [int(stamp) for stamp in stamps]


def _extract_action(mp4, folder, targets, fps):
    paths, stamps = _extract_samples(mp4, folder, targets)
    for frame, stamp in zip(targets, stamps, strict=True):
        if abs(int(stamp) / 1e6 - frame / fps) > 0.0001:
            raise ValueError(f"F{frame}: presentation time disagrees with shotlist fps or start")
    return dict(zip(targets, paths, strict=True))


def _windows(board, context):
    if type(context) is not int or not 0 <= context <= 12:
        raise ValueError("context must be an integer in [0,12]")
    if not context:
        return
    previous = None
    for shot in board["shots"]:
        start, stop = shot["start_frame"], shot["end_frame_exclusive"]
        if previous and previous["end_frame_exclusive"] == start:
            yield "cut", start, list(range(max(previous["start_frame"], start-context), min(stop, start+context)))
        hit = next(b["output_frame"] for b in shot["beats"] if b["phase"] == "contact")
        yield "contact", hit, list(range(max(start, hit-context), min(stop, hit+context+1)))
        previous = shot


def _tile(path):
    with Image.open(path) as image:
        return image.convert("RGB")


def _detail(frame, master, preview):
    """Locate the worst 1/20-short-side patch. The number ranks crops, never approves them."""
    a, b = _tile(master), _tile(preview)
    if a.size != b.size:
        raise ValueError(f"F{frame}: master and preview aspect ratios differ")
    side = max(1, min(a.size) // 20)
    diff = np.asarray(a, dtype=np.float64) - np.asarray(b, dtype=np.float64)
    square = np.mean(diff * diff, axis=2)
    # Integral image gives all overlapping square errors, including border pixels.
    sums = np.pad(square, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    boxes = sums[side:, side:] - sums[:-side, side:] - sums[side:, :-side] + sums[:-side, :-side]
    y, x = map(int, np.unravel_index(boxes.argmax(), boxes.shape))
    return dict(frame=frame, size=list(a.size), box=[x, y, x+side, y+side],
                patch_rmse=round(math.sqrt(boxes[y, x])/side, 3),
                global_rmse=round(math.sqrt(square.mean()), 3))


def _detail_sheet(rows, master, preview, path):
    canvas = Image.new("RGB", (3*248, len(rows)*242), (16, 18, 25))
    draw = ImageDraw.Draw(canvas)
    for index, row in enumerate(rows):
        f = row["frame"]
        a, b = _tile(master[f]), _tile(preview[f])
        x, y, x1, y1 = row["box"]
        side = (x1-x)*6
        x = max(0, min(a.width-side, (x+x1-side)//2))
        y = max(0, min(a.height-side, (y+y1-side)//2))
        rect = (x, y, x+side, y+side)
        thumb = a.copy()
        ImageDraw.Draw(thumb).rectangle(rect, outline="#ff9432", width=4)
        for col, (image, label) in enumerate(((thumb, f"F{f}"), (a.crop(rect), "Master"),
                                               (b.crop(rect), f"Preview  RMSE {row['patch_rmse']:.2f}"))):
            tile = ImageOps.contain(image, (236, 208), Image.Resampling.LANCZOS)
            left, top = col*248, index*242
            canvas.paste(tile, (left+(248-tile.width)//2, top+4))
            draw.text((left+18, top+218), label, fill="#eeeef9")
    canvas.save(path)


def run_action_review(mp4: pathlib.Path, out_dir: pathlib.Path, shotlist: pathlib.Path,
                      *, context=0, preview=None) -> dict:
    """Compare the planned poses and optionally the motion across cuts and contact."""
    if __package__:
        from .shotlist_gate import validate_shotlist
        from .media_tools import publish_files
    else:
        from shotlist_gate import validate_shotlist
        from media_tools import publish_files

    files = [mp4, shotlist] + ([preview] if preview else [])
    identities = [digest(path) for path in files]
    data = json.loads(shotlist.read_text(encoding="utf-8-sig"))
    plan = validate_shotlist(data)
    if not plan["ok"]:
        raise ValueError("\n".join(plan["errors"]))
    board = plan.get("action_board")
    if not board:
        raise ValueError("no structured action shots in this plan")
    windows = list(_windows(board, context))
    targets = sorted(set(board["review_frames"]).union(*(frames for _, _, frames in windows)))
    fps = board["fps"]
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out_dir) as tmp:
        folder = pathlib.Path(tmp)
        master = _extract_action(mp4, folder/"master", targets, fps)
        rows, seams = [], []
        report = dict(video=str(mp4), fps=fps, sampled_frames=targets, shots=rows, windows=seams,
                      video_sha256=identities[0], shotlist_sha256=identities[1], needs_visual_review=True)
        if preview:
            other = _extract_action(preview, folder/"preview", targets, fps)
            differences = [_detail(f, master[f], other[f]) for f in targets]
            differences.sort(key=lambda row: -row["patch_rmse"])
            _detail_sheet(differences[:4], master, other, folder/"details.png")
            report["comparison"] = dict(preview=str(preview), sha256=identities[2],
                                        sheet="details.png", differences=differences)

        for index, shot in enumerate(board["shots"], 1):
            images, labels = [], []
            for beat in shot["beats"]:
                frame = beat["output_frame"]
                images.append((frame/fps, _tile(master[frame])))
                labels.append(f"F{frame}   {beat['phase']}   {frame/fps:.3f}s")
            name = f"action_{index:03d}.jpg"
            _build_contact_sheet(images, folder/name, labels=labels)
            rows.append(dict(sheet=name, shot_id=shot["shot_id"], planned_beats=shot["beats"]))
        for kind, center, frames in windows:
            marks, labels = [], []
            for f in frames:
                shot = next(s for s in board["shots"] if s["start_frame"] <= f < s["end_frame_exclusive"])
                source = data["shots"][shot["index"]]
                mark = dict(frame=f, shot_id=shot["shot_id"])
                label = f"F{f}   {kind if f == center else ''}"
                if "take_review" in source:
                    mark["source_frame"] = round(source["src_t0"]*fps) + f - shot["start_frame"]
                    label += f"   src F{mark['source_frame']}"
                marks.append(mark)
                labels.append(label)
            name = f"{kind}_{center:05d}.jpg"
            _build_contact_sheet([(f/fps, _tile(master[f])) for f in frames], folder/name,
                                 cols=min(7, len(frames)), labels=labels)
            seams.append(dict(kind=kind, center=center, samples=marks, sheet=name))
        if identities != [digest(path) for path in files]:
            raise ValueError("review inputs changed while extracting frames")
        staged = {out_dir / sheet.name: sheet for sheet in folder.iterdir() if sheet.is_file()}
        receipt = folder/"action_review.json"
        receipt.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        staged[out_dir/receipt.name] = receipt
        if {path.resolve() for path in files}.intersection(path.resolve() for path in staged):
            raise ValueError("review outputs overlap inputs")
        publish_files(staged, replace=True)
    return report


def _load_cues(timeline_path: pathlib.Path | None) -> list[dict[str, Any]]:
    if timeline_path is None:
        return []
    if __package__:
        from .edit_map import normalize_timeline
    else:
        from edit_map import normalize_timeline
    data = normalize_timeline(json.loads(timeline_path.read_text(encoding="utf-8-sig")))
    tracks = [data[k] for k in ("cues", "subtitles", "dialogue") if data.get(k)]
    if len(tracks) > 1:
        raise ValueError("ambiguous subtitle tracks")
    return tracks[0] if tracks else []


def _cue_at(cues: list[dict[str, Any]], t: float) -> str:
    lines = []
    for c in cues:
        start = float(c.get("start", c.get("t0", c.get("start_s", 0))))
        end = float(c.get("end", c.get("t1", c.get("end_s", 0))))
        if start <= t < end:
            lines.append(str(c.get("text", "")).strip())
    return " / ".join(lines)


def run_visual_review(
    mp4: pathlib.Path,
    out_dir: pathlib.Path,
    timeline: pathlib.Path | None = None,
    n_frames: int = 16,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    sheet_path = out_dir / "qa_16frames.jpg"
    report_json = out_dir / "visual_review.json"
    report_md = out_dir / "visual_review.md"

    if type(n_frames) is not int or n_frames <= 0:
        raise ValueError("expected a positive frame count")
    inputs = [mp4] + ([timeline] if timeline else [])
    outputs = [sheet_path, report_md, report_json]
    if {p.resolve() for p in inputs}.intersection(p.resolve() for p in outputs):
        raise ValueError("review outputs overlap inputs")
    before = [digest(p) for p in inputs]
    with stage_outputs(outputs, replace=True) as staged:
        frames = _extract_frames(mp4, n_frames, staged[sheet_path].parent)
        if len(frames) != n_frames:
            raise ValueError(f"missing review frames: got {len(frames)} of {n_frames}")
        _build_contact_sheet(frames, staged[sheet_path])
        cues = _load_cues(timeline)
        payload = {
            "video": str(mp4), "video_sha256": before[0],
            "timeline_sha256": before[1] if timeline else None,
            "sheet": str(sheet_path), "sheet_sha256": digest(staged[sheet_path]),
            "carousel_check": _detect_carousel_repeats(frames),
            "frames": [
                {"index": i + 1, "time_s": round(t, 6), "subtitle": _cue_at(cues, t)}
                for i, (t, _) in enumerate(frames)
            ],
        }
        staged[report_md].write_text(_review_text(payload), encoding="utf-8")
        staged[report_json].write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        if before != [digest(p) for p in inputs]:
            raise ValueError("review inputs changed during extraction")
    return payload


def _review_text(payload):
    mp4, sheet_path = pathlib.Path(payload["video"]), pathlib.Path(payload["sheet"])
    carousel, frame_notes = payload["carousel_check"], payload["frames"]
    lines = [
        f"# 视觉审片报告 · {mp4.name}",
        "",
        f"- 审片拼图 `{sheet_path.name}`（{len(frame_notes)} 帧）",
        f"- 非相邻帧重复率（Anti-Carousel）：**{carousel['carousel_repeat_ratio']*100:.1f}%**（重复对数：{carousel['repeat_pair_count']}）",
        f"- 轮播作弊判定：{'❌ 疑似机械轮播（请改为原生动态演进，禁止复用静态图刷多样性）' if carousel['is_carousel_suspect'] else '✅ 未检出明显机械轮播'}",
        "",
    ]
    if carousel["repeat_pairs"]:
        lines.append("## 检出的高度重复非相邻帧")
        for p in carousel["repeat_pairs"]:
            lines.append(f"- #{p['frame_a']+1:02d} ({p['time_a']}s) ↔ #{p['frame_b']+1:02d} ({p['time_b']}s) · 相似度 {p['similarity']}")
        lines.append("")
    lines.append(f"## {len(frame_notes)} 帧时间码与口播对照（供视觉审片打分与定向改代码）")
    for fn in frame_notes:
        lines.append(f"- **#{fn['index']:02d} ({fn['time_s']}s)**：{fn['subtitle'] or '（无字幕/气口）'}")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="视觉审片与反机械轮播检测")
    ap.add_argument("mp4", type=pathlib.Path)
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    ap.add_argument("--timeline", type=pathlib.Path, default=None)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--frames", type=int, default=16)
    mode.add_argument("--shotlist", type=pathlib.Path, help="按动作分镜抽取四姿势对照，替代等距轮播检查")
    ap.add_argument("--context", type=int, default=0, help="动作镜接触和切点两侧各看几帧，0–12")
    ap.add_argument("--preview", type=pathlib.Path, help="同步比较压缩预览局部差异")
    args = ap.parse_args()
    if (args.context or args.preview) and not args.shotlist:
        ap.error("--context and --preview require --shotlist")
    if args.shotlist:
        try:
            report = run_action_review(args.mp4, args.out_dir, args.shotlist, context=args.context, preview=args.preview)
        except (ValueError, OSError, RuntimeError) as exc:
            ap.error(str(exc))
        print(f"{len(report['shots'])} action sheets extracted. Visual review required.")
        return 0
    try:
        res = run_visual_review(args.mp4, args.out_dir, args.timeline, args.frames)
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        ap.error(f"Review failed. No new sheet or report published. {exc}")
    c = res["carousel_check"]
    print(f"[visual_review] repeat_ratio={c['carousel_repeat_ratio']} pairs={c['repeat_pair_count']} suspect={c['is_carousel_suspect']}")
    return 2 if c["is_carousel_suspect"] else 0


if __name__ == "__main__":
    sys.exit(main())
