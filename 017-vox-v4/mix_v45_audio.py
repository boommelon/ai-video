"""V4.5 Physical Micro-Foley & Beat-Aligned Audio Mix for 017-vox-v4.

Reuses V4.2's proven Route-A voiceover master (`public/mix_017_vox_v42.wav`, F0 span 18.0 Hz)
without re-running TTS, and overlays crisp, restrained physical UI & editorial micro-foley
tightly locked to the 8-stage progressive-reveal beats (-1.28f AAC priming compensation),
normalized to -14.0 LUFS / -1.5 dBTP.
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
BASE_WAV = ROOT / "public/mix_017_vox_v42.wav"
OUT_WAV = ROOT / "public/mix_017_vox_v45.wav"
FF = os.path.expanduser("~/bin/ffmpeg")
SR = 48000
FPS = 30
AAC_PRIMING_SEC = 1.28 / FPS


def read_stereo(path: pathlib.Path) -> np.ndarray:
    raw = subprocess.run(
        [FF, "-loglevel", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    arr = np.frombuffer(raw, dtype=np.float32).copy()
    return arr.reshape(-1, 2)


def write_stereo(path: pathlib.Path, audio_lr: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(audio_lr, -0.99, 0.99) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def synth_v45_foley(kind: str, seed: int = 0) -> tuple[np.ndarray, float]:
    """Restrained physical micro-foley (zero sci-fi lasers)."""
    rng = np.random.default_rng(4500 + seed * 37 + sum(ord(c) for c in kind))
    jit = 1.0 + (0.03 if seed % 2 else -0.03)

    if kind == "mouse_click":
        n = int(0.045 * SR)
        t = np.arange(n) / SR
        snap = np.sin(2 * np.pi * (3100 * jit) * t) * np.exp(-t * 190.0)
        body = np.sin(2 * np.pi * (520 * jit) * t) * np.exp(-t * 110.0)
        noise = rng.normal(0, 1, n).astype(np.float32) * np.exp(-t * 210.0)
        sig = (0.45 * snap + 0.35 * body + 0.25 * noise) * 0.34
        return sig.astype(np.float32), 0.003

    if kind == "key_tap":
        n = int(0.055 * SR)
        t = np.arange(n) / SR
        click = np.sin(2 * np.pi * (1850 * jit) * t) * np.exp(-t * 130.0)
        thock = np.sin(2 * np.pi * (240 * jit) * t) * np.exp(-t * 70.0)
        sig = (0.40 * click + 0.60 * thock) * 0.30
        return sig.astype(np.float32), 0.004

    if kind == "marker_sweep":
        n = int(0.28 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n).astype(np.float32)
        bp = np.diff(noise, prepend=0.0)
        env = np.sin(np.pi * np.clip(t / 0.28, 0, 1)) ** 1.2
        sig = bp * env * 0.16
        return sig.astype(np.float32), 0.08

    if kind == "switch_clack":
        n = int(0.11 * SR)
        t = np.arange(n) / SR
        hi = np.sin(2 * np.pi * (1320 * jit) * t) * np.exp(-t * 95.0)
        lo = np.sin(2 * np.pi * (190 * jit) * t) * np.exp(-t * 42.0)
        sig = (0.45 * hi + 0.65 * lo) * 0.38
        return sig.astype(np.float32), 0.005

    if kind == "sub_settle":
        n = int(0.24 * SR)
        t = np.arange(n) / SR
        freq = 92.0 * np.exp(-t * 5.0) + 46.0
        phase = 2 * np.pi * np.cumsum(freq) / SR
        body = np.sin(phase) * np.exp(-t * 14.0)
        sig = body * 0.42
        return sig.astype(np.float32), 0.012

    if kind == "paper_flip":
        n = int(0.18 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n).astype(np.float32)
        hp = np.diff(noise, prepend=0.0)
        env = np.sin(np.pi * np.clip(t / 0.18, 0, 1)) ** 1.6
        sig = hp * env * 0.18
        return sig.astype(np.float32), 0.05

    raise ValueError(f"Unknown foley kind: {kind}")


# Beat-locked physical foley schedule aligned to V4.5 progressive reveals & 7 stage cuts
EVENTS: list[tuple[str, float, float]] = [
    # Stage 1: Hook 0–3s ignition
    ("key_tap", 0.35, -14.0),
    ("key_tap", 1.45, -13.0),
    ("sub_settle", 2.50, -10.0),      # 100% 429 red wall hit
    ("mouse_click", 4.95, -12.0),     # 16:00 stamp tag
    # Stage 2: Paper dispatch proof
    ("paper_flip", 6.76, -12.0),
    ("mouse_click", 7.80, -13.0),     # mail 1-3 progressive checks
    ("marker_sweep", 8.20, -12.0),    # yellow highlighter sweep
    ("key_tap", 9.76, -13.0),         # curved arrow draw
    # Stage 3: Single window progressive slam
    ("switch_clack", 11.37, -12.0),
    ("switch_clack", 12.95, -11.0),   # MAX REASONING
    ("key_tap", 13.89, -12.0),        # 扫网页
    ("key_tap", 14.89, -12.0),        # 改错字
    ("key_tap", 15.73, -12.0),        # 审架构
    ("sub_settle", 16.31, -9.5),      # 全塞一个窗口 overload
    # Stage 4: Evidence paper + formula
    ("paper_flip", 17.81, -12.0),
    ("marker_sweep", 18.89, -12.0),   # 仅跑 5 小时
    ("marker_sweep", 20.11, -12.0),   # 烧空 50% 额度
    ("key_tap", 21.50, -13.0),        # formula card pop
    ("sub_settle", 24.05, -11.0),     # 半天见底
    # Stage 5: 3-track split + Lane 1 spotlight (after 0.6s Audio Drop)
    ("switch_clack", 26.25, -10.5),
    ("sub_settle", 30.19, -10.5),     # 拆成三条轨 split
    ("mouse_click", 31.93, -12.0),    # Lane 1 spotlight
    # Stage 6: CodeDiff + Local 6G GPU terminal
    ("switch_clack", 35.27, -11.5),
    ("key_tap", 37.71, -12.5),        # RTX 3060 wake
    ("sub_settle", 39.37, -10.0),     # 零云端额度 lock
    # Stage 7: 5% flagship + Auto-failover switch click
    ("paper_flip", 40.53, -12.0),
    ("marker_sweep", 42.51, -12.0),   # 5% 旗舰出山
    ("mouse_click", 45.23, -10.0),    # Toggle switch click!
    ("switch_clack", 46.55, -11.5),   # 整晚零中断
    # Stage 8: Editorial split compare lock
    ("switch_clack", 47.69, -11.5),
    ("sub_settle", 51.27, -9.5),      # 右侧翡翠绿对比拉开
]


def main() -> None:
    base = read_stereo(BASE_WAV)
    out = base.copy()
    n_total = len(out)

    for idx, (kind, peak_sec, gain_db) in enumerate(EVENTS):
        sig, offset_s = synth_v45_foley(kind, seed=idx)
        gain = 10.0 ** (gain_db / 20.0)
        start_s = peak_sec - offset_s - AAC_PRIMING_SEC
        i0 = int(round(start_s * SR))
        i1 = i0 + len(sig)
        if i1 <= 0 or i0 >= n_total:
            continue
        s0 = max(0, -i0)
        d0 = max(0, i0)
        length = min(len(sig) - s0, n_total - d0)
        if length > 0:
            chunk = sig[s0 : s0 + length] * gain
            out[d0 : d0 + length, 0] += chunk
            out[d0 : d0 + length, 1] += chunk

    tmp_wav = ROOT / "public/_tmp_v45_raw.wav"
    write_stereo(tmp_wav, out)
    # Normalize cleanly to -14.0 LUFS / -1.5 dBTP
    subprocess.run(
        [
            FF, "-y", "-loglevel", "error",
            "-i", str(tmp_wav),
            "-af", "loudnorm=I=-14.0:TP=-1.5:LRA=7:linear=true",
            "-ar", str(SR), "-ac", "2",
            str(OUT_WAV),
        ],
        check=True,
    )
    tmp_wav.unlink(missing_ok=True)
    print(f"V4.5 audio master written: {OUT_WAV} ({len(EVENTS)} physical foley hits)")


if __name__ == "__main__":
    main()
