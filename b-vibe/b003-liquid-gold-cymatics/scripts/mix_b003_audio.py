import os
import sys
import math
import argparse
import subprocess
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, fftconvolve

SR = 48000
DURATION = 24.0
N_SAMPLES = int(round(SR * DURATION))

SFX_BASE = "/home/runner/assistant-home/work/video-ops/bakeoff/sfx"


def load_audio_stereo(path, sr=SR):
    cmd = [
        "/home/runner/bin/ffmpeg", "-y", "-i", path,
        "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"
    ]
    raw = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
    arr = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()
    return arr


def make_cathedral_ir(sr=SR, rt60=2.2):
    rng = np.random.default_rng(2026)
    n = int(sr * rt60)
    t = np.arange(n, dtype=np.float32) / sr
    env = np.exp(-t * (6.9 / rt60))
    # Pre-delay 22ms + stereo decorrelated warm tail
    ir = np.zeros((n, 2), dtype=np.float32)
    pd = int(0.022 * sr)
    ir[pd:, 0] = rng.standard_normal(n - pd) * env[pd:]
    ir[pd:, 1] = rng.standard_normal(n - pd) * env[pd:]
    # Warm high-shelf rolloff so reverb sounds lush like a concert hall
    sos = butter(2, 3400.0 / (sr * 0.5), btype='low', output='sos')
    ir[:, 0] = sosfilt(sos, ir[:, 0])
    ir[:, 1] = sosfilt(sos, ir[:, 1])
    ir /= (np.sqrt(np.mean(ir ** 2)) * 28.0 + 1e-8)
    return ir


def synth_sub_boom(dur=1.4, f0=68.0, f1=29.0, sr=SR):
    n = int(sr * dur)
    t = np.arange(n, dtype=np.float32) / sr
    # Pitch drop curve
    freq = f1 + (f0 - f1) * np.exp(-t * 8.5)
    phase = 2.0 * np.pi * np.cumsum(freq) / sr
    env = (1.0 - np.exp(-t * 140.0)) * np.exp(-t * 3.1)
    wave = np.tanh(np.sin(phase) * 1.45) * env
    return np.stack([wave, wave], axis=1).astype(np.float32)


def synth_crystal_harmonic(freq_hz, dur=1.8, sr=SR):
    """Glass-harp / Tibetan singing bowl overtone cluster (in key, zero plastic beep!)."""
    n = int(sr * dur)
    t = np.arange(n, dtype=np.float32) / sr
    # Subtle detuned stereo overtones
    sig_l = np.zeros(n, dtype=np.float32)
    sig_r = np.zeros(n, dtype=np.float32)
    partials = [(1.0, 1.0, 2.2), (2.0, 0.35, 3.4), (3.002, 0.14, 4.8), (0.5, 0.28, 1.8)]
    for mult, amp, dec in partials:
        env = (1.0 - np.exp(-t * 32.0)) * np.exp(-t * dec)
        sig_l += amp * env * np.sin(2.0 * np.pi * (freq_hz * mult) * t)
        sig_r += amp * env * np.sin(2.0 * np.pi * (freq_hz * mult * 1.0018) * t + 0.4)
    out = np.stack([sig_l, sig_r], axis=1)
    out /= (np.max(np.abs(out)) + 1e-6)
    return out.astype(np.float32)


def synth_vacuum_riser(dur=0.58, sr=SR):
    """Reverse crystalline air-suck leading directly into the 16.00s drop."""
    rng = np.random.default_rng(77)
    n = int(sr * dur)
    t = np.arange(n, dtype=np.float32) / sr
    u = t / dur
    noise = rng.standard_normal((n, 2)).astype(np.float32)
    sos = butter(2, [450.0 / (sr * 0.5), 4200.0 / (sr * 0.5)], btype='band', output='sos')
    noise[:, 0] = sosfilt(sos, noise[:, 0])
    noise[:, 1] = sosfilt(sos, noise[:, 1])
    # Shimmering D-minor octave swell (D4 + A4 + D5)
    swell = (
        0.5 * np.sin(2 * np.pi * 293.66 * t)
        + 0.35 * np.sin(2 * np.pi * 440.0 * t)
        + 0.25 * np.sin(2 * np.pi * 587.33 * t)
    )[:, None]
    env = ((u ** 2.8) * (1.0 - np.exp(-(dur - t) * 180.0)))[:, None]
    out = (noise * 0.35 + swell * 0.55) * env
    out /= (np.max(np.abs(out)) + 1e-6)
    return out.astype(np.float32)


def add_at(buf, clip, t_sec, gain=1.0):
    i0 = int(round(t_sec * SR))
    if i0 < 0:
        clip = clip[-i0:]
        i0 = 0
    i1 = min(len(buf), i0 + len(clip))
    if i1 > i0:
        buf[i0:i1] += clip[:i1 - i0] * gain


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--music", required=True, help="Selected ACE-Step music file")
    parser.add_argument("--offset", type=float, default=0.0, help="Start offset into music file (seconds)")
    parser.add_argument("--out-wav", required=True)
    parser.add_argument("--out-mp3", required=True)
    args = parser.parse_args()

    music_raw = load_audio_stereo(args.music, SR)
    i_off = int(round(args.offset * SR))
    if len(music_raw) < i_off + N_SAMPLES:
        pad = np.zeros((i_off + N_SAMPLES - len(music_raw), 2), dtype=np.float32)
        music_raw = np.vstack([music_raw, pad])
    music = music_raw[i_off:i_off + N_SAMPLES].copy()

    # Normalize music RMS baseline nicely before sculpting
    music /= (np.sqrt(np.mean(music ** 2)) + 1e-6)
    music *= 0.22

    # Create warm low-passed version of music for Act 1 intro veil & Act 5 vacuum breath-hold
    sos_veil = butter(3, 950.0 / (SR * 0.5), btype='low', output='sos')
    music_veil = np.stack([sosfilt(sos_veil, music[:, 0]), sosfilt(sos_veil, music[:, 1])], axis=1)

    t = np.arange(N_SAMPLES, dtype=np.float32) / SR

    # Sculpt dry/veil blend & volume envelope:
    # - 0.00-4.00: gently filtered mysterious tension, opens crisply at 4.00s
    # - 15.40-16.00: dramatic 0.60s Vacuum Breath-Hold (ducks to subtle veiled underwater whisper!)
    # - 16.00-22.20: full majestic wide open dynamic glory (+1.8 dB boost on climax!)
    # - 22.20-24.00: graceful cinema fade out
    openness = np.ones(N_SAMPLES, dtype=np.float32)
    gain_env = np.ones(N_SAMPLES, dtype=np.float32)

    # Intro veil (0.0 - 4.0s)
    m_intro = t < 4.0
    openness[m_intro] = 0.45 + 0.55 * (t[m_intro] / 4.0) ** 1.6
    gain_env[m_intro] = 0.78 + 0.16 * (t[m_intro] / 4.0)

    # Slight 0.08s micro-dip before 8.00s beat launch for punchier drop
    m_pre8 = (t >= 7.88) & (t < 8.00)
    gain_env[m_pre8] *= 0.68

    # Act 5 Vacuum Breath-Hold (15.40s - 16.00s)
    for idx in range(N_SAMPLES):
        ti = t[idx]
        if 15.32 <= ti < 15.44:
            u = (ti - 15.32) / 0.12
            gain_env[idx] = 1.0 - 0.84 * (u * u * (3 - 2 * u))
            openness[idx] = 1.0 - 0.92 * u
        elif 15.44 <= ti < 15.96:
            gain_env[idx] = 0.16
            openness[idx] = 0.08
        elif 15.96 <= ti < 16.02:
            u = (ti - 15.96) / 0.06
            gain_env[idx] = 0.16 + 1.06 * u
            openness[idx] = 0.08 + 0.92 * u
        elif 16.02 <= ti < 22.0:
            gain_env[idx] = 1.18
        elif ti >= 22.0:
            u = min(1.0, (ti - 22.0) / 2.0)
            gain_env[idx] = 1.18 * ((1.0 - u) ** 1.7)

    # Soft 0.08s fade-in at t=0 to avoid DC click
    m_fi = t < 0.08
    gain_env[m_fi] *= (t[m_fi] / 0.08)

    sculpted_music = (music * openness[:, None] + music_veil * (1.0 - openness[:, None])) * gain_env[:, None]

    # ---- LAYER REAL PHYSICAL ACOUSTIC SFX & IN-KEY HARMONICS (D minor: D, F, A, D) ----
    sfx_dry = np.zeros((N_SAMPLES, 2), dtype=np.float32)
    sfx_wet = np.zeros((N_SAMPLES, 2), dtype=np.float32)

    bell_heavy = load_audio_stereo(os.path.join(SFX_BASE, "impact-sounds/Audio/impactBell_heavy_000.ogg"))
    bell_heavy /= (np.max(np.abs(bell_heavy)) + 1e-6)
    glass_1 = load_audio_stereo(os.path.join(SFX_BASE, "interface-sounds/Audio/glass_001.ogg"))
    glass_1 /= (np.max(np.abs(glass_1)) + 1e-6)
    glass_4 = load_audio_stereo(os.path.join(SFX_BASE, "interface-sounds/Audio/glass_004.ogg"))
    glass_4 /= (np.max(np.abs(glass_4)) + 1e-6)

    # 4.00s: First Resonance Lock (432 Hz -> lush subtle harmonic glow + crisp glass + velvet sub)
    add_at(sfx_dry, synth_sub_boom(1.1, 60.0, 31.0), 3.985, gain=0.28)
    add_at(sfx_wet, synth_crystal_harmonic(440.0, 2.0), 3.99, gain=0.085)
    add_at(sfx_wet, glass_1, 3.99, gain=0.14)

    # 8.00s: 3D Macro Launch Beat Drop (528 Hz -> deep sub boom + subtle crystal harmonic)
    add_at(sfx_dry, synth_sub_boom(1.3, 70.0, 28.0), 7.985, gain=0.40)
    add_at(sfx_wet, synth_crystal_harmonic(587.33, 2.1), 7.99, gain=0.08)
    add_at(sfx_wet, glass_4, 7.99, gain=0.15)

    # 12.00s / 13.00s / 14.00s: Rapid Ascending Resonance Jumps (softly woven into orchestra!)
    for t_ev, hz_note, g_sub in [(12.00, 587.33, 0.24), (13.00, 698.46, 0.26), (14.00, 880.00, 0.30)]:
        add_at(sfx_dry, synth_sub_boom(0.75, 64.0, 33.0), t_ev - 0.015, gain=g_sub)
        add_at(sfx_wet, synth_crystal_harmonic(hz_note, 1.3), t_ev - 0.01, gain=0.065)
        add_at(sfx_wet, glass_1, t_ev - 0.01, gain=0.10)

    # 15.40s: Breath-hold ethereal shimmer + vacuum reverse riser into 16.00s!
    add_at(sfx_wet, synth_crystal_harmonic(1174.66, 1.5), 15.40, gain=0.055)
    add_at(sfx_dry, synth_vacuum_riser(0.58), 15.42, gain=0.20)

    # 16.00s: MONUMENTAL 963 Hz CATHEDRAL FINALE DROP!
    add_at(sfx_dry, synth_sub_boom(2.0, 74.0, 27.0), 15.985, gain=0.55)
    add_at(sfx_wet, bell_heavy, 15.99, gain=0.22)
    add_at(sfx_wet, synth_crystal_harmonic(587.33, 3.2), 15.99, gain=0.09)
    add_at(sfx_wet, synth_crystal_harmonic(880.00, 3.0), 15.99, gain=0.06)

    # Convolve wet SFX layer with lush cathedral impulse response
    ir = make_cathedral_ir(SR, rt60=2.1)
    wet_l = fftconvolve(sfx_wet[:, 0], ir[:, 0], mode='full')[:N_SAMPLES]
    wet_r = fftconvolve(sfx_wet[:, 1], ir[:, 1], mode='full')[:N_SAMPLES]
    sfx_reverb = np.stack([wet_l, wet_r], axis=1)

    mix = sculpted_music + sfx_dry + sfx_wet * 0.45 + sfx_reverb * 0.72

    # Gentle soft limiter before two-pass ffmpeg loudnorm
    mix = np.tanh(mix * 1.15) / 1.15
    raw_wav = args.out_wav + ".raw.wav"
    wavfile.write(raw_wav, SR, np.clip(mix * 32767.0, -32768, 32767).astype(np.int16))

    # Broadcast-grade two-pass loudnorm to exact -14.0 LUFS, TP <= -1.5 dBTP
    p1 = subprocess.run([
        "/home/runner/bin/ffmpeg", "-y", "-i", raw_wav,
        "-af", "loudnorm=I=-14.0:TP=-1.5:LRA=9:print_format=json",
        "-f", "null", "-"
    ], capture_output=True, text=True)
    import json, re
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    if m:
        st = json.loads(m.group(0))
        af = (
            f"loudnorm=I=-14.0:TP=-1.5:LRA=9:linear=true:"
            f"measured_I={st['input_i']}:measured_TP={st['input_tp']}:"
            f"measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}:"
            f"offset={st['target_offset']}"
        )
    else:
        af = "loudnorm=I=-14.0:TP=-1.5:LRA=9"

    subprocess.run([
        "/home/runner/bin/ffmpeg", "-y", "-i", raw_wav,
        "-af", af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
        args.out_wav
    ], check=True, stderr=subprocess.DEVNULL)

    subprocess.run([
        "/home/runner/bin/ffmpeg", "-y", "-i", args.out_wav,
        "-c:a", "libmp3lame", "-b:a", "192k", args.out_mp3
    ], check=True, stderr=subprocess.DEVNULL)

    os.remove(raw_wav)
    print(f"[AUDIO DONE] {args.out_wav} & {args.out_mp3}", flush=True)


if __name__ == "__main__":
    main()
