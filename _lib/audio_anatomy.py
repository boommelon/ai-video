#!/usr/bin/env python3
"""Audio Anatomy Bench & Cut-to-Picture Engine (_lib/audio_anatomy.py · V5.2).

Enforces the V5.2 "以画裁音 (Cut Audio to Picture)" rule:
1. Analyzes any FLAC/WAV/MP3 track for:
   - Loudness (LUFS) & True Peak (dBTP)
   - Frame-level RMS dB envelope & onset transient spikes
   - Dead-air / filler silence spans (e.g. 0.75s dead gap that ruins pacing)
   - Beat-drop / energy jump candidates with millisecond timestamps
   - Per-second energy profile (to cherry-pick the hottest window from a 30s full ACE-Step track)
2. Renders a crisp 3-track PNG waveform anatomy chart (pure PIL, zero matplotlib bloat)
   for mandatory multimodal `read_file` visual inspection alongside MP3 ear audition.
3. Provides equal-power cos/sin crossfade slicing (`cut_audio_to_shots`) + FFmpeg EBU R128
   loudnorm mastering (-14.0 LUFS / -1.5 dBTP) so audio adapts to real-time 1.0x picture.

Usage:
  python _lib/audio_anatomy.py analyze track.flac --out-dir ./anatomy
  python _lib/audio_anatomy.py snap track.wav --plan shotlist.json --out synced.json
  python _lib/audio_anatomy.py snap track.wav --durations 2.5,2.5
  python _lib/audio_anatomy.py cut track.flac --cuts cuts.json --out-wav master.wav --out-mp3 master.mp3
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
from itertools import accumulate
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
from scipy.io import wavfile

SR_DEFAULT = 48000


def find_ffmpeg() -> str:
    cand = (
        os.environ.get("FFMPEG"),
        os.path.expanduser("~/bin/ffmpeg"),
        "/home/runner/bin/ffmpeg",
        r"E:\tools\video-ops\venv\Scripts\ffmpeg.exe",
        shutil.which("ffmpeg"),
    )
    for c in cand:
        if c and os.path.isfile(c):
            return c
    return "ffmpeg"


FF = find_ffmpeg()


def run_ff(args: list[str], capture: bool = False) -> subprocess.CompletedProcess[str]:
    cmd = [FF, "-y", "-hide_banner"] + (["-v", "error"] if not capture else []) + args
    return subprocess.run(cmd, check=True, capture_output=capture, text=True, errors="replace")


def measure_loudness(path: str | pathlib.Path) -> dict[str, float | None]:
    p = subprocess.run(
        [FF, "-nostdin", "-hide_banner", "-i", str(path), "-map", "0:a:0", "-vn",
         "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
        errors="replace",
    )
    st = p.stderr if p.returncode == 0 else ""
    lufs_vals = re.findall(r"I:\s+(-?[\d.]+)\s+LUFS", st)
    tp_vals = re.findall(r"Peak:\s+(-?[\d.]+)\s+dBFS", st)
    return {
        "lufs": float(lufs_vals[-1]) if lufs_vals else None,
        "true_peak_dbfs": float(tp_vals[-1]) if tp_vals else None,
    }


def load_audio(
    path: str | pathlib.Path,
    *,
    sr: int = SR_DEFAULT,
    atempo: float | None = None,
) -> tuple[np.ndarray, int]:
    """Decode any audio file via FFmpeg into float64 stereo [-1, 1]."""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp_wav = tf.name
    try:
        cmd = ["-i", str(path)]
        if atempo is not None and (not math.isfinite(atempo) or atempo <= 0):
            raise ValueError("atempo must be finite and positive")
        if atempo is not None and abs(atempo - 1.0) > 1e-3:
            # Chain atempo filters if outside [0.5, 2.0]
            val = float(atempo)
            chain: list[str] = []
            while val > 2.0:
                chain.append("atempo=2.0")
                val /= 2.0
            while val < 0.5:
                chain.append("atempo=0.5")
                val /= 0.5
            chain.append(f"atempo={val:.5f}")
            cmd += ["-af", ",".join(chain)]
        cmd += ["-ar", str(sr), "-ac", "2", tmp_wav]
        run_ff(cmd)
        read_sr, x = wavfile.read(tmp_wav)
    finally:
        if os.path.exists(tmp_wav):
            os.remove(tmp_wav)

    if x.dtype == np.int16:
        arr = x.astype(np.float64) / 32768.0
    elif x.dtype == np.int32:
        arr = x.astype(np.float64) / 2147483648.0
    else:
        arr = x.astype(np.float64)
    if arr.ndim == 1:
        arr = np.column_stack([arr, arr])
    return arr, int(read_sr)


def fade(x: np.ndarray, sr: int = SR_DEFAULT, fi: float = 0.01, fo: float = 0.02) -> np.ndarray:
    y = x.copy()
    if len(y) == 0:
        return y
    if fi > 0:
        ni = min(len(y), max(1, int(round(sr * fi))))
        y[:ni] *= np.linspace(0.0, 1.0, ni)[:, None]
    if fo > 0:
        no = min(len(y), max(1, int(round(sr * fo))))
        y[-no:] *= np.linspace(1.0, 0.0, no)[:, None]
    return y


def xfade_concat(parts: list[np.ndarray], sr: int = SR_DEFAULT, xfade_s: float = 0.035) -> np.ndarray:
    """Equal-power cos/sin crossfade concatenation (zero phase pop)."""
    if not parts:
        return np.zeros((0, 2), dtype=np.float64)
    out = parts[0].copy()
    xf = max(0, int(round(xfade_s * sr)))
    for p in parts[1:]:
        if len(p) == 0:
            continue
        if xf <= 1 or len(out) <= xf or len(p) <= xf:
            out = np.vstack([out, p])
            continue
        n = min(xf, len(out), len(p))
        w_out = np.cos(np.linspace(0.0, math.pi / 2.0, n))[:, None]
        w_in = np.sin(np.linspace(0.0, math.pi / 2.0, n))[:, None]
        out = np.vstack([out[:-n], out[-n:] * w_out + p[:n] * w_in, p[n:]])
    return out


def analyze_audio(
    path: str | pathlib.Path,
    *,
    sr: int = SR_DEFAULT,
    hop_s: float = 0.02,
    dead_air_rel_db: float = -24.0,
    dead_air_abs_db: float = -34.0,
    min_dead_air_s: float = 0.35,
    max_drops: int | None = 6,
) -> tuple[dict[str, Any], np.ndarray, int]:
    """Compute energy envelope, dead-air spans, beat-drop candidates, and per-second heat map."""
    stereo, sr = load_audio(path, sr=sr)
    mono = stereo.mean(axis=1)
    dur_s = len(mono) / sr
    hop = max(1, int(round(hop_s * sr)))
    if len(mono) < hop:
        raise ValueError("audio is shorter than the analysis window")
    n_frames = len(mono) // hop
    trimmed = mono[: n_frames * hop].reshape(n_frames, hop)
    rms = np.sqrt(np.mean(trimmed * trimmed, axis=1) + 1e-12)
    rms_db = 20.0 * np.log10(np.maximum(rms, 1e-6))
    times = (np.arange(n_frames) + 0.5) * hop_s

    # Onset novelty (positive first-difference of RMS dB)
    pos_diff = np.maximum(0.0, np.diff(rms_db, prepend=rms_db[0]))

    # Dead-air spans: below max(dead_air_abs_db, p90 + dead_air_rel_db)
    p90_db = float(np.percentile(rms_db, 90))
    dead_thresh = max(dead_air_abs_db, p90_db + dead_air_rel_db)
    # Fast edits can have several attacks between the main drops. Keep only
    # measured, locally maximal rises into distinctly audible material.
    attacks = np.flatnonzero(
        (pos_diff >= 8.0) & (rms_db >= max(dead_thresh, p90_db - 6))
        & (pos_diff > np.r_[0, pos_diff[:-1]]) & (pos_diff >= np.r_[pos_diff[1:], 0])
    )
    is_dead = rms_db < dead_thresh
    dead_air_spans: list[dict[str, float]] = []
    i = 0
    while i < n_frames:
        if is_dead[i]:
            j = i + 1
            while j < n_frames and is_dead[j]:
                j += 1
            t0 = i * hop_s
            t1 = j * hop_s
            if (t1 - t0) >= min_dead_air_s:
                dead_air_spans.append({
                    "t0": round(t0, 3),
                    "t1": round(t1, 3),
                    "duration_s": round(t1 - t0, 3),
                    "mean_db": round(float(rms_db[i:j].mean()), 2),
                })
            i = j
        else:
            i += 1

    # Drop candidates: strong jump from local 0.6s pre-window into 0.8s post-window
    pre_w = max(2, int(round(0.6 / hop_s)))
    post_w = max(2, int(round(0.8 / hop_s)))
    jump_score = np.zeros(n_frames, dtype=np.float64)
    for k in range(pre_w, n_frames - post_w):
        pre_mean = rms_db[k - pre_w : k].mean()
        post_mean = rms_db[k : k + post_w].mean()
        jump_score[k] = (post_mean - pre_mean) + 0.35 * pos_diff[k]

    drop_candidates: list[dict[str, float]] = []
    min_sep = max(1, int(round(1.5 / hop_s)))
    order = np.argsort(jump_score)[::-1]
    suppressed = np.zeros(n_frames, dtype=bool)
    for k in order:
        if jump_score[k] < 4.0:
            break
        if suppressed[k]:
            continue
        suppressed[max(0, int(k) - min_sep + 1):int(k) + min_sep] = True
        drop_candidates.append({
            "t": round(float(k * hop_s), 3),
            "jump_score": round(float(jump_score[k]), 2),
            "post_db": round(float(rms_db[k : min(n_frames, k + post_w)].mean()), 2),
        })
        if max_drops is not None and len(drop_candidates) >= max_drops:
            break
    drop_candidates.sort(key=lambda d: d["t"])

    # Per-second energy profile (1s bins)
    n_secs = max(1, int(math.ceil(dur_s)))
    sec_profile: list[dict[str, float]] = []
    for s_idx in range(n_secs):
        a = int(s_idx * sr)
        b = min(len(mono), int((s_idx + 1) * sr))
        if b <= a:
            continue
        seg = mono[a:b]
        s_rms = float(np.sqrt(np.mean(seg * seg) + 1e-12))
        sec_profile.append({
            "sec": s_idx,
            "rms_db": round(20.0 * math.log10(max(s_rms, 1e-6)), 2),
            "peak": round(float(np.max(np.abs(seg))), 4),
        })

    loud = measure_loudness(path)
    report: dict[str, Any] = {
        "file": str(path),
        "sample_rate": sr,
        "duration_s": round(dur_s, 3),
        "lufs": loud["lufs"],
        "true_peak_dbfs": loud["true_peak_dbfs"],
        "p90_rms_db": round(p90_db, 2),
        "dead_air_threshold_db": round(dead_thresh, 2),
        "dead_air_spans": dead_air_spans,
        "drop_candidates": drop_candidates,
        "onsets_s": [round(float(k * hop / sr), 3) for k in attacks],
        "per_second_profile": sec_profile,
        "_times": times.tolist(),
        "_rms_db": rms_db.tolist(),
    }
    return report, mono, sr


def render_anatomy_plot(
    analysis: dict[str, Any],
    mono: np.ndarray,
    sr: int,
    out_png: str | pathlib.Path,
    width: int = 1400,
    height: int = 620,
) -> pathlib.Path:
    """Render a high-contrast 3-track audio anatomy chart PNG using pure PIL."""
    out_p = pathlib.Path(out_png)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    img = Image.new("RGB", (width, height), (14, 17, 24))
    dr = ImageDraw.Draw(img)

    pad_l, pad_r = 72, 28
    plot_w = width - pad_l - pad_r
    dur_s = max(float(analysis["duration_s"]), 0.1)

    def t_to_x(t: float) -> int:
        return int(round(pad_l + (min(max(t, 0.0), dur_s) / dur_s) * plot_w))

    # Header
    title = (
        f"AUDIO ANATOMY BENCH | {pathlib.Path(analysis['file']).name} | "
        f"dur={dur_s:.2f}s | LUFS={analysis.get('lufs')} | "
        f"dead_air={len(analysis['dead_air_spans'])} | drops={len(analysis['drop_candidates'])}"
    )
    dr.text((pad_l, 14), title, fill=(235, 240, 248))

    # Track 1: Waveform (y: 52..252)
    w_top, w_bot = 54, 254
    w_mid = (w_top + w_bot) // 2
    dr.rectangle([pad_l, w_top, pad_l + plot_w, w_bot], fill=(22, 27, 38), outline=(52, 62, 82))
    dr.text((12, w_top + 6), "WAVE", fill=(160, 178, 204))

    # Highlight dead-air spans in red on both tracks
    e_top, e_bot = 282, 512
    dr.rectangle([pad_l, e_top, pad_l + plot_w, e_bot], fill=(22, 27, 38), outline=(52, 62, 82))
    dr.text((12, e_top + 6), "RMS dB", fill=(160, 178, 204))

    for sp in analysis["dead_air_spans"]:
        x0, x1 = t_to_x(sp["t0"]), max(t_to_x(sp["t1"]), t_to_x(sp["t0"]) + 2)
        dr.rectangle([x0, w_top + 1, x1, w_bot - 1], fill=(78, 24, 30))
        dr.rectangle([x0, e_top + 1, x1, e_bot - 1], fill=(78, 24, 30))
        dr.text((x0 + 3, w_top + 4), f"DEAD {sp['duration_s']:.2f}s", fill=(255, 130, 130))

    # Waveform min/max columns
    n_samples = len(mono)
    amp_scale = (w_bot - w_top) * 0.45
    for px in range(plot_w):
        s0 = int((px / plot_w) * n_samples)
        s1 = max(s0 + 1, int(((px + 1) / plot_w) * n_samples))
        seg = mono[s0 : min(s1, n_samples)]
        if len(seg) == 0:
            continue
        lo, hi = float(seg.min()), float(seg.max())
        x = pad_l + px
        dr.line([(x, int(w_mid - hi * amp_scale)), (x, int(w_mid - lo * amp_scale))], fill=(88, 186, 255))
    dr.line([(pad_l, w_mid), (pad_l + plot_w, w_mid)], fill=(65, 82, 108))

    # Track 2: RMS dB curve (-60..0 dB)
    times = analysis.get("_times") or []
    rms_db = analysis.get("_rms_db") or []
    db_min, db_max = -60.0, 0.0

    def db_to_y(db: float) -> int:
        u = (min(max(db, db_min), db_max) - db_min) / (db_max - db_min)
        return int(round(e_bot - u * (e_bot - e_top)))

    for g_db in (-48, -36, -24, -12, -6):
        gy = db_to_y(g_db)
        dr.line([(pad_l, gy), (pad_l + plot_w, gy)], fill=(38, 46, 62))
        dr.text((16, gy - 6), f"{g_db:>3}dB", fill=(120, 134, 158))

    # Dead-air threshold dashed line
    th_y = db_to_y(float(analysis["dead_air_threshold_db"]))
    dr.line([(pad_l, th_y), (pad_l + plot_w, th_y)], fill=(235, 95, 95))

    if len(times) >= 2:
        pts = [(t_to_x(t), db_to_y(db)) for t, db in zip(times, rms_db)]
        dr.line(pts, fill=(255, 206, 86), width=2)

    # Drop candidates in bright green
    for dc in analysis["drop_candidates"]:
        dx = t_to_x(dc["t"])
        dr.line([(dx, w_top), (dx, e_bot)], fill=(70, 235, 140), width=2)
        dr.text((dx + 4, e_top + 6), f"DROP {dc['t']:.2f}s", fill=(110, 255, 165))

    # Track 3: Time ruler (y: 520..595)
    r_y = 528
    dr.line([(pad_l, r_y), (pad_l + plot_w, r_y)], fill=(120, 136, 160))
    step_s = 1.0 if dur_s <= 20 else (2.0 if dur_s <= 45 else 5.0)
    t_tick = 0.0
    while t_tick <= dur_s + 1e-3:
        tx = t_to_x(t_tick)
        dr.line([(tx, r_y - 4), (tx, r_y + 8)], fill=(160, 178, 204))
        dr.text((tx - 10, r_y + 12), f"{t_tick:.0f}s", fill=(195, 208, 226))
        t_tick += step_s

    legend = "BLUE=Waveform  YELLOW=RMS_dB  RED_BAND=DeadAir(cut!)  GREEN_LINE=DropCandidate"
    dr.text((pad_l, height - 28), legend, fill=(175, 190, 210))
    img.save(out_p)
    return out_p


def cut_audio_to_shots(
    audio_path: str | pathlib.Path,
    cuts: list[dict[str, Any]],
    out_wav: str | pathlib.Path,
    *,
    out_mp3: str | pathlib.Path | None = None,
    target_lufs: float = -14.0,
    true_peak: float = -1.5,
    lra: float = 6.0,
    xfade_s: float = 0.035,
    atempo: float | None = None,
    sr: int = SR_DEFAULT,
) -> dict[str, Any]:
    """Slice and equal-power crossfade audio segments to match real-time picture duration."""
    if not cuts:
        raise ValueError("cuts list cannot be empty")
    audio, sr = load_audio(audio_path, sr=sr, atempo=atempo)
    total_src_s = len(audio) / sr

    parts: list[np.ndarray] = []
    cut_marks: list[dict[str, Any]] = []
    cursor_s = 0.0

    for idx, c in enumerate(cuts):
        s0 = float(c["src_t0"])
        s1 = float(c["src_t1"])
        if s1 <= s0 or s0 < 0 or s1 > total_src_s + 0.05:
            raise ValueError(
                f"cut[{idx}] invalid source range [{s0:.3f}, {s1:.3f}] for audio duration {total_src_s:.3f}s"
            )
        i0 = max(0, int(round(s0 * sr)))
        i1 = min(len(audio), int(round(s1 * sr)))
        seg = audio[i0:i1].copy()
        gain = float(c.get("gain", 1.0))
        seg *= gain
        parts.append(seg)

        seg_dur = len(seg) / sr
        t_start = cursor_s if idx == 0 else max(0.0, cursor_s - xfade_s)
        cursor_s = t_start + seg_dur
        cut_marks.append({
            "index": idx,
            "label": c.get("label") or f"part_{idx:02d}",
            "src_t0": round(s0, 3),
            "src_t1": round(s1, 3),
            "out_t0": round(t_start, 3),
            "out_t1": round(cursor_s, 3),
            "gain": gain,
        })

    merged = xfade_concat(parts, sr=sr, xfade_s=xfade_s)
    merged = fade(merged, sr=sr, fi=0.012, fo=0.10)
    peak = float(np.max(np.abs(merged))) + 1e-9
    if peak > 0.92:
        merged = merged / peak * 0.92

    out_wav_p = pathlib.Path(out_wav)
    out_wav_p.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        raw_wav = tf.name
    try:
        wavfile.write(raw_wav, sr, (np.clip(merged, -1.0, 1.0) * 32767.0).astype(np.int16))
        run_ff([
            "-i", raw_wav,
            "-af", f"loudnorm=I={target_lufs:.1f}:TP={true_peak:.1f}:LRA={lra:.1f}",
            "-ar", str(sr), "-ac", "2",
            str(out_wav_p),
        ])
    finally:
        if os.path.exists(raw_wav):
            os.remove(raw_wav)

    if out_mp3:
        out_mp3_p = pathlib.Path(out_mp3)
        out_mp3_p.parent.mkdir(parents=True, exist_ok=True)
        run_ff(["-i", str(out_wav_p), "-b:a", "128k", str(out_mp3_p)])

    loud = measure_loudness(out_wav_p)
    return {
        "out_wav": str(out_wav_p),
        "out_mp3": str(out_mp3) if out_mp3 else None,
        "duration_s": round(len(merged) / sr, 3),
        "lufs": loud["lufs"],
        "true_peak_dbfs": loud["true_peak_dbfs"],
        "cuts": cut_marks,
    }


def snap_cuts_to_drops(
    analysis: dict[str, Any],
    shot_durations: list[float],
    *,
    tolerance_s: float = 0.70,
    min_shot_s: float = 0.001,
    render_fps: float | None = None,
) -> dict[str, Any]:
    """Snap provisional internal cut boundaries onto real audio drop candidates.

    Preserve picture length on a millisecond grid. In diagnostic mode keep
    unmatched cuts marked as such. Render plans require actual transients.
    """
    durations = [float(d) for d in shot_durations]
    if not durations or any(not math.isfinite(d) or d <= 0 for d in durations):
        raise ValueError("shot_durations must be positive numbers")
    if not math.isfinite(tolerance_s) or tolerance_s < 0:
        raise ValueError("tolerance_s must be finite and non-negative")
    if not math.isfinite(min_shot_s) or min_shot_s <= 0:
        raise ValueError("min_shot_s must be finite and positive")
    cuts_ms = [round(t * 1000) for t in accumulate(durations)]
    end_ms = cuts_ms.pop()
    total_target = end_ms / 1000
    dur_s = float(analysis.get("duration_s", total_target))
    if not math.isfinite(dur_s) or round(dur_s * 1000) < end_ms:
        raise ValueError(f"audio ({dur_s}s) must cover the full picture ({total_target}s)")
    minimum_ms = math.ceil(min_shot_s * 1000)
    tolerance_ms = math.floor(tolerance_s * 1000)
    if end_ms < len(durations) * minimum_ms:
        raise ValueError("picture is too short for the requested minimum shot duration")
    drops = sorted(float(dc["t"]) for dc in (analysis.get("drop_candidates") or []) if "t" in dc)
    if any(not math.isfinite(t) or t < 0 or t > dur_s for t in drops):
        raise ValueError("invalid drop time in analysis")

    # A valid millisecond interval can still collapse to zero rendered frames.
    if render_fps is not None and (not math.isfinite(render_fps) or render_fps <= 0):
        raise ValueError("render_fps must be finite and positive")

    def fits_frames(a: int, b: int) -> bool:
        if render_fps is None:
            return True
        count = round(b / 1000 * render_fps) - round(a / 1000 * render_fps)
        return count > 0 and count / render_fps + 1e-9 >= min_shot_s

    # Reserve room for all following cuts within their own tolerance before
    # selecting any candidate. A greedy first cut must not break later cuts.
    drops_ms = [round(t * 1000) for t in drops]
    primary = set(drops_ms)
    events = primary.copy()
    if render_fps is not None:
        for onset in analysis.get("onsets_s", []):
            if not 0 <= onset <= dur_s:
                raise ValueError("invalid onset time in analysis")
            events.add(round(onset * 1000))
    events = sorted(events)
    latest = [end_ms] * (len(cuts_ms) + 1)
    for i in reversed(range(len(cuts_ms))):
        latest[i] = min(cuts_ms[i] + tolerance_ms, latest[i + 1] - minimum_ms)
        if render_fps is not None:
            possible = [t for t in events if cuts_ms[i] - tolerance_ms <= t <= latest[i]
                        and fits_frames(t, latest[i + 1])]
            if not possible:
                raise ValueError(f"cut {i}: no feasible audio transient within tolerance")
            latest[i] = possible[-1]

    bounds_ms = [0]
    details: list[dict[str, Any]] = []
    for idx, prov in enumerate(cuts_ms):
        lo = max(prov - tolerance_ms, bounds_ms[-1] + minimum_ms)
        hi = latest[idx]
        if lo > hi:
            raise ValueError(f"cut {idx} cannot meet both tolerance and minimum shot duration")
        candidates = [t for t in events if lo <= t <= hi and fits_frames(bounds_ms[-1], t)]
        if render_fps is not None and not candidates:
            raise ValueError(f"cut {idx}: no feasible audio transient on the frame grid")
        best = min(candidates, key=lambda t: (t not in primary, abs(t - prov)), default=max(lo, min(hi, prov)))
        bounds_ms.append(best)
        details.append({"cut_index": idx, "provisional_s": prov / 1000, "snapped_s": best / 1000,
                        "delta_s": (best - prov) / 1000, "snapped": bool(candidates)})
        if candidates and best not in primary:
            details[-1]["event"] = "onset"

    bounds_ms.append(end_ms)
    return {
        "duration_s": total_target,
        "drop_candidates_s": [t / 1000 for t in drops_ms],
        "tolerance_s": tolerance_s,
        "boundaries_s": [t / 1000 for t in bounds_ms],
        "shot_durations_s": [(b - a) / 1000 for a, b in zip(bounds_ms, bounds_ms[1:])],
        "cuts": details,
    }


def snap_shotlist(
    plan: dict[str, Any],
    analysis: dict[str, Any],
    *,
    tolerance_s: float = 0.70,
    min_shot_s: float = 0.001,
) -> dict[str, Any]:
    """Return a new, frame-quantized plan for unbound duration-based shots.

    Never stretch a source clip, silently overwrite its timecode or invent a beat.
    """
    if __package__:
        from .shotlist_gate import validate_shotlist
    else:
        from shotlist_gate import validate_shotlist

    if not isinstance(plan, dict) or not isinstance(plan.get("audio_plan", {}), dict):
        raise ValueError("expected a shotlist object with optional audio_plan object")
    fps = float(plan.get("fps") or 0)
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("plan requires positive fps")
    if "duration_s" not in analysis:
        raise ValueError("cannot check picture coverage without audio duration")
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("plan requires a non-empty shots list")
    fixed_times = {"src_t0", "src_t1", "src_clip_duration_s", "out_t0", "out_t1", "t0", "t1"}
    for i, shot in enumerate(shots):
        if not isinstance(shot, dict) or "duration_s" not in shot or fixed_times.intersection(shot):
            raise ValueError(f"shot {i}: automatic snapping requires duration_s without fixed timecodes")
        if "duration_frames" in shot and shot["duration_frames"] != round(float(shot["duration_s"]) * fps):
            raise ValueError(f"shot {i}: conflicting duration_frames and duration_s")
    snap = snap_cuts_to_drops(analysis, [s["duration_s"] for s in shots], tolerance_s=tolerance_s,
                              min_shot_s=min_shot_s, render_fps=fps)
    # Quantize cumulative boundaries, not individual durations, to avoid drift.
    bounds = [round(t * fps) for t in snap["boundaries_s"]]
    if bounds[-1] / fps > float(analysis["duration_s"]) + 0.0005:
        raise ValueError("audio is shorter than the frame-quantized picture")
    adjusted = []
    for i, (shot, start, end) in enumerate(zip(shots, bounds, bounds[1:])):
        frames = end - start
        if frames < 1 or frames / fps + 1e-9 < min_shot_s:
            raise ValueError(f"shot {i} too short after frame quantization")
        adjusted.append({**shot, "duration_frames": frames, "duration_s": frames / fps})
    audio_plan = {**plan.get("audio_plan", {}), "cuts": snap["cuts"], "boundaries_frames": bounds}
    result = {**plan, "shots": adjusted, "audio_plan": audio_plan}
    report = validate_shotlist(result)
    if not report["ok"]:
        raise ValueError(report["errors"])
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description="V5.2 Audio Anatomy Bench & Cut-to-Picture Engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("analyze", help="Analyze audio envelope, dead-air spans, drops, and render PNG plot")
    pa.add_argument("audio", help="Input .flac/.wav/.mp3")
    pa.add_argument("--out-dir", required=True, help="Output directory for anatomy JSON and PNG")

    ps = sub.add_parser("snap", help="Snap provisional shot durations onto real waveform drop timestamps")
    ps.add_argument("audio", help="Input .flac/.wav/.mp3")
    source = ps.add_mutually_exclusive_group(required=True)
    source.add_argument("--durations", help="Diagnose provisional shot durations, e.g. 2.5,2.5")
    source.add_argument("--plan", type=pathlib.Path, help="Snap unbound duration_s shots to actual drops and whole frames")
    ps.add_argument("--tolerance", type=float, default=0.70, help="Max snap shift in seconds (default 0.70)")
    ps.add_argument("--min-shot", type=float, default=0.001, help="Optional minimum duration (seconds, 1 ms precision)")
    ps.add_argument("--out", default=None, help="Optional JSON output path")

    pc = sub.add_parser("cut", help="Cut and crossfade audio segments to match picture timing")
    pc.add_argument("audio", help="Input .flac/.wav/.mp3")
    pc.add_argument("--cuts", required=True, help="JSON file containing list of {src_t0, src_t1, gain?, label?}")
    pc.add_argument("--out-wav", required=True, help="Mastered WAV output path")
    pc.add_argument("--out-mp3", default=None, help="Optional lightweight MP3 for read_file ear audition")
    pc.add_argument("--lufs", type=float, default=-14.0)
    pc.add_argument("--xfade", type=float, default=0.035)
    pc.add_argument("--atempo", type=float, default=None)

    args = ap.parse_args()
    if args.cmd == "analyze":
        out_dir = pathlib.Path(args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        rep, mono, sr = analyze_audio(args.audio)
        stem = pathlib.Path(args.audio).stem
        png_path = render_anatomy_plot(rep, mono, sr, out_dir / f"{stem}_anatomy.png")
        public_rep = {k: v for k, v in rep.items() if not k.startswith("_")}
        public_rep["plot_png"] = str(png_path)
        json_path = out_dir / f"{stem}_anatomy.json"
        json_path.write_text(json.dumps(public_rep, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(public_rep, ensure_ascii=False, indent=2))
    elif args.cmd == "snap":
        try:
            # A long plan can need more than the six highlights of the overview.
            rep, _, _ = analyze_audio(args.audio, max_drops=None if args.plan else 6)
            if args.plan:
                plan = json.loads(args.plan.read_text(encoding="utf-8"))
                snapped = snap_shotlist(plan, rep, tolerance_s=args.tolerance, min_shot_s=args.min_shot)
            else:
                durs = [float(x.strip()) for x in args.durations.split(",")]
                snapped = snap_cuts_to_drops(rep, durs, tolerance_s=args.tolerance, min_shot_s=args.min_shot)
        except (ValueError, TypeError, OverflowError, OSError, subprocess.CalledProcessError) as e:
            ps.error(str(e))
        txt = json.dumps(snapped, ensure_ascii=False, indent=2)
        if args.out:
            out_p = pathlib.Path(args.out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(txt + "\n", encoding="utf-8")
        print(txt)
    elif args.cmd == "cut":
        cuts = json.loads(pathlib.Path(args.cuts).read_text(encoding="utf-8"))
        if isinstance(cuts, dict) and "cuts" in cuts:
            cuts = cuts["cuts"]
        res = cut_audio_to_shots(
            args.audio,
            cuts,
            args.out_wav,
            out_mp3=args.out_mp3,
            target_lufs=args.lufs,
            xfade_s=args.xfade,
            atempo=args.atempo,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
