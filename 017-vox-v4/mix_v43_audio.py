"""V4.3 Cinema-Impact Acoustic Mix Engine for 017-vox-v4.

Builds strictly on V4.2 Route A foundation (NEVER re-runs TTS, NEVER modifies V4.2 artifacts):
1. Reuses `audio/v42_segs/*.wav` with per-segment active RMS leveling (`target_rms=0.148`).
2. Preserves V4.2 Broadcast SM7B vocal chain, `-52 dBFS` warm room tone, `0.56s` pre-pivot
   Audio Drop, and BGM 2-4kHz vocal pocket + smooth sidechaincompress.
3. Adds 5 cinema transition DSP synthesizers:
   - `riser_sweep`  (0.38s resonant bandpass upward inhale sweep, peak 1f before cut)
   - `sub_boom`     (65Hz -> 32Hz cinematic low-frequency impact boom on cut/impact frame)
   - `whip_whoosh`  (Doppler frequency-swept high-speed whip pan aligned to peak velocity)
   - `paper_rip`    (high-frequency fibrous tearing crackle + mid-low paper sheet vibration)
   - `shutter_slam` (high-craft mechanical shutter / guillotine blade slam + housing thud)
4. Places precision `riser + hit/rip/whoosh/slam` transition combos across the 14 shots
   (with `-1.28f` AAC priming compensation) and emits `public/mix_017_vox_v43.wav`
   (2-pass loudnorm targeting `-14.0 LUFS`, `TP <= -1.5 dBTP`) + `src/timeline_v43.json`.
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import re
import subprocess
import wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
AI_VIDEO = ROOT.parent
SEG_DIR = ROOT / "audio/v42_segs"
FF = os.path.expanduser("~/bin/ffmpeg")
SR = 48000
FPS = 30
AAC_PRIMING_FRAMES = 1.28


def read_wav_mono(path: pathlib.Path, sr: int = SR) -> np.ndarray:
    raw = subprocess.run(
        [FF, "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def write_wav_stereo(path: pathlib.Path, audio_lr: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(audio_lr, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def trim_silence_with_offset(
    x: np.ndarray, thresh: float = 0.011, pad_s: float = 0.03
) -> tuple[np.ndarray, float, float]:
    idx = np.where(np.abs(x) > thresh)[0]
    if len(idx) == 0:
        return x, 0.0, len(x) / SR
    pad = int(pad_s * SR)
    lo = max(0, int(idx[0]) - pad)
    hi = min(len(x), int(idx[-1]) + pad)
    out = x[lo:hi].copy()
    fade = min(int(0.010 * SR), len(out) // 4)
    if fade > 0:
        ramp = 0.5 * (1.0 - np.cos(np.linspace(0, np.pi, fade, dtype=np.float32)))
        out[:fade] *= ramp
        out[-fade:] *= ramp[::-1]
    return out, lo / SR, hi / SR


def level_segment(x: np.ndarray, target_rms: float = 0.148) -> np.ndarray:
    active = x[np.abs(x) > 0.012]
    if len(active) < 512:
        active = x
    rms = float(np.sqrt(np.mean(active ** 2) + 1e-12))
    gain = target_rms / max(rms, 1e-5)
    return np.clip(x * gain, -0.95, 0.95)


def fft_bandpass(x: np.ndarray, f_lo: float, f_hi: float, sr: int = SR) -> np.ndarray:
    """Zero-phase FFT bandpass filter with smooth cosine skirts."""
    n = len(x)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    spec = np.fft.rfft(x)
    bw_lo = max(20.0, f_lo * 0.25)
    bw_hi = max(40.0, f_hi * 0.20)
    mask_lo = np.clip((freqs - (f_lo - bw_lo)) / (2.0 * bw_lo), 0.0, 1.0)
    mask_hi = np.clip(((f_hi + bw_hi) - freqs) / (2.0 * bw_hi), 0.0, 1.0)
    mask = (0.5 - 0.5 * np.cos(np.pi * mask_lo)) * (0.5 - 0.5 * np.cos(np.pi * mask_hi))
    return np.fft.irfft(spec * mask, n=n).astype(np.float32)


def synth_foley(kind: str, variant: int = 0) -> tuple[np.ndarray, float]:
    """V4.2 tactile intra-shot Foley + V4.3 5 cinema transition DSP synthesizers."""
    rng = np.random.default_rng(300 + variant * 47 + sum(ord(c) for c in kind))
    pitch_jit = 1.0 + (0.035 if variant % 2 else -0.035)

    # --- V4.3 Cinema Transition Synthesizers ---

    if kind == "riser_sweep":
        # 0.38s resonant bandpass upward inhale sweep; peak lands at 0.365s (1f before cut)
        dur = 0.38
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        u = t / dur
        white = rng.normal(0.0, 1.0, n).astype(np.float32)

        # 20-band log-spaced time-varying resonant sweep (240 Hz -> 3800 Hz)
        n_bands = 20
        f_centers = np.geomspace(240.0 * pitch_jit, 3800.0 * pitch_jit, n_bands)
        swept = np.zeros(n, dtype=np.float32)
        for idx, fc in enumerate(f_centers):
            t_center = (idx / (n_bands - 1)) * 0.355
            win = np.exp(-0.5 * ((t - t_center) / 0.048) ** 2).astype(np.float32)
            band = fft_bandpass(white, fc * 0.78, fc * 1.28)
            swept += band * win

        # Subtle rising resonant harmonic shimmer (130 Hz -> 520 Hz)
        f_shimmer = (130.0 * pitch_jit) * (4.0 ** (u ** 1.35))
        phi = 2.0 * np.pi * np.cumsum(f_shimmer) / SR
        shimmer = np.sin(phi).astype(np.float32) * 0.22

        # Exponential inhale swell peaking sharply at 0.365s then crisp 15ms release
        swell = np.where(
            t <= 0.365,
            np.power(np.clip(t / 0.365, 0.0, 1.0), 2.5),
            np.clip((dur - t) / (dur - 0.365), 0.0, 1.0) ** 1.6,
        ).astype(np.float32)
        sig = (swept * 0.72 + shimmer) * swell
        peak = float(np.max(np.abs(sig)) + 1e-6)
        sig = (sig / peak) * 0.42
        return sig.astype(np.float32), 0.365

    if kind == "sub_boom":
        # 65Hz -> 32Hz cinematic low-frequency impact boom
        dur = 0.58
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        f_inst = 32.0 + 33.0 * np.exp(-t * 13.5)
        phi = 2.0 * np.pi * np.cumsum(f_inst) / SR
        sub = np.tanh(1.55 * np.sin(phi)) * np.exp(-t * 5.8)

        # Tight attack punch transient (190Hz -> 68Hz in first 16ms)
        f_atk = 68.0 + 122.0 * np.exp(-t * 120.0)
        phi_atk = 2.0 * np.pi * np.cumsum(f_atk) / SR
        punch = np.sin(phi_atk) * np.exp(-t * 48.0) * 0.55

        # Subtle air chest-thump noise burst
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        thump_air = fft_bandpass(noise, 70.0, 320.0) * np.exp(-t * 36.0) * 0.38

        # 3ms anti-click attack ramp + smooth tail fade
        atk = np.clip(t / 0.003, 0.0, 1.0)
        tail = np.clip((dur - t) / 0.04, 0.0, 1.0)
        sig = (sub * 0.92 + punch + thump_air) * atk * tail
        peak = float(np.max(np.abs(sig)) + 1e-6)
        sig = (sig / peak) * 0.72
        return sig.astype(np.float32), 0.008

    if kind == "whip_whoosh":
        # Doppler frequency-swept high-speed whip pan (peak velocity at 0.115s)
        dur = 0.28
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        t_peak = 0.115
        white = rng.normal(0.0, 1.0, n).astype(np.float32)

        # Doppler curve: rises rapidly 300 -> 2500 Hz at t_peak, then falls 2500 -> 260 Hz
        n_bands = 16
        f_low = 280.0 * pitch_jit
        f_high = 2500.0 * pitch_jit
        swept = np.zeros(n, dtype=np.float32)
        for idx in range(n_bands):
            u_b = idx / (n_bands - 1)
            t_c = u_b * dur
            # Triangular/Gaussian Doppler frequency trajectory peaking at t_peak
            dist = abs(t_c - t_peak) / (t_peak if t_c <= t_peak else (dur - t_peak))
            fc = f_low + (f_high - f_low) * ((1.0 - np.clip(dist, 0.0, 1.0)) ** 1.45)
            win = np.exp(-0.5 * ((t - t_c) / 0.032) ** 2).astype(np.float32)
            band = fft_bandpass(white, fc * 0.65, fc * 1.45)
            swept += band * win

        # Airy Doppler core whistle
        doppler_f = 180.0 + 420.0 * np.exp(-0.5 * ((t - t_peak) / 0.045) ** 2)
        phi = 2.0 * np.pi * np.cumsum(doppler_f) / SR
        core = np.sin(phi).astype(np.float32) * 0.18

        env = np.where(
            t <= t_peak,
            np.sin(0.5 * np.pi * np.clip(t / t_peak, 0.0, 1.0)) ** 1.7,
            np.cos(0.5 * np.pi * np.clip((t - t_peak) / (dur - t_peak), 0.0, 1.0)) ** 1.4,
        ).astype(np.float32)
        sig = (swept * 0.85 + core) * env
        peak = float(np.max(np.abs(sig)) + 1e-6)
        sig = (sig / peak) * 0.50
        return sig.astype(np.float32), t_peak

    if kind == "paper_rip":
        # High-frequency fibrous tearing crackle + mid-low paper sheet vibration
        dur = 0.34
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        white = rng.normal(0.0, 1.0, n).astype(np.float32)

        # Granular fiber-snap modulation (irregular 50-95Hz micro-tears)
        mod_rate = 58.0 * pitch_jit
        jitter_phase = 2.0 * np.pi * mod_rate * t + 1.8 * np.sin(2.0 * np.pi * 17.0 * t)
        granules = np.clip(0.45 + 0.55 * np.sin(jitter_phase) ** 3, 0.08, 1.0).astype(np.float32)

        # Layer A: High-frequency crisp fibrous tear (2.6kHz - 8.5kHz)
        hf_tear = fft_bandpass(white, 2600.0, 8500.0) * granules
        # Layer B: Mid-high paper body rip (1.1kHz - 3.2kHz)
        mf_tear = fft_bandpass(white, 1100.0, 3200.0) * (0.65 + 0.35 * granules)
        # Layer C: Mid-low paper sheet flutter & resonance (180Hz - 460Hz)
        lf_sheet = fft_bandpass(white, 180.0, 460.0) * (0.7 + 0.3 * np.sin(2.0 * np.pi * 24.0 * t))

        # Asymmetric tear envelope: crisp bite at 0.085s, ripping sustain, clean release
        env = np.where(
            t <= 0.085,
            np.power(np.clip(t / 0.085, 0.0, 1.0), 0.75),
            np.exp(-(t - 0.085) * 7.8) * np.clip((dur - t) / 0.04, 0.0, 1.0),
        ).astype(np.float32)
        sig = (hf_tear * 0.95 + mf_tear * 0.75 + lf_sheet * 0.58) * env
        peak = float(np.max(np.abs(sig)) + 1e-6)
        sig = (sig / peak) * 0.48
        return sig.astype(np.float32), 0.085

    if kind == "shutter_slam":
        # High-craft mechanical shutter / guillotine blade slam
        dur = 0.20
        n = int(round(dur * SR))
        t = np.arange(n, dtype=np.float32) / SR
        white = rng.normal(0.0, 1.0, n).astype(np.float32)

        # Sharp metallic blade transient + multi-mode housing ring
        blade_imp = fft_bandpass(white, 2200.0, 9500.0) * np.exp(-t * 145.0) * 0.95
        ring = (
            0.45 * np.sin(2.0 * np.pi * (2780.0 * pitch_jit) * t) * np.exp(-t * 95.0)
            + 0.30 * np.sin(2.0 * np.pi * (4920.0 * pitch_jit) * t) * np.exp(-t * 130.0)
        ).astype(np.float32)

        # Heavy mechanical chassis thud (160Hz -> 58Hz)
        f_thud = 58.0 + 102.0 * np.exp(-t * 75.0)
        phi_thud = 2.0 * np.pi * np.cumsum(f_thud) / SR
        thud = np.sin(phi_thud).astype(np.float32) * np.exp(-t * 28.0) * 0.85

        # Subtle secondary mechanical latch click at +22ms
        t2 = np.maximum(0.0, t - 0.022)
        latch_mask = (t >= 0.022).astype(np.float32)
        latch = (
            latch_mask
            * (
                np.sin(2.0 * np.pi * (1650.0 * pitch_jit) * t2) * np.exp(-t2 * 160.0) * 0.25
                + fft_bandpass(white, 3000.0, 8000.0) * np.exp(-t2 * 180.0) * 0.22
            )
        )

        sig = blade_imp + ring + thud + latch
        peak = float(np.max(np.abs(sig)) + 1e-6)
        sig = (sig / peak) * 0.56
        return sig.astype(np.float32), 0.005

    # --- Preserved V4.2 Intra-Shot Foley Synthesizers ---

    if kind == "receipt_tick":
        n = int(0.055 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n).astype(np.float32)
        env = np.exp(-t * 95.0)
        tone = np.sin(2 * np.pi * (2400 * pitch_jit) * t) * np.exp(-t * 140.0)
        sig = (0.55 * noise * env + 0.45 * tone) * 0.24
        return sig.astype(np.float32), 0.004
    if kind == "stamp_thump":
        n = int(0.18 * SR)
        t = np.arange(n) / SR
        body = np.sin(2 * np.pi * (115 * pitch_jit) * t * np.exp(-t * 8.0)) * np.exp(-t * 26.0)
        slap = rng.normal(0, 1, n).astype(np.float32) * np.exp(-t * 75.0) * 0.32
        sig = (body * 0.85 + slap) * 0.48
        return sig.astype(np.float32), 0.008
    if kind == "paper_brush":
        n = int(0.24 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n).astype(np.float32)
        hp = np.diff(noise, prepend=0.0)
        env = np.sin(np.pi * np.clip(t / 0.24, 0, 1)) ** 1.4
        sig = hp * env * 0.14
        return sig.astype(np.float32), 0.10
    if kind == "dial_clunk":
        n = int(0.14 * SR)
        t = np.arange(n) / SR
        click = np.sin(2 * np.pi * (680 * pitch_jit) * t) * np.exp(-t * 75.0)
        body = np.sin(2 * np.pi * (165 * pitch_jit) * t) * np.exp(-t * 36.0)
        sig = (click * 0.5 + body * 0.7) * 0.44
        return sig.astype(np.float32), 0.006
    if kind == "breaker_switch":
        n = int(0.16 * SR)
        t = np.arange(n) / SR
        click1 = np.sin(2 * np.pi * (920 * pitch_jit) * t) * np.exp(-t * 85.0)
        thud = np.sin(2 * np.pi * (150 * pitch_jit) * t) * np.exp(-t * 32.0)
        sig = (click1 * 0.45 + thud * 0.75) * 0.46
        return sig.astype(np.float32), 0.006

    n = int(0.28 * SR)
    t = np.arange(n) / SR
    sig = (np.sin(2 * np.pi * (880 * pitch_jit) * t) * 0.5) * np.exp(-t * 12.0) * 0.22
    return sig.astype(np.float32), 0.008


# Exact local clause timestamps (identical to V4.2 Route A locked speech)
SEGMENT_SPECS = [
    {
        "id": "seg0_hook",
        "chapter": 0,
        "breath_before_s": 0.0,
        "audio_drop_before_s": 0.0,
        "clauses": [
            (0.52, 1.38, "你有没有遇到过"),
            (1.68, 2.42, "活干到一半"),
            (2.74, 4.66, "主力额度直接飙到百分百"),
            (5.20, 6.72, "今天下午四点 我就撞上了"),
            (7.10, 7.76, "但我没停手"),
            (8.06, 9.70, "三封岗位邮件照常发出"),
            (10.02, 11.14, "因为另一条线接了班"),
        ],
    },
    {
        "id": "seg1_problem",
        "chapter": 1,
        "breath_before_s": 0.52,
        "audio_drop_before_s": 0.0,
        "clauses": [
            (0.54, 1.92, "很多人一开新模型"),
            (1.96, 2.72, "就把推理拉满"),
            (2.90, 3.58, "扫网页"),
            (3.90, 4.46, "改错字"),
            (4.74, 5.32, "审架构"),
            (5.32, 6.60, "全塞一个窗口"),
            (6.92, 7.66, "社区实测"),
            (7.90, 8.88, "才跑五小时"),
            (9.12, 10.18, "就烧空一半额度"),
            (10.50, 12.70, "你让总设计师天天去抄表"),
            (13.06, 14.48, "预算怎么可能不半天见底"),
        ],
    },
    {
        "id": "seg2_three_lanes",
        "chapter": 2,
        "breath_before_s": 0.76,
        "audio_drop_before_s": 0.56,
        "clauses": [
            (0.50, 1.90, "真正不断电的工作台"),
            (2.24, 3.78, "不靠押注一个神仙模型"),
            (4.32, 5.52, "我把活拆成三条轨"),
            (6.06, 8.00, "每两小时扫网页筛邮箱"),
            (8.22, 9.14, "交给轻量哨兵"),
            (9.52, 11.60, "费算力的配音和七百条打标"),
            (11.84, 13.16, "叫醒家里六G显卡"),
            (13.50, 14.32, "零云端额度"),
            (14.78, 16.42, "只有最后百分之五的硬骨头"),
            (16.64, 17.68, "才请旗舰出山"),
        ],
    },
    {
        "id": "seg3_closing",
        "chapter": 3,
        "breath_before_s": 0.52,
        "audio_drop_before_s": 0.0,
        "clauses": [
            (0.50, 1.32, "撞上限流"),
            (1.58, 2.54, "自动切备用号"),
            (2.90, 3.78, "整晚零中断"),
            (4.18, 5.70, "下次额度再撞红墙"),
            (6.10, 6.96, "别当场熄火了"),
            (7.62, 8.52, "拆开三条轨"),
            (8.80, 9.48, "错峰接力"),
        ],
    },
]


def measure_loudnorm_stats(wav_path: pathlib.Path) -> dict[str, float]:
    """Run FFmpeg loudnorm 1st-pass measurement to lock 2nd-pass accuracy."""
    proc = subprocess.run(
        [
            FF, "-hide_banner", "-i", str(wav_path),
            "-af", "loudnorm=I=-14.0:TP=-1.5:LRA=7:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.S)
    if not m:
        raise RuntimeError(f"Could not parse loudnorm stats:\n{proc.stderr[-600:]}")
    raw = json.loads(m.group(0))
    return {
        "input_i": float(raw["input_i"]),
        "input_tp": float(raw["input_tp"]),
        "input_lra": float(raw["input_lra"]),
        "input_thresh": float(raw["input_thresh"]),
        "target_offset": float(raw["target_offset"]),
    }


def main() -> None:
    cursor_s = 0.25
    voice_events: list[tuple[float, np.ndarray]] = []
    subtitles: list[dict] = []
    audio_drops: list[dict] = []
    seg_timeline: dict[str, dict] = {}
    clause_map: dict[str, tuple[float, float]] = {}

    for spec in SEGMENT_SPECS:
        sid = spec["id"]
        wav_p = SEG_DIR / f"{sid}.wav"
        if not wav_p.is_file():
            raise FileNotFoundError(f"Missing Route A WAV: {wav_p}")
        raw_wav = read_wav_mono(wav_p)
        trimmed, trim_lo_s, trim_hi_s = trim_silence_with_offset(raw_wav)
        leveled = level_segment(trimmed, target_rms=0.148)
        dur = len(leveled) / SR

        breath_s = float(spec["breath_before_s"])
        if breath_s > 0:
            tr_t0 = cursor_s
            tr_t1 = cursor_s + breath_s
            if spec["audio_drop_before_s"] > 0:
                drop_d = float(spec["audio_drop_before_s"])
                audio_drops.append({
                    "t0": round(max(0.0, tr_t1 - drop_d), 3),
                    "t1": round(tr_t1 + 0.04, 3),
                    "purpose": "pre_pivot_vacuum_silence",
                })
            cursor_s = tr_t1

        seg_t0 = cursor_s
        seg_t1 = cursor_s + dur
        voice_events.append((seg_t0, leveled))
        seg_timeline[sid] = {
            "t0": round(seg_t0, 3),
            "t1": round(seg_t1, 3),
            "trimLo": round(trim_lo_s, 3),
            "dur": round(dur, 3),
        }

        for idx, (c0, c1, txt) in enumerate(spec["clauses"]):
            abs_t0 = max(seg_t0, seg_t0 + (c0 - trim_lo_s))
            abs_t1 = min(seg_t1, seg_t0 + (c1 - trim_lo_s))
            key = f"{sid}_{idx}"
            clause_map[key] = (round(abs_t0, 3), round(abs_t1, 3))
            subtitles.append({
                "cueId": key,
                "t0": round(abs_t0, 3),
                "t1": round(abs_t1, 3),
                "text": txt,
            })

        cursor_s = seg_t1

    total_dur = round(cursor_s + 0.85, 3)
    total_samples = int(math.ceil(total_dur * SR))

    def c_start(k: str) -> float:
        return clause_map[k][0]

    # 14 narrative-driven shots with explicit V4.3 cinema transitionIn choreography
    shots = [
        {
            "id": "s0_quota_desk",
            "surface": "dark",
            "t0": 0.0,
            "t1": round(c_start("seg0_hook_4") - 0.08, 3),
            "stampT": round(c_start("seg0_hook_3") + 0.35, 3),
            "transitionIn": "cut",
            "transitionFrames": 0,
        },
        {
            "id": "s1_backup_dispatch",
            "surface": "paper",
            "t0": round(c_start("seg0_hook_4") - 0.08, 3),
            "t1": round(c_start("seg1_problem_0") - 0.16, 3),
            "mailT": round(c_start("seg0_hook_5"), 3),
            "transitionIn": "paper_rip",
            "transitionDir": "left-to-right",
            "transitionFrames": 11,
        },
        {
            "id": "s2_reasoning_dial",
            "surface": "dark",
            "t0": round(c_start("seg1_problem_0") - 0.16, 3),
            "t1": round(c_start("seg1_problem_2") - 0.06, 3),
            "crankT": round(c_start("seg1_problem_1"), 3),
            "transitionIn": "whip_left",
            "transitionDir": "left",
            "transitionFrames": 8,
        },
        {
            "id": "s3_montage_crawl",
            "surface": "dark",
            "t0": round(c_start("seg1_problem_2") - 0.06, 3),
            "t1": round(c_start("seg1_problem_3") - 0.06, 3),
            "transitionIn": "kinetic_slam",
            "transitionDir": "up",
            "transitionFrames": 6,
        },
        {
            "id": "s4_montage_typo",
            "surface": "dark",
            "t0": round(c_start("seg1_problem_3") - 0.06, 3),
            "t1": round(c_start("seg1_problem_4") - 0.06, 3),
            "transitionIn": "kinetic_slam",
            "transitionDir": "left",
            "transitionFrames": 6,
        },
        {
            "id": "s5_montage_choke",
            "surface": "dark",
            "t0": round(c_start("seg1_problem_4") - 0.06, 3),
            "t1": round(c_start("seg1_problem_6") - 0.10, 3),
            "slamT": round(c_start("seg1_problem_5"), 3),
            "transitionIn": "whip_down",
            "transitionDir": "down",
            "transitionFrames": 8,
        },
        {
            "id": "s6_clipping_burn",
            "surface": "paper",
            "t0": round(c_start("seg1_problem_6") - 0.10, 3),
            "t1": round(c_start("seg1_problem_9") - 0.12, 3),
            "highlightT": round(c_start("seg1_problem_7"), 3),
            "transitionIn": "paper_rip",
            "transitionDir": "diagonal",
            "transitionFrames": 11,
        },
        {
            "id": "s7_architect_scale",
            "surface": "paper",
            "t0": round(c_start("seg1_problem_9") - 0.12, 3),
            "t1": round(c_start("seg2_three_lanes_0") - 0.18, 3),
            "tipT": round(c_start("seg1_problem_10"), 3),
            "transitionIn": "whip_right",
            "transitionDir": "right",
            "transitionFrames": 8,
        },
        {
            "id": "s8_switchboard_split",
            "surface": "dark",
            "t0": round(c_start("seg2_three_lanes_0") - 0.18, 3),
            "t1": round(c_start("seg2_three_lanes_3") - 0.12, 3),
            "splitT": round(c_start("seg2_three_lanes_2"), 3),
            "transitionIn": "z_flythrough",
            "transitionFrames": 11,
        },
        {
            "id": "s9_lane1_sentinel",
            "surface": "paper",
            "t0": round(c_start("seg2_three_lanes_3") - 0.12, 3),
            "t1": round(c_start("seg2_three_lanes_5") - 0.12, 3),
            "transitionIn": "match_iris",
            "transitionFrames": 11,
        },
        {
            "id": "s10_lane2_gpu_scope",
            "surface": "dark",
            "t0": round(c_start("seg2_three_lanes_5") - 0.12, 3),
            "t1": round(c_start("seg2_three_lanes_8") - 0.12, 3),
            "zeroStampT": round(c_start("seg2_three_lanes_7"), 3),
            "transitionIn": "z_flythrough",
            "transitionFrames": 11,
        },
        {
            "id": "s11_lane3_flagship_5pct",
            "surface": "paper",
            "t0": round(c_start("seg2_three_lanes_8") - 0.12, 3),
            "t1": round(c_start("seg3_closing_0") - 0.16, 3),
            "unlockT": round(c_start("seg2_three_lanes_9"), 3),
            "transitionIn": "paper_rip",
            "transitionDir": "top-to-bottom",
            "transitionFrames": 11,
        },
        {
            "id": "s12_overnight_relay",
            "surface": "dark",
            "t0": round(c_start("seg3_closing_0") - 0.16, 3),
            "t1": round(c_start("seg3_closing_3") - 0.14, 3),
            "switchT": round(c_start("seg3_closing_1"), 3),
            "transitionIn": "whip_left",
            "transitionDir": "left",
            "transitionFrames": 8,
        },
        {
            "id": "s13_closing_stamp",
            "surface": "dark",
            "t0": round(c_start("seg3_closing_3") - 0.14, 3),
            "t1": total_dur,
            "stampT": round(c_start("seg3_closing_5"), 3),
            "transitionIn": "z_flythrough",
            "transitionFrames": 10,
        },
    ]

    # Assemble voice bus + -52 dBFS warm room tone
    voice_bus = np.zeros(total_samples, dtype=np.float32)
    for t0, wav in voice_events:
        s0 = int(round(t0 * SR))
        s1 = min(total_samples, s0 + len(wav))
        voice_bus[s0:s1] += wav[: s1 - s0]

    rng = np.random.default_rng(42)
    white = rng.normal(0, 1, total_samples).astype(np.float32)
    room = np.convolve(white, np.ones(12, dtype=np.float32) / 12.0, mode="same")
    room = room / (np.std(room) + 1e-6) * (10.0 ** (-52.0 / 20.0))
    voice_bus = np.clip(voice_bus + room, -0.95, 0.95)

    # Foley + V4.3 Cinema Transition SFX bus with -1.28f AAC priming compensation
    foley_bus = np.zeros(total_samples, dtype=np.float32)
    foley_log: list[dict] = []
    cinema_transitions_log: list[dict] = []
    aac_comp_s = AAC_PRIMING_FRAMES / FPS
    one_frame_s = 1.0 / FPS

    def add_sfx(
        target_peak_s: float,
        kind: str,
        gain_db: float,
        variant: int = 0,
        category: str = "foley",
        shot_id: str | None = None,
    ) -> None:
        sig, peak_off = synth_foley(kind, variant=variant)
        gain = 10.0 ** (gain_db / 20.0)
        start_s = max(0.0, target_peak_s - peak_off - aac_comp_s)
        s0 = int(round(start_s * SR))
        s1 = min(total_samples, s0 + len(sig))
        if s1 > s0:
            foley_bus[s0:s1] += sig[: s1 - s0] * gain
            entry = {
                "kind": kind,
                "category": category,
                "targetPeakSec": round(target_peak_s, 3),
                "gainDb": gain_db,
            }
            if shot_id:
                entry["shotId"] = shot_id
            foley_log.append(entry)

    # --- A. Preserved V4.2 Intra-Shot Tactile Foley ---
    for k, dt_s in enumerate([0.45, 1.55, 2.75, 3.85]):
        add_sfx(dt_s, "receipt_tick", -15.5, variant=k)
    add_sfx(shots[0]["stampT"], "stamp_thump", -8.5, variant=0, shot_id="s0_quota_desk")
    add_sfx(shots[0]["stampT"], "sub_boom", -12.0, variant=0, category="impact", shot_id="s0_quota_desk")

    add_sfx(shots[2]["crankT"], "dial_clunk", -10.0, variant=2, shot_id="s2_reasoning_dial")
    add_sfx(shots[3]["t0"] + 0.02, "shutter_slam", -10.5, variant=3, category="transition", shot_id="s3_montage_crawl")
    add_sfx(shots[4]["t0"] + 0.02, "shutter_slam", -10.5, variant=4, category="transition", shot_id="s4_montage_typo")
    add_sfx(shots[5]["slamT"], "stamp_thump", -9.5, variant=5, shot_id="s5_montage_choke")
    add_sfx(shots[5]["slamT"], "sub_boom", -11.5, variant=5, category="impact", shot_id="s5_montage_choke")
    add_sfx(shots[6]["highlightT"] + 0.15, "paper_brush", -12.0, variant=6, shot_id="s6_clipping_burn")
    add_sfx(shots[8]["splitT"], "dial_clunk", -10.5, variant=8, shot_id="s8_switchboard_split")
    add_sfx(shots[10]["zeroStampT"], "stamp_thump", -9.5, variant=9, shot_id="s10_lane2_gpu_scope")
    add_sfx(shots[10]["zeroStampT"], "sub_boom", -11.5, variant=9, category="impact", shot_id="s10_lane2_gpu_scope")
    add_sfx(shots[12]["switchT"], "breaker_switch", -9.5, variant=10, shot_id="s12_overnight_relay")
    add_sfx(shots[13]["stampT"], "stamp_thump", -8.0, variant=11, shot_id="s13_closing_stamp")
    add_sfx(shots[13]["stampT"], "sub_boom", -9.5, variant=11, category="impact", shot_id="s13_closing_stamp")

    # --- B. 8 High-Perception Cinema Transition Combos (riser + hit/rip/whoosh/slam) ---
    # Each riser peaks 1 frame (0.033s) before shot.t0; impact/rip/whoosh locks to shot.t0.
    cinema_combos = [
        # 1. s0 -> s1 (dark -> paper): PaperRipWipe
        (1, True, [("paper_rip", 0.055, -8.5), ("sub_boom", 0.005, -12.0)]),
        # 2. s1 -> s2 (paper -> dark): WhipPan Left
        (2, True, [("whip_whoosh", 0.080, -8.5), ("shutter_slam", 0.005, -10.5)]),
        # 3. s4 -> s5 (paper -> dark choke): WhipPan Down
        (5, True, [("whip_whoosh", 0.070, -9.0), ("shutter_slam", 0.005, -9.5)]),
        # 4. s5 -> s6 (dark -> paper): PaperRip Diagonal
        (6, True, [("paper_rip", 0.055, -8.5), ("shutter_slam", 0.005, -12.0)]),
        # 5. s6 -> s7 (paper -> paper brass scale): WhipPan Right + Riser
        (7, True, [("whip_whoosh", 0.075, -9.5), ("shutter_slam", 0.005, -11.5)]),
        # 6. s7 -> s8 (Audio-drop vacuum pivot -> Z-Axis Fly-Through; keep vacuum clean, slam entry!)
        (8, False, [("sub_boom", 0.005, -7.5), ("shutter_slam", 0.005, -8.5), ("breaker_switch", 0.060, -9.0)]),
        # 6. s8 -> s9 (dark -> paper circular Match Cut): IrisFocusWipe
        (9, True, [("whip_whoosh", 0.075, -9.5), ("shutter_slam", 0.005, -10.5)]),
        # 7. s9 -> s10 (paper -> dark GPU Oscilloscope): Z-Axis Fly-Through
        (10, True, [("sub_boom", 0.005, -8.5), ("whip_whoosh", 0.065, -9.5)]),
        # 8. s10 -> s11 (dark -> paper): PaperRip Top-to-Bottom
        (11, True, [("paper_rip", 0.055, -8.5), ("shutter_slam", 0.005, -11.5)]),
        # 9. s11 -> s12 (paper -> dark): WhipPan Left
        (12, True, [("whip_whoosh", 0.080, -9.0), ("sub_boom", 0.005, -10.5)]),
        # 10. s12 -> s13 (closing Z-Axis Fly-Through)
        (13, True, [("sub_boom", 0.005, -8.5), ("shutter_slam", 0.005, -10.0)]),
    ]

    for idx, (shot_idx, use_riser, hits) in enumerate(cinema_combos):
        sh = shots[shot_idx]
        cut_t = sh["t0"]
        combo_kinds: list[str] = []
        if use_riser:
            add_sfx(
                cut_t - one_frame_s,
                "riser_sweep",
                -11.0,
                variant=20 + idx,
                category="transition_riser",
                shot_id=sh["id"],
            )
            combo_kinds.append("riser_sweep")
        for h_i, (kind, offset_s, gain_db) in enumerate(hits):
            add_sfx(
                cut_t + offset_s,
                kind,
                gain_db,
                variant=40 + idx * 3 + h_i,
                category="transition_hit",
                shot_id=sh["id"],
            )
            combo_kinds.append(kind)
        cinema_transitions_log.append({
            "shotId": sh["id"],
            "cutSec": cut_t,
            "cutFrame": int(round(cut_t * FPS)),
            "transitionIn": sh["transitionIn"],
            "sfxCombo": combo_kinds,
        })

    # Soft limiter safety on foley bus before final FFmpeg mix
    foley_bus = np.tanh(foley_bus * 1.05).astype(np.float32) * 0.92

    stems_dir = ROOT / "audio/stems_v43"
    stems_dir.mkdir(parents=True, exist_ok=True)
    voice_raw_wav = stems_dir / "voice_raw.wav"
    voice_wav = stems_dir / "voice.wav"
    foley_wav = stems_dir / "foley.wav"
    pre_norm_wav = stems_dir / "pre_loudnorm.wav"
    write_wav_stereo(voice_raw_wav, np.stack([voice_bus, voice_bus], axis=1))
    write_wav_stereo(foley_wav, np.stack([foley_bus, foley_bus], axis=1))

    # Broadcast SM7B Vocal Chain (identical to V4.2)
    vocal_chain = (
        "highpass=f=85,"
        "equalizer=f=185:t=q:w=1.2:g=2.2,"
        "equalizer=f=380:t=q:w=1.4:g=-2.2,"
        "equalizer=f=3200:t=q:w=1.2:g=2.0,"
        "equalizer=f=8500:t=h:w=2000:g=1.2,"
        "deesser=i=0.35:s=0.5,"
        "acompressor=threshold=-20dB:ratio=2.4:attack=12:release=140:makeup=2.0"
    )
    subprocess.run(
        [
            FF, "-y", "-loglevel", "error",
            "-i", str(voice_raw_wav),
            "-af", vocal_chain,
            "-ar", str(SR), "-ac", "2",
            str(voice_wav),
        ],
        check=True,
    )

    bgm_src = AI_VIDEO / "017-multi-agent-quota-relay/audio/stems/music.wav"
    if not bgm_src.is_file():
        bgm_src = AI_VIDEO / "013-dual-machine-agent/audio/bgm_013.wav"

    drop_expr = "1"
    for dr in audio_drops:
        a, b = dr["t0"], dr["t1"]
        fade = 0.05
        drop_expr = (
            f"if(between(t,{a:.3f},{b:.3f}),0,"
            f"if(between(t,{a-fade:.3f},{a:.3f}),({a:.3f}-t)/{fade:.3f},"
            f"if(between(t,{b:.3f},{b+fade:.3f}),(t-{b:.3f})/{fade:.3f},{drop_expr})))"
        )

    # Pass 1: Mix voice + ducked BGM + cinema Foley into pre_norm_wav
    fc_mix = (
        f"[0:a]aloop=loop=-1:size=2e+09,atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
        f"equalizer=f=3000:t=h:w=2000:g=-3.5,"
        f"volume=-17.5dB,"
        f"volume='{drop_expr}':eval=frame,"
        f"afade=t=in:st=0:d=0.5,afade=t=out:st={max(0.0, total_dur-1.0):.3f}:d=1.0[bgm];"
        f"[1:a]asplit=2[vsc][vmain];"
        f"[bgm][vsc]sidechaincompress=threshold=0.025:ratio=3.2:attack=25:release=480:makeup=1[bgm_duck];"
        f"[vmain][bgm_duck][2:a]amix=inputs=3:duration=first:dropout_transition=0:normalize=0[mix]"
    )
    subprocess.run(
        [
            FF, "-y", "-loglevel", "error",
            "-i", str(bgm_src),
            "-i", str(voice_wav),
            "-i", str(foley_wav),
            "-filter_complex", fc_mix,
            "-map", "[mix]",
            "-ar", str(SR), "-ac", "2",
            str(pre_norm_wav),
        ],
        check=True,
    )

    # Pass 2: True 2-pass EBU R128 loudnorm targeting -14.0 LUFS / -1.5 dBTP
    stats = measure_loudnorm_stats(pre_norm_wav)
    out_mix = ROOT / "public/mix_017_vox_v43.wav"
    ln_filter = (
        f"loudnorm=I=-14.0:TP=-1.5:LRA=7:"
        f"measured_I={stats['input_i']:.2f}:"
        f"measured_TP={stats['input_tp']:.2f}:"
        f"measured_LRA={stats['input_lra']:.2f}:"
        f"measured_thresh={stats['input_thresh']:.2f}:"
        f"offset={stats['target_offset']:.2f}:"
        f"linear=true:print_format=summary"
    )
    subprocess.run(
        [
            FF, "-y", "-loglevel", "error",
            "-i", str(pre_norm_wav),
            "-af", ln_filter,
            "-ar", str(SR), "-ac", "2",
            str(out_mix),
        ],
        check=True,
    )

    final_stats = measure_loudnorm_stats(out_mix)

    # Collect impact frames for CameraImpactRig convenience
    impact_frames = sorted({
        int(round(t_sec * FPS))
        for t_sec in [
            shots[0]["stampT"],
            shots[5]["slamT"],
            shots[8]["t0"],
            shots[10]["t0"],
            shots[10]["zeroStampT"],
            shots[13]["stampT"],
        ]
    })

    timeline_v43 = {
        "id": "017_vox_v4_3",
        "version": "4.3",
        "audioFile": "mix_017_vox_v43.wav",
        "fps": FPS,
        "durationSec": total_dur,
        "durationFrames": int(math.ceil(total_dur * FPS)),
        "loudness": {
            "integratedLufs": round(final_stats["input_i"], 2),
            "truePeakDbtp": round(final_stats["input_tp"], 2),
            "lra": round(final_stats["input_lra"], 2),
        },
        "impactFrames": impact_frames,
        "segments": seg_timeline,
        "audioDrops": audio_drops,
        "shots": shots,
        "subtitles": subtitles,
        "cinemaTransitions": cinema_transitions_log,
        "foleyEvents": foley_log,
    }
    (ROOT / "src/timeline_v43.json").write_text(
        json.dumps(timeline_v43, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(
        f"MIX_V4.3_DONE dur={total_dur:.2f}s ({timeline_v43['durationFrames']}f) "
        f"LUFS={final_stats['input_i']:.2f} TP={final_stats['input_tp']:.2f} dBTP "
        f"LRA={final_stats['input_lra']:.2f} LU"
    )
    print(f"CINEMA_TRANSITIONS={len(cinema_transitions_log)} TOTAL_FOLEY={len(foley_log)}")
    for tr in cinema_transitions_log:
        print(
            f"  {tr['shotId']:24s} @{tr['cutSec']:5.2f}s (f{tr['cutFrame']:4d}) "
            f"in={tr['transitionIn']:14s} sfx={','.join(tr['sfxCombo'])}"
        )


if __name__ == "__main__":
    main()
