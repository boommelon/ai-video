"""Recipe-driven Multi-Style Audio Master + Timeline Alignment Builder (Step 4).

Decoupled from hardcoded 128 BPM EDM drums and 0.16s pause clamping:
- Supports style-driven pause preservation (`preserve_natural` vs `tight_punchy` vs `adaptive`).
- Supports 4 distinct BGM + Foley paradigms (`whiteboard_acoustic`, `sandbox_foley`,
  `neopop_groove`, plus legacy `electronic_tech`) and optional external ACE-Step WAV beds.
- Handles silent / physics-only episodes (`chunks=[]`) seamlessly.
- Preserves backward-compatible signatures for 008 / 009 legacy callers.
"""
import json
import os
import subprocess
import sys
import numpy as np
import pathlib

from dialogue_duck import background_gain
from media_tools import find_ffmpeg, stage_outputs

_HERE = pathlib.Path(__file__).resolve().parent
TOOLS_DIR = next(
    (str(p) for p in (_HERE.parent.parent / "video-ops/tools", pathlib.Path.home() / "assistant-home/work/video-ops/tools", pathlib.Path("/home/runner/assistant-home/work/video-ops/tools")) if p.is_dir()),
    os.path.expanduser("~/assistant-home/work/video-ops/tools"),
)
sys.path.insert(0, TOOLS_DIR)
FF = find_ffmpeg()
SR_VOICE = 24000
SR_MIX = 48000


def _decode(path, rate, channels):
    if not pathlib.Path(path).is_file():
        raise FileNotFoundError(path)
    raw = subprocess.check_output(
        [FF, "-nostdin", "-loglevel", "error", "-i", path, "-map", "0:a:0",
         "-ac", str(channels), "-ar", str(rate), "-f", "f32le", "-"])
    audio = np.frombuffer(raw, dtype="<f4")
    if not len(audio) or not np.isfinite(audio).all():
        raise ValueError(f"Missing or invalid audio: {path}")
    return audio if channels == 1 else audio.reshape(-1, channels)


def load_24k(path):
    import soundfile as sf

    y, sr = sf.read(path, dtype="float32")
    if y.ndim > 1:
        y = y.mean(axis=1)
    return y if sr == SR_VOICE else _decode(path, SR_VOICE, 1)


def load_48k_stereo(path):
    return _decode(path, SR_MIX, 2)


def _float_wav(path, audio, rate):
    channels = 1 if audio.ndim == 1 else audio.shape[1]
    subprocess.run(
        [FF, "-nostdin", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(rate),
         "-ac", str(channels), "-i", "-", "-c:a", "pcm_f32le", path],
        input=audio.astype("<f4", copy=False).tobytes(), check=True)


def clean_chunk(y, sr=SR_VOICE, pause_policy=None):
    """Trim outer dead air while dynamically respecting the style recipe's pause policy."""
    pol = pause_policy or {}
    mode = pol.get("mode", "legacy")
    if mode == "preserve_natural":
        return y
    min_gap = float(pol.get("min_gap", 0.035))
    thresh = float(pol.get("long_gap_threshold", 0.45))
    scale = float(pol.get("long_gap_scale", 1.0))
    max_gap = float(pol.get("max_gap", 0.16 if mode == "legacy" else 1.25))

    y16 = np.interp(np.linspace(0, len(y) - 1, int(len(y) * 16000 / sr)), np.arange(len(y)), y).astype(np.float32)
    import voice_metrics as VM
    runs, _, _ = VM.speech_runs(y16)
    if not runs:
        return y
    fade = int(0.015 * sr)
    pieces = []
    for idx, (a_s, b_s) in enumerate(runs):
        i0 = max(0, int((a_s - 0.025) * sr))
        i1 = min(len(y), int((b_s + 0.035) * sr))
        seg = y[i0:i1].copy()
        if len(seg) > 2 * fade:
            win = np.linspace(0, 1, fade, dtype=np.float32)
            seg[:fade] *= win
            seg[-fade:] *= win[::-1]
        if idx > 0:
            gap_s = a_s - runs[idx - 1][1]
            if mode == "legacy":
                keep_gap = 0.035 if gap_s < 0.45 else 0.16
            elif gap_s < thresh:
                keep_gap = min(max_gap, max(min_gap, gap_s * 0.65))
            else:
                keep_gap = min(max_gap, max(min_gap, gap_s * scale))
            pieces.append(np.zeros(int(keep_gap * sr), dtype=np.float32))
        pieces.append(seg)
    return np.concatenate(pieces)


def audio_cfg_from_recipe(recipe):
    """Extract clean audio_cfg dict from a recipe_router.py JSON file."""
    ad = recipe.get("dimensions", {}).get("audio_design", {})
    vc = recipe.get("dimensions", {}).get("voice", {})
    return {
        "bgm_style": ad.get("bgm_style", "neopop_groove"),
        "bpm": float(ad.get("bpm", 96.0)),
        "bgm_gain_db": float(ad.get("bgm_gain_db", -26.0)),
        "duck_depth": float(ad.get("duck_depth", 0.70)),
        "ducking": ad.get("ducking", {}),
        "sfx_paradigm": ad.get("sfx_paradigm", "ui_pop"),
        "pause_policy": vc.get("pause_policy", {"mode": "adaptive"}),
    }


def _put_mono(buf, sig, at, gain_db, pan=0.0):
    n = len(buf)
    i = int(at * SR_MIX)
    if i >= n or i < 0:
        return
    j = min(n, i + len(sig))
    g = 10.0 ** (gain_db / 20.0)
    s = sig[: j - i]
    buf[i:j, 0] += s * g * np.sqrt(0.5 * (1 - pan))
    buf[i:j, 1] += s * g * np.sqrt(0.5 * (1 + pan))


def _build_foley_bank(rng):
    def felt_note(freq, d=0.95):
        tt = np.arange(int(SR_MIX * d), dtype=np.float32) / SR_MIX
        s = (0.7 * np.sin(2 * np.pi * freq * tt) + 0.22 * np.sin(2 * np.pi * freq * 2 * tt) + 0.08 * np.sin(2 * np.pi * freq * 3 * tt))
        s *= (1 - np.exp(-tt * 90)) * np.exp(-tt * 3.4)
        return s / (np.max(np.abs(s)) + 1e-8)

    def marimba(freq, d=0.32):
        tt = np.arange(int(SR_MIX * d), dtype=np.float32) / SR_MIX
        s = (np.sin(2 * np.pi * freq * tt) + 0.30 * np.sin(2 * np.pi * freq * 4 * tt) * np.exp(-tt * 28)) * np.exp(-tt * 14)
        return s / (np.max(np.abs(s)) + 1e-8)

    def chalk_pen(d=0.065):
        m = int(SR_MIX * d)
        x = rng.standard_normal(m).astype(np.float32)
        X = np.fft.rfft(x)
        fr = np.fft.rfftfreq(m, 1.0 / SR_MIX)
        X *= (fr > 1800) & (fr < 5200)
        s = np.fft.irfft(X, m).astype(np.float32) * np.exp(-np.linspace(0, 6, m, dtype=np.float32))
        return s / (np.max(np.abs(s)) + 1e-8)

    def ui_pop(freq=680.0, d=0.09):
        tt = np.arange(int(SR_MIX * d), dtype=np.float32) / SR_MIX
        f = freq * (1.0 + 0.65 * np.exp(-tt * 48))
        ph = 2 * np.pi * np.cumsum(f) / SR_MIX
        s = np.sin(ph) * np.exp(-tt * 38)
        return s / (np.max(np.abs(s)) + 1e-8)

    def ui_click(d=0.035):
        tt = np.arange(int(SR_MIX * d), dtype=np.float32) / SR_MIX
        s = (np.sin(2 * np.pi * 1850 * tt) + 0.6 * rng.standard_normal(len(tt)).astype(np.float32)) * np.exp(-tt * 110)
        return s / (np.max(np.abs(s)) + 1e-8)

    def cannon_thump(d=0.45):
        tt = np.arange(int(SR_MIX * d), dtype=np.float32) / SR_MIX
        f = 42.0 + 135.0 * np.exp(-tt * 26)
        ph = 2 * np.pi * np.cumsum(f) / SR_MIX
        sub = np.sin(ph) * np.exp(-tt * 7.5)
        punch = rng.standard_normal(len(tt)).astype(np.float32) * np.exp(-tt * 34)
        s = 0.85 * sub + 0.45 * punch
        return s / (np.max(np.abs(s)) + 1e-8)

    def domino_clack(pitch_mul=1.0, d=0.11):
        tt = np.arange(int(SR_MIX * d), dtype=np.float32) / SR_MIX
        f1 = 760.0 * pitch_mul
        f2 = 1920.0 * pitch_mul
        s = (0.65 * np.sin(2 * np.pi * f1 * tt) * np.exp(-tt * 48) + 0.50 * np.sin(2 * np.pi * f2 * tt) * np.exp(-tt * 75))
        s += 0.45 * rng.standard_normal(len(tt)).astype(np.float32) * np.exp(-tt * 95)
        return s / (np.max(np.abs(s)) + 1e-8)

    def shatter_crash(d=0.85):
        m = int(SR_MIX * d)
        tt = np.arange(m, dtype=np.float32) / SR_MIX
        x = rng.standard_normal(m).astype(np.float32)
        X = np.fft.rfft(x)
        fr = np.fft.rfftfreq(m, 1.0 / SR_MIX)
        X *= (fr > 280) & (fr < 7800)
        noise = np.fft.irfft(X, m).astype(np.float32) * np.exp(-tt * 4.8)
        boom = np.sin(2 * np.pi * np.cumsum(38 + 80 * np.exp(-tt * 14)) / SR_MIX) * np.exp(-tt * 4.2)
        s = 0.72 * noise + 0.65 * boom
        return s / (np.max(np.abs(s)) + 1e-8)

    def whoosh(d=0.18):
        m = int(SR_MIX * d)
        x = rng.standard_normal(m).astype(np.float32)
        X = np.fft.rfft(x)
        fr = np.fft.rfftfreq(m, 1.0 / SR_MIX)
        X *= np.exp(-((np.log(fr + 1) - np.log(1400)) ** 2) / 0.9)
        s = np.fft.irfft(X, m).astype(np.float32) * np.linspace(0, 1, m, dtype=np.float32) ** 2 * np.exp(-np.linspace(0, 4, m, dtype=np.float32))
        return s / (np.max(np.abs(s)) + 1e-8)

    def ping(freq=1396.9, d=0.65):
        tt = np.arange(int(SR_MIX * d), dtype=np.float32) / SR_MIX
        s = (np.sin(2 * np.pi * freq * tt) + 0.4 * np.sin(2 * np.pi * freq * 2 * tt)) * np.exp(-tt * 5.5)
        return s / (np.max(np.abs(s)) + 1e-8)

    return {
        "felt_note": felt_note,
        "marimba": marimba,
        "chalk_pen": chalk_pen,
        "ui_pop": ui_pop,
        "ui_click": ui_click,
        "cannon_thump": cannon_thump,
        "domino_clack": domino_clack,
        "shatter_crash": shatter_crash,
        "whoosh": whoosh,
        "ping": ping,
    }


def synthesize_mix(
    voice_path,
    dur,
    segs,
    beats,
    out_path,
    seed=8,
    chord_mode="minor_to_major",
    audio_cfg=None,
    sfx_events=None,
    bgm_wav=None,
    stem_dir=None,
):
    cfg = audio_cfg or {}
    bgm_style = cfg.get("bgm_style", "electronic_tech")
    bpm = float(cfg.get("bpm", 128.0))
    bgm_gain_db = float(cfg.get("bgm_gain_db", -21.0))
    duck_depth = float(cfg.get("duck_depth", 0.62))
    sfx_paradigm = cfg.get("sfx_paradigm", "electronic_cut" if bgm_style == "electronic_tech" else "ui_pop")

    n = int(round(dur * SR_MIX))
    t = np.arange(n, dtype=np.float32) / SR_MIX
    rng = np.random.default_rng(seed)
    db = lambda x: 10.0 ** (x / 20.0)
    bank = _build_foley_bank(rng)

    if voice_path:
        v48 = _decode(voice_path, SR_MIX, 1)
        v48 = np.pad(v48, (0, max(0, n - len(v48))))[:n]
        duck_gain = background_gain(n, SR_MIX, voice=v48, depth=duck_depth, **cfg.get("ducking", {}))
    else:
        v48 = np.zeros(n, dtype=np.float32)
        duck_gain = np.ones(n, dtype=np.float32)

    bed = np.zeros((n, 2), dtype=np.float32)
    step_s = 60.0 / max(40.0, bpm)

    if bgm_wav:
        b48 = load_48k_stereo(bgm_wav)
        if len(b48) < n:
            reps = int(np.ceil(n / len(b48)))
            b48 = np.tile(b48, (reps, 1))
        b48 = b48[:n]
        fade_io = np.minimum(np.clip(t / 0.35, 0, 1), np.clip((dur - t) / 0.9, 0, 1))
        bed += b48 * db(bgm_gain_db) * fade_io[:, None]
    elif bgm_style == "none":
        pass  # Leave the zeroed bed untouched for narration or authored SFX only.
    elif bgm_style == "whiteboard_acoustic":
        chord_notes = [261.63, 329.63, 392.00, 493.88, 392.00, 329.63, 293.66, 392.00]
        bt = 0.12
        idx = 0
        while bt < dur - 0.6:
            f = chord_notes[idx % len(chord_notes)]
            _put_mono(bed, bank["felt_note"](f, 1.05), bt, bgm_gain_db + 8.0, pan=((idx % 3) - 1) * 0.18)
            if idx % 4 == 0:
                _put_mono(bed, bank["felt_note"](f * 0.5, 1.4), bt, bgm_gain_db + 6.0, pan=0.0)
            bt += step_s
            idx += 1
    elif bgm_style == "neopop_groove":
        notes = [329.63, 392.00, 493.88, 587.33, 493.88, 392.00, 349.23, 440.00]
        bt = 0.08
        idx = 0
        while bt < dur - 0.35:
            _put_mono(bed, bank["marimba"](notes[idx % len(notes)], 0.34), bt, bgm_gain_db + 9.0, pan=((idx % 2) * 2 - 1) * 0.20)
            if idx % 2 == 0:
                _put_mono(bed, bank["felt_note"](notes[idx % len(notes)] * 0.5, 0.70), bt, bgm_gain_db + 7.5, pan=0.0)
            bt += step_s
            idx += 1
    elif bgm_style == "sandbox_foley":
        pad_l = np.zeros(n, dtype=np.float32)
        pad_r = np.zeros(n, dtype=np.float32)
        for k_f, f0 in enumerate((65.41, 98.00, 146.83)):
            ph = 2 * np.pi * f0 * t
            pad_l += 0.30 * np.sin(ph + k_f * 0.5)
            pad_r += 0.30 * np.sin(ph * 1.002 + k_f * 0.8)
        fade_io = np.minimum(np.clip(t / 0.4, 0, 1), np.clip((dur - t) / 1.0, 0, 1))
        bed[:, 0] += pad_l * db(bgm_gain_db) * fade_io
        bed[:, 1] += pad_r * db(bgm_gain_db) * fade_io
        bt = 0.10
        while bt < dur - 0.5:
            _put_mono(bed, bank["cannon_thump"](0.18), bt, bgm_gain_db + 3.0)
            bt += step_s
    else:
        tt_k = np.arange(int(0.22 * SR_MIX), dtype=np.float32) / SR_MIX
        kick = np.sin(2 * np.pi * np.cumsum(44 + 92 * np.exp(-tt_k * 28)) / SR_MIX) * np.exp(-tt_k * 16)
        tt_h = np.arange(int(0.042 * SR_MIX), dtype=np.float32) / SR_MIX
        hat = rng.standard_normal(len(tt_h)).astype(np.float32)
        X_h = np.fft.rfft(hat)
        fr_h = np.fft.rfftfreq(len(tt_h), 1.0 / SR_MIX)
        X_h *= (fr_h > 3600) * (fr_h < 10500)
        hat = np.fft.irfft(X_h, len(tt_h)).astype(np.float32) * np.exp(-tt_h * 92)
        hat /= np.max(np.abs(hat)) + 1e-8
        bar_s = step_s * 4.0
        bt = 0.08
        while bt < dur - 0.55:
            _put_mono(bed, kick, bt, -9.8)
            _put_mono(bed, hat, bt + 0.22, -13.5, pan=0.18)
            _put_mono(bed, hat, bt + 0.44, -15.5, pan=-0.18)
            if bt + 0.94 < dur - 0.55:
                _put_mono(bed, kick, bt + 0.94, -10.8)
                _put_mono(bed, hat, bt + 1.14, -14.2, pan=0.14)
            bt += bar_s
        pad_l = np.zeros(n, dtype=np.float32)
        pad_r = np.zeros(n, dtype=np.float32)
        t_shift = segs[len(segs) // 2]["t"] if len(segs) >= 3 else dur * 0.5
        f_a = [130.81, 196.00, 233.08, 311.13] if chord_mode == "tension" else [146.83, 220.00, 261.63, 349.23]
        f_b = [174.61, 261.63, 329.63, 440.00]
        blend = np.clip((t - (t_shift - 0.25)) / 0.7, 0, 1)
        for k_f in range(4):
            f_arr = f_a[k_f] * (1 - blend) + f_b[k_f] * blend
            ph = 2 * np.pi * np.cumsum(f_arr) / SR_MIX
            pad_l += 0.24 * np.sin(ph + k_f * 0.4)
            pad_r += 0.24 * np.sin(ph * 1.0018 + k_f * 0.7)
        fade_io = np.minimum(np.clip(t / 0.3, 0, 1), np.clip((dur - t) / 1.1, 0, 1))
        bed[:, 0] += pad_l * db(-21.0) * fade_io
        bed[:, 1] += pad_r * db(-21.0) * fade_io

        # Preserve legacy electronic balance at the original -21 dB reference.
        bed *= db(bgm_gain_db + 21.0)

    sfx = np.zeros((n, 2), dtype=np.float32)
    for ev in (sfx_events or []):
        kind = ev.get("kind", "ui_pop")
        at = float(ev.get("t", -1))
        if not 0 <= at < dur:
            raise ValueError(f"SFX outside timeline: {ev}")
        g_db = float(ev.get("gain_db", -10.0))
        pan = float(ev.get("pan", 0.0))
        if "gain" in ev:
            if "gain_db" in ev or not 0 <= float(ev["gain"]) <= 1:
                raise ValueError(f"Expected linear gain 0..1 or gain_db: {ev}")
            amp = float(ev["gain"])
            g_db = 20 * np.log10(amp) if amp else -np.inf
        if not -1 <= pan <= 1 or (not np.isfinite(g_db) and ev.get("gain") != 0):
            raise ValueError(f"Invalid SFX level or pan: {ev}")
        if kind == "chalk_pen":
            _put_mono(sfx, bank["chalk_pen"](), at, g_db, pan=pan)
        elif kind in ("ui_pop", "pop"):
            _put_mono(sfx, bank["ui_pop"](float(ev.get("freq", 680.0))), at, g_db, pan=pan)
        elif kind == "ui_click":
            _put_mono(sfx, bank["ui_click"](), at, g_db, pan=pan)
        elif kind == "cannon_thump":
            _put_mono(sfx, bank["cannon_thump"](), at, g_db, pan=pan)
        elif kind == "domino_clack":
            _put_mono(sfx, bank["domino_clack"](float(ev.get("pitch", 1.0))), at, g_db, pan=pan)
        elif kind == "shatter_crash":
            _put_mono(sfx, bank["shatter_crash"](), at, g_db, pan=pan)
        elif kind == "chime":
            _put_mono(sfx, bank["ping"](float(ev.get("freq", 1174.66)), 0.55), at, g_db, pan=pan)

        elif kind == "whoosh":
            _put_mono(sfx, bank["whoosh"](), at, g_db, pan=pan)
        elif kind == "ping":
            _put_mono(sfx, bank["ping"](float(ev.get("freq", 1396.9))), at, g_db, pan=pan)
        else:
            raise ValueError(f"Unknown SFX kind: {kind}")

    if sfx_paradigm == "chalk_pen" and not sfx_events:
        for s in segs[1:]:
            _put_mono(sfx, bank["chalk_pen"](), s["t"], -20.0)
    elif sfx_paradigm == "ui_pop" and not sfx_events:
        _put_mono(sfx, bank["ui_pop"](740.0), 0.05, -11.0)
        for s in segs[1:]:
            _put_mono(sfx, bank["whoosh"](), max(0.02, s["t"] - 0.04), -18.0)
            _put_mono(sfx, bank["ui_pop"](680.0), s["t"], -10.5)
    elif sfx_paradigm == "electronic_cut" and not sfx_events:
        w_sig = bank["whoosh"]()
        _put_mono(sfx, bank["ui_click"](), 0.06, -5.0)
        _put_mono(sfx, bank["ping"](1567.98, 0.6), 0.06, -9.5)
        for s in segs[1:]:
            _put_mono(sfx, w_sig, max(0.02, s["t"] - 0.05), -16.5)
            _put_mono(sfx, bank["ping"](1480.0, 0.65), s["t"], -9.5)
        for b in beats:
            if b.get("kind") == "accent":
                _put_mono(sfx, bank["ping"](1760.0, 0.65), b["t"], -10.5)

    bed *= duck_gain[:, None]
    mix = bed + sfx + np.stack([v48 * db(-1.0), v48 * db(-1.0)], axis=1)

    master = pathlib.Path(out_path)
    tracks = {}
    if stem_dir is not None:
        folder = pathlib.Path(stem_dir)
        tracks = {folder / "voice.wav": v48 * db(-1.0),
                  folder / "music.wav": bed, folder / "sfx.wav": sfx}

    targets = [master, *tracks]
    resolved = {path.resolve() for path in targets}
    if (len(resolved) != len(targets)
            or any(x and pathlib.Path(x).resolve() in resolved for x in (voice_path, bgm_wav))):
        raise ValueError("Mix outputs must be distinct from each other and source tracks")
    if not np.isfinite(mix).all():
        raise ValueError("Nonfinite mix")
    with stage_outputs(targets, replace=True) as staged:
        for dest, track in tracks.items():
            _float_wav(staged[dest], track, SR_MIX)
        return _master(staged[master], mix)


def _master(out_path, mix):
    # Keep over-unity samples intact until loudness normalization.
    tmp_m = out_path.parent / ".scratch" / "mix.wav"
    tmp_m.parent.mkdir()
    _float_wav(tmp_m, mix, SR_MIX)
    r = subprocess.run(
        [FF, "-nostdin", "-hide_banner", "-i", tmp_m, "-af", "loudnorm=I=-14:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL, check=True,
    ).stderr
    m = json.loads(r[r.rindex("{") : r.rindex("}") + 1])
    af = (
        f"loudnorm=I=-14:TP=-1.5:LRA=9:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
        f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
        "alimiter=limit=0.89:level=false:latency=1"
    )
    subprocess.run([FF, "-nostdin", "-y", "-loglevel", "error", "-i", tmp_m, "-af", af, "-ar", str(SR_MIX), out_path], check=True, stdin=subprocess.DEVNULL)
    measured = subprocess.run(
        [FF, "-nostdin", "-hide_banner", "-i", out_path, "-af",
         "loudnorm=print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    ).stderr
    level = float(json.loads(measured[measured.rindex("{"):measured.rindex("}")+1])["input_i"])
    return level if np.isfinite(level) else None


def build_voice_and_align(proj, chunks, cue_specs, pause_policy=None, lead_in_sec=0.06, target_dur=None,
                          *, output_dir=None):
    """Read immutable chunks from the project and optionally stage derived files elsewhere."""
    audio_dir = os.path.join(proj, "audio") if output_dir is None else os.fspath(output_dir)
    os.makedirs(audio_dir, exist_ok=True)
    if not chunks:
        if cue_specs:
            raise RuntimeError("Cue phrase missing: cannot align without speech chunks")
        dur_total = float(target_dur or 22.0)
        return None, dur_total, [], (lambda phrase, fallback: fallback)

    import align_zh
    import soundfile as sf
    import voice_metrics as VM

    chunks_dir = os.path.join(proj, "audio", "chunks")
    parts = [np.zeros(int(lead_in_sec * SR_VOICE), dtype=np.float32)]
    spoken_all = []
    for cid, text, gap_after in chunks:
        wav_path = os.path.join(chunks_dir, f"{cid}.wav")
        y = clean_chunk(load_24k(wav_path), pause_policy=pause_policy)
        parts.append(y)
        parts.append(np.zeros(int(gap_after * SR_VOICE), dtype=np.float32))
        spoken_all.append(text)
    voice_clean = np.concatenate(parts)
    dur_total = round(len(voice_clean) / SR_VOICE, 2)
    voice_out = os.path.join(audio_dir, "voice_clean.wav")
    sf.write(voice_out, voice_clean, SR_VOICE)

    vm = VM.metrics(voice_out, asr=True)
    with open(os.path.join(audio_dir, "voice_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(vm, f, ensure_ascii=False, indent=2, default=float)
    print("voice_metrics:", json.dumps({k: float(v) if isinstance(v, (np.floating, float)) else v for k, v in vm.items()}, ensure_ascii=False))

    full_text = "".join(spoken_all)
    stamps, hit_rate = align_zh.align(voice_out, full_text, model="small")
    stamp_objs = [{"c": c, "t0": t0, "t1": t1} for c, t0, t1 in stamps]
    with open(os.path.join(audio_dir, "char_stamps.json"), "w", encoding="utf-8") as f:
        json.dump(stamp_objs, f, ensure_ascii=False, indent=1)
    print(f"align_zh hit={hit_rate:.1%} chars={len(stamp_objs)}")

    pure_str = "".join(c for c, _, _ in stamps)

    def find_t(phrase, fallback):
        p = "".join(c for c in phrase if align_zh.keep(c))
        idx = pure_str.find(p) if p else -1
        if idx < 0:
            print(f"WARNING: phrase not found: {phrase}", file=sys.stderr)
            return fallback
        return round(stamps[idx][1], 3)

    cues = []
    # Subtitle cues follow speech order. Independent scene anchors above may
    # deliberately seek backwards, so they do not share the subtitle cursor.
    cursor = 0
    for i, (spoken_p, disp, kws) in enumerate(cue_specs):
        p = "".join(c for c in spoken_p if align_zh.keep(c))
        idx = pure_str.find(p, cursor) if p else -1
        if idx < 0:
            raise RuntimeError(f"Cue phrase missing or out of order at c{i+1}: {spoken_p}")
        cursor = idx + len(p)
        t0 = round(max(0.0, stamps[idx][1] - 0.04), 3)
        t1 = round(stamps[idx + len(p) - 1][2] + 0.14, 3)
        cues.append({"id": f"c{i+1}", "t0": t0, "t1": t1, "text": disp, "keywords": kws})
    for i in range(len(cues) - 1):
        if cues[i]["t1"] > cues[i + 1]["t0"] or (cues[i + 1]["t0"] - cues[i]["t1"]) < 0.65:
            cues[i]["t1"] = cues[i + 1]["t0"]
    if cues:
        cues[0]["t0"] = 0.0
        cues[-1]["t1"] = round(dur_total - 0.08, 3)
        for cue in cues:
            if not 0 <= cue["t0"] < cue["t1"] <= dur_total:
                raise RuntimeError(f"Invalid aligned caption interval: {cue}")

    return voice_out, dur_total, cues, find_t
