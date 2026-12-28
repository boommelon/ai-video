#!/usr/bin/env python3
"""Studio-grade 48kHz audio mixer for b004 v4 (Persona 5 Acid-Jazz + Real Kenney Foley!).

Zero cheesy synth bells!
Uses `c1_persona_acid_jazz_120.flac` (ACE-Step 1.5 full 5Hz-LM-1.7B):
  - 0.00 - 5.20s : Funky slap bass & breakbeat groove (raw Act 1 swagger!)
  - 5.20 - 7.20s : Dramatic filtered spotlight hold + vinyl brake dip + rising swell
  - 7.20 - 17.50s: Hard slam right into the explosive 00:08.3-00:18.6 brass fanfare + sax lead!
Layers subtle, punchy real Kenney SFX strictly on `simData.json` contact timestamps!
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np

SR = 48000
DUR = 17.50
N = int(SR * DUR)

ROOT = Path("/home/runner/assistant-home/work/ai-video/b-vibe/b004-dimension-breakout")
SFX_ROOT = Path("/home/runner/assistant-home/work/video-ops/bakeoff/sfx/impact-sounds/Audio")
BGM_FLAC = ROOT / "audio" / "comic_bgm" / "c1_persona_acid_jazz_120.flac"
SIM_JSON = ROOT / "comic-remotion" / "src" / "v4" / "simData.json"
OUT_DIR = ROOT / "audio" / "mix_v4"
OUT_DIR.mkdir(parents=True, exist_ok=True)
FF = imageio_ffmpeg.get_ffmpeg_exe()


def load_audio(path: Path, af: str | None = None) -> np.ndarray:
    cmd = [FF, "-y", "-i", str(path)]
    if af:
        cmd += ["-af", af]
    cmd += ["-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]
    res = subprocess.run(cmd, capture_output=True, check=True)
    arr = np.frombuffer(res.stdout, dtype=np.float32).reshape(-1, 2).copy()
    return arr


def place(mix: np.ndarray, clip: np.ndarray, t_s: float, gain: float = 1.0, rate: float = 1.0) -> None:
    if abs(rate - 1.0) > 1e-3:
        new_len = max(2, int(len(clip) / rate))
        idx = np.linspace(0, len(clip) - 1, new_len)
        clip = np.stack([np.interp(idx, np.arange(len(clip)), clip[:, c]) for c in range(2)], axis=1).astype(np.float32)
    i0 = int(round(t_s * SR))
    if i0 >= len(mix):
        return
    i1 = min(len(mix), i0 + len(clip))
    seg = clip[: i1 - i0]
    mix[i0:i1] += seg * gain


def main() -> None:
    print("[mix-v4] Loading Persona 5 acid-jazz master & real foley SFX...", flush=True)
    bgm_full = load_audio(BGM_FLAC)
    # Filtered version for the 5.20-7.20s spotlight freeze (warm muffled tension!)
    bgm_filt = load_audio(BGM_FLAC, af="highpass=f=280,lowpass=f=1100,volume=0.82")

    mix = np.zeros((N, 2), dtype=np.float32)

    # 1. Act 1 (0.00 - 5.20s): full groovy slap bass + breakbeat
    n1 = int(5.20 * SR)
    mix[:n1] = bgm_full[:n1] * 0.94

    # 2. Act 2 (5.20 - 7.20s): dramatic bass cut & filtered tension hold + gentle fade into drop
    n2_a, n2_b = int(5.20 * SR), int(7.20 * SR)
    seg2 = bgm_filt[n2_a:n2_b].copy()
    # Slight dip in middle + ramp out cleanly over 40ms right before brass slam
    env2 = np.ones(len(seg2), dtype=np.float32) * 0.72
    dip_len = int(0.45 * SR)
    env2[:dip_len] = np.linspace(0.32, 0.75, dip_len, dtype=np.float32)
    ramp_out = int(0.05 * SR)
    env2[-ramp_out:] *= np.linspace(1.0, 0.25, ramp_out, dtype=np.float32)
    mix[n2_a:n2_b] = seg2 * env2[:, None]

    # Subtle sub-riser swoosh during 6.30 - 7.20s into brass drop
    nr = int(0.90 * SR)
    tr = np.linspace(0, 1, nr, dtype=np.float32)
    freq = 65.0 + 380.0 * (tr ** 2.4)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    riser = np.sin(phase) * (tr ** 2.1) * 0.16
    r0 = int(6.30 * SR)
    mix[r0 : r0 + nr, 0] += riser
    mix[r0 : r0 + nr, 1] += riser

    # 3. Act 3 & Epilogue (7.20 - 17.50s): slam straight into the 8.30s -> 18.60s brass fanfare + sax lead!
    n3_src0 = int(8.30 * SR)
    n3_len = N - n2_b
    seg3 = bgm_full[n3_src0 : n3_src0 + n3_len].copy()
    # Crisp 20ms cross-entry + smooth 0.85s musical tail fade at end
    fi_n = int(0.02 * SR)
    seg3[:fi_n] *= np.linspace(0.4, 1.0, fi_n, dtype=np.float32)[:, None]
    fo_n = int(0.85 * SR)
    seg3[-fo_n:] *= (np.linspace(1.0, 0.0, fo_n, dtype=np.float32) ** 1.4)[:, None]
    mix[n2_b:] += seg3 * 1.00

    # Short soft low sub-boom at 7.20s launch & 12.40s iron collapse
    def make_boom(dur_s=0.45, f0=110.0, f1=38.0, amp=0.35):
        ln = int(dur_s * SR)
        tt = np.linspace(0, 1, ln, dtype=np.float32)
        ph = 2 * np.pi * np.cumsum(f0 * ((f1 / f0) ** tt)) / SR
        w = np.sin(ph) * np.exp(-tt * 6.5) * amp
        return np.stack([w, w], axis=1)

    place(mix, make_boom(0.42, 115, 42, 0.30), 7.20)
    place(mix, make_boom(0.65, 130, 34, 0.42), 12.40)

    # 4. Real Kenney Foley SFX synced to exact simData.json contact events!
    sfx_metal = load_audio(SFX_ROOT / "impactMetal_heavy_001.ogg")
    sfx_punch = load_audio(SFX_ROOT / "impactPunch_heavy_001.ogg")
    sfx_glass_l = load_audio(SFX_ROOT / "impactGlass_light_002.ogg")
    sfx_glass_m = load_audio(SFX_ROOT / "impactGlass_medium_001.ogg")
    sfx_glass_h = load_audio(SFX_ROOT / "impactGlass_heavy_000.ogg")
    sfx_bell = load_audio(SFX_ROOT / "impactBell_heavy_001.ogg")

    sim = json.loads(SIM_JSON.read_text(encoding="utf-8"))
    for ev in sim["events"]:
        et = float(ev["t"])
        if et >= DUR:
            continue
        typ = ev["type"]
        if typ == "iron_clang":
            place(mix, sfx_metal, et, gain=0.28, rate=0.95)
            place(mix, sfx_punch, et, gain=0.16, rate=1.15)
        elif typ == "miss_fail":
            place(mix, sfx_punch, et, gain=0.42, rate=0.72)
        elif typ == "slash_freeze":
            place(mix, sfx_glass_l, et, gain=0.38, rate=1.22)
        elif typ == "gap_launch":
            place(mix, sfx_bell, et, gain=0.22, rate=1.12)
        elif typ == "brick_pop":
            combo = int(ev.get("combo", 1))
            # Subtle crisp ascending ceramic/glass pops tucked nicely beneath the brass!
            rate = 0.88 + min(15, combo) * 0.032
            place(mix, sfx_glass_m, et, gain=0.20, rate=rate)
        elif typ == "iron_collapse_boom":
            place(mix, sfx_glass_h, et, gain=0.45, rate=0.88)
            place(mix, sfx_punch, et, gain=0.46, rate=0.78)
            place(mix, sfx_metal, et + 0.09, gain=0.30, rate=0.72)
            place(mix, sfx_metal, et + 0.21, gain=0.22, rate=0.64)

    # Save raw WAV
    raw_wav = OUT_DIR / "b004_v4_mix_raw.wav"
    clipped = np.clip(mix, -0.99, 0.99)
    subprocess.run(
        [FF, "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s16le", str(raw_wav)],
        input=clipped.astype(np.float32).tobytes(),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Broadcast EBU R128 loudnorm (-14.0 LUFS, -1.5 dBTP)
    master_wav = OUT_DIR / "b004_v4_master_audio.wav"
    aud_mp3 = OUT_DIR / "b004_v4_audition.mp3"
    subprocess.run(
        [FF, "-y", "-i", str(raw_wav), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), "-c:a", "pcm_s16le", str(master_wav)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        [FF, "-y", "-i", str(master_wav), "-b:a", "192k", str(aud_mp3)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"[mix-v4] DONE! Master={master_wav} | Audition={aud_mp3}")


if __name__ == "__main__":
    main()
