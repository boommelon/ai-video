"""Stage 3 Audio Master + Director DSL Compiler for 007-pinch-atom.
Usage:
  python tools/build_audio_and_dsl.py <chunks_dir>
Produces:
  audio/voice_clean.wav   (24kHz cleaned/stitched narration)
  audio/voice_metrics.json
  audio/char_stamps.json  (align_zh forced alignment)
  audio/mix_007.wav       (48kHz -14.0 LUFS narration + beat + SFX)
  public/mix_007.wav
  src/timeline.json       (Director DSL JSON)
"""
import json
import os
import re
import subprocess
import sys
import numpy as np
import soundfile as sf

TOOLS_DIR = os.path.expanduser("~/assistant-home/work/video-ops/tools")
sys.path.insert(0, TOOLS_DIR)
import align_zh  # noqa: E402
import voice_metrics as VM  # noqa: E402

FF = os.environ.get("FFMPEG") or os.path.expanduser("~/bin/ffmpeg")
SR_VOICE = 24000
SR_MIX = 48000

CHUNKS = [
    ("01_hook", "两根手指相距一点五厘米对半捏近，很多人猜要几百万次才能碰到原子。其实，只要二十六次！", 0.55),
    ("02_micro", "第八次，间距不到六十微米，已经细过一根人类发丝。第十一次，直接缩成一颗红细胞。而第二十六次，你已经捏住了一颗金原子。", 0.62),
    ("03_proton", "如果继续往下捏呢？到第四十四次，间距不到一飞米，直接触碰到质子核心。", 0.42),
    ("04_planck", "而当你捏到第一百一十次，尺度跌破十的负三十五次方米，连时空本身都沸腾成量子泡沫，物理意义上的距离就此终结。", 1.25),
    ("05_flip", "现在，把方向反过来。拿一张零点一毫米厚的普通白纸，每对折一次厚度翻倍。别小看这薄薄一页。", 0.38),
    ("06_cosmos", "对折四十二次，它的厚度就会突破四十四万公里，直接搭到月球。而对折到第一百零三次，厚度超过一千亿光年，彻底撑爆整个可观测宇宙！", 1.15),
    ("07_outro", "人类的大脑天生习惯加减法，却永远低估翻倍的威力。短短一百步，就足以从指尖，跨过整个宇宙。", 1.60),
]

CUE_SPECS = [
    ("两根手指相距一点五厘米对半捏近", "两根手指相距 1.5 厘米，对半捏近", ["1.5 厘米", "对半捏近"]),
    ("很多人猜要几百万次才能碰到原子", "很多人猜要几百万次，才能碰到原子", ["几百万次", "原子"]),
    ("其实只要二十六次", "其实，只要 26 次！", ["26 次"]),
    ("第八次间距不到六十微米已经细过一根人类发丝", "第 8 次 · 不到 60 μm，细过发丝", ["第 8 次", "60 μm", "发丝"]),
    ("第十一次直接缩成一颗红细胞", "第 11 次 · 缩成一颗红细胞", ["第 11 次", "红细胞"]),
    ("而第二十六次你已经捏住了一颗金原子", "第 26 次 · 直接捏住一颗金原子！", ["第 26 次", "金原子"]),
    ("如果继续往下捏呢", "如果继续往下捏呢？", ["继续往下捏"]),
    ("到第四十四次间距不到一飞米直接触碰到质子核心", "第 44 次 · 不到 1 飞米，触碰质子核心", ["第 44 次", "1 飞米", "质子核心"]),
    ("而当你捏到第一百一十次尺度跌破十的负三十五次方米", "第 110 次 · 跌破 10⁻³⁵ 米", ["第 110 次", "10⁻³⁵ 米"]),
    ("连时空本身都沸腾成量子泡沫物理意义上的距离就此终结", "时空沸腾成量子泡沫，距离就此终结", ["量子泡沫", "终结"]),
    ("现在把方向反过来", "现在，把方向反过来！", ["反过来"]),
    ("拿一张零点一毫米厚的普通白纸每对折一次厚度翻倍", "0.1 mm 白纸，每对折一次厚度翻倍", ["0.1 mm", "厚度翻倍"]),
    ("别小看这薄薄一页", "别小看这薄薄一页", ["薄薄一页"]),
    ("对折四十二次它的厚度就会突破四十四万公里直接搭到月球", "对折 42 次 · 突破 44 万 km，直抵月球！", ["42 次", "44 万 km", "月球"]),
    ("而对折到第一百零三次厚度超过一千亿光年彻底撑爆整个可观测宇宙", "对折 103 次 · 超 1000 亿光年，撑爆宇宙！", ["103 次", "1000 亿光年", "宇宙"]),
    ("人类的大脑天生习惯加减法却永远低估翻倍的威力", "人类习惯加减法，却总低估翻倍的威力", ["加减法", "翻倍"]),
    ("短短一百步就足以从指尖跨过整个宇宙", "短短一百步，从指尖跨过整个宇宙", ["一百步", "整个宇宙"]),
]


def load_24k(path):
    y, sr = sf.read(path, dtype="float32")
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != SR_VOICE:
        tmp = path + ".24k.wav"
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", str(SR_VOICE), tmp], check=True)
        y, _ = sf.read(tmp, dtype="float32")
        os.remove(tmp)
    return y


def clean_chunk(y, sr=SR_VOICE):
    """Trim outer silence and tighten accidental micro-pauses (0.14s..0.34s -> 0.05s) while preserving sentence pauses."""
    y16 = np.interp(np.linspace(0, len(y) - 1, int(len(y) * 16000 / sr)), np.arange(len(y)), y).astype(np.float32)
    runs, _, _ = VM.speech_runs(y16)
    if not runs:
        return y
    fade = int(0.015 * sr)
    pieces = []
    # Keep 20ms lead-in and 40ms tail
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
            # Collapse short breaths (<0.48s) to 0.04s for fluent runs; keep sentence pauses ~0.22s so pause_cv stays high against 1.2s act pauses
            keep_gap = 0.04 if gap_s < 0.48 else 0.20
            pieces.append(np.zeros(int(keep_gap * sr), dtype=np.float32))
        pieces.append(seg)
    return np.concatenate(pieces)


def synthesize_mix(voice_path, dur, segs, beats, out_path):
    """Synthesize 48kHz rhythmic drum/percussion + sub-drops + whooshes + sidechained ambient pad, normalized to -14 LUFS."""
    # Load voice at 48kHz mono
    tmp_v = out_path + ".v48.wav"
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", voice_path, "-ac", "1", "-ar", str(SR_MIX), tmp_v], check=True)
    v48, _ = sf.read(tmp_v, dtype="float32")
    os.remove(tmp_v)

    n = int(round(dur * SR_MIX))
    if len(v48) < n:
        v48 = np.pad(v48, (0, n - len(v48)))
    else:
        v48 = v48[:n]

    t = np.arange(n, dtype=np.float32) / SR_MIX
    rng = np.random.default_rng(7)
    db = lambda x: 10.0 ** (x / 20.0)

    # Voice activity envelope for clean ducking (windowed RMS -> smooth gain)
    hop = 480  # 10ms
    nf = n // hop
    v_rms = np.sqrt((v48[:nf * hop].reshape(nf, hop) ** 2).mean(axis=1) + 1e-10)
    talking = np.interp(np.arange(n), np.arange(nf) * hop + hop // 2, (v_rms > 0.015).astype(np.float32))
    # Smooth envelope over ~120ms
    k = np.ones(int(0.12 * SR_MIX), dtype=np.float32)
    k /= k.sum()
    duck_env = np.convolve(talking, k, mode="same")
    duck_gain = 1.0 - 0.58 * np.clip(duck_env, 0, 1)  # ~ -7.5 dB under speech

    bed = np.zeros((n, 2), dtype=np.float32)

    # 1) Subtle rhythmic pulse (kick + crisp high-frequency tick) to hit a_onset_rate ~2.0-2.3 & centroid ~1300-1700Hz
    bpm = 128.0
    step_s = 60.0 / bpm  # 0.46875s -> ~2.13/s
    tt_k = np.arange(int(0.24 * SR_MIX), dtype=np.float32) / SR_MIX
    kick = np.sin(2 * np.pi * np.cumsum(42 + 88 * np.exp(-tt_k * 28)) / SR_MIX) * np.exp(-tt_k * 16)
    tt_h = np.arange(int(0.045 * SR_MIX), dtype=np.float32) / SR_MIX
    hat = rng.standard_normal(len(tt_h)).astype(np.float32)
    X_h = np.fft.rfft(hat)
    fr_h = np.fft.rfftfreq(len(tt_h), 1.0 / SR_MIX)
    X_h *= (fr_h > 3200) * (fr_h < 9500)
    hat = np.fft.irfft(X_h, len(tt_h)).astype(np.float32) * np.exp(-tt_h * 90)
    hat /= np.max(np.abs(hat)) + 1e-8

    t_flip = next((s["t"] for s in segs if s["id"] == "paper_fold"), dur * 0.55)
    t_outro = next((s["t"] for s in segs if s["id"] == "outro"), dur - 8.0)

    def put_mono(buf, sig, at, gain_db, pan=0.0):
        i = int(at * SR_MIX)
        if i >= n or i < 0:
            return
        j = min(n, i + len(sig))
        g = db(gain_db)
        l_g = g * np.sqrt(0.5 * (1 - pan))
        r_g = g * np.sqrt(0.5 * (1 + pan))
        s = sig[: j - i]
        buf[i:j, 0] += s * l_g
        buf[i:j, 1] += s * r_g

    bt = 0.0
    idx_b = 0
    while bt < dur - 0.5:
        if bt < t_outro:
            if idx_b % 2 == 0:
                put_mono(bed, kick, bt, -10.5)
            else:
                put_mono(bed, hat, bt, -15.5, pan=0.12 if idx_b % 4 == 1 else -0.12)
            # Off-beat light shimmer tick for crisp spectral centroid
            if idx_b % 2 == 1 and bt + step_s * 0.5 < t_outro:
                put_mono(bed, hat, bt + step_s * 0.5, -19.0, pan=-0.18)
        bt += step_s
        idx_b += 1

    # 2) Harmonic ambient pad (D minor before flip -> F major lift after flip)
    pad_l = np.zeros(n, dtype=np.float32)
    pad_r = np.zeros(n, dtype=np.float32)
    freqs_minor = [146.83, 220.00, 261.63, 349.23]  # Dm7
    freqs_major = [174.61, 261.63, 329.63, 440.00]  # Fmaj7
    blend = np.clip((t - (t_flip - 0.3)) / 0.8, 0, 1)
    for k_f in range(4):
        f_arr = freqs_minor[k_f] * (1 - blend) + freqs_major[k_f] * blend
        ph = 2 * np.pi * np.cumsum(f_arr) / SR_MIX
        pad_l += 0.25 * np.sin(ph + k_f * 0.4)
        pad_r += 0.25 * np.sin(ph * 1.0015 + k_f * 0.7)
    fade_io = np.minimum(np.clip(t / 0.5, 0, 1), np.clip((dur - t) / 1.4, 0, 1))
    bed[:, 0] += pad_l * db(-20.0) * fade_io
    bed[:, 1] += pad_r * db(-20.0) * fade_io

    # 3) Transition whooshes + pings + crisp cut transient + dramatic sub-drops (un-ducked sfx layer!)
    sfx = np.zeros((n, 2), dtype=np.float32)

    def whoosh(d=0.22):
        m = int(SR_MIX * d)
        x = rng.standard_normal(m).astype(np.float32)
        X = np.fft.rfft(x)
        fr = np.fft.rfftfreq(m, 1.0 / SR_MIX)
        X *= np.exp(-((np.log(fr + 1) - np.log(1400)) ** 2) / 0.9)
        s = np.fft.irfft(X, m).astype(np.float32) * np.linspace(0, 1, m, dtype=np.float32) ** 2 * np.exp(-np.linspace(0, 4, m, dtype=np.float32))
        return s / (np.max(np.abs(s)) + 1e-8)

    def ping(freq=1318.5, d=0.8):
        tt = np.arange(int(SR_MIX * d), dtype=np.float32) / SR_MIX
        s = (np.sin(2 * np.pi * freq * tt) + 0.45 * np.sin(2 * np.pi * freq * 2 * tt) + 0.25 * np.sin(2 * np.pi * freq * 3 * tt)) * np.exp(-tt * 5.0)
        s += 0.35 * rng.standard_normal(len(tt)).astype(np.float32) * np.exp(-tt * 160)
        return s / (np.max(np.abs(s)) + 1e-8)

    def cut_snap():
        tt = np.arange(int(SR_MIX * 0.09), dtype=np.float32) / SR_MIX
        s = np.sin(2 * np.pi * (240 * np.exp(-tt * 45) + 60) * tt) * np.exp(-tt * 28)
        s += 0.65 * np.sin(2 * np.pi * 2400 * tt) * np.exp(-tt * 55)
        s += 0.55 * rng.standard_normal(len(tt)).astype(np.float32) * np.exp(-tt * 80)
        return s / (np.max(np.abs(s)) + 1e-8)

    def subdrop(d=1.6):
        tt = np.arange(int(SR_MIX * d), dtype=np.float32) / SR_MIX
        f = 42.0 * np.exp(-tt * 1.2) + 34.0
        ph = 2 * np.pi * np.cumsum(f) / SR_MIX
        s = (np.sin(ph) + 0.55 * np.sin(2 * ph) * np.exp(-tt * 0.8)) * np.exp(-tt * 2.1)
        s += 0.2 * rng.standard_normal(len(tt)).astype(np.float32) * np.exp(-tt * 22)
        return s / (np.max(np.abs(s)) + 1e-8)

    w_sig = whoosh()
    snap_sig = cut_snap()
    for s in segs[1:]:
        put_mono(sfx, w_sig, max(0.02, s["t"] - 0.05), -17.0)
        put_mono(sfx, snap_sig, s["t"], -5.5)
        put_mono(sfx, ping(1318.5 if s.get("rulerKey") != "fold" else 1567.98), s["t"], -9.5)

    for b in beats:
        if b["kind"] == "accent":
            put_mono(sfx, subdrop(), b["t"], -7.0)
            put_mono(sfx, ping(1760.0, 0.7), b["t"], -10.5)

    # Apply ducking to bed only, then add crisp sfx + clean centered voice
    bed *= duck_gain[:, None]
    mix = bed + sfx + np.stack([v48 * db(-1.5), v48 * db(-1.5)], axis=1)

    tmp_m = out_path + ".tmp.wav"
    pcm = (np.clip(mix, -0.99, 0.99) * 32767).astype("<i2").tobytes()
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(SR_MIX), "-ac", "2", "-i", "-", tmp_m], input=pcm, check=True)

    # Two-pass loudnorm to -14.0 LUFS
    r = subprocess.run([FF, "-nostdin", "-hide_banner", "-i", tmp_m, "-af", "loudnorm=I=-14:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL).stderr
    m = json.loads(r[r.rindex("{") : r.rindex("}") + 1])
    af = (
        f"loudnorm=I=-14:TP=-1.5:LRA=9:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
        f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
        "alimiter=limit=0.89:level=false"
    )
    subprocess.run([FF, "-nostdin", "-y", "-loglevel", "error", "-i", tmp_m, "-af", af, "-ar", str(SR_MIX), out_path], check=True, stdin=subprocess.DEVNULL)
    os.remove(tmp_m)


def main():
    proj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    chunks_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(proj, "audio", "chunks")
    audio_dir = os.path.join(proj, "audio")
    os.makedirs(audio_dir, exist_ok=True)

    # 1) Clean & stitch chunks
    parts = [np.zeros(int(0.08 * SR_VOICE), dtype=np.float32)]
    spoken_all = []
    for cid, text, gap_after in CHUNKS:
        wav_path = os.path.join(chunks_dir, f"{cid}.wav")
        y = clean_chunk(load_24k(wav_path))
        parts.append(y)
        parts.append(np.zeros(int(gap_after * SR_VOICE), dtype=np.float32))
        spoken_all.append(text)
    voice_clean = np.concatenate(parts)
    dur_total = round(len(voice_clean) / SR_VOICE, 2)
    voice_out = os.path.join(audio_dir, "voice_clean.wav")
    sf.write(voice_out, voice_clean, SR_VOICE)
    print(f"voice_clean.wav -> {dur_total}s")

    # 2) Voice metrics
    vm = VM.metrics(voice_out, asr=True)
    with open(os.path.join(audio_dir, "voice_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(vm, f, ensure_ascii=False, indent=2, default=float)
    print("voice_metrics:", json.dumps({k: float(v) if isinstance(v, (np.floating, float)) else v for k, v in vm.items()}, ensure_ascii=False))

    # 3) Forced alignment
    full_text = "".join(spoken_all)
    stamps, hit_rate = align_zh.align(voice_out, full_text, model="small")
    stamp_objs = [{"c": c, "t0": t0, "t1": t1} for c, t0, t1 in stamps]
    with open(os.path.join(audio_dir, "char_stamps.json"), "w", encoding="utf-8") as f:
        json.dump(stamp_objs, f, ensure_ascii=False, indent=1)
    print(f"align_zh hit={hit_rate:.1%} chars={len(stamp_objs)}")

    pure_str = "".join(c for c, _, _ in stamps)

    def find_t(phrase, fallback):
        p = "".join(c for c in phrase if align_zh.keep(c))
        idx = pure_str.find(p)
        if idx < 0:
            print(f"WARNING: phrase not found: {phrase}", file=sys.stderr)
            return fallback
        return round(stamps[idx][1], 3)

    # 4) Build exact Cues & Segment anchor times
    cues = []
    for i, (spoken_p, disp, kws) in enumerate(CUE_SPECS):
        p = "".join(c for c in spoken_p if align_zh.keep(c))
        idx = pure_str.find(p)
        if idx < 0:
            raise RuntimeError(f"Cue phrase missing: {spoken_p}")
        t0 = round(max(0.0, stamps[idx][1] - 0.04), 3)
        t1 = round(stamps[idx + len(p) - 1][2] + 0.14, 3)
        cues.append({"id": f"c{i+1}", "t0": t0, "t1": t1, "text": disp, "keywords": kws})
    # Ensure non-overlapping sequential cues and extend last cue softly
    for i in range(len(cues) - 1):
        if cues[i]["t1"] > cues[i + 1]["t0"]:
            cues[i]["t1"] = cues[i + 1]["t0"]
    cues[0]["t0"] = 0.0
    cues[-1]["t1"] = round(dur_total - 0.1, 3)

    t_tunnel = find_t("很多人猜", 3.1)
    t_truth = find_t("其实只要二十六次", 6.2)
    t_hair = find_t("第八次", 9.8)
    t_rbc = find_t("第十一次", 13.8)
    t_atom = find_t("而第二十六次", 17.5)
    t_proton = find_t("如果继续往下捏", 21.8)
    t_planck = find_t("而当你捏到第一百一十次", 29.0)
    t_flip = find_t("现在把方向反过来", 40.5)
    t_moon = find_t("对折四十二次", 47.0)
    t_universe = find_t("而对折到第一百零三次", 54.0)
    t_outro = find_t("人类的大脑", 62.0)

    segments = [
        {"id": "macro", "t": 0.0, "scene": "macro", "rulerKey": "pinch", "nStart": 0, "nHold": 4, "nEnd": 4, "holdFrac": 0.25, "label": "宏观间距 · 起始态", "palette": {"colorA": "#0F2942", "colorB": "#1D4ED8", "accent": "#38BDF8", "gridScale": 4.2}},
        {"id": "tunnel", "t": t_tunnel, "scene": "tunnel", "rulerKey": "pinch", "nStart": 4, "nHold": 7, "nEnd": 7, "holdFrac": 0.65, "label": "直觉误区 · 几百万次？", "altLabel": {"at": t_truth, "text": "26 次即可碰见原子"}, "palette": {"colorA": "#1E1B4B", "colorB": "#4338CA", "accent": "#FBBF24", "gridScale": 6.2}},
        {"id": "hair", "t": t_hair, "scene": "hair", "rulerKey": "pinch", "nStart": 8, "nHold": 8, "nEnd": 10, "holdFrac": 0.65, "label": "细过人类发丝 (~75 μm)", "palette": {"colorA": "#064E3B", "colorB": "#0F766E", "accent": "#34D399", "gridScale": 4.5}},
        {"id": "rbc", "t": t_rbc, "scene": "rbc", "rulerKey": "pinch", "nStart": 11, "nHold": 11, "nEnd": 20, "holdFrac": 0.65, "label": "缩成红细胞 (~7.5 μm)", "palette": {"colorA": "#4C0519", "colorB": "#9F1239", "accent": "#FB7185", "gridScale": 4.8}},
        {"id": "atom", "t": t_atom, "scene": "atom", "rulerKey": "pinch", "nStart": 21, "nHold": 26, "nEnd": 26, "holdFrac": 0.65, "label": "捏住金原子 (~0.29 nm)", "palette": {"colorA": "#1E1B4B", "colorB": "#6D28D9", "accent": "#FBBF24", "gridScale": 7.6}},
        {"id": "proton", "t": t_proton, "scene": "proton", "rulerKey": "pinch", "nStart": 27, "nHold": 44, "nEnd": 44, "holdFrac": 0.65, "label": "触碰质子半径 (~0.84 fm)", "palette": {"colorA": "#3B0764", "colorB": "#9D174D", "accent": "#F472B6", "gridScale": 8.2}},
        {"id": "planck", "t": t_planck, "scene": "planck", "rulerKey": "pinch", "nStart": 45, "nHold": 110, "nEnd": 110, "holdFrac": 0.60, "label": "量子泡沫 · 普朗克长度极限", "palette": {"colorA": "#082F49", "colorB": "#0E7490", "accent": "#22D3EE", "gridScale": 9.5}},
        {"id": "paper_fold", "t": t_flip, "scene": "paper_fold", "rulerKey": "fold", "nStart": 0, "nHold": 18, "nEnd": 28, "holdFrac": 0.55, "label": "逆向对折 · 0.1 mm 白纸翻倍", "palette": {"colorA": "#1E293B", "colorB": "#92400E", "accent": "#FBBF24", "gridScale": 4.4}},
        {"id": "moon_bridge", "t": t_moon, "scene": "moon_bridge", "rulerKey": "fold", "nStart": 29, "nHold": 42, "nEnd": 42, "holdFrac": 0.65, "label": "突破地月距离 (~38.4 万 km)", "palette": {"colorA": "#0F172A", "colorB": "#B45309", "accent": "#F59E0B", "gridScale": 5.2}},
        {"id": "universe", "t": t_universe, "scene": "universe", "rulerKey": "fold", "nStart": 43, "nHold": 103, "nEnd": 103, "holdFrac": 0.65, "label": "撑爆可观测宇宙 (~930 亿光年)", "palette": {"colorA": "#0F172A", "colorB": "#4C1D95", "accent": "#FDE047", "gridScale": 6.8}},
        {"id": "outro", "t": t_outro, "scene": "outro", "rulerKey": "fold", "nStart": 103, "nHold": 103, "nEnd": 103, "holdFrac": 0.90, "label": "2ⁿ 的指数尺度跃迁", "palette": {"colorA": "#0B1120", "colorB": "#1E3A8A", "accent": "#FBBF24", "gridScale": 3.8}},
    ]

    beats = [
        {"t": 0.0, "kind": "cut", "strength": 1.3},
        {"t": t_tunnel, "kind": "cut", "strength": 1.35},
        {"t": t_truth, "kind": "accent", "strength": 1.45},
        {"t": t_hair, "kind": "cut", "strength": 1.3},
        {"t": t_rbc, "kind": "cut", "strength": 1.3},
        {"t": t_atom, "kind": "accent", "strength": 1.45},
        {"t": t_proton, "kind": "cut", "strength": 1.35},
        {"t": find_t("第四十四次", t_proton + 1.8), "kind": "step", "strength": 1.1},
        {"t": t_planck, "kind": "accent", "strength": 1.45},
        {"t": t_flip, "kind": "accent", "strength": 1.45},
        {"t": t_moon, "kind": "accent", "strength": 1.4},
        {"t": t_universe, "kind": "accent", "strength": 1.5},
        {"t": t_outro, "kind": "cut", "strength": 1.2},
    ]

    mix_audio = os.path.join(audio_dir, "mix_007.wav")
    pub_audio = os.path.join(proj, "public", "mix_007.wav")
    synthesize_mix(voice_out, dur_total, segments, beats, mix_audio)
    subprocess.run(["cp", "-f", mix_audio, pub_audio], check=True)
    print("mix_007.wav ready ->", pub_audio)

    timeline = {
        "id": "007-pinch-atom",
        "title": "两根手指相距 1.5 厘米，对半捏几次能捏住一颗原子？",
        "fps": 30,
        "durationSec": dur_total,
        "audioFile": "mix_007.wav",
        "hasAudio": True,
        "rulers": {
            "pinch": {
                "mode": "pinch",
                "minN": 0,
                "maxN": 110,
                "formulaTag": "GAP · 1.5 cm × 2⁻ⁿ",
                "stepVerb": "对半",
                "stops": [
                    {"n": 0, "label": "1.5 cm"},
                    {"n": 8, "label": "N=8 发丝"},
                    {"n": 26, "label": "N=26 金原子"},
                    {"n": 44, "label": "N=44 质子"},
                    {"n": 110, "label": "N=110 普朗克"},
                ],
            },
            "fold": {
                "mode": "fold",
                "minN": 0,
                "maxN": 103,
                "formulaTag": "FOLD · 0.1 mm × 2ⁿ",
                "stepVerb": "对折",
                "stops": [
                    {"n": 0, "label": "0.1 mm"},
                    {"n": 24, "label": "N=24 千米"},
                    {"n": 42, "label": "N=42 月球"},
                    {"n": 103, "label": "N=103 宇宙"},
                ],
            },
        },
        "segments": segments,
        "beats": beats,
        "cues": cues,
        "outroQuote": {
            "t0": round(t_outro + 0.4, 3),
            "headline": "短短一百步",
            "subline": "从指尖跨过整个宇宙",
        },
    }

    tl_path = os.path.join(proj, "src", "timeline.json")
    with open(tl_path, "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=2)
    print("Wrote Director DSL ->", tl_path)


if __name__ == "__main__":
    main()
