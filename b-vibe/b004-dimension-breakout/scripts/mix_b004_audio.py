#!/usr/bin/env python3
"""b004 Audio Mastering Engine: ACE-Step 1.5 Full-Power Bed + Real Recorded Glass/Metal Foley + Musical Pentatonic Shatter Notes.

Strictly enforces V5.2 "以画裁音 (Cut Audio to Picture)":
  - Aligns selected ACE-Step 1.5 128 BPM track's peak drop right onto t=6.5625s (Dimension Ascension Drop)
  - 0.00 - 5.625s (Low-dim blind grind): subtle low-pass claustrophobic filter (2200 Hz) + dull heavy metal thuds on brick hits
  - 5.625 - 6.5625s (Vacuum lift): crisp audio vacuum dip (-26 dB breath at 5.65-6.15s) + deep sub-bass inhale riser leading into 6.5625s
  - 6.5625 - 15.9375s (Elevated foresight & roof combo): full-spectrum blazing ACE-Step drop + real recorded glass shatters + ascending D-minor pentatonic crystal chime notes triggered at the EXACT millisecond of every brick shatter in physics_events.json!
  - 15.9375 - 19.50s (Order epilogue): resonant golden bell chord + gentle music swell tail + clean fade-out
  - EBU R128 broadcast loudness mastered to -14.0 LUFS / <= -1.5 dBTP
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

SR = 48000
DURATION_S = 19.50
N_SAMPLES = int(round(DURATION_S * SR))
FFMPEG = os.path.expanduser("~/bin/ffmpeg") if os.path.exists(os.path.expanduser("~/bin/ffmpeg")) else "ffmpeg"
SFX_IMPACT = Path("/home/runner/assistant-home/work/video-ops/bakeoff/sfx/impact-sounds/Audio")

# D minor pentatonic crystal scale (D4 -> A6) for euphoric breakout combo chimes
D_MINOR_PENTA_HZ = [
    293.66, 349.23, 392.00, 440.00, 523.25,
    587.33, 698.46, 783.99, 880.00, 1046.50,
    1174.66, 1396.91, 1567.98, 1760.00, 2093.00, 2349.32,
]


def load_stereo(path: Path) -> np.ndarray:
    """Decode any audio file to float32 stereo (N, 2) at 48kHz via FFmpeg."""
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-v", "error",
        "-i", str(path), "-ar", str(SR), "-ac", "2", "-f", "f32le", "pipe:1",
    ]
    raw = subprocess.check_output(cmd)
    arr = np.frombuffer(raw, dtype=np.float32)
    return arr.reshape(-1, 2).copy()


def synth_crystal_note(freq: float, dur: float = 0.42, gain: float = 0.22) -> np.ndarray:
    """Warm glassy celesta/marimba harmonic ping (NOT plastic raw sine!) with stereo shimmer."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    # Harmonic glass bell partials (1x, 2x, 3.01x, 4.98x) with fast metallic attack & smooth decay
    env1 = np.exp(-t * 9.5) * (1.0 - np.exp(-t * 420.0))
    env2 = np.exp(-t * 18.0) * (1.0 - np.exp(-t * 500.0))
    env3 = np.exp(-t * 32.0) * (1.0 - np.exp(-t * 600.0))
    s_l = (
        0.65 * np.sin(2 * np.pi * freq * t) * env1
        + 0.28 * np.sin(2 * np.pi * freq * 2.002 * t + 0.3) * env2
        + 0.14 * np.sin(2 * np.pi * freq * 3.007 * t) * env3
        + 0.08 * np.sin(2 * np.pi * freq * 5.01 * t) * env3
    )
    s_r = (
        0.65 * np.sin(2 * np.pi * freq * 1.0015 * t + 0.15) * env1
        + 0.28 * np.sin(2 * np.pi * freq * 1.998 * t) * env2
        + 0.14 * np.sin(2 * np.pi * freq * 2.994 * t + 0.4) * env3
        + 0.08 * np.sin(2 * np.pi * freq * 4.99 * t) * env3
    )
    out = np.stack([s_l, s_r], axis=1) * gain
    return out.astype(np.float32)


def synth_sub_riser(dur: float = 0.72, gain: float = 0.38) -> np.ndarray:
    """Tension vacuum reverse inhale riser leading cleanly into 6.5625s ascension drop."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    p = t / dur
    # Pitch sweeps smoothly from 52 Hz up to 220 Hz with exponential swell
    freq = 52.0 + 170.0 * (p ** 2.4)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    env = (p ** 2.6) * np.clip((1.0 - p) * 28.0, 0.0, 1.0)
    rng = np.random.default_rng(77)
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    sos = butter(3, [400, 4800], btype="band", fs=SR, output="sos")
    air = sosfilt(sos, noise) * (p ** 3.0) * 0.32
    sig = (np.sin(phase) * 0.75 + air) * env * gain
    return np.stack([sig, sig], axis=1).astype(np.float32)


def synth_sub_boom(dur: float = 1.10, f0: float = 92.0, f1: float = 34.0, gain: float = 0.55) -> np.ndarray:
    """Cinema IMAX sub-bass impact drop."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    freq = f1 + (f0 - f1) * np.exp(-t * 7.5)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    env = np.exp(-t * 3.6) * (1.0 - np.exp(-t * 240.0))
    sig = np.tanh(np.sin(phase) * 1.4) * env * gain
    return np.stack([sig, sig], axis=1).astype(np.float32)


def synth_golden_chord(dur: float = 3.2, gain: float = 0.24) -> np.ndarray:
    """Lush D minor 9 / golden resolution resonant shimmer chord for 15.9375s final clear."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    freqs = [146.83, 220.00, 293.66, 349.23, 440.00, 659.25]  # D3, A3, D4, F4, A4, E5
    out_l = np.zeros(n, dtype=np.float32)
    out_r = np.zeros(n, dtype=np.float32)
    env = np.exp(-t * 1.15) * (1.0 - np.exp(-t * 45.0))
    for i, f in enumerate(freqs):
        w = 0.35 if i < 2 else 0.18
        out_l += w * np.sin(2 * np.pi * f * (1.0 + 0.0012 * (i % 2)) * t)
        out_r += w * np.sin(2 * np.pi * f * (1.0 - 0.0012 * ((i + 1) % 2)) * t + 0.25)
    return (np.stack([out_l, out_r], axis=1) * env[:, None] * gain).astype(np.float32)


def add_at(buf: np.ndarray, clip: np.ndarray, t_s: float, gain: float = 1.0, pan: float = 0.0):
    """Mix clip into stereo buf at exact timestamp t_s with stereo pan (-1..+1)."""
    i0 = int(round(t_s * SR))
    if i0 >= len(buf) or i0 + len(clip) <= 0:
        return
    c0 = max(0, -i0)
    b0 = max(0, i0)
    length = min(len(clip) - c0, len(buf) - b0)
    if length <= 0:
        return
    g_l = gain * math.cos((pan + 1.0) * math.pi * 0.25) * 1.414
    g_r = gain * math.sin((pan + 1.0) * math.pi * 0.25) * 1.414
    buf[b0 : b0 + length, 0] += clip[c0 : c0 + length, 0] * g_l
    buf[b0 : b0 + length, 1] += clip[c0 : c0 + length, 1] * g_r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bgm", required=True, help="Path to chosen ACE-Step 1.5 FLAC/WAV")
    ap.add_argument("--events", required=True, help="Path to physics_events.json")
    ap.add_argument("--drop-src-s", type=float, default=6.5625, help="Timestamp in source BGM where main drop hits (will align to t=6.5625s)")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    bgm_raw = load_stereo(Path(args.bgm))
    with open(args.events, "r", encoding="utf-8") as f:
        ev_data = json.load(f)
    events = ev_data.get("events", [])

    # 1. Cut BGM to exact 19.50s picture timeline, aligning source drop to 6.5625s
    target_drop = 6.5625
    src_start = max(0.0, args.drop_src_s - target_drop)
    i_start = int(round(src_start * SR))
    bgm = np.zeros((N_SAMPLES, 2), dtype=np.float32)
    avail = min(N_SAMPLES, max(0, len(bgm_raw) - i_start))
    if avail > 0:
        bgm[:avail] = bgm_raw[i_start : i_start + avail]

    # Precompute muffled low-pass version (2000 Hz) for Phase 1 claustrophobic grind (0.0 - 5.625s)
    sos_lp = butter(4, 2000.0, btype="low", fs=SR, output="sos")
    bgm_lp = np.stack([sosfilt(sos_lp, bgm[:, 0]), sosfilt(sos_lp, bgm[:, 1])], axis=1).astype(np.float32)

    t_ax = np.arange(N_SAMPLES, dtype=np.float32) / SR
    # Smooth blend: muffled low-dim (0..5.625s) -> open full-spectrum blazing clarity (6.56..16.1s) -> warm soft outro (16.3..19.5s)
    open_mask = np.clip((t_ax - 6.35) / 0.25, 0.0, 1.0) * (1.0 - 0.65 * np.clip((t_ax - 16.10) / 0.75, 0.0, 1.0))
    bgm_shaped = bgm_lp * (1.0 - open_mask[:, None]) + bgm * open_mask[:, None]

    # Dynamic energy envelope:
    # - 0.00 - 5.50s: 0.72 tense groove
    # - 5.60 - 6.38s: vacuum dip down to 0.08! (breath pause for "往上看一眼")
    # - 6.50 - 15.90s: 1.08 full explosive drop!
    # - 15.95 - 19.50s: gentle warm pull-back to 0.62 -> clean fade-out over last 0.6s
    env = np.full(N_SAMPLES, 0.74, dtype=np.float32)
    # Dip into vacuum at 5.55 -> 5.72, hold till 6.28, snap back by 6.54
    for i in range(N_SAMPLES):
        t = i / SR
        if t < 0.08:
            env[i] = 0.74 * (t / 0.08)
        elif t < 5.52:
            env[i] = 0.74
        elif t < 5.70:
            p = (t - 5.52) / 0.18
            env[i] = 0.74 * (1.0 - p) + 0.07 * p
        elif t < 6.26:
            env[i] = 0.07
        elif t < 6.56:
            p = (t - 6.26) / 0.30
            env[i] = 0.07 + 1.00 * (p ** 1.6)
        elif t < 15.94:
            env[i] = 1.07
        elif t < 16.50:
            p = (t - 15.94) / 0.56
            env[i] = 1.07 * (1.0 - p) + 0.62 * p
        elif t < 18.85:
            env[i] = 0.62
        else:
            p = max(0.0, (DURATION_S - t) / 0.65)
            env[i] = 0.62 * (p ** 1.5)

    mix = bgm_shaped * env[:, None] * 0.78

    # 2. Load real recorded foley samples (Kenney CC0)
    sfx_metal = [load_stereo(SFX_IMPACT / f"impactMetal_heavy_00{i}.ogg") for i in range(5)]
    sfx_glass_m = [load_stereo(SFX_IMPACT / f"impactGlass_medium_00{i}.ogg") for i in range(5)]
    sfx_glass_h = [load_stereo(SFX_IMPACT / f"impactGlass_heavy_00{i}.ogg") for i in range(5)]
    sfx_punch = [load_stereo(SFX_IMPACT / f"impactPunch_heavy_00{i}.ogg") for i in range(3)]
    sfx_bell = [load_stereo(SFX_IMPACT / f"impactBell_heavy_00{i}.ogg") for i in range(3)]

    # 3. Trigger exact millisecond physics foley + ascending D-minor pentatonic crystal notes!
    last_shatter_t = -1.0
    last_dull_t = -1.0
    for idx, ev in enumerate(events):
        et = float(ev["t"])
        etype = ev.get("type", "")
        pan = float(((idx % 7) - 3) * 0.16)

        if etype == "brick_dull" and et - last_dull_t > 0.09:
            last_dull_t = et
            add_at(mix, sfx_metal[idx % len(sfx_metal)], et, gain=0.40, pan=pan)
        elif etype == "miss_fail":
            add_at(mix, sfx_punch[0], et, gain=0.68, pan=0.0)
            add_at(mix, synth_sub_boom(0.55, 78.0, 28.0, 0.45), et, gain=0.85, pan=0.0)
        elif etype == "paddle":
            ph = ev.get("phase", 1)
            if ph == 1:
                add_at(mix, sfx_metal[2], et, gain=0.22, pan=0.0)
            else:
                add_at(mix, synth_crystal_note(293.66, 0.22, 0.16), et, gain=0.85, pan=0.0)
        elif etype == "brick_shatter" and et - last_shatter_t > 0.065:
            last_shatter_t = et
            n_idx = int(ev.get("note", 0)) % len(D_MINOR_PENTA_HZ)
            freq = D_MINOR_PENTA_HZ[n_idx]
            tier = int(ev.get("tier", 1))
            # Layer real glass shatter + shimmering crystal musical note!
            g_clip = sfx_glass_h[idx % len(sfx_glass_h)] if tier == 2 else sfx_glass_m[idx % len(sfx_glass_m)]
            add_at(mix, g_clip, et, gain=0.22 if tier < 2 else 0.29, pan=pan)
            add_at(mix, synth_crystal_note(freq, dur=0.40, gain=0.19), et, gain=1.0, pan=-pan * 0.6)
        elif etype == "roof_breakthrough":
            add_at(mix, synth_sub_boom(0.85, 95.0, 36.0, 0.48), et, gain=1.0, pan=0.0)
            add_at(mix, sfx_bell[0], et, gain=0.36, pan=0.0)
        elif etype == "final_clear":
            add_at(mix, synth_sub_boom(1.35, 105.0, 32.0, 0.62), et, gain=1.0, pan=0.0)
            add_at(mix, sfx_glass_h[0], et, gain=0.45, pan=-0.25)
            add_at(mix, sfx_glass_h[2], et + 0.04, gain=0.40, pan=0.25)
            add_at(mix, sfx_bell[1], et, gain=0.42, pan=0.0)
            add_at(mix, synth_golden_chord(3.4, gain=0.28), et + 0.02, gain=1.0, pan=0.0)

    # 4. Choreographed Ascension Breath Riser (5.84 -> 6.5625s) & Drop Sub-Boom (6.5625s)
    add_at(mix, synth_sub_riser(0.72, gain=0.42), 5.8425, gain=1.0, pan=0.0)
    add_at(mix, synth_sub_boom(1.05, 96.0, 34.0, 0.58), 6.5625, gain=1.0, pan=0.0)
    add_at(mix, sfx_bell[2], 6.5625, gain=0.32, pan=0.0)

    # Soft limiter pre-master
    peak = float(np.max(np.abs(mix)))
    if peak > 0.92:
        mix = mix * (0.90 / peak)

    raw_wav = out_dir / "b004_mix_raw.wav"
    master_wav = out_dir / "b004_master_audio.wav"
    audition_mp3 = out_dir / "b004_audition.mp3"

    wavfile.write(raw_wav, SR, np.clip(mix, -1.0, 1.0))

    # 5. Exact broadcast mastering: measure integrated LUFS -> apply exact dB gain -> true-peak limiter (level=false!)
    import re
    def _measure(p_in: Path) -> tuple[float, float]:
        r = subprocess.run(
            [FFMPEG, "-hide_banner", "-i", str(p_in), "-af", "ebur128=peak=true", "-f", "null", "-"],
            capture_output=True, text=True,
        )
        lv = re.findall(r"I:\s+(-?[\d.]+)\s+LUFS", r.stderr)
        tv = re.findall(r"Peak:\s+(-?[\d.]+)\s+dBFS", r.stderr)
        return (float(lv[-1]) if lv else -16.0, float(tv[-1]) if tv else -1.0)

    cur_lufs, _ = _measure(raw_wav)
    gain_db = -14.0 - cur_lufs
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-v", "error",
        "-i", str(raw_wav),
        "-af", f"volume={gain_db:.2f}dB,alimiter=limit=0.84:level=false:attack=2:release=40",
        "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
        str(master_wav),
    ], check=True)

    # Final verification pass (trim +-0.2 dB if limiter shaved slightly)
    f_lufs, f_tp = _measure(master_wav)
    if abs(f_lufs - (-14.0)) > 0.35:
        adj = -14.0 - f_lufs
        tmp_w = out_dir / "_tmp_norm.wav"
        subprocess.run([
            FFMPEG, "-y", "-hide_banner", "-v", "error",
            "-i", str(master_wav),
            "-af", f"volume={adj:.2f}dB,alimiter=limit=0.84:level=false:attack=2:release=40",
            "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
            str(tmp_w),
        ], check=True)
        tmp_w.replace(master_wav)
        f_lufs, f_tp = _measure(master_wav)

    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-v", "error",
        "-i", str(master_wav),
        "-c:a", "libmp3lame", "-b:a", "192k",
        str(audition_mp3),
    ], check=True)

    print(f"[b004 AUDIO] Mastered -> {master_wav} | LUFS={f_lufs:.1f} | TP={f_tp:.2f} dBFS", flush=True)


if __name__ == "__main__":
    main()
