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
import subprocess
import sys
import tempfile
from typing import Any

import numpy as np
from PIL import Image, ImageDraw


import re


def _ffmpeg_bin() -> str:
    import shutil
    p = shutil.which("ffmpeg")
    if p:
        return p
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _ffprobe_duration(mp4: pathlib.Path) -> float:
    proc = subprocess.run([_ffmpeg_bin(), "-i", str(mp4)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not m:
        raise ValueError(f"Could not parse duration from ffmpeg output for {mp4}")
    h, mi, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return h * 3600 + mi * 60 + s


def _extract_frames(mp4: pathlib.Path, n_frames: int, tmp_dir: pathlib.Path) -> list[tuple[float, Image.Image]]:
    dur = _ffprobe_duration(mp4)
    if dur <= 0:
        raise ValueError(f"Invalid video duration: {dur}")
    margin = min(0.5, dur * 0.02)
    times = np.linspace(margin, max(margin, dur - margin), n_frames)
    frames: list[tuple[float, Image.Image]] = []
    ff = _ffmpeg_bin()
    for idx, t in enumerate(times):
        out_img = tmp_dir / f"f_{idx:02d}.jpg"
        cmd = [
            ff, "-y", "-v", "error",
            "-ss", f"{t:.3f}", "-i", str(mp4),
            "-frames:v", "1", "-q:v", "3",
            str(out_img),
        ]
        subprocess.run(cmd, check=True)
        if out_img.is_file():
            with Image.open(out_img) as im:
                frames.append((float(t), im.convert("RGB").copy()))
    return frames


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


def _build_contact_sheet(frames: list[tuple[float, Image.Image]], out_jpg: pathlib.Path, cols: int = 4) -> None:
    if not frames:
        return
    rows = math.ceil(len(frames) / cols)
    tw, th = 480, 270
    canvas = Image.new("RGB", (cols * tw, rows * th), (12, 14, 20))
    for idx, (t, im) in enumerate(frames):
        r, c = divmod(idx, cols)
        tile = im.resize((tw, th), Image.Resampling.LANCZOS)
        draw = ImageDraw.Draw(tile)
        draw.rectangle([0, 0, 128, 24], fill=(15, 18, 25))
        draw.text((8, 6), f"#{idx+1:02d} {t:05.1f}s", fill=(240, 245, 255))
        canvas.paste(tile, (c * tw, r * th))
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_jpg, quality=88)


def _load_cues(timeline_path: pathlib.Path | None) -> list[dict[str, Any]]:
    if not timeline_path or not timeline_path.is_file():
        return []
    data = json.loads(timeline_path.read_text(encoding="utf-8"))
    return data.get("cues", [])


def _cue_at(cues: list[dict[str, Any]], t: float) -> str:
    for c in cues:
        s = float(c.get("start", c.get("t0", 0)))
        e = float(c.get("end", c.get("t1", 0)))
        if s <= t <= e:
            return str(c.get("text", "")).strip()
    return ""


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

    with tempfile.TemporaryDirectory() as td:
        frames = _extract_frames(mp4, n_frames=n_frames, tmp_dir=pathlib.Path(td))
        _build_contact_sheet(frames, sheet_path)
        carousel = _detect_carousel_repeats(frames)
        cues = _load_cues(timeline)
        frame_notes = [
            {"index": i + 1, "time_s": round(t, 2), "subtitle": _cue_at(cues, t)}
            for i, (t, _) in enumerate(frames)
        ]

    payload = {
        "video": str(mp4),
        "sheet": str(sheet_path),
        "carousel_check": carousel,
        "frames": frame_notes,
    }
    report_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        f"# 视觉审片报告 · {mp4.name}",
        "",
        f"- 审片拼图：`{sheet_path.name}`（{n_frames} 帧）",
        f"- 非相邻帧重复率（Anti-Carousel）：**{carousel['carousel_repeat_ratio']*100:.1f}%**（重复对数：{carousel['repeat_pair_count']}）",
        f"- 轮播作弊判定：{'❌ 疑似机械轮播（请改为原生动态演进，禁止复用静态图刷多样性）' if carousel['is_carousel_suspect'] else '✅ 未检出明显机械轮播'}",
        "",
    ]
    if carousel["repeat_pairs"]:
        lines.append("## 检出的高度重复非相邻帧")
        for p in carousel["repeat_pairs"]:
            lines.append(f"- #{p['frame_a']+1:02d} ({p['time_a']}s) ↔ #{p['frame_b']+1:02d} ({p['time_b']}s) · 相似度 {p['similarity']}")
        lines.append("")
    lines.append("## 16 帧时间码与口播对照（供视觉审片打分与定向改代码）")
    for fn in frame_notes:
        lines.append(f"- **#{fn['index']:02d} ({fn['time_s']}s)**：{fn['subtitle'] or '（无字幕/气口）'}")
    report_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    ap = argparse.ArgumentParser(description="视觉审片与反机械轮播检测")
    ap.add_argument("mp4", type=pathlib.Path)
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    ap.add_argument("--timeline", type=pathlib.Path, default=None)
    ap.add_argument("--frames", type=int, default=16)
    args = ap.parse_args()
    res = run_visual_review(args.mp4, args.out_dir, args.timeline, args.frames)
    c = res["carousel_check"]
    print(f"[visual_review] repeat_ratio={c['carousel_repeat_ratio']} pairs={c['repeat_pair_count']} suspect={c['is_carousel_suspect']}")
    return 2 if c["is_carousel_suspect"] else 0


if __name__ == "__main__":
    sys.exit(main())
