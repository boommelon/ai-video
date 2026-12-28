"""soundscape_v44.py — V4.4 Adaptive 4-Layer Cinema Soundscape DSP Engine (48kHz Stereo).

Reusable across all V4.4+ AI-video projects. Zero heavy external dependencies (NumPy + FFmpeg only).
Built-in -1.28f (-42.67ms) AAC priming compensation for frame-locked A/V sync.

Layers:
  Layer 1: Scene-Adaptive Sub-Drone (55Hz/82.4Hz) + Surface-Aware Air Bed (dark vs paper, 180ms xfade)
  Layer 2: Dynamic Rhythmic Pulse (muted kick + 16th L/R ping-pong tick, 0.50-0.56s pre-pivot vacuum)
  Layer 3: 4 V4.4 Physics/Morph Foley + V4.3 Cinema Transition Synthesizers (riser/sub_boom/whip_whoosh/...)
  Layer 4: Multiband Vocal Pocket + Dual Sidechain + True 2-pass EBU R128 loudnorm (-14.0 LUFS / -1.5 dBTP)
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
import wave
from typing import Any

import numpy as np

SR = 48000
FPS = 30
AAC_PRIMING_FRAMES = 1.28
AAC_PRIMING_SEC = AAC_PRIMING_FRAMES / FPS  # 0.042667s


def get_ffmpeg_bin() -> str:
    home_ff = os.path.expanduser("~/bin/ffmpeg")
    if os.path.isfile(home_ff) and os.access(home_ff, os.X_OK):
        return home_ff
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise FileNotFoundError("Neither ~/bin/ffmpeg nor system ffmpeg was found.")


# =============================================================================
# Core Zero-Phase FFT Filters & Audio I/O Helpers
# =============================================================================
def fft_lowpass(x: np.ndarray, cutoff_hz: float, sr: int = SR) -> np.ndarray:
    """Zero-phase FFT lowpass with smooth cosine roll-off."""
    n = len(x)
    if n == 0:
        return x.astype(np.float32)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    spec = np.fft.rfft(x)
    bw = max(30.0, cutoff_hz * 0.28)
    mask = np.clip(((cutoff_hz + bw) - freqs) / (2.0 * bw), 0.0, 1.0)
    mask = 0.5 - 0.5 * np.cos(np.pi * mask)
    return np.fft.irfft(spec * mask, n=n).astype(np.float32)


def fft_bandpass(x: np.ndarray, f_lo: float, f_hi: float, sr: int = SR) -> np.ndarray:
    """Zero-phase FFT bandpass with cosine skirts (compatible with mix_v43_audio.py)."""
    n = len(x)
    if n == 0:
        return x.astype(np.float32)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    spec = np.fft.rfft(x)
    bw_lo = max(20.0, f_lo * 0.25)
    bw_hi = max(40.0, f_hi * 0.20)
    m_lo = np.clip((freqs - (f_lo - bw_lo)) / (2.0 * bw_lo), 0.0, 1.0)
    m_hi = np.clip(((f_hi + bw_hi) - freqs) / (2.0 * bw_hi), 0.0, 1.0)
    mask = (0.5 - 0.5 * np.cos(np.pi * m_lo)) * (0.5 - 0.5 * np.cos(np.pi * m_hi))
    return np.fft.irfft(spec * mask, n=n).astype(np.float32)


def smooth_step_envelope(
    total_samples: int,
    segments: list[tuple[float, float, float]],
    xfade_s: float = 0.18,
    sr: int = SR,
) -> np.ndarray:
    """Build click-free piecewise-smooth control envelope from [(t0, t1, target_val), ...]."""
    raw = np.zeros(total_samples, dtype=np.float32)
    for t0, t1, val in segments:
        s0 = max(0, int(round(t0 * sr)))
        s1 = min(total_samples, int(round(t1 * sr)))
        if s1 > s0:
            raw[s0:s1] = float(val)
    win_n = max(16, int(round(xfade_s * sr)))
    # Pad edges by repeating boundary values so start/end never dip artificially to 0
    pad = win_n // 2
    padded = np.pad(raw, (pad, pad), mode="edge")
    kernel = 0.5 * (1.0 - np.cos(2.0 * np.pi * np.arange(win_n, dtype=np.float32) / win_n))
    kernel /= float(np.sum(kernel))
    n_fft = 1 << int(math.ceil(math.log2(len(padded) + win_n)))
    conv = np.fft.irfft(np.fft.rfft(padded, n_fft) * np.fft.rfft(kernel, n_fft), n_fft)
    start = pad + win_n // 2
    return conv[start : start + total_samples].astype(np.float32)


def write_wav_stereo(path: pathlib.Path | str, audio_lr: np.ndarray, sr: int = SR) -> None:
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if audio_lr.ndim == 1:
        audio_lr = np.stack([audio_lr, audio_lr], axis=1)
    clipped = np.clip(audio_lr, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(p), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def read_wav_stereo(path: pathlib.Path | str, sr: int = SR) -> np.ndarray:
    ff = get_ffmpeg_bin()
    raw = subprocess.run(
        [ff, "-loglevel", "error", "-i", str(path), "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    arr = np.frombuffer(raw, dtype=np.float32).copy()
    return arr.reshape(-1, 2)


def rms_dbfs(x: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(x, dtype=np.float64)) + 1e-18))
    return 20.0 * math.log10(max(rms, 1e-9))


def spectral_centroid_hz(x: np.ndarray, sr: int = SR) -> float:
    mono = x.mean(axis=1) if x.ndim == 2 else x
    if len(mono) < 64:
        return 0.0
    win = np.hanning(len(mono)).astype(np.float32)
    mag = np.abs(np.fft.rfft(mono * win))
    freqs = np.fft.rfftfreq(len(mono), d=1.0 / sr)
    denom = float(np.sum(mag))
    return float(np.sum(freqs * mag) / denom) if denom > 1e-12 else 0.0


# =============================================================================
# LAYER 1: Scene-Adaptive Sub-Drone + Surface-Aware Air Bed (Dark vs Paper)
# =============================================================================
def synth_layer1_adaptive_bed(
    total_samples: int,
    shots: list[dict[str, Any]],
    audio_drops: list[dict[str, float]],
    seed: int = 4401,
    xfade_s: float = 0.18,
) -> np.ndarray:
    """Returns stereo (N, 2) float32 adaptive Sub-Drone + Air Bed.
    - Dark surface: heavy 55Hz/82.4Hz beating Sub-Drone + 45-180Hz dark-room air rumble.
    - Paper surface: Sub-Drone ducks -9dB (0.35x), air opens to 260-1150Hz crisp paper room tone.
    - Pre-pivot audio_drops: clean vacuum cut (< -100 dBFS) with 45ms smooth cosine ramp.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(total_samples, dtype=np.float32) / SR

    # 1. Surface indicator envelope: 1.0 = dark, 0.0 = paper (180ms smooth crossfade)
    dark_segs = [
        (float(sh["t0"]), float(sh["t1"]), 1.0 if sh.get("surface", "dark") == "dark" else 0.0)
        for sh in shots
    ]
    if not dark_segs:
        dark_segs = [(0.0, total_samples / SR, 1.0)]
    dark_env = np.clip(smooth_step_envelope(total_samples, dark_segs, xfade_s=xfade_s), 0.0, 1.0)
    paper_env = 1.0 - dark_env

    # 2. Warm analog Sub-Drone (A1=55Hz + E2=82.41Hz + slow 0.14Hz binaural stereo drift)
    lfo = 0.5 + 0.5 * np.sin(2.0 * np.pi * 0.14 * t)
    sub_l = (
        0.58 * np.sin(2.0 * np.pi * 55.0 * t)
        + 0.28 * np.sin(2.0 * np.pi * 82.41 * t + 0.35 * lfo)
        + 0.14 * np.sin(2.0 * np.pi * 110.0 * t)
    )
    sub_r = (
        0.58 * np.sin(2.0 * np.pi * 55.12 * t + 0.2)
        + 0.28 * np.sin(2.0 * np.pi * 82.30 * t + 0.35 * (1.0 - lfo))
        + 0.14 * np.sin(2.0 * np.pi * 110.0 * t + 0.5)
    )
    sub_l = np.tanh(sub_l * 1.15).astype(np.float32)
    sub_r = np.tanh(sub_r * 1.15).astype(np.float32)

    # 3. Dual-band filtered noise crossfade (continuous resonant LPF sweep, zero-click)
    white_l = rng.normal(0.0, 1.0, total_samples).astype(np.float32)
    white_r = rng.normal(0.0, 1.0, total_samples).astype(np.float32)
    dark_air_l = fft_bandpass(white_l, 45.0, 180.0)
    dark_air_r = fft_bandpass(white_r, 45.0, 180.0)
    paper_air_l = fft_bandpass(white_l, 260.0, 1150.0)
    paper_air_r = fft_bandpass(white_r, 260.0, 1150.0)

    dark_air_l /= float(np.std(dark_air_l) + 1e-6)
    dark_air_r /= float(np.std(dark_air_r) + 1e-6)
    paper_air_l /= float(np.std(paper_air_l) + 1e-6)
    paper_air_r /= float(np.std(paper_air_r) + 1e-6)

    # Sub-Drone full on dark, -9dB (0.35x) on paper; air crossfades seamlessly
    sub_gain = 0.055 * (0.35 + 0.65 * dark_env)
    bed_l = sub_l * sub_gain + dark_air_l * (0.018 * dark_env) + paper_air_l * (0.012 * paper_env)
    bed_r = sub_r * sub_gain + dark_air_r * (0.018 * dark_env) + paper_air_r * (0.012 * paper_env)

    # 4. Pre-pivot Audio Drop vacuum gate (45ms smooth cosine skirt)
    drop_gate = np.ones(total_samples, dtype=np.float32)
    fade_n = int(0.045 * SR)
    for dr in audio_drops:
        s0 = max(0, int(round(dr["t0"] * SR)))
        s1 = min(total_samples, int(round(dr["t1"] * SR)))
        drop_gate[s0:s1] = 0.0
        if s0 > fade_n:
            ramp = 0.5 * (1.0 + np.cos(np.linspace(0, np.pi, fade_n, dtype=np.float32)))
            drop_gate[s0 - fade_n : s0] = np.minimum(drop_gate[s0 - fade_n : s0], ramp)
        if s1 + fade_n < total_samples:
            ramp = 0.5 * (1.0 - np.cos(np.linspace(0, np.pi, fade_n, dtype=np.float32)))
            drop_gate[s1 : s1 + fade_n] = np.minimum(drop_gate[s1 : s1 + fade_n], ramp)

    # Gentle 150ms fade-in/out at global edges
    edge_n = min(int(0.15 * SR), total_samples // 6)
    if edge_n > 0:
        fin = 0.5 * (1.0 - np.cos(np.linspace(0, np.pi, edge_n, dtype=np.float32)))
        drop_gate[:edge_n] *= fin
        drop_gate[-edge_n:] *= fin[::-1]

    return np.stack([bed_l * drop_gate, bed_r * drop_gate], axis=1).astype(np.float32)


# =============================================================================
# LAYER 2: Adaptive Rhythmic Pulse Engine (Tension-Driven, Vacuum-Gated)
# =============================================================================
def synth_layer2_dynamic_pulse(
    total_samples: int,
    tension_segments: list[tuple[float, float, float]],
    audio_drops: list[dict[str, float]],
    bpm: float = 116.0,
    seed: int = 4402,
) -> np.ndarray:
    """Returns stereo (N, 2) dynamic tension pulse:
    - Quarter-note muted sub-pulse kick enters when tension > 0.25.
    - 16th-note micro-clock tick (3.2kHz filtered ping, L/R ping-pong) enters when tension > 0.55.
    - Completely evacuates 0.50-0.56s before narrative pivot via `audio_drops` (< -100 dBFS).
    """
    rng = np.random.default_rng(seed)
    tension = np.clip(smooth_step_envelope(total_samples, tension_segments, xfade_s=0.35), 0.0, 1.0)
    out_l = np.zeros(total_samples, dtype=np.float32)
    out_r = np.zeros(total_samples, dtype=np.float32)

    beat_s = 60.0 / bpm
    step16_s = beat_s / 4.0

    # Pre-synthesize 1 muted pulse kick (140ms) and 1 micro-tick (28ms)
    n_kick = int(0.14 * SR)
    tk = np.arange(n_kick, dtype=np.float32) / SR
    fk = 38.0 + 36.0 * np.exp(-tk * 34.0)
    kick = (
        np.sin(2.0 * np.pi * np.cumsum(fk) / SR)
        * np.exp(-tk * 22.0)
        * np.clip(tk / 0.004, 0.0, 1.0)
    ).astype(np.float32)

    n_tick = int(0.028 * SR)
    tt = np.arange(n_tick, dtype=np.float32) / SR
    tick_noise = fft_bandpass(rng.normal(0.0, 1.0, n_tick).astype(np.float32), 2800.0, 6200.0)
    tick = (tick_noise * 0.7 + np.sin(2.0 * np.pi * 3400.0 * tt) * 0.3) * np.exp(-tt * 145.0)
    tick = (tick / (float(np.max(np.abs(tick))) + 1e-6)).astype(np.float32)

    total_s = total_samples / SR
    step_idx = 0
    while True:
        t_hit = step_idx * step16_s
        if t_hit >= total_s - 0.15:
            break
        s0 = int(round(t_hit * SR))
        lvl = float(tension[min(s0, total_samples - 1)])

        # Quarter-note palm-muted pulse
        if step_idx % 4 == 0 and lvl > 0.25:
            g = 0.075 * float(np.clip((lvl - 0.25) / 0.75, 0.0, 1.0))
            s1 = min(total_samples, s0 + n_kick)
            out_l[s0:s1] += kick[: s1 - s0] * g
            out_r[s0:s1] += kick[: s1 - s0] * g

        # 16th-note precision tick with subtle L/R stereo ping-pong
        if lvl > 0.55:
            accent = 1.0 if (step_idx % 4 == 0) else (0.65 if step_idx % 2 == 0 else 0.38)
            g = 0.028 * accent * float(np.clip((lvl - 0.55) / 0.45, 0.0, 1.0))
            pan_l = 0.72 if (step_idx % 2 == 0) else 0.42
            pan_r = 1.14 - pan_l
            s1 = min(total_samples, s0 + n_tick)
            out_l[s0:s1] += tick[: s1 - s0] * g * pan_l
            out_r[s0:s1] += tick[: s1 - s0] * g * pan_r

        step_idx += 1

    # Hard-clean vacuum gate on audio_drops (40ms smooth skirt)
    fade_n = int(0.040 * SR)
    for dr in audio_drops:
        s0 = max(0, int(round(dr["t0"] * SR)))
        s1 = min(total_samples, int(round(dr["t1"] * SR)))
        out_l[s0:s1] = 0.0
        out_r[s0:s1] = 0.0
        if s0 > fade_n:
            ramp = 0.5 * (1.0 + np.cos(np.linspace(0, np.pi, fade_n, dtype=np.float32)))
            out_l[s0 - fade_n : s0] *= ramp
            out_r[s0 - fade_n : s0] *= ramp
        if s1 + fade_n < total_samples:
            ramp = 0.5 * (1.0 - np.cos(np.linspace(0, np.pi, fade_n, dtype=np.float32)))
            out_l[s1 : s1 + fade_n] *= ramp
            out_r[s1 : s1 + fade_n] *= ramp

    return np.stack([out_l, out_r], axis=1).astype(np.float32)


# =============================================================================
# LAYER 3: V4.4 4 New Physics & Morphing Foley + V4.3 Cinema Transition SFX
# =============================================================================
def synth_v44_physics_sfx(
    kind: str, duration_s: float = 0.45, variant: int = 0
) -> tuple[np.ndarray, float]:
    """Returns (mono float32 signal, peak_offset_sec) for exact frame-locked placement."""
    rng = np.random.default_rng(900 + variant * 53 + sum(ord(c) for c in kind))
    jit = 1.0 + (0.03 if variant % 2 else -0.03)

    if kind == "dolly_airflow":
        # Z-Axis camera push/pull low-pressure airflow (45-240Hz gentle swell)
        dur = max(0.35, duration_s)
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        white = rng.normal(0.0, 1.0, n).astype(np.float32)
        low_air = fft_bandpass(white, 45.0, 220.0)
        mid_whoosh = fft_bandpass(white, 220.0, 620.0) * 0.25
        env = np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.65
        sig = (low_air + mid_whoosh) * env
        sig = (sig / (float(np.max(np.abs(sig))) + 1e-6)) * 0.34
        return sig.astype(np.float32), dur * 0.50

    if kind == "servo_microstep":
        # Precision stepper-motor whir + mechanical detent click (dial / architecture card lock)
        dur = max(0.18, duration_s)
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        u = t / dur
        steps = np.floor(u * 12.0) / 12.0
        f_inst = (1150.0 + 800.0 * steps) * jit
        phi = 2.0 * np.pi * np.cumsum(f_inst) / SR
        whir = (0.65 * np.sin(phi) + 0.25 * np.sin(2.0 * phi)) * (np.sin(np.pi * u) ** 0.8)
        t_det = dur * 0.88
        td = np.maximum(0.0, t - t_det)
        detent = (t >= t_det).astype(np.float32) * (
            np.sin(2.0 * np.pi * 2600.0 * jit * td) * np.exp(-td * 170.0) * 0.85
            + np.sin(2.0 * np.pi * 240.0 * td) * np.exp(-td * 65.0) * 0.65
        )
        sig = whir * 0.32 + detent * 0.72
        sig = (sig / (float(np.max(np.abs(sig))) + 1e-6)) * 0.38
        return sig.astype(np.float32), t_det

    if kind == "morph_elastic_charge":
        # Shape Morphing elastic stretch + resonant charge + magnetic lock-in snap
        dur = max(0.38, duration_s)
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        t_lock = dur * 0.78
        u = np.clip(t / t_lock, 0.0, 1.0)

        f_body = (140.0 * jit) * (3.15 ** (u ** 1.5))
        phi = 2.0 * np.pi * np.cumsum(f_body) / SR
        body = (
            (0.7 * np.sin(phi) + 0.3 * np.tanh(1.8 * np.sin(1.5 * phi)))
            * (u ** 1.3)
            * (t <= t_lock)
        )
        white = rng.normal(0.0, 1.0, n).astype(np.float32)
        pull_air = fft_bandpass(white, 480.0, 2200.0) * (u ** 1.8) * (t <= t_lock) * 0.45

        tl = np.maximum(0.0, t - t_lock)
        mask_l = (t >= t_lock).astype(np.float32)
        snap = mask_l * (
            np.sin(2.0 * np.pi * (1850.0 * jit) * tl) * np.exp(-tl * 110.0) * 0.75
            + np.sin(2.0 * np.pi * 115.0 * tl) * np.exp(-tl * 38.0) * 0.90
        )
        sig = body * 0.55 + pull_air + snap * 0.95
        sig = (sig / (float(np.max(np.abs(sig))) + 1e-6)) * 0.48
        return sig.astype(np.float32), t_lock

    if kind == "data_stream_grains":
        # High-frequency granular data ticks whose density follows S-curve stroke velocity
        dur = max(0.30, duration_s)
        n = int(round(dur * SR))
        sig = np.zeros(n, dtype=np.float32)
        n_grains = 18
        for k in range(n_grains):
            u = (k + 0.5) / n_grains
            t_g = dur * (0.5 + 0.46 * math.copysign(abs(2 * u - 1) ** 0.65, 2 * u - 1))
            s0 = int(round(t_g * SR))
            g_len = int(0.014 * SR)
            tg = np.arange(g_len, dtype=np.float32) / SR
            fg = (3200.0 + 3800.0 * rng.random()) * jit
            grain = np.sin(2.0 * np.pi * fg * tg) * np.exp(-tg * 260.0)
            s1 = min(n, s0 + g_len)
            if s1 > s0:
                sig[s0:s1] += grain[: s1 - s0] * (0.55 + 0.45 * math.sin(math.pi * u))
        sig = (sig / (float(np.max(np.abs(sig))) + 1e-6)) * 0.26
        return sig.astype(np.float32), dur * 0.50

    raise ValueError(f"Unknown V4.4 SFX kind: {kind}")


def synth_v43_transition_sfx(kind: str, variant: int = 0) -> tuple[np.ndarray, float]:
    """V4.3 Cinema Transition Synthesizers (riser_sweep, sub_boom, whip_whoosh, paper_rip, shutter_slam)."""
    rng = np.random.default_rng(300 + variant * 47 + sum(ord(c) for c in kind))
    pitch_jit = 1.0 + (0.035 if variant % 2 else -0.035)

    if kind == "riser_sweep":
        dur = 0.38
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        u = t / dur
        white = rng.normal(0.0, 1.0, n).astype(np.float32)
        n_bands = 20
        f_centers = np.geomspace(240.0 * pitch_jit, 3800.0 * pitch_jit, n_bands)
        swept = np.zeros(n, dtype=np.float32)
        for idx, fc in enumerate(f_centers):
            t_center = (idx / (n_bands - 1)) * 0.355
            win = np.exp(-0.5 * ((t - t_center) / 0.048) ** 2).astype(np.float32)
            swept += fft_bandpass(white, fc * 0.78, fc * 1.28) * win
        f_shimmer = (130.0 * pitch_jit) * (4.0 ** (u ** 1.35))
        shimmer = np.sin(2.0 * np.pi * np.cumsum(f_shimmer) / SR).astype(np.float32) * 0.22
        swell = np.where(
            t <= 0.365,
            np.power(np.clip(t / 0.365, 0.0, 1.0), 2.5),
            np.clip((dur - t) / (dur - 0.365), 0.0, 1.0) ** 1.6,
        ).astype(np.float32)
        sig = (swept * 0.72 + shimmer) * swell
        sig = (sig / (float(np.max(np.abs(sig))) + 1e-6)) * 0.42
        return sig.astype(np.float32), 0.365

    if kind == "sub_boom":
        dur = 0.58
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        f_inst = 32.0 + 33.0 * np.exp(-t * 13.5)
        sub = np.tanh(1.55 * np.sin(2.0 * np.pi * np.cumsum(f_inst) / SR)) * np.exp(-t * 5.8)
        f_atk = 68.0 + 122.0 * np.exp(-t * 120.0)
        punch = np.sin(2.0 * np.pi * np.cumsum(f_atk) / SR) * np.exp(-t * 48.0) * 0.55
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        thump_air = fft_bandpass(noise, 70.0, 320.0) * np.exp(-t * 36.0) * 0.38
        atk = np.clip(t / 0.003, 0.0, 1.0)
        tail = np.clip((dur - t) / 0.04, 0.0, 1.0)
        sig = (sub * 0.92 + punch + thump_air) * atk * tail
        sig = (sig / (float(np.max(np.abs(sig))) + 1e-6)) * 0.72
        return sig.astype(np.float32), 0.008

    if kind == "whip_whoosh":
        dur = 0.28
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        t_peak = 0.115
        white = rng.normal(0.0, 1.0, n).astype(np.float32)
        n_bands = 16
        f_low = 280.0 * pitch_jit
        f_high = 2500.0 * pitch_jit
        swept = np.zeros(n, dtype=np.float32)
        for idx in range(n_bands):
            t_c = (idx / (n_bands - 1)) * dur
            dist = abs(t_c - t_peak) / (t_peak if t_c <= t_peak else (dur - t_peak))
            fc = f_low + (f_high - f_low) * ((1.0 - np.clip(dist, 0.0, 1.0)) ** 1.45)
            win = np.exp(-0.5 * ((t - t_c) / 0.032) ** 2).astype(np.float32)
            swept += fft_bandpass(white, fc * 0.65, fc * 1.45) * win
        doppler_f = 180.0 + 420.0 * np.exp(-0.5 * ((t - t_peak) / 0.045) ** 2)
        core = np.sin(2.0 * np.pi * np.cumsum(doppler_f) / SR).astype(np.float32) * 0.18
        env = np.where(
            t <= t_peak,
            np.sin(0.5 * np.pi * np.clip(t / t_peak, 0.0, 1.0)) ** 1.7,
            np.cos(0.5 * np.pi * np.clip((t - t_peak) / (dur - t_peak), 0.0, 1.0)) ** 1.4,
        ).astype(np.float32)
        sig = (swept * 0.85 + core) * env
        sig = (sig / (float(np.max(np.abs(sig))) + 1e-6)) * 0.50
        return sig.astype(np.float32), t_peak

    if kind == "paper_rip":
        dur = 0.34
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        white = rng.normal(0.0, 1.0, n).astype(np.float32)
        mod_rate = 58.0 * pitch_jit
        jitter_phase = 2.0 * np.pi * mod_rate * t + 1.8 * np.sin(2.0 * np.pi * 17.0 * t)
        granules = np.clip(0.45 + 0.55 * (np.sin(jitter_phase) ** 3), 0.08, 1.0).astype(np.float32)
        hf_tear = fft_bandpass(white, 2600.0, 8500.0) * granules
        mf_tear = fft_bandpass(white, 1100.0, 3200.0) * (0.65 + 0.35 * granules)
        lf_sheet = fft_bandpass(white, 180.0, 460.0) * (0.7 + 0.3 * np.sin(2.0 * np.pi * 24.0 * t))
        env = np.where(
            t <= 0.085,
            np.power(np.clip(t / 0.085, 0.0, 1.0), 0.75),
            np.exp(-(t - 0.085) * 7.8) * np.clip((dur - t) / 0.04, 0.0, 1.0),
        ).astype(np.float32)
        sig = (hf_tear * 0.95 + mf_tear * 0.75 + lf_sheet * 0.58) * env
        sig = (sig / (float(np.max(np.abs(sig))) + 1e-6)) * 0.48
        return sig.astype(np.float32), 0.085

    if kind == "shutter_slam":
        dur = 0.20
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        white = rng.normal(0.0, 1.0, n).astype(np.float32)
        blade_imp = fft_bandpass(white, 2200.0, 9500.0) * np.exp(-t * 145.0) * 0.95
        ring = (
            0.45 * np.sin(2.0 * np.pi * (2780.0 * pitch_jit) * t) * np.exp(-t * 95.0)
            + 0.30 * np.sin(2.0 * np.pi * (4920.0 * pitch_jit) * t) * np.exp(-t * 130.0)
        ).astype(np.float32)
        f_thud = 58.0 + 102.0 * np.exp(-t * 75.0)
        thud = np.sin(2.0 * np.pi * np.cumsum(f_thud) / SR).astype(np.float32) * np.exp(-t * 28.0) * 0.85
        sig = (blade_imp + ring + thud) * np.clip((dur - t) / 0.02, 0.0, 1.0)
        sig = (sig / (float(np.max(np.abs(sig))) + 1e-6)) * 0.52
        return sig.astype(np.float32), 0.005

    raise ValueError(f"Unknown V4.3 SFX kind: {kind}")


V44_SFX_KINDS = frozenset(
    {"dolly_airflow", "servo_microstep", "morph_elastic_charge", "data_stream_grains"}
)
V43_SFX_KINDS = frozenset(
    {"riser_sweep", "sub_boom", "whip_whoosh", "paper_rip", "shutter_slam"}
)


def synth_sfx(kind: str, duration_s: float = 0.45, variant: int = 0) -> tuple[np.ndarray, float]:
    """Unified SFX factory dispatching V4.4 physics/morph and V4.3 transition synthesizers."""
    if kind in V44_SFX_KINDS:
        return synth_v44_physics_sfx(kind, duration_s=duration_s, variant=variant)
    if kind in V43_SFX_KINDS:
        return synth_v43_transition_sfx(kind, variant=variant)
    raise ValueError(f"Unknown SFX kind: {kind}")


def render_layer3_foley(
    total_samples: int,
    events: list[dict[str, Any]],
    apply_aac_priming: bool = True,
) -> np.ndarray:
    """Place SFX events onto a stereo (N, 2) bus with -1.28f AAC priming compensation.

    Each event dict:
      - kind: SFX name (V4.4 or V4.3)
      - t_peak: target visual peak/hit time in seconds
      - gain: optional amplitude multiplier (default 1.0)
      - duration_s: optional duration for V4.4 SFX (default 0.45)
      - variant: optional integer seed variant (default 0)
      - pan: optional stereo pan in [-1.0, 1.0] (default 0.0)
    """
    out_l = np.zeros(total_samples, dtype=np.float32)
    out_r = np.zeros(total_samples, dtype=np.float32)
    priming_s = AAC_PRIMING_SEC if apply_aac_priming else 0.0

    for idx, ev in enumerate(events):
        kind = str(ev["kind"])
        t_peak = float(ev["t_peak"])
        gain = float(ev.get("gain", 1.0))
        dur_s = float(ev.get("duration_s", 0.45))
        variant = int(ev.get("variant", idx))
        pan = float(np.clip(ev.get("pan", 0.0), -1.0, 1.0))

        sig, peak_off = synth_sfx(kind, duration_s=dur_s, variant=variant)
        t_start = t_peak - peak_off - priming_s
        s0 = int(round(t_start * SR))
        src_start = 0
        if s0 < 0:
            src_start = -s0
            s0 = 0
        if src_start >= len(sig) or s0 >= total_samples:
            continue
        copy_n = min(len(sig) - src_start, total_samples - s0)
        chunk = sig[src_start : src_start + copy_n] * gain

        # Constant-power stereo pan law
        angle = (pan + 1.0) * 0.25 * math.pi
        g_l = math.cos(angle) * math.sqrt(2.0) * 0.7071
        g_r = math.sin(angle) * math.sqrt(2.0) * 0.7071
        out_l[s0 : s0 + copy_n] += chunk * g_l
        out_r[s0 : s0 + copy_n] += chunk * g_r

    return np.stack([out_l, out_r], axis=1).astype(np.float32)


# =============================================================================
# LAYER 4: Multiband Vocal Pocket + Dual Sidechain + True 2-pass EBU R128
# =============================================================================
def measure_loudnorm_stats(
    wav_path: pathlib.Path | str,
    target_i: float = -14.0,
    target_tp: float = -1.5,
    target_lra: float = 7.0,
) -> dict[str, float]:
    """Run ffmpeg loudnorm Pass 1 analysis and parse JSON metrics."""
    ff = get_ffmpeg_bin()
    proc = subprocess.run(
        [
            ff,
            "-hide_banner",
            "-i",
            str(wav_path),
            "-af",
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    stderr = proc.stderr
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr, re.DOTALL)
    if not m:
        raise RuntimeError(f"Failed to parse loudnorm JSON from ffmpeg stderr:\n{stderr[-800:]}")
    raw = json.loads(m.group(0))
    return {
        "input_i": float(raw["input_i"]),
        "input_tp": float(raw["input_tp"]),
        "input_lra": float(raw["input_lra"]),
        "input_thresh": float(raw["input_thresh"]),
        "target_offset": float(raw["target_offset"]),
    }


def measure_ebur128_and_astats(wav_path: pathlib.Path | str) -> dict[str, float]:
    """Run ffmpeg ebur128 (with true peak) and astats to audit loudness, TP, LRA, and clipping."""
    ff = get_ffmpeg_bin()
    p1 = subprocess.run(
        [
            ff,
            "-hide_banner",
            "-i",
            str(wav_path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    s1 = p1.stderr
    # Parse final summary block of ebur128
    m_i = re.search(r"Integrated loudness:\s*\n\s*I:\s*([-\d.]+)\s*LUFS", s1)
    m_lra = re.search(r"Loudness range:\s*\n\s*LRA:\s*([-\d.]+)\s*LU", s1)
    m_tp = re.search(r"True peak:\s*\n\s*Peak:\s*([-\d.]+)\s*dBFS", s1)

    p2 = subprocess.run(
        [
            ff,
            "-hide_banner",
            "-i",
            str(wav_path),
            "-af",
            "astats=metadata=0:reset=0",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    s2 = p2.stderr
    m_peak = re.search(r"Overall\s.*?Peak level dB:\s*([-\d.]+)", s2, re.DOTALL)
    m_flat = re.search(r"Overall\s.*?Flat factor:\s*([-\d.]+)", s2, re.DOTALL)
    m_rms = re.search(r"Overall\s.*?RMS level dB:\s*([-\d.]+)", s2, re.DOTALL)

    return {
        "integrated_lufs": float(m_i.group(1)) if m_i else float("nan"),
        "lra_lu": float(m_lra.group(1)) if m_lra else float("nan"),
        "true_peak_dbtp": float(m_tp.group(1)) if m_tp else float("nan"),
        "astats_peak_db": float(m_peak.group(1)) if m_peak else float("nan"),
        "astats_rms_db": float(m_rms.group(1)) if m_rms else float("nan"),
        "astats_flat_factor": float(m_flat.group(1)) if m_flat else 0.0,
    }


def mix_soundscape_v44(
    out_wav: pathlib.Path | str,
    bed_lr: np.ndarray,
    pulse_lr: np.ndarray,
    foley_lr: np.ndarray,
    voice_wav: pathlib.Path | str | None = None,
    target_i: float = -14.0,
    target_tp: float = -1.5,
    target_lra: float = 7.0,
    work_dir: pathlib.Path | str | None = None,
) -> dict[str, Any]:
    """Master 4-layer V4.4 soundscape with Multiband Vocal Pocket + 2-pass EBU R128 loudnorm.

    If `voice_wav` is provided, applies independent Multiband Vocal Pocket EQ + dual sidechain
    ducking to Layer 1 (bed) and Layer 2 (pulse) before 4-bus summing and 2-pass loudnorm.
    """
    ff = get_ffmpeg_bin()
    out_path = pathlib.Path(out_wav)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    tmp_ctx = tempfile.TemporaryDirectory(prefix="v44_soundscape_") if work_dir is None else None
    wdir = pathlib.Path(tmp_ctx.name) if tmp_ctx is not None else pathlib.Path(work_dir)
    wdir.mkdir(parents=True, exist_ok=True)

    try:
        bed_path = wdir / "layer1_bed.wav"
        pulse_path = wdir / "layer2_pulse.wav"
        foley_path = wdir / "layer3_foley.wav"
        pre_norm_path = wdir / "pre_loudnorm_v44.wav"

        write_wav_stereo(bed_path, bed_lr, sr=SR)
        write_wav_stereo(pulse_path, pulse_lr, sr=SR)
        write_wav_stereo(foley_path, foley_lr, sr=SR)

        if voice_wav is not None:
            fc = (
                "[0:a]asplit=3[vmain][vsc1][vsc2];"
                "[1:a]equalizer=f=320:t=q:w=1.2:g=-2.2,"
                "equalizer=f=2600:t=q:w=1.0:g=-3.5[bed_eq];"
                "[bed_eq][vsc1]sidechaincompress=threshold=0.022:ratio=2.8:attack=35:release=650:makeup=1[bed_duck];"
                "[2:a]equalizer=f=2800:t=q:w=1.1:g=-4.5,"
                "equalizer=f=360:t=q:w=1.3:g=-2.0[pulse_eq];"
                "[pulse_eq][vsc2]sidechaincompress=threshold=0.025:ratio=3.5:attack=18:release=320:makeup=1[pulse_duck];"
                "[vmain][bed_duck][pulse_duck][3:a]amix=inputs=4:duration=first:dropout_transition=0:normalize=0,"
                "alimiter=limit=0.95:attack=3:release=40[pre_norm]"
            )
            subprocess.run(
                [
                    ff,
                    "-y",
                    "-loglevel",
                    "error",
                    "-i",
                    str(voice_wav),
                    "-i",
                    str(bed_path),
                    "-i",
                    str(pulse_path),
                    "-i",
                    str(foley_path),
                    "-filter_complex",
                    fc,
                    "-map",
                    "[pre_norm]",
                    "-ar",
                    str(SR),
                    "-ac",
                    "2",
                    str(pre_norm_path),
                ],
                check=True,
            )
        else:
            fc = (
                "[0:a]equalizer=f=320:t=q:w=1.2:g=-2.2,equalizer=f=2600:t=q:w=1.0:g=-3.5[bed_eq];"
                "[1:a]equalizer=f=2800:t=q:w=1.1:g=-4.5,equalizer=f=360:t=q:w=1.3:g=-2.0[pulse_eq];"
                "[bed_eq][pulse_eq][2:a]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,"
                "alimiter=limit=0.95:attack=3:release=40[pre_norm]"
            )
            subprocess.run(
                [
                    ff,
                    "-y",
                    "-loglevel",
                    "error",
                    "-i",
                    str(bed_path),
                    "-i",
                    str(pulse_path),
                    "-i",
                    str(foley_path),
                    "-filter_complex",
                    fc,
                    "-map",
                    "[pre_norm]",
                    "-ar",
                    str(SR),
                    "-ac",
                    "2",
                    str(pre_norm_path),
                ],
                check=True,
            )

        # Pass 1 measurement -> Pass 2 linear=true EBU R128 loudnorm
        stats = measure_loudnorm_stats(
            pre_norm_path, target_i=target_i, target_tp=target_tp, target_lra=target_lra
        )
        ln_filter = (
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
            f"measured_I={stats['input_i']:.2f}:"
            f"measured_TP={stats['input_tp']:.2f}:"
            f"measured_LRA={stats['input_lra']:.2f}:"
            f"measured_thresh={stats['input_thresh']:.2f}:"
            f"offset={stats['target_offset']:.2f}:"
            f"linear=true:print_format=summary"
        )
        subprocess.run(
            [
                ff,
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(pre_norm_path),
                "-af",
                ln_filter,
                "-ar",
                str(SR),
                "-ac",
                "2",
                str(out_path),
            ],
            check=True,
        )
        audit = measure_ebur128_and_astats(out_path)
        return {"pre_norm_stats": stats, "audit": audit, "out_wav": str(out_path)}
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


# =============================================================================
# Built-in 15-Second Self-Test Suite (`--self-test`)
# =============================================================================
def _synth_mock_voice(total_samples: int, audio_drops: list[dict[str, float]], seed: int = 4499) -> np.ndarray:
    """Synthesize a speech-like formant vocal track (130-260Hz F0 + 600/2400Hz formants)
    with natural syllable cadence and breath pause during `audio_drops`."""
    rng = np.random.default_rng(seed)
    t = np.arange(total_samples, dtype=np.float32) / SR
    f0 = 148.0 + 26.0 * np.sin(2.0 * np.pi * 0.45 * t) + 12.0 * np.sin(2.0 * np.pi * 1.9 * t)
    phi = 2.0 * np.pi * np.cumsum(f0) / SR
    glottal = np.tanh(2.2 * np.sin(phi)) * 0.55 + 0.30 * np.sin(2.0 * phi) + 0.15 * np.sin(3.0 * phi)
    breath = fft_bandpass(rng.normal(0.0, 1.0, total_samples).astype(np.float32), 1800.0, 4800.0) * 0.12
    voiced = fft_bandpass(glottal.astype(np.float32), 110.0, 3200.0) + breath

    # Syllable amplitude modulation (~3.8 Hz) with natural phrase gaps
    syllable = np.clip(0.55 + 0.55 * np.sin(2.0 * np.pi * 3.8 * t), 0.0, 1.0) ** 1.3
    gate = np.ones(total_samples, dtype=np.float32)
    fade_n = int(0.035 * SR)
    for dr in audio_drops:
        s0 = max(0, int(round(dr["t0"] * SR)))
        s1 = min(total_samples, int(round(dr["t1"] * SR)))
        gate[s0:s1] = 0.0
        if s0 > fade_n:
            gate[s0 - fade_n : s0] *= 0.5 * (1.0 + np.cos(np.linspace(0, np.pi, fade_n, dtype=np.float32)))
        if s1 + fade_n < total_samples:
            gate[s1 : s1 + fade_n] *= 0.5 * (1.0 - np.cos(np.linspace(0, np.pi, fade_n, dtype=np.float32)))

    sig = voiced * syllable * gate
    sig = (sig / (float(np.sqrt(np.mean(sig ** 2)) + 1e-6))) * 0.14
    return np.stack([sig, sig], axis=1).astype(np.float32)


def run_self_test(out_path: str = "/tmp/v44_soundscape_selftest.wav") -> int:
    dur_s = 15.0
    total_samples = int(round(dur_s * SR))

    shots = [
        {"id": "S1_dark_hook", "t0": 0.0, "t1": 5.0, "surface": "dark"},
        {"id": "S2_paper_analysis", "t0": 5.0, "t1": 10.0, "surface": "paper"},
        {"id": "S3_dark_climax", "t0": 10.0, "t1": 15.0, "surface": "dark"},
    ]
    audio_drops = [{"t0": 9.46, "t1": 10.00}]  # 0.54s pre-pivot vacuum
    tension_segments = [
        (0.0, 2.5, 0.20),
        (2.5, 5.0, 0.52),
        (5.0, 9.46, 0.88),
        (10.0, 15.0, 0.85),
    ]
    sfx_events = [
        {"kind": "dolly_airflow", "t_peak": 1.60, "duration_s": 0.55, "gain": 0.90},
        {"kind": "servo_microstep", "t_peak": 3.40, "duration_s": 0.28, "gain": 0.85, "pan": -0.25},
        {"kind": "whip_whoosh", "t_peak": 5.00, "gain": 0.90},
        {"kind": "morph_elastic_charge", "t_peak": 6.80, "duration_s": 0.48, "gain": 0.95},
        {"kind": "data_stream_grains", "t_peak": 8.10, "duration_s": 0.45, "gain": 0.90, "pan": 0.20},
        # Pre-pivot vacuum at 9.46..10.00s -> impact boom lands cleanly on 10.00s!
        {"kind": "riser_sweep", "t_peak": 9.38, "gain": 0.85},
        {"kind": "sub_boom", "t_peak": 10.02, "gain": 0.95},
        {"kind": "morph_elastic_charge", "t_peak": 12.60, "duration_s": 0.50, "gain": 0.90},
    ]

    bed_lr = synth_layer1_adaptive_bed(total_samples, shots, audio_drops)
    pulse_lr = synth_layer2_dynamic_pulse(total_samples, tension_segments, audio_drops, bpm=116.0)
    foley_lr = render_layer3_foley(total_samples, sfx_events, apply_aac_priming=True)

    # Check dark vs paper spectral centroid contrast on Layer 1 Bed
    dark_slice = bed_lr[int(1.0 * SR) : int(4.2 * SR)]
    paper_slice = bed_lr[int(5.6 * SR) : int(8.8 * SR)]
    c_dark = spectral_centroid_hz(dark_slice)
    c_paper = spectral_centroid_hz(paper_slice)
    centroid_diff = c_paper - c_dark

    # Check pre-pivot drop silence depth on Layer 1 + Layer 2 inside [9.50, 9.96]
    d0 = int(9.50 * SR)
    d1 = int(9.96 * SR)
    bed_pulse_drop_db = rms_dbfs(bed_lr[d0:d1] + pulse_lr[d0:d1])

    with tempfile.TemporaryDirectory(prefix="v44_selftest_") as td:
        voice_wav = pathlib.Path(td) / "mock_voice.wav"
        write_wav_stereo(voice_wav, _synth_mock_voice(total_samples, audio_drops), sr=SR)
        res = mix_soundscape_v44(
            out_wav=out_path,
            bed_lr=bed_lr,
            pulse_lr=pulse_lr,
            foley_lr=foley_lr,
            voice_wav=voice_wav,
            work_dir=td,
        )

    final_audio = read_wav_stereo(out_path)
    max_abs = float(np.max(np.abs(final_audio)))
    clipped_samples = int(np.sum(np.abs(final_audio) >= 0.9999))
    audit = res["audit"]

    checks = {
        "lufs_in_range (-14.0 +/- 0.5)": -14.5 <= audit["integrated_lufs"] <= -13.5,
        "true_peak_le_-1.5_dBTP": audit["true_peak_dbtp"] <= -1.45,
        "zero_clipping": clipped_samples == 0 and max_abs < 0.99,
        "drop_vacuum_lt_-60_dBFS": bed_pulse_drop_db < -60.0,
        "surface_centroid_diff_ge_120Hz": centroid_diff >= 120.0,
    }
    all_ok = all(checks.values())

    print("=== V4.4 SOUNDSCAPE SELF-TEST REPORT ===")
    print(f"Output WAV           : {out_path} ({dur_s:.1f}s, {SR}Hz stereo)")
    print(f"Integrated Loudness  : {audit['integrated_lufs']:.2f} LUFS  (target -14.0 +/- 0.5)")
    print(f"True Peak            : {audit['true_peak_dbtp']:.2f} dBTP  (limit <= -1.50 dBTP)")
    print(f"Loudness Range (LRA) : {audit['lra_lu']:.2f} LU")
    print(f"astats Peak / RMS    : {audit['astats_peak_db']:.2f} dB / {audit['astats_rms_db']:.2f} dB")
    print(f"Max Sample / Clipped : {max_abs:.5f} / {clipped_samples} samples")
    print(f"Dark vs Paper Bed SC : dark={c_dark:.1f} Hz, paper={c_paper:.1f} Hz, diff=+{centroid_diff:.1f} Hz")
    print(f"Drop Vacuum (L1+L2)  : {bed_pulse_drop_db:.2f} dBFS  (limit < -60.0 dBFS)")
    for k, ok in checks.items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {k}")
    print(f"OVERALL              : {'PASS' if all_ok else 'FAIL'}")
    return 0 if all_ok else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="V4.4 Adaptive 4-Layer Cinema Soundscape DSP Engine")
    parser.add_argument("--self-test", action="store_true", help="Generate 15s test soundscape and run FFmpeg ebur128/astats checks")
    parser.add_argument("--out", default="/tmp/v44_soundscape_selftest.wav", help="Output WAV path for --self-test")
    args = parser.parse_args()
    if args.self_test:
        raise SystemExit(run_self_test(args.out))
    parser.print_help()


if __name__ == "__main__":
    main()
