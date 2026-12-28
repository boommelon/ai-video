#!/usr/bin/env python3
"""Anti-PPT Visual ECG Diagnostic Engine (_lib/visual_ecg.py · V5.2).

Diagnoses whether a video has a healthy, living visual heartbeat versus:
  1. FLATLINE PPT: long frozen stretches (> 3.5s) where the main stage is dead still.
  2. FAKE-MOTION PPT: dead static background with tiny corner badge/text flickering
     (high micro_flicker relative to macro stage shifts).
  3. MONOTONE SCREENSAVER: continuous ambient motion with low 2-second visual novelty
     (e.g., spinning abstract particles without new narrative subjects/scenes).

Computes a synchronized 4-Lead Visual ECG at 4 fps (lightweight, ~2s per minute on cloud CPU):
  - Lead I  : Macro Stage Motion (4x4 grid active ratio excluding bottom 22% subtitle band)
  - Lead II : Fake-Motion Micro-Flicker detector (1-2 tiny cells twitching on static stage)
  - Lead III: 2-Second Visual Novelty Pulse (structural + color refresh vs t - 2.0s)
  - Lead IV : Audio RMS dB Envelope overlay (checks beat coupling & pause stability)

Usage:
  python _lib/visual_ecg.py <video.mp4> --out-dir ./ecg
  python _lib/visual_ecg.py --compare a.mp4 b.mp4 c.mp4 --out-dir ./ecg_compare
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pathlib
import shutil
import subprocess
import sys
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def find_ffmpeg() -> str:
    ff = (
        os.environ.get("FFMPEG")
        or next(
            (p for p in (os.path.expanduser("~/bin/ffmpeg"), "/home/runner/bin/ffmpeg", shutil.which("ffmpeg")) if p and os.path.isfile(p)),
            "ffmpeg",
        )
    )
    return ff


FF = find_ffmpeg()
FONT_ZH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"


def _load_font(size: int) -> ImageFont.ImageFont:
    if os.path.isfile(FONT_ZH):
        try:
            return ImageFont.truetype(FONT_ZH, size)
        except Exception:
            pass
    return ImageFont.load_default()


def probe_video(path: str | pathlib.Path) -> dict[str, Any]:
    """Probe resolution, duration, and audio presence using ffmpeg stderr (no ffprobe required)."""
    import re
    p = subprocess.run(
        [FF, "-hide_banner", "-i", str(path)],
        capture_output=True, text=True, errors="replace",
    )
    st = p.stderr
    w, h = 1920, 1080
    m_res = re.search(r"Video:.*?,\s*(\d{2,5})x(\d{2,5})(?:\s|,|\[)", st)
    if m_res:
        w, h = int(m_res.group(1)), int(m_res.group(2))
    dur = 0.0
    m_dur = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", st)
    if m_dur:
        dur = int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))
    has_audio = bool(re.search(r"Stream #\d+:\d+.*Audio:", st))
    return {"width": w, "height": h, "duration_s": dur, "has_audio": has_audio}


def extract_visual_ecg(
    video_path: str | pathlib.Path,
    *,
    fps: float = 4.0,
    max_sec: float = 180.0,
    flatline_min_s: float = 3.5,
) -> dict[str, Any]:
    """Extract 4-lead Visual ECG time series, flatline/PPT diagnostics, and health score."""
    vp = pathlib.Path(video_path)
    meta = probe_video(vp)
    vw, vh, dur = meta["width"], meta["height"], meta["duration_s"]
    if vw >= vh:
        tw = 160
        th = max(16, int(round(tw * vh / max(vw, 1) / 2)) * 2)
    else:
        th = 160
        tw = max(16, int(round(th * vw / max(vh, 1) / 2)) * 2)

    raw_v = subprocess.run(
        [
            FF, "-loglevel", "error", "-t", str(max_sec), "-i", str(vp),
            "-vf", f"fps={fps},scale={tw}:{th}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ],
        capture_output=True, check=True,
    ).stdout
    n = len(raw_v) // (tw * th * 3)
    if n < 4:
        raise RuntimeError(f"Video too short or unreadable ({n} frames decoded): {vp}")

    frames = np.frombuffer(raw_v[: n * tw * th * 3], np.uint8).reshape(n, th, tw, 3).astype(np.float32) / 255.0
    # Strip bottom 22% subtitle band so scrolling captions never mask a frozen stage
    stage_h = max(8, int(round(th * 0.78)))
    stage = frames[:, :stage_h, :, :]

    # 4x4 grid diffs between consecutive frames
    diffs = np.abs(stage[1:] - stage[:-1]).mean(axis=-1)  # (n-1, stage_h, tw)
    gh, gw = max(1, stage_h // 4), max(1, tw // 4)
    n_steps = diffs.shape[0]
    times = (np.arange(n_steps) + 1.0) / fps

    macro_motion = np.zeros(n_steps, dtype=np.float64)
    active_grid_ratio = np.zeros(n_steps, dtype=np.float64)
    micro_flicker_flag = np.zeros(n_steps, dtype=np.float64)
    hard_cut_flag = np.zeros(n_steps, dtype=np.float64)

    for ti in range(n_steps):
        d = diffs[ti]
        macro_motion[ti] = float(d.mean())
        active = 0
        for r in range(4):
            for c in range(4):
                cell = d[r * gh : (r + 1) * gh, c * gw : (c + 1) * gw]
                if float(cell.mean()) > 0.026:
                    active += 1
        agr = active / 16.0
        active_grid_ratio[ti] = agr
        # Micro-flicker: only 1-2 tiny cells moving while global diff stays tiny (classic PPT corner badge/tick)
        if 0 < active <= 2 and macro_motion[ti] < 0.020:
            micro_flicker_flag[ti] = 1.0
        if macro_motion[ti] > 0.11 and agr >= 0.625:
            hard_cut_flag[ti] = 1.0

    # Lead III: 2.0-second visual novelty pulse (measures real new visual content vs local t-2s)
    lag = max(1, int(round(2.0 * fps)))
    novelty_2s = np.zeros(n_steps, dtype=np.float64)
    for ti in range(n_steps):
        ref_i = max(0, ti + 1 - lag)
        cur_f = stage[ti + 1]
        ref_f = stage[ref_i]
        # Combine spatial structural delta + downsampled spatial-color layout delta
        spatial_delta = float(np.abs(cur_f - ref_f).mean())
        c_mean_delta = float(np.abs(cur_f.mean(axis=(0, 1)) - ref_f.mean(axis=(0, 1))).mean())
        novelty_2s[ti] = min(1.0, spatial_delta * 2.8 + c_mean_delta * 1.5)

    # Also measure macro visual variety across whole video (catches monotone abstract screensavers)
    sample_idx = np.linspace(0, n - 1, min(n, 24), dtype=int)
    samp = stage[sample_idx]
    # Pairwise color-layout variance & structural diversity across sampled frames
    coarse = samp.reshape(len(sample_idx), 4, stage_h // 4 if stage_h >= 4 else 1, 4, tw // 4 if tw >= 4 else 1, 3) if (stage_h % 4 == 0 and tw % 4 == 0) else None
    if coarse is not None:
        sig = coarse.mean(axis=(2, 4)).reshape(len(sample_idx), -1)
    else:
        sig = samp[:, :: max(1, stage_h // 4), :: max(1, tw // 4), :].reshape(len(sample_idx), -1)
    scene_diversity = float(np.std(sig, axis=0).mean())

    # Lead IV: Audio RMS dB at matching fps
    audio_rms_db = np.full(n_steps, -60.0, dtype=np.float64)
    if meta["has_audio"]:
        sr = 16000
        raw_a = subprocess.run(
            [FF, "-loglevel", "error", "-t", str(max_sec), "-i", str(vp), "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
            capture_output=True,
        ).stdout
        if len(raw_a) >= 2:
            aud = np.frombuffer(raw_a, np.int16).astype(np.float64) / 32768.0
            win = max(1, int(round(sr / fps)))
            for ti in range(n_steps):
                a0 = ti * win
                a1 = min(len(aud), a0 + win)
                if a1 > a0:
                    r = float(np.sqrt(np.mean(aud[a0:a1] ** 2) + 1e-12))
                    audio_rms_db[ti] = max(-60.0, 20.0 * math.log10(max(r, 1e-6)))

    # Detect Flatline (PPT cardiac arrest) spans: active_grid_ratio < 0.125 and macro_motion < 0.012
    is_flat = (active_grid_ratio < 0.125) & (macro_motion < 0.012)
    flatline_spans: list[dict[str, float]] = []
    i = 0
    while i < n_steps:
        if is_flat[i]:
            j = i + 1
            while j < n_steps and is_flat[j]:
                j += 1
            d_s = (j - i) / fps
            if d_s >= flatline_min_s:
                flatline_spans.append({
                    "t0": round(i / fps, 2),
                    "t1": round(j / fps, 2),
                    "duration_s": round(d_s, 2),
                })
            i = j
        else:
            i += 1

    # Detect Fake-Motion PPT spans: consecutive micro_flicker >= 2.0s
    fake_flicker_spans: list[dict[str, float]] = []
    i = 0
    while i < n_steps:
        if micro_flicker_flag[i] > 0.5:
            j = i + 1
            while j < n_steps and micro_flicker_flag[j] > 0.5:
                j += 1
            d_s = (j - i) / fps
            if d_s >= 1.5:
                fake_flicker_spans.append({
                    "t0": round(i / fps, 2),
                    "t1": round(j / fps, 2),
                    "duration_s": round(d_s, 2),
                })
            i = j
        else:
            i += 1

    # Audio-Visual coupling & pause-shift check
    aud_diff = np.diff(audio_rms_db, prepend=audio_rms_db[0])
    aud_peaks = np.where(aud_diff > 6.0)[0]
    if len(aud_peaks) > 0:
        hits = 0
        for pk in aud_peaks:
            w0, w1 = max(0, pk - 1), min(n_steps, pk + 3)
            if float(macro_motion[w0:w1].max()) > 0.025 or float(active_grid_ratio[w0:w1].max()) >= 0.25:
                hits += 1
        av_beat_coupling = hits / len(aud_peaks)
    else:
        av_beat_coupling = 0.5

    # Summary metrics
    actual_dur = n_steps / fps
    flat_ratio = float(is_flat.mean())
    max_flat_s = max([sp["duration_s"] for sp in flatline_spans], default=0.0)
    micro_ratio = float(micro_flicker_flag.mean())
    macro_shift_steps = float(((active_grid_ratio >= 0.25) & (macro_motion >= 0.020)).sum())
    micro_steps = float(micro_flicker_flag.sum())
    micro_to_macro = micro_steps / max(macro_shift_steps, 1.0)
    hard_cuts_pm = float(hard_cut_flag.sum()) / max(actual_dur / 60.0, 1e-4)
    visual_beats_pm = float(((active_grid_ratio >= 0.1875) & (macro_motion >= 0.016)).sum()) / max(actual_dur / 60.0, 1e-4)
    novelty_mean = float(novelty_2s.mean())
    novelty_p90 = float(np.percentile(novelty_2s, 90))
    # Visual Heartbeat BPM equivalent (distinct visual pulses per minute)
    pulse_peaks = 0
    last_p = -10
    for ti in range(1, n_steps - 1):
        if macro_motion[ti] > max(0.022, float(np.median(macro_motion)) * 1.4) and macro_motion[ti] >= macro_motion[ti - 1] and macro_motion[ti] >= macro_motion[ti + 1]:
            if ti - last_p >= int(round(0.5 * fps)):
                pulse_peaks += 1
                last_p = ti
    visual_bpm = pulse_peaks / max(actual_dur / 60.0, 1e-4)

    # Composite Visual ECG Health Score (0-100)
    score = 100.0
    penalties: list[str] = []
    if flat_ratio > 0.45:
        p = min(35.0, (flat_ratio - 0.45) * 70.0)
        score -= p
        penalties.append(f"死屏停滞过高 ({flat_ratio*100:.1f}%, -{p:.1f}分)")
    if max_flat_s >= 5.0:
        p = min(22.0, (max_flat_s - 4.0) * 3.5)
        score -= p
        penalties.append(f"出现长心脏骤停区 ({max_flat_s:.1f}s, -{p:.1f}分)")
    if micro_to_macro > 0.60 and micro_ratio > 0.12:
        p = min(32.0, 12.0 + micro_ratio * 55.0 + min(12.0, (micro_to_macro - 0.6) * 8.0))
        score -= p
        penalties.append(f"微闪伪动 PPT 病 (微闪占比={micro_ratio*100:.1f}%, 微/宏={micro_to_macro:.2f}, -{p:.1f}分)")
    if scene_diversity < 0.085:
        p = min(32.0, 16.0 + (0.085 - scene_diversity) / 0.085 * 22.0)
        score -= p
        penalties.append(f"跨帧画面单一/抽象屏保风险 (多样性={scene_diversity:.3f}, -{p:.1f}分)")
    if novelty_mean < 0.08:
        p = min(18.0, (0.08 - novelty_mean) / 0.08 * 20.0)
        score -= p
        penalties.append(f"2秒视觉新鲜度偏低 ({novelty_mean:.3f}, -{p:.1f}分)")
    if av_beat_coupling < 0.40:
        p = (0.40 - av_beat_coupling) * 20.0
        score -= p
        penalties.append(f"声画节拍耦合弱 ({av_beat_coupling*100:.0f}%, -{p:.1f}分)")

    score = round(max(0.0, min(100.0, score)), 1)

    # Diagnostic label
    if micro_to_macro > 0.65 and micro_ratio > 0.14:
        diagnosis = "FAKE_FLICKER_PPT（假动微闪 PPT 病）"
    elif max_flat_s >= 5.0 or flat_ratio > 0.50:
        diagnosis = "FLATLINE_PPT_RISK（心脏骤停 PPT 病）"
    elif scene_diversity < 0.085:
        diagnosis = "MONOTONE_SCREENSAVER（单一抽象屏保心律）"
    elif score >= 82.0 and visual_bpm >= 18.0:
        diagnosis = "HEALTHY_DYNAMIC（健壮高能视觉心律）"
    else:
        diagnosis = "CALM_EDITORIAL（沉稳编辑部信息生长心律）"

    # Keep legacy field names for report consumers. Pixel changes cannot judge a story.
    surgery: list[str] = []
    for sp in flatline_spans[:5]:
        surgery.append(f"[{sp['t0']:.1f}s–{sp['t1']:.1f}s] 画面变化小，时长 {sp['duration_s']:.1f}s。复看是否有意停留。")
    for sp in fake_flicker_spans[:5]:
        surgery.append(f"[{sp['t0']:.1f}s–{sp['t1']:.1f}s] 局部变化持续 {sp['duration_s']:.1f}s。复看是否有意外闪烁。")
    if scene_diversity < 0.085:
        surgery.append("跨帧构图和色彩相近。固定机位、细节演示等情况可保留。")

    return {
        "file": str(vp),
        "name": vp.name,
        "resolution": f"{vw}x{vh}",
        "duration_s": round(dur, 2),
        "analyzed_s": round(actual_dur, 2),
        "is_advisory": True,
        "advisory_note": "Diagnostic radar only — do NOT chase ECG 100.0; steady single-board physics/close-up storytelling is valid.",
        "visual_ecg_score": score,
        "diagnosis": diagnosis,
        "metrics": {
            "flatline_ratio": round(flat_ratio, 4),
            "max_flatline_s": round(max_flat_s, 2),
            "micro_flicker_ratio": round(micro_ratio, 4),
            "micro_to_macro_ratio": round(micro_to_macro, 3),
            "scene_diversity": round(scene_diversity, 4),
            "novelty_2s_mean": round(novelty_mean, 4),
            "novelty_2s_p90": round(novelty_p90, 4),
            "hard_cuts_per_min": round(hard_cuts_pm, 2),
            "visual_beats_per_min": round(visual_beats_pm, 2),
            "visual_bpm": round(visual_bpm, 1),
            "av_beat_coupling": round(av_beat_coupling, 3),
        },
        "penalties": penalties,
        "flatline_spans": flatline_spans,
        "fake_flicker_spans": fake_flicker_spans,
        "surgery_orders": surgery,
        "_series": {
            "times": times.tolist(),
            "macro_motion": macro_motion.tolist(),
            "active_grid_ratio": active_grid_ratio.tolist(),
            "micro_flicker": micro_flicker_flag.tolist(),
            "novelty_2s": novelty_2s.tolist(),
            "audio_rms_db": audio_rms_db.tolist(),
            "is_flat": is_flat.astype(float).tolist(),
        },
    }


def render_ecg_monitor_png(res: dict[str, Any], out_png: str | pathlib.Path, width: int = 1440, height: int = 760) -> pathlib.Path:
    """Render a crisp hospital-monitor style 4-lead Visual ECG PNG using pure PIL."""
    out_p = pathlib.Path(out_png)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    img = Image.new("RGB", (width, height), (10, 14, 20))
    dr = ImageDraw.Draw(img)
    f_title = _load_font(20)
    f_score = _load_font(34)
    f_sub = _load_font(14)
    f_tiny = _load_font(12)

    s = res["_series"]
    times = s["times"]
    dur = max(float(res["analyzed_s"]), 0.5)
    pad_l, pad_r = 128, 36
    plot_w = width - pad_l - pad_r

    def t2x(t: float) -> int:
        return int(round(pad_l + (min(max(t, 0.0), dur) / dur) * plot_w))

    # Top monitor header bar
    dr.rectangle([0, 0, width, 96], fill=(16, 22, 33))
    dr.line([(0, 96), (width, 96)], fill=(42, 56, 78), width=2)
    sc = float(res["visual_ecg_score"])
    sc_col = (52, 211, 153) if sc >= 80 else ((251, 191, 36) if sc >= 62 else (248, 113, 113))
    dr.text((24, 14), f"反 PPT 视觉心电图 (VISUAL ECG) | {res['name']} ({res['resolution']}, {res['duration_s']}s)", font=f_title, fill=(241, 245, 249))
    m = res["metrics"]
    sub_line = (
        f"诊断: {res['diagnosis']}  |  停滞={m['flatline_ratio']*100:.1f}% (最长{m['max_flatline_s']:.1f}s)  |  "
        f"微闪伪动={m['micro_flicker_ratio']*100:.1f}%  |  跨帧多样性={m['scene_diversity']:.3f}  |  "
        f"2s新鲜度={m['novelty_2s_mean']:.3f}  |  声画耦合={m['av_beat_coupling']*100:.0f}%"
    )
    dr.text((24, 52), sub_line, font=f_sub, fill=(186, 200, 220))
    dr.text((width - 210, 18), f"ECG {sc:.1f}", font=f_score, fill=sc_col)
    dr.text((width - 208, 62), f"视觉心率 {m['visual_bpm']:.0f} BPM", font=f_sub, fill=(148, 163, 184))

    tracks = [
        ("Lead I\n宏观动能", 112, 244, s["macro_motion"], 0.0, 0.22, (52, 211, 153), "主舞台大面积运动/转场 (红区=心脏骤停)"),
        ("Lead II\n微闪伪动", 262, 376, s["micro_flicker"], 0.0, 1.15, (251, 191, 36), "死背景+角落小字/卡片微闪警报 (越平越好)"),
        ("Lead III\n2s新鲜度", 394, 526, s["novelty_2s"], 0.0, 0.65, (56, 189, 248), "相对2秒前的新信息/新景别刷新度 (防屏保)"),
        ("Lead IV\n音频能量", 544, 668, s["audio_rms_db"], -55.0, -4.0, (192, 132, 252), "同步声音 RMS dB 包络 (核对气口与节拍耦合)"),
    ]

    # Subtle ECG grid
    step_s = 1.0 if dur <= 16 else (2.0 if dur <= 35 else 5.0)
    for lbl, y0, y1, vals, vmin, vmax, col, desc in tracks:
        dr.rectangle([pad_l, y0, pad_l + plot_w, y1], fill=(16, 21, 30), outline=(38, 48, 66))
        dr.text((16, y0 + 18), lbl, font=f_sub, fill=col)

        # Horizontal grid lines
        for frac in (0.25, 0.5, 0.75):
            gy = int(y0 + (y1 - y0) * frac)
            dr.line([(pad_l, gy), (pad_l + plot_w, gy)], fill=(26, 34, 48))

        # Vertical time grid
        tt = 0.0
        while tt <= dur + 1e-3:
            tx = t2x(tt)
            dr.line([(tx, y0), (tx, y1)], fill=(26, 34, 48))
            tt += step_s

        # Shade flatline zones strictly on Lead I & Lead III (before drawing text so labels stay crisp)
        if lbl.startswith("Lead I\n") or lbl.startswith("Lead III\n"):
            for sp in res["flatline_spans"]:
                fx0, fx1 = t2x(sp["t0"]), max(t2x(sp["t1"]), t2x(sp["t0"]) + 2)
                dr.rectangle([fx0, y0 + 22, fx1, y1 - 1], fill=(82, 22, 28))
                if lbl.startswith("Lead I\n"):
                    dr.text((fx0 + 3, y0 + 26), f"FLAT {sp['duration_s']:.1f}s", font=f_tiny, fill=(255, 145, 145))

        dr.text((pad_l + 8, y0 + 4), desc, font=f_tiny, fill=(148, 163, 184))

        # Plot polyline
        pts = []
        for t, v in zip(times, vals):
            u = (min(max(float(v), vmin), vmax) - vmin) / max(vmax - vmin, 1e-6)
            py = int(round((y1 - 8) - u * (y1 - y0 - 26)))
            pts.append((t2x(t), py))
        if len(pts) >= 2:
            dr.line(pts, fill=col, width=2)

    # Time ruler
    ry = 682
    dr.line([(pad_l, ry), (pad_l + plot_w, ry)], fill=(100, 116, 139), width=1)
    tt = 0.0
    while tt <= dur + 1e-3:
        tx = t2x(tt)
        dr.line([(tx, ry - 4), (tx, ry + 6)], fill=(148, 163, 184))
        dr.text((tx - 10, ry + 10), f"{tt:.0f}s", font=f_tiny, fill=(203, 213, 225))
        tt += step_s

    footer = "手术建议: " + (" | ".join(res["surgery_orders"][:2]) if res["surgery_orders"] else "视觉心律健康，无心脏骤停或假动 PPT 区间。")
    dr.text((24, height - 34), footer[:120], font=f_sub, fill=(226, 232, 240))
    img.save(out_p)
    return out_p


def render_compare_board_png(results: list[dict[str, Any]], out_png: str | pathlib.Path) -> pathlib.Path:
    """Render a side-by-side comparison bar & diagnostic board across multiple videos."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.font_manager as fm
    import matplotlib.pyplot as plt

    if os.path.isfile(FONT_ZH):
        fm.fontManager.addfont(FONT_ZH)
        _p = fm.FontProperties(fname=FONT_ZH)
        plt.rcParams["font.sans-serif"] = [_p.get_name(), "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    out_p = pathlib.Path(out_png)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 2, figsize=(17, 6.8), dpi=160)
    fig.patch.set_facecolor("#0f141e")

    names = [r["name"].replace("_preview.mp4", "").replace(".mp4", "").replace("_Clico_Husky_Swap", "_Husky") for r in results]
    scores = [r["visual_ecg_score"] for r in results]
    y_pos = np.arange(len(results))

    ax = axes[0]
    ax.set_facecolor("#161d2b")
    cols = ["#34d399" if s >= 80 else ("#fbbf24" if s >= 65 else "#f87171") for s in scores]
    bars = ax.barh(y_pos, scores, color=cols, height=0.62)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(names, color="#f1f5f9", fontsize=9.8)
    ax.set_xlim(0, 145)
    ax.axvline(80, color="#34d399", linestyle="--", alpha=0.6, linewidth=1.2)
    ax.set_xlabel("反 PPT 视觉心电健康评分 Visual_ECG_Score (0-100)", color="#cbd5e1", fontsize=10)
    ax.set_title("线③-A · 6 支横跨不同代际实片：视觉心电总分横向体检", color="#f8fafc", fontsize=11.5, pad=10)
    for bar, r in zip(bars, results):
        short_diag = r["diagnosis"].split("（")[1].rstrip("）") if "（" in r["diagnosis"] else r["diagnosis"]
        ax.text(bar.get_width() + 1.5, bar.get_y() + bar.get_height() / 2, f"{r['visual_ecg_score']:.1f} · {short_diag}", va="center", color="#f1f5f9", fontsize=8.8)
    ax.grid(axis="x", color="#263147", linestyle="--", alpha=0.6)
    ax.tick_params(colors="#cbd5e1")
    ax.invert_yaxis()

    ax2 = axes[1]
    ax2.set_facecolor("#161d2b")
    div_v = [r["metrics"]["scene_diversity"] * 100.0 for r in results]
    nov_v = [r["metrics"]["novelty_2s_mean"] * 100.0 for r in results]
    flat_v = [r["metrics"]["flatline_ratio"] * 100.0 for r in results]
    h = 0.25
    ax2.barh(y_pos - h, div_v, height=h, color="#38bdf8", label="跨帧场景多样性 (×100, 防屏保)")
    ax2.barh(y_pos, nov_v, height=h, color="#34d399", label="2秒视觉新鲜度 (×100, 新信息)")
    ax2.barh(y_pos + h, flat_v, height=h, color="#f87171", label="心脏骤停停滞占比 (%, 越低越活)")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(names, color="#f1f5f9", fontsize=9.8)
    ax2.set_xlabel("关键心电维度实测值", color="#cbd5e1", fontsize=10)
    ax2.set_title("线③-B · 多样性 × 2s 新鲜度 × 停滞占比（一眼揪出 PPT 与抽象屏保）", color="#f8fafc", fontsize=11.5, pad=10)
    ax2.legend(loc="lower right", facecolor="#0f141e", edgecolor="#334155", labelcolor="#f1f5f9", fontsize=8.8)
    ax2.grid(axis="x", color="#263147", linestyle="--", alpha=0.6)
    ax2.tick_params(colors="#cbd5e1")
    ax2.invert_yaxis()

    fig.suptitle("反 PPT 视觉心电图 (Visual ECG) 横向实战体检：旧刷分版 vs V4.6 破框 vs 波普矢量 vs 抽象屏保 vs V9 多镜爆款", color="#f8fafc", fontsize=12.5, y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.93], w_pad=3.2)
    fig.savefig(out_p, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_p


def main() -> None:
    ap = argparse.ArgumentParser(description="Advisory visual motion measurements")
    ap.add_argument("video", nargs="?", help="Single MP4 path to diagnose")
    ap.add_argument("--compare", nargs="+", help="Multiple MP4 paths to compare side-by-side")
    ap.add_argument("--out-dir", required=True, help="Output directory for PNG charts & JSON report")
    ap.add_argument("--strict", action="store_true", help="Enforce an explicitly supplied --min-score. By itself this does not gate on motion.")
    ap.add_argument("--min-score", type=float, help="Optional legacy score floor, enforced only with --strict")
    args = ap.parse_args()

    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    floor = args.min_score if args.strict else None
    if floor is not None and not 0 <= floor <= 100:
        ap.error("--min-score must be between 0 and 100")

    def public_report(vp: str) -> dict[str, Any]:
        res = extract_visual_ecg(vp)
        path = render_ecg_monitor_png(res, out_dir / f"ecg_{pathlib.Path(vp).stem}.png")
        pub = {k: v for k, v in res.items() if not k.startswith("_")}
        pub["ecg_png"] = str(path)
        if floor is not None:
            pub.update(is_advisory=False, min_score=floor, advisory_note="Caller requested a score threshold.")
        return pub

    if args.compare:
        summary = []
        for vp in args.compare:
            pub = public_report(vp)
            summary.append(pub)
            print(f"[{pub['visual_ecg_score']:5.1f}] {pub['name']:<42} | {pub['diagnosis']} | div={pub['metrics']['scene_diversity']:.3f} nov={pub['metrics']['novelty_2s_mean']:.3f} flat={pub['metrics']['flatline_ratio']*100:.1f}%")
        board_png = render_compare_board_png(summary, out_dir / "visual_ecg_compare_board.png")
        out_json = out_dir / "visual_ecg_compare.json"
        out_json.write_text(json.dumps({"board_png": str(board_png), "videos": summary}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved comparison board: {board_png} & {out_json}")
        if floor is not None and any(item["visual_ecg_score"] < floor for item in summary):
            sys.exit(2)
        return

    if not args.video:
        ap.error("Provide a video path or --compare <v1> <v2> ...")

    pub = public_report(args.video)
    stem = pathlib.Path(args.video).stem
    json_p = out_dir / f"ecg_{stem}.json"
    json_p.write_text(json.dumps(pub, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(pub, ensure_ascii=False, indent=2))
    if floor is not None and pub["visual_ecg_score"] < floor:
        sys.exit(2)


if __name__ == "__main__":
    main()
