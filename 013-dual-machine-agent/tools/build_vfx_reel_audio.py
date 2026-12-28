#!/usr/bin/env python3
"""Synthesize a crisp 18.0s 48kHz stereo Apple/Linear-style groove + UI Foley whoosh/pop soundtrack for DualMachineVfxReel."""
import wave
from pathlib import Path
import numpy as np

OUT = Path("/home/runner/assistant-home/work/ai-video/013-dual-machine-agent/public/assets/vfx_reel_audio.wav")
OUT.parent.mkdir(parents=True, exist_ok=True)

SR = 48000
DUR = 18.0
N = int(SR * DUR)
t = np.arange(N, dtype=np.float64) / SR
L = np.zeros(N, dtype=np.float64)
R = np.zeros(N, dtype=np.float64)


def add_note(start_s: float, freq: float, dur_s: float, amp: float, pan: float = 0.0):
    i0 = int(start_s * SR)
    ln = int(dur_s * SR)
    if i0 >= N or i0 < 0:
        return
    ln = min(ln, N - i0)
    lt = np.arange(ln) / SR
    env = np.exp(-lt * 6.5) * (1.0 - np.exp(-lt * 180.0))
    sig = (np.sin(2 * np.pi * freq * lt) + 0.32 * np.sin(2 * np.pi * freq * 2 * lt)) * env * amp
    L[i0 : i0 + ln] += sig * (0.5 * (1 - pan))
    R[i0 : i0 + ln] += sig * (0.5 * (1 + pan))


def add_kick(start_s: float, amp: float = 0.28):
    i0 = int(start_s * SR)
    ln = min(int(0.22 * SR), N - i0)
    if ln <= 0:
        return
    lt = np.arange(ln) / SR
    freq = 48.0 + 110.0 * np.exp(-lt * 36.0)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    sig = np.sin(phase) * np.exp(-lt * 14.0) * amp
    L[i0 : i0 + ln] += sig
    R[i0 : i0 + ln] += sig


def add_whoosh(center_s: float, amp: float = 0.20):
    rng = np.random.default_rng(int(center_s * 100) + 7)
    dur_s = 0.38
    i0 = max(0, int((center_s - dur_s * 0.5) * SR))
    ln = min(int(dur_s * SR), N - i0)
    if ln <= 0:
        return
    lt = np.linspace(0, 1, ln)
    env = np.sin(np.pi * lt) ** 2.2
    noise = rng.standard_normal(ln)
    # Simple moving-average bandpass sweep feel
    k = 18
    smooth = np.convolve(noise, np.ones(k) / k, mode="same")
    sweep = np.sin(2 * np.pi * (180 + 620 * lt) * (np.arange(ln) / SR)) * 0.35
    sig = (smooth * 0.8 + sweep) * env * amp
    L[i0 : i0 + ln] += sig * (1.0 - 0.5 * lt)
    R[i0 : i0 + ln] += sig * (0.5 + 0.5 * lt)


def add_chime(start_s: float, freqs=(587.33, 880.0, 1174.66), amp=0.11):
    for idx, f in enumerate(freqs):
        add_note(start_s + idx * 0.045, f, 0.45, amp, pan=(idx - 1) * 0.35)


# 108 BPM crisp modern tech pulse
beat = 60.0 / 108.0
chords = [
    (261.63, 329.63, 392.00, 493.88),  # Cmaj7
    (220.00, 261.63, 329.63, 392.00),  # Am7
    (174.61, 220.00, 261.63, 349.23),  # Fmaj7
    (196.00, 246.94, 293.66, 392.00),  # G6
]

b_idx = 0
cur = 0.0
while cur < DUR:
    add_kick(cur, 0.24 if b_idx % 2 == 0 else 0.15)
    chord = chords[(b_idx // 4) % len(chords)]
    arp_f = chord[b_idx % len(chord)] * 2.0
    add_note(cur, arp_f, 0.28, 0.09, pan=0.25 if b_idx % 2 else -0.25)
    if b_idx % 2 == 1:
        add_note(cur + beat * 0.5, chord[(b_idx + 1) % len(chord)] * 2.0, 0.20, 0.06, pan=-0.2)
    cur += beat
    b_idx += 1

# Whip-cut whooshes & UI chimes at the 5 reel transitions and key pop moments
for cut_t in [0.08, 3.6, 7.2, 10.8, 14.4]:
    add_whoosh(cut_t, 0.24)

for pop_t in [0.95, 2.2, 4.9, 5.8, 8.2, 11.8, 13.0, 15.6, 16.8]:
    add_chime(pop_t, amp=0.10)

# Gentle fade-out last 0.6s
fade_n = int(0.6 * SR)
fade = np.linspace(1.0, 0.0, fade_n)
L[-fade_n:] *= fade
R[-fade_n:] *= fade

peak = max(np.max(np.abs(L)), np.max(np.abs(R)), 1e-6)
gain = 0.65 / peak
stereo = np.stack([L * gain, R * gain], axis=-1)
pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

with wave.open(str(OUT), "wb") as wf:
    wf.setnchannels(2)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    wf.writeframes(pcm.tobytes())

print(f"Saved {OUT} ({OUT.stat().st_size // 1024} KB)")
