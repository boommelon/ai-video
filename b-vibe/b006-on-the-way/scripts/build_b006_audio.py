import json
import math
import os
import subprocess
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
FPS = 30
FFMPEG = r"E:\tools\video-ops\venv\Scripts\ffmpeg.exe"
WORK = r"E:\tools\b006_render\audio"
LINES_DIR = os.path.join(WORK, "lines")
OUT_WAV = os.path.join(WORK, "master_audio.wav")
OUT_MP3 = os.path.join(WORK, "master_audio.mp3")
PLAN_JSON = r"E:\tools\b006_render\timeline_plan.json"


def load_wav_mono_48k(path, atempo=1.0):
    cmd = [FFMPEG, "-y", "-i", path]
    if abs(atempo - 1.0) > 1e-3:
        cmd += ["-af", f"atempo={atempo:.3f}"]
    cmd += ["-ar", str(SR), "-ac", "1", "-f", "f32le", "pipe:1"]
    raw = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
    arr = np.frombuffer(raw, dtype=np.float32).copy()
    return np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)


def trim_silence(x, thresh_db=-34.0, pad_pre=0.03, pad_post=0.05):
    if len(x) == 0:
        return x
    peak = np.max(np.abs(x)) + 1e-8
    thresh = peak * (10.0 ** (thresh_db / 20.0))
    idx = np.where(np.abs(x) > thresh)[0]
    if len(idx) == 0:
        return x
    s = max(0, idx[0] - int(pad_pre * SR))
    e = min(len(x), idx[-1] + int(pad_post * SR))
    out = x[s:e].copy()
    f = min(int(0.01 * SR), len(out) // 4)
    if f > 0:
        out[:f] *= np.linspace(0, 1, f, dtype=np.float32)
        out[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
    return out


def rms_normalize(x, target_rms=0.19):
    r = np.sqrt(np.mean(x * x) + 1e-10)
    g = min(4.0, target_rms / r)
    y = x * g
    pk = np.max(np.abs(y)) + 1e-8
    if pk > 0.90:
        y *= 0.90 / pk
    return y


def apply_cabin_voice_eq(x):
    """Authentic enclosed sedan cabin voice: warm close proximity + tight 12ms box reflections + slight high rolloff."""
    b_hp, a_hp = signal.butter(2, 105 / (SR / 2), btype="highpass")
    y = signal.lfilter(b_hp, a_hp, x)
    b_lp, a_lp = signal.butter(2, 5600 / (SR / 2), btype="lowpass")
    y = signal.lfilter(b_lp, a_lp, y)
    # Subtle warm chest body boost around 240Hz
    b_w, a_w = signal.butter(2, [160 / (SR / 2), 380 / (SR / 2)], btype="bandpass")
    y = y + 0.18 * signal.lfilter(b_w, a_w, y)
    # Tight enclosed car interior reflections
    ref = np.zeros_like(y)
    for d_ms, gain in [(8, 0.18), (15, 0.12), (24, 0.06)]:
        d = int(d_ms * 0.001 * SR)
        if d < len(y):
            ref[d:] += gain * y[:-d]
    return (y * 0.92 + ref).astype(np.float32)


def apply_outdoor_voice_eq(x):
    """Grounded outdoor rainy-overhang voice: slight distance air damping + subtle wet-concrete early reflections."""
    b_hp, a_hp = signal.butter(2, 130 / (SR / 2), btype="highpass")
    y = signal.lfilter(b_hp, a_hp, x)
    b_lp, a_lp = signal.butter(2, 6200 / (SR / 2), btype="lowpass")
    y = signal.lfilter(b_lp, a_lp, y)
    # Wet overhang subtle slap & open-air tail (makes voices sit INSIDE the rain instead of dry studio!)
    tail = np.zeros_like(y)
    for d_ms, gain in [(26, 0.14), (54, 0.09), (92, 0.05)]:
        d = int(d_ms * 0.001 * SR)
        if d < len(y):
            tail[d:] += gain * y[:-d]
    b_t, a_t = signal.butter(2, 2600 / (SR / 2), btype="lowpass")
    tail = signal.lfilter(b_t, a_t, tail)
    return (y * 0.88 + tail).astype(np.float32)


def apply_nav_speaker_eq(x):
    """Authentic car dashboard small speaker bandpass (400Hz-3500Hz) + compression."""
    b, a = signal.butter(3, [400 / (SR / 2), 3500 / (SR / 2)], btype="bandpass")
    y = signal.lfilter(b, a, x)
    y = np.tanh(y * 1.75) * 0.65
    d1 = int(0.012 * SR)
    ref = np.zeros_like(y)
    ref[d1:] += 0.15 * y[:-d1]
    return (y + ref).astype(np.float32)


def pink_noise(n, rng):
    white = rng.standard_normal(n).astype(np.float32)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    spec = np.fft.rfft(white)
    scale = 1.0 / np.maximum(freqs, 25.0) ** 0.62
    scale[0] = 0.0
    out = np.fft.irfft(spec * scale, n=n).astype(np.float32)
    out /= (np.std(out) + 1e-8)
    return out


def synth_rain_bed(dur_s, seed=42):
    """Warm, soft, realistic nocturnal rain bed (no harsh white-noise hiss!)."""
    n = int(dur_s * SR)
    rng = np.random.default_rng(seed)

    pL = pink_noise(n, rng)
    pR = pink_noise(n, rng)
    # Gentle warm rain bandpass (220Hz - 4400Hz -> lush wet rain, zero harsh hiss)
    b_bp, a_bp = signal.butter(2, [220 / (SR / 2), 4400 / (SR / 2)], btype="bandpass")
    outL = signal.lfilter(b_bp, a_bp, pL) * 0.044
    outR = signal.lfilter(b_bp, a_bp, pR) * 0.044

    # Soft organic rain droplets on wet pavement
    num_drops = int(dur_s * 95)
    drop_t = rng.integers(0, max(1, n - 1200), size=num_drops)
    drop_f = rng.uniform(1100, 3800, size=num_drops)
    drop_a = rng.uniform(0.006, 0.022, size=num_drops)
    drop_pan = rng.uniform(0.15, 0.85, size=num_drops)
    t_small = np.arange(700, dtype=np.float32) / SR
    for i in range(num_drops):
        env = np.exp(-t_small * rng.uniform(100, 220)) * drop_a[i]
        imp = np.sin(2 * np.pi * drop_f[i] * t_small) * env
        st = drop_t[i]
        outL[st:st + 700] += imp * (1.0 - drop_pan[i])
        outR[st:st + 700] += imp * drop_pan[i]

    outdoor = np.stack([outL, outR], axis=1).astype(np.float32)

    # Close soft umbrella nylon patter
    umbL = np.zeros(n, dtype=np.float32)
    umbR = np.zeros(n, dtype=np.float32)
    num_u = int(dur_s * 48)
    ut = rng.integers(0, max(1, n - 1200), size=num_u)
    t_u = np.arange(900, dtype=np.float32) / SR
    for i in range(num_u):
        f0 = rng.uniform(240, 780)
        amp = rng.uniform(0.010, 0.032)
        pan = rng.uniform(0.25, 0.75)
        env = np.exp(-t_u * rng.uniform(65, 145))
        sig = (np.sin(2 * np.pi * f0 * t_u) * 0.65 + rng.standard_normal(900).astype(np.float32) * 0.35) * env * amp
        st = ut[i]
        umbL[st:st + 900] += sig * (1.0 - pan)
        umbR[st:st + 900] += sig * pan
    b_u, a_u = signal.butter(2, [180 / (SR / 2), 2000 / (SR / 2)], btype="bandpass")
    umbL = signal.lfilter(b_u, a_u, umbL)
    umbR = signal.lfilter(b_u, a_u, umbR)
    umbrella = np.stack([umbL, umbR], axis=1).astype(np.float32)

    # Muffled enclosed car cabin rain + subtle warm engine idle hum
    b_cab, a_cab = signal.butter(3, 620 / (SR / 2), btype="lowpass")
    cabL = signal.lfilter(b_cab, a_cab, outL) * 0.55
    cabR = signal.lfilter(b_cab, a_cab, outR) * 0.55
    t_all = np.arange(n, dtype=np.float32) / SR
    idle = (np.sin(2 * np.pi * 46.0 * t_all) * 0.014 +
            np.sin(2 * np.pi * 92.0 * t_all) * 0.007 +
            np.sin(2 * np.pi * 138.0 * t_all) * 0.0025)
    idle *= (1.0 + 0.07 * np.sin(2 * np.pi * 2.1 * t_all))
    cabL += idle
    cabR += idle
    # Soft muffled raindrops on roof glass
    num_r = int(dur_s * 16)
    rt = rng.integers(0, max(1, n - 1200), size=num_r)
    for i in range(num_r):
        f0 = rng.uniform(120, 290)
        amp = rng.uniform(0.008, 0.022)
        pan = rng.uniform(0.25, 0.75)
        env = np.exp(-t_u * rng.uniform(50, 95))
        thud = np.sin(2 * np.pi * f0 * t_u) * env * amp
        st = rt[i]
        cabL[st:st + 900] += thud * (1.0 - pan)
        cabR[st:st + 900] += thud * pan
    cabin = np.stack([cabL, cabR], axis=1).astype(np.float32)

    return outdoor, umbrella, cabin


def sfx_umbrella_open():
    dur = 0.34
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(101)
    wn = rng.standard_normal(n).astype(np.float32)
    b, a = signal.butter(2, [220 / (SR / 2), 2200 / (SR / 2)], btype="bandpass")
    whoosh = signal.lfilter(b, a, wn) * np.exp(-((t - 0.09) / 0.060) ** 2) * 0.28
    c_t = np.maximum(0.0, t - 0.13)
    click = (t >= 0.13) * (np.sin(2 * np.pi * 2000 * c_t) * 0.14 + np.sin(2 * np.pi * 4100 * c_t) * 0.08) * np.exp(-c_t * 145)
    m = whoosh + click
    return np.stack([m * 0.9, m * 0.85], axis=1).astype(np.float32)


def sfx_car_unlock_double():
    dur = 0.52
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    out = np.zeros(n, dtype=np.float32)
    for t0 in [0.02, 0.20]:
        dt = t - t0
        mask = (dt >= 0) & (dt < 0.085)
        env = np.where(mask, np.minimum(1.0, dt / 0.008) * np.minimum(1.0, (0.085 - dt) / 0.015), 0.0)
        tone = (np.sin(2 * np.pi * 1680 * np.maximum(dt, 0)) * 0.55 +
                np.sin(2 * np.pi * 3360 * np.maximum(dt, 0)) * 0.24)
        out += tone * env * 0.19
    d = int(0.048 * SR)
    out[d:] += out[:-d] * 0.22
    return np.stack([out * 0.72, out * 1.0], axis=1).astype(np.float32)


def sfx_car_door_close(pan=0.5):
    dur = 0.40
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(202)
    thump = (np.sin(2 * np.pi * 70 * t) * 0.70 + np.sin(2 * np.pi * 115 * t) * 0.32) * np.exp(-t * 28.0)
    wn = rng.standard_normal(n).astype(np.float32)
    b, a = signal.butter(2, [550 / (SR / 2), 2800 / (SR / 2)], btype="bandpass")
    latch = signal.lfilter(b, a, wn) * np.exp(-t * 88.0) * 0.38
    m = (thump * 0.72 + latch * 0.38) * np.minimum(1.0, t / 0.004)
    return np.stack([m * (1.2 - pan), m * (0.2 + pan)], axis=1).astype(np.float32)


def sfx_seatbelt_click():
    dur = 0.18
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(303)
    wn = rng.standard_normal(n).astype(np.float32)
    b, a = signal.butter(2, [1700 / (SR / 2), 5800 / (SR / 2)], btype="bandpass")
    c1 = signal.lfilter(b, a, wn) * np.exp(-t * 165) * 0.26
    t2 = np.maximum(0.0, t - 0.040)
    c2 = (t >= 0.040) * (np.sin(2 * np.pi * 2800 * t2) * 0.18 + np.sin(2 * np.pi * 4900 * t2) * 0.10) * np.exp(-t2 * 185)
    m = c1 + c2
    return np.stack([m * 0.7, m * 1.0], axis=1).astype(np.float32)


def sfx_voice_chime():
    dur = 0.32
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    n1 = np.sin(2 * np.pi * 880 * t) * np.exp(-t * 19) * 0.14
    t2 = np.maximum(0.0, t - 0.075)
    n2 = (t >= 0.075) * np.sin(2 * np.pi * 1318.5 * t2) * np.exp(-t2 * 15) * 0.16
    m = n1 + n2
    return np.stack([m, m], axis=1).astype(np.float32)


def sfx_gear_shift():
    dur = 0.20
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    m = (np.sin(2 * np.pi * 175 * t) * 0.18 * np.exp(-t * 50) +
         (t >= 0.048) * np.sin(2 * np.pi * 310 * np.maximum(0, t - 0.048)) * 0.12 * np.exp(-np.maximum(0, t - 0.048) * 70))
    return np.stack([m * 0.9, m * 0.9], axis=1).astype(np.float32)


def sfx_wiper_cycle_soft():
    """Ultra-subtle realistic wet-rubber windshield wiper (background ambience, never loud metronome)."""
    dur = 1.26
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(404)

    b1, a1 = signal.butter(3, [320 / (SR / 2), 1350 / (SR / 2)], btype="bandpass")
    n1 = signal.lfilter(b1, a1, rng.standard_normal(n).astype(np.float32))
    s_up = np.maximum(0.0, np.sin(np.pi * np.clip((t - 0.02) / 0.52, 0.0, 1.0)))
    env_up = np.where((t >= 0.02) & (t <= 0.54), s_up ** 1.4, 0.0)
    wipe_up = n1 * env_up * 0.085

    dt_top = np.maximum(0.0, t - 0.55)
    click_top = (t >= 0.55) * (np.sin(2 * np.pi * 240 * dt_top) * 0.026) * np.exp(-dt_top * 105)

    b2, a2 = signal.butter(3, [280 / (SR / 2), 1150 / (SR / 2)], btype="bandpass")
    n2 = signal.lfilter(b2, a2, rng.standard_normal(n).astype(np.float32))
    s_dn = np.maximum(0.0, np.sin(np.pi * np.clip((t - 0.60) / 0.52, 0.0, 1.0)))
    env_dn = np.where((t >= 0.60) & (t <= 1.12), s_dn ** 1.4, 0.0)
    wipe_dn = n2 * env_dn * 0.072

    dt_bot = np.maximum(0.0, t - 1.14)
    click_bot = (t >= 1.14) * (np.sin(2 * np.pi * 210 * dt_bot) * 0.022) * np.exp(-dt_bot * 110)

    m = wipe_up + click_top + wipe_dn + click_bot
    pan = 0.5 - 0.14 * np.sin(np.pi * np.clip(t / 1.16, 0.0, 1.0))
    return np.stack([m * (1.0 - pan + 0.35), m * (pan + 0.35)], axis=1).astype(np.float32)


def sfx_turn_signal_distant(count=4, interval=0.66):
    """Subtle distant street-side U-turn blinker & low turning tires on wet pavement."""
    dur = count * interval + 0.2
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(512)
    # Soft distant wet tire turning hiss
    b, a = signal.butter(2, [300 / (SR / 2), 2400 / (SR / 2)], btype="bandpass")
    tire = signal.lfilter(b, a, rng.standard_normal(n).astype(np.float32)) * 0.048 * np.minimum(1.0, t / 0.3)
    # Subtle low engine rev starting the U-turn
    eng = (np.sin(2 * np.pi * 68 * t) * 0.035 + np.sin(2 * np.pi * 136 * t) * 0.018) * np.minimum(1.0, t / 0.4)
    m = tire + eng
    return np.stack([m * 0.9, m * 0.9], axis=1).astype(np.float32)


def sfx_car_passby_splash(dur=4.3, peak_t=1.20):
    """Restrained everyday family sedan smooth passby + crisp wet-asphalt tire splash (NO aggressive sports-car roar!)."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(707)

    x = (t - peak_t) * 14.0
    y_lat = 5.2
    dist = np.sqrt(x * x + y_lat * y_lat)
    att = (y_lat / dist) ** 1.25
    radial_v = (x / dist) * 12.5
    doppler = 340.0 / (340.0 + radial_v)

    # Gentle restrained ordinary commuter sedan low hum (soft lowpass 320Hz, never motorcycle/sports-car growl!)
    rpm_hz = (58.0 + 18.0 * np.clip(t / 2.2, 0, 1.1)) * doppler
    phase = np.cumsum(2 * np.pi * rpm_hz / SR)
    eng = (np.sin(phase) * 0.55 + np.sin(2 * phase) * 0.25 + np.sin(3 * phase) * 0.08)
    b_e, a_e = signal.butter(2, [55 / (SR / 2), 340 / (SR / 2)], btype="bandpass")
    eng = signal.lfilter(b_e, a_e, eng) * att * 0.11

    # Dominant realistic sound: wet tires gliding briskly through rain-slick street water ("shua-la---")
    wn = rng.standard_normal(n).astype(np.float32)
    b_w1, a_w1 = signal.butter(2, [380 / (SR / 2), 3400 / (SR / 2)], btype="bandpass")
    splash_hi = signal.lfilter(b_w1, a_w1, wn)
    b_w2, a_w2 = signal.butter(2, [140 / (SR / 2), 700 / (SR / 2)], btype="bandpass")
    splash_lo = signal.lfilter(b_w2, a_w2, rng.standard_normal(n).astype(np.float32))
    splash = (splash_hi * 0.56 + splash_lo * 0.44) * (att ** 1.38) * 0.36

    fade_in = np.minimum(1.0, t / 0.35)
    fade_out = np.minimum(1.0, (dur - t) / 1.05)
    mono = (eng + splash) * fade_in * fade_out

    pan = np.clip(0.5 + np.tanh(x / 7.5) * 0.45, 0.05, 0.95)
    return np.stack([mono * np.sqrt(1.0 - pan), mono * np.sqrt(pan)], axis=1).astype(np.float32)


def sfx_quiet_exhale():
    """Ultra-subtle, natural human quiet sigh / resigned exhale in the rain at the ending beat."""
    dur = 0.72
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(909)
    wn = rng.standard_normal(n).astype(np.float32)
    # Soft vocal-tract formant-shaped breath (450Hz + 1250Hz)
    b1, a1 = signal.butter(2, [300 / (SR / 2), 850 / (SR / 2)], btype="bandpass")
    b2, a2 = signal.butter(2, [1050 / (SR / 2), 2100 / (SR / 2)], btype="bandpass")
    breath = signal.lfilter(b1, a1, wn) * 0.65 + signal.lfilter(b2, a2, wn) * 0.35
    env = np.maximum(0.0, np.sin(np.pi * np.clip(t / dur, 0.0, 1.0))) ** 1.6 * np.exp(-t * 1.4)
    m = breath * env * 0.095
    return np.stack([m, m], axis=1).astype(np.float32)


def add_stereo(buf, clip, start_s, gain=1.0):
    st = int(round(start_s * SR))
    if st < 0:
        clip = clip[-st:]
        st = 0
    end = min(len(buf), st + len(clip))
    if end <= st:
        return
    buf[st:end] += clip[:end - st] * gain


def add_mono(buf, clip, start_s, gain=1.0, pan=0.5):
    st = int(round(start_s * SR))
    if st < 0:
        clip = clip[-st:]
        st = 0
    end = min(len(buf), st + len(clip))
    if end <= st:
        return
    c = clip[:end - st] * gain
    buf[st:end, 0] += c * math.sqrt(1.0 - pan) * 1.414
    buf[st:end, 1] += c * math.sqrt(pan) * 1.414


def compute_frame_speech_envelopes(dialogue_tracks, wavs, total_frames):
    """Per-frame [0..1] RMS speech energy per speaker for authentic 2D anime lip-sync!"""
    chen_env = np.zeros(total_frames, dtype=np.float32)
    lin_env = np.zeros(total_frames, dtype=np.float32)
    hop = SR / FPS
    win = int(SR * 0.040)

    for dt in dialogue_tracks:
        spk = dt["speaker"]
        if spk not in ("陈哥", "小林"):
            continue
        w = wavs[dt["id"]]
        t0 = dt["start_s"]
        f0 = max(0, int(math.floor(t0 * FPS)))
        f1 = min(total_frames, int(math.ceil(dt["end_s"] * FPS)) + 1)
        for f in range(f0, f1):
            local_s = (f / FPS) - t0
            c_idx = int(round(local_s * SR))
            a = max(0, c_idx - win // 2)
            b = min(len(w), c_idx + win // 2)
            if b > a:
                rms = float(np.sqrt(np.mean(w[a:b] ** 2)))
                val = min(1.0, rms / 0.22)
                if spk == "陈哥":
                    chen_env[f] = max(chen_env[f], val)
                else:
                    lin_env[f] = max(lin_env[f], val)

    # Smooth slightly across 2 frames for organic anime lip motion
    for arr in (chen_env, lin_env):
        if len(arr) >= 3:
            arr[1:-1] = 0.25 * arr[:-2] + 0.50 * arr[1:-1] + 0.25 * arr[2:]
    return chen_env.tolist(), lin_env.tolist()


def main():
    line_ids = [
        "L01_chen", "L02_lin", "L03_chen", "L04_lin",
        "L05_chen", "L06_lin", "L07_chen", "L08_nav",
        "L09_chen", "L10_lin", "L11_chen", "L12_lin",
        "L13_chen", "L14_lin", "L15_lin", "L16_chen",
    ]
    subtitles = {
        "L01_chen": ("陈哥", "哎小林，回呢？走，捎你一程。"),
        "L02_lin":  ("小林", "不用不用陈哥，就两站地铁，不麻烦您。"),
        "L03_chen": ("陈哥", "客气啥，这么大雨，走吧走吧！"),
        "L04_lin":  ("小林", "那行，太谢谢陈哥了！"),
        "L05_chen": ("陈哥", "你住哪片啊？"),
        "L06_lin":  ("小林", "往东，锦绣花园。"),
        "L07_chen": ("陈哥", "导航去锦绣花园。"),
        "L08_nav":  ("导航", "开始导航，前方拥堵2.4公里，预计用时28分钟。"),
        "L09_chen": ("陈哥", "你们组最近……还挺忙吧？"),
        "L10_lin":  ("小林", "嗯，还行，正常下班。"),
        "L11_chen": ("陈哥", "嗯，早点回挺好。"),
        "L12_lin":  ("小林", "陈哥，要不前面地铁口放我就行，不耽误您回家。"),
        "L13_chen": ("陈哥", "那哪行，下着雨呢，都开这儿了，直接送楼下。"),
        "L14_lin":  ("小林", "……行，太谢谢陈哥了。"),
        "L15_lin":  ("小林", "今天真太麻烦陈哥了，改天请你吃饭！"),
        "L16_chen": ("陈哥", "客气啥，必须的，快进去吧雨大！"),
    }

    wavs = {}
    durs = {}
    for lid in line_ids:
        p = os.path.join(LINES_DIR, f"{lid}.wav")
        if not os.path.exists(p):
            p = os.path.join(WORK, "edge_backup", f"{lid}.mp3")
        spd = 1.05 if lid == "L08_nav" else 1.10
        raw = load_wav_mono_48k(p, atempo=spd)
        trimmed = trim_silence(raw, thresh_db=-33.0, pad_pre=0.025, pad_post=0.045)
        if lid == "L08_nav":
            proc = rms_normalize(apply_nav_speaker_eq(trimmed), target_rms=0.175)
        elif lid in ["L01_chen", "L02_lin", "L03_chen", "L04_lin", "L15_lin"]:
            proc = rms_normalize(apply_outdoor_voice_eq(trimmed), target_rms=0.215)
        else:
            proc = rms_normalize(apply_cabin_voice_eq(trimmed), target_rms=0.210)
        wavs[lid] = proc
        durs[lid] = len(proc) / SR
        print(f"Loaded {lid}: {durs[lid]:.3f}s")

    # ============================================================
    # MASTER CINEMATIC TIMELINE V2 (~58.2s crisp pacing, <= 60s!)
    # ============================================================
    events = {}
    dialogue_tracks = []
    shots = []
    wiper_times = []

    def place_line(lid, t_start, pan=0.5, gain=1.0):
        t_end = t_start + durs[lid]
        spk, txt = subtitles[lid]
        dialogue_tracks.append({
            "id": lid, "speaker": spk, "text": txt,
            "start_s": round(t_start, 3), "end_s": round(t_end, 3),
            "pan": pan, "gain": gain
        })
        return t_end

    # --- ACT 1: OFFICE OVERHANG ---
    t = 0.0
    s01_start = t
    events["umbrella_open"] = 0.16
    events["car_unlock"] = 0.44
    t = place_line("L01_chen", 0.78, pan=0.56, gain=1.0)
    s01_end = t + 0.08
    shots.append({"id": "S01_entrance_chen", "start_s": s01_start, "end_s": s01_end, "env": "outdoor"})

    s02a_start = s01_end
    t = place_line("L02_lin", s02a_start + 0.06, pan=0.45, gain=1.0)
    s02a_end = t + 0.08
    shots.append({"id": "S02a_lin_decline", "start_s": s02a_start, "end_s": s02a_end, "env": "outdoor_umb"})

    s02b_start = s02a_end
    t = place_line("L03_chen", s02b_start + 0.06, pan=0.56, gain=1.0)
    s02b_end = t + 0.08
    shots.append({"id": "S02b_chen_insist", "start_s": s02b_start, "end_s": s02b_end, "env": "outdoor"})

    s03_start = s02b_end
    t = place_line("L04_lin", s03_start + 0.34, pan=0.48, gain=1.0)
    s03_end = t + 0.14
    shots.append({"id": "S03_lin_accept", "start_s": s03_start, "end_s": s03_end, "env": "outdoor_umb"})

    # --- ACT 2: INSIDE CAR -> REALIZATION FREEZE -> NAV ---
    s04_start = s03_end
    events["door_close_1"] = s04_start + 0.03
    events["door_close_2"] = s04_start + 0.34
    t = place_line("L05_chen", s04_start + 0.56, pan=0.56, gain=1.0)
    events["seatbelt_click"] = t + 0.05
    t = place_line("L06_lin", t + 0.14, pan=0.38, gain=0.96)
    # Brother Chen freezes for 0.95s when hearing "East, Jinxiu Garden"!
    events["chen_freeze_start"] = round(t, 3)
    events["chen_freeze_end"] = round(t + 0.95, 3)
    events["voice_chime"] = round(t + 0.95, 3)
    t = place_line("L07_chen", t + 1.12, pan=0.55, gain=0.96)
    s04_end = t + 0.10
    shots.append({"id": "S04_chen_seatbelt_freeze", "start_s": s04_start, "end_s": s04_end, "env": "cabin"})

    s05_start = s04_end
    events["nav_route_pop"] = round(s05_start + 0.24, 3)
    t = place_line("L08_nav", s05_start + 0.26, pan=0.50, gain=0.96)
    events["gear_shift"] = round(t + 0.08, 3)
    s05_end = t + 0.30
    shots.append({"id": "S05_nav_console", "start_s": s05_start, "end_s": s05_end, "env": "cabin"})

    # --- ACT 3: TRAFFIC JAM, WIPERS & SUBWAY WINDOW ---
    s06_start = s05_end
    wiper_period = 2.05
    t = s06_start + 1.15
    t = place_line("L09_chen", t, pan=0.42, gain=0.96)
    t = place_line("L10_lin", t + 0.20, pan=0.58, gain=0.96)
    t = place_line("L11_chen", t + 0.20, pan=0.42, gain=0.96)
    s06_end = t + 0.95
    shots.append({"id": "S06_cabin_jam_awkward", "start_s": s06_start, "end_s": s06_end, "env": "cabin"})

    s07_start = s06_end
    s07_end = s07_start + 2.65
    shots.append({"id": "S07_subway_window", "start_s": s07_start, "end_s": s07_end, "env": "cabin"})

    s08_start = s07_end
    t = place_line("L12_lin", s08_start + 0.12, pan=0.58, gain=0.98)
    t = place_line("L13_chen", t + 0.14, pan=0.42, gain=1.0)
    t = place_line("L14_lin", t + 0.20, pan=0.58, gain=0.95)
    s08_end = t + 0.85
    shots.append({"id": "S08_cabin_jam_trapped", "start_s": s08_start, "end_s": s08_end, "env": "cabin"})

    wt = s06_start + 0.12
    while wt < s08_end - 0.50:
        wiper_times.append(round(wt, 3))
        wt += wiper_period

    # --- ACT 4: ARRIVAL FAREWELL (CLEAN NO-SEATBELT CLOSEUP + XIAOLIN CURBSIDE) ---
    s09a_start = s08_end
    events["door_open_arrival"] = round(s09a_start + 0.04, 3)
    t = place_line("L15_lin", s09a_start + 0.18, pan=0.46, gain=1.0)
    s09a_end = t + 0.08
    shots.append({"id": "S09a_lin_thanks", "start_s": s09a_start, "end_s": s09a_end, "env": "outdoor_umb"})

    s09b_start = s09a_end
    t = place_line("L16_chen", s09b_start + 0.08, pan=0.54, gain=1.02)
    events["door_close_arrival"] = round(t + 0.12, 3)
    s09b_end = t + 0.45
    shots.append({"id": "S09b_chen_farewell", "start_s": s09b_start, "end_s": s09b_end, "env": "door_open"})

    # --- ACT 5: CURBSIDE WATCH -> 180 U-TURN -> HEADLIGHT SWEEP -> OPPOSITE TAILLIGHTS -> SPEECHLESS ENDING ---
    s10_start = s09b_end
    s10_end = s10_start + 1.05
    shots.append({"id": "S10_curbside_watch", "start_s": s10_start, "end_s": s10_end, "env": "outdoor_umb"})

    s11_start = s10_end
    events["uturn_blinker"] = round(s11_start + 0.05, 3)
    s11_end = s11_start + 2.30
    shots.append({"id": "S11_uturn_180", "start_s": s11_start, "end_s": s11_end, "env": "outdoor"})

    s12a_start = s11_end
    events["passby_start"] = round(s12a_start - 0.42, 3)
    events["headlight_peak"] = round(s12a_start + 0.72, 3)
    s12a_end = s12a_start + 1.65
    shots.append({"id": "S12a_headlight_shock", "start_s": s12a_start, "end_s": s12a_end, "env": "outdoor_umb"})

    s12b_start = s12a_end
    s12b_end = s12b_start + 2.60
    shots.append({"id": "S12b_taillights_recede", "start_s": s12b_start, "end_s": s12b_end, "env": "outdoor_umb"})

    s13_start = s12b_end
    events["quiet_exhale"] = round(s13_start + 1.05, 3)
    s13_end = s13_start + 2.95
    shots.append({"id": "S13_ending_rain_drop", "start_s": s13_start, "end_s": s13_end, "env": "outdoor_umb"})

    cur_f = 0
    for sh in shots:
        dur_f = max(15, int(round((sh["end_s"] - sh["start_s"]) * FPS)))
        sh["start_frame"] = cur_f
        sh["duration_frames"] = dur_f
        sh["start_s"] = round(cur_f / FPS, 4)
        cur_f += dur_f
        sh["end_frame"] = cur_f
        sh["end_s"] = round(cur_f / FPS, 4)
        sh["duration_s"] = round(dur_f / FPS, 4)

    total_frames = cur_f
    total_dur_s = total_frames / FPS
    print(f"TOTAL DURATION V2: {total_dur_s:.3f}s ({total_frames} frames @ {FPS}fps)")

    # ============================================================
    # RENDER STEREO 48KHZ MASTER AUDIO TRACK
    # ============================================================
    n_tot = int(round(total_dur_s * SR))
    mix = np.zeros((n_tot, 2), dtype=np.float32)

    outdoor_bed, umbrella_bed, cabin_bed = synth_rain_bed(total_dur_s + 1.0, seed=2026)

    env_out = np.zeros(n_tot, dtype=np.float32)
    env_umb = np.zeros(n_tot, dtype=np.float32)
    env_cab = np.zeros(n_tot, dtype=np.float32)

    for sh in shots:
        a = int(sh["start_s"] * SR)
        b = min(n_tot, int(sh["end_s"] * SR))
        e = sh["env"]
        if e == "outdoor":
            env_out[a:b] = 1.0
            env_umb[a:b] = 0.22
        elif e == "outdoor_umb":
            env_out[a:b] = 0.82
            env_umb[a:b] = 0.88
        elif e == "cabin":
            env_cab[a:b] = 1.0
        elif e == "door_open":
            env_out[a:b] = 0.68
            env_umb[a:b] = 0.30
            env_cab[a:b] = 0.48

    win = int(0.08 * SR)
    ker = np.ones(win, dtype=np.float32) / win
    env_out = np.convolve(env_out, ker, mode="same")
    env_umb = np.convolve(env_umb, ker, mode="same")
    env_cab = np.convolve(env_cab, ker, mode="same")

    # Gentle intro fade-in (0.2s) and lingering emotional rain fade-out (1.15s)
    fi = int(0.20 * SR)
    fo = int(1.15 * SR)
    master_fade = np.ones(n_tot, dtype=np.float32)
    master_fade[:fi] = np.linspace(0, 1, fi)
    master_fade[-fo:] = np.linspace(1, 0, fo) ** 1.4

    mix += outdoor_bed[:n_tot] * env_out[:, None] * 0.85
    mix += umbrella_bed[:n_tot] * env_umb[:, None] * 0.72
    mix += cabin_bed[:n_tot] * env_cab[:, None] * 1.05

    # Layer refined Foley SFX synced to exact timeline events
    add_stereo(mix, sfx_umbrella_open(), events["umbrella_open"], gain=0.90)
    add_stereo(mix, sfx_car_unlock_double(), events["car_unlock"], gain=1.0)
    add_stereo(mix, sfx_car_door_close(pan=0.65), events["door_close_1"], gain=0.92)
    add_stereo(mix, sfx_car_door_close(pan=0.35), events["door_close_2"], gain=0.88)
    add_stereo(mix, sfx_seatbelt_click(), events["seatbelt_click"], gain=0.80)
    add_stereo(mix, sfx_voice_chime(), events["voice_chime"], gain=0.88)
    add_stereo(mix, sfx_gear_shift(), events["gear_shift"], gain=0.75)

    wiper_clip = sfx_wiper_cycle_soft()
    for wt in wiper_times:
        g = 0.48 if (s07_start <= wt < s07_end) else 0.95
        add_stereo(mix, wiper_clip, wt, gain=g)

    add_stereo(mix, sfx_seatbelt_click(), events["door_open_arrival"], gain=0.68)
    add_stereo(mix, sfx_car_door_close(pan=0.45), events["door_close_arrival"], gain=0.92)
    add_stereo(mix, sfx_turn_signal_distant(count=3, interval=0.66), events["uturn_blinker"], gain=0.85)

    passby_dur = 4.45
    passby_peak_offset = events["headlight_peak"] - events["passby_start"]
    add_stereo(mix, sfx_car_passby_splash(dur=passby_dur, peak_t=passby_peak_offset), events["passby_start"], gain=1.18)
    add_stereo(mix, sfx_quiet_exhale(), events["quiet_exhale"], gain=1.0)

    # Smooth ambience ducking under speech
    speech_duck = np.ones(n_tot, dtype=np.float32)
    for dt in dialogue_tracks:
        a = max(0, int((dt["start_s"] - 0.08) * SR))
        b = min(n_tot, int((dt["end_s"] + 0.12) * SR))
        speech_duck[a:b] = 0.65
    speech_duck = np.convolve(speech_duck, np.ones(int(0.12 * SR), dtype=np.float32) / int(0.12 * SR), mode="same")
    mix *= speech_duck[:, None]

    for dt in dialogue_tracks:
        add_mono(mix, wavs[dt["id"]], dt["start_s"], gain=dt["gain"] * 1.18, pan=dt["pan"])

    mix = np.nan_to_num(mix, nan=0.0, posinf=0.0, neginf=0.0)
    mix *= master_fade[:, None]
    assert np.isfinite(mix).all(), "Non-finite samples in audio mix!"

    pk = np.max(np.abs(mix)) + 1e-8
    if pk > 0.94:
        mix *= 0.94 / pk

    raw_wav = os.path.join(WORK, "master_audio_raw.wav")
    wavfile.write(raw_wav, SR, (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16))

    # Two-pass EBU R128 loudnorm to exact -14.0 LUFS, TP <= -1.5 dBTP
    p1 = subprocess.run([
        FFMPEG, "-y", "-i", raw_wav,
        "-af", "loudnorm=I=-14.0:TP=-1.5:LRA=9:print_format=json",
        "-f", "null", "-"
    ], capture_output=True, text=True, check=True)
    stderr = p1.stderr
    m = json.loads(stderr[stderr.rfind("{"):stderr.rfind("}") + 1])
    af2 = (
        f"loudnorm=I=-14.0:TP=-1.5:LRA=9:linear=true:"
        f"measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
        f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
        f"offset={m['target_offset']}"
    )
    subprocess.run([
        FFMPEG, "-y", "-i", raw_wav, "-af", af2, "-ar", str(SR), "-ac", "2", OUT_WAV
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run([
        FFMPEG, "-y", "-i", OUT_WAV, "-b:a", "192k", OUT_MP3
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    chen_env, lin_env = compute_frame_speech_envelopes(dialogue_tracks, wavs, total_frames)

    plan = {
        "fps": FPS,
        "sample_rate": SR,
        "total_frames": total_frames,
        "total_duration_s": round(total_dur_s, 4),
        "events": events,
        "wiper_times": wiper_times,
        "wiper_period": wiper_period,
        "dialogue": dialogue_tracks,
        "shots": shots,
        "lip_chen": [round(x, 3) for x in chen_env],
        "lip_lin": [round(x, 3) for x in lin_env],
    }
    with open(PLAN_JSON, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)

    print("AUDIO_V2_AND_PLAN_READY", OUT_WAV, PLAN_JSON)


if __name__ == "__main__":
    main()
