"""V4.1 Acoustic Mix Engine for 017-vox-v4 (Broadcast Vocal Chain + Anti-PPT Pacing).

Upgrades over V4.0:
1. Broadcast SM7B-style Vocal Chain via FFmpeg:
   - highpass=f=85 (remove sub-rumble)
   - equalizer 185Hz +2.2dB (proximity chest warmth)
   - equalizer 380Hz -2.2dB (remove boxy AI mid-mud)
   - equalizer 3200Hz +2.0dB (crisp articulation / presence)
   - equalizer 8500Hz +1.2dB (natural studio air)
   - deesser=i=0.35:s=0.5 (tame harsh sibilance)
   - acompressor (gentle broadcast leveling)
   - subtle -52 dBFS warm room-tone bed across voice bus (eliminates digital-black gaps)
2. Anti-PPT pacing:
   - Removes 2.00s black-screen DarkChapterCard dead holes; replaces with crisp
     0.72-0.85s spatial-pan breath transitions (`chapterTransitions`).
   - Tight intra-paragraph gaps (0.14-0.28s) + 0.65s Audio Drop vacuum before Ch2 pivot.
3. Generates G14 micro-subtitles (`subtitles[]`, 5-14 hanzi chunks without trailing
   punctuation) proportionally locked to real CosyVoice3 waveform timing.
4. Documentary Foley with AAC priming compensation (-1.28f) + BGM 2-4kHz vocal pocket
   + smooth 480ms sidechaincompress + -14.0 LUFS / -1.5 dBTP mastering.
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


def trim_silence(x: np.ndarray, thresh: float = 0.009, pad_s: float = 0.025) -> np.ndarray:
    idx = np.where(np.abs(x) > thresh)[0]
    if len(idx) == 0:
        return x
    pad = int(pad_s * SR)
    lo = max(0, int(idx[0]) - pad)
    hi = min(len(x), int(idx[-1]) + pad)
    out = x[lo:hi].copy()
    # 8ms cosine edge fade to avoid splice clicks
    fade = min(int(0.008 * SR), len(out) // 4)
    if fade > 0:
        ramp = 0.5 * (1.0 - np.cos(np.linspace(0, np.pi, fade, dtype=np.float32)))
        out[:fade] *= ramp
        out[-fade:] *= ramp[::-1]
    return out


def split_micro_subtitles(cue_id: str, text: str, t0: float, t1: float) -> list[dict]:
    """Split a cue into crisp 5-14 char micro-subtitles (G14 documentary style)."""
    raw_parts = [p.strip() for p in re.split(r"[，。？！；、]+", text) if p.strip()]
    if not raw_parts:
        raw_parts = [text.strip()]
    # Merge overly short fragments (<= 4 chars) with neighbor when combined <= 14 chars
    merged: list[str] = []
    for p in raw_parts:
        if merged and len(merged[-1]) <= 4 and len(merged[-1]) + len(p) + 1 <= 14:
            merged[-1] = f"{merged[-1]} {p}"
        elif merged and len(p) <= 4 and len(merged[-1]) + len(p) + 1 <= 14:
            merged[-1] = f"{merged[-1]} {p}"
        else:
            merged.append(p)
    weights = [max(1, len(p.replace(" ", ""))) for p in merged]
    total_w = sum(weights)
    dur = max(0.1, t1 - t0)
    cur = t0
    out = []
    for idx, (part, w) in enumerate(zip(merged, weights)):
        seg_d = dur * (w / total_w)
        seg_t1 = t1 if idx == len(merged) - 1 else cur + seg_d
        out.append({
            "cueId": cue_id,
            "t0": round(cur, 3),
            "t1": round(seg_t1, 3),
            "text": part,
        })
        cur = seg_t1
    return out


def synth_foley(kind: str, variant: int = 0) -> tuple[np.ndarray, float]:
    rng = np.random.default_rng(100 + variant * 37 + sum(ord(c) for c in kind))
    pitch_jit = 1.0 + (0.04 if variant % 2 else -0.04)
    if kind == "receipt_tick":
        n = int(0.055 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n).astype(np.float32)
        env = np.exp(-t * 95.0)
        tone = np.sin(2 * np.pi * (2400 * pitch_jit) * t) * np.exp(-t * 140.0)
        sig = (0.55 * noise * env + 0.45 * tone) * 0.26
        return sig.astype(np.float32), 0.004
    if kind == "stamp_thump":
        n = int(0.18 * SR)
        t = np.arange(n) / SR
        body = np.sin(2 * np.pi * (115 * pitch_jit) * t * np.exp(-t * 8.0)) * np.exp(-t * 26.0)
        slap = rng.normal(0, 1, n).astype(np.float32) * np.exp(-t * 75.0) * 0.35
        sig = (body * 0.85 + slap) * 0.50
        return sig.astype(np.float32), 0.008
    if kind == "paper_brush":
        n = int(0.24 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n).astype(np.float32)
        hp = np.diff(noise, prepend=0.0)
        env = np.sin(np.pi * np.clip(t / 0.24, 0, 1)) ** 1.4
        sig = hp * env * 0.14
        return sig.astype(np.float32), 0.10
    if kind == "breaker_switch":
        n = int(0.16 * SR)
        t = np.arange(n) / SR
        click1 = np.sin(2 * np.pi * (920 * pitch_jit) * t) * np.exp(-t * 85.0)
        thud = np.sin(2 * np.pi * (150 * pitch_jit) * t) * np.exp(-t * 32.0)
        sig = (click1 * 0.45 + thud * 0.75) * 0.48
        return sig.astype(np.float32), 0.006
    if kind == "whoosh_soft":
        n = int(0.38 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n).astype(np.float32)
        # Smooth low-pass sweep feel via simple moving average
        kernel = np.ones(18, dtype=np.float32) / 18.0
        lp = np.convolve(noise, kernel, mode="same")
        env = np.sin(np.pi * np.clip(t / 0.38, 0, 1)) ** 1.8
        sig = lp * env * 0.22
        return sig.astype(np.float32), 0.19
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    sig = (np.sin(2 * np.pi * (880 * pitch_jit) * t) * 0.5 + np.sin(2 * np.pi * (1320 * pitch_jit) * t) * 0.25) * np.exp(-t * 11.0) * 0.25
    return sig.astype(np.float32), 0.008


def main() -> None:
    ep = json.loads((ROOT / "episode.json").read_text(encoding="utf-8"))
    chunks_cfg = ep["tts"]["chunks"]
    chunks_dir = ROOT / "audio/chunks"

    cursor_s = 0.28
    cues = []
    subtitles = []
    chapter_transitions = []
    chapter_spans = {}
    audio_drops = []
    voice_events = []

    ch_labels = {
        0: ("00", "实录现场"),
        1: ("01", "单口混烧账本"),
        2: ("02", "三轨错峰分流"),
        3: ("03", "整晚零中断实测"),
    }

    current_ch = 0
    chapter_spans[0] = {"start": 0.0}

    for ch in chunks_cfg:
        wav_p = chunks_dir / f"{ch['id']}.wav"
        if not wav_p.is_file():
            raise FileNotFoundError(f"Missing synthesized chunk: {wav_p}")
        wav = trim_silence(read_wav_mono(wav_p))
        dur = len(wav) / SR

        breath_s = float(ch.get("chapter_breath_s") or 0.0)
        if breath_s > 0:
            tr_t0 = cursor_s
            tr_t1 = cursor_s + breath_s
            chapter_spans[current_ch]["end"] = round(tr_t0 + breath_s * 0.45, 3)
            idx_lbl, title = ch_labels[int(ch["chapter"])]
            chapter_transitions.append({
                "chapter": int(ch["chapter"]),
                "indexLabel": idx_lbl,
                "title": title,
                "t0": round(tr_t0, 3),
                "t1": round(tr_t1, 3),
            })
            if ch.get("audio_drop_before_s"):
                drop_d = float(ch["audio_drop_before_s"])
                audio_drops.append({
                    "t0": round(max(0.0, tr_t1 - drop_d), 3),
                    "t1": round(tr_t1 + 0.05, 3),
                    "purpose": "pre_pivot_vacuum_silence",
                })
            cursor_s = tr_t1
            current_ch = int(ch["chapter"])
            chapter_spans[current_ch] = {"start": round(tr_t0 + breath_s * 0.45, 3)}

        t0 = cursor_s
        t1 = cursor_s + dur
        voice_events.append((t0, wav))
        cues.append({
            "id": ch["id"],
            "chapter": int(ch["chapter"]),
            "t0": round(t0, 3),
            "t1": round(t1, 3),
            "text": ch["text"],
        })
        subtitles.extend(split_micro_subtitles(ch["id"], ch["text"], t0, t1))
        cursor_s = t1 + float(ch.get("gap_after", 0.20))

    total_dur = round(cursor_s + 0.45, 3)
    chapter_spans[current_ch]["end"] = total_dur
    total_samples = int(math.ceil(total_dur * SR))

    voice_bus = np.zeros(total_samples, dtype=np.float32)
    for t0, wav in voice_events:
        s0 = int(round(t0 * SR))
        s1 = min(total_samples, s0 + len(wav))
        voice_bus[s0:s1] += wav[: s1 - s0]

    # Add ultra-subtle warm room tone (-52 dBFS) to prevent digital-black dead gaps
    rng = np.random.default_rng(42)
    white = rng.normal(0, 1, total_samples).astype(np.float32)
    # 1-pole low-pass for warm analog room tone
    room = np.convolve(white, np.ones(12, dtype=np.float32) / 12.0, mode="same")
    room = room / (np.std(room) + 1e-6) * (10.0 ** (-52.0 / 20.0))

    v_rms = float(np.sqrt(np.mean(voice_bus[np.abs(voice_bus) > 0.01] ** 2) + 1e-9))
    voice_bus = np.clip(voice_bus * (0.15 / max(v_rms, 1e-4)) + room, -0.95, 0.95)

    # 2. Schedule Foley events with AAC priming compensation (-1.28f)
    foley_bus = np.zeros(total_samples, dtype=np.float32)
    foley_log = []
    aac_comp_s = AAC_PRIMING_FRAMES / FPS

    def add_foley(target_peak_s: float, kind: str, gain_db: float, variant: int = 0):
        sig, peak_off = synth_foley(kind, variant=variant)
        gain = 10.0 ** (gain_db / 20.0)
        start_s = max(0.0, target_peak_s - peak_off - aac_comp_s)
        s0 = int(round(start_s * SR))
        s1 = min(total_samples, s0 + len(sig))
        if s1 > s0:
            foley_bus[s0:s1] += sig[: s1 - s0] * gain
            foley_log.append({
                "kind": kind,
                "targetPeakSec": round(target_peak_s, 3),
                "startSecCompensated": round(start_s, 3),
                "gainDb": gain_db,
            })

    # Opening receipt print ticks + red stamp
    for k, dt_s in enumerate([0.45, 1.55, 2.75, 4.05, 5.20]):
        add_foley(dt_s, "receipt_tick", -14.0, variant=k)
    add_foley(cues[1]["t1"] + 0.05, "stamp_thump", -8.0, variant=0)

    # Spatial pan transitions
    for idx, tr in enumerate(chapter_transitions):
        if tr["chapter"] == 2:
            add_foley(tr["t1"] - 0.04, "breaker_switch", -9.0, variant=idx)
        else:
            add_foley(tr["t0"] + 0.25, "whoosh_soft", -12.0, variant=idx)

    # Highlighter brush in Ch1 & switchboard ticks in Ch2 & closing stamp in Ch3
    ch1_cues = [c for c in cues if c["chapter"] == 1]
    if len(ch1_cues) >= 3:
        add_foley(ch1_cues[2]["t0"] + 0.25, "paper_brush", -12.0, variant=2)
    ch2_cues = [c for c in cues if c["chapter"] == 2]
    for idx, c in enumerate(ch2_cues[2:5]):
        add_foley(c["t0"] + 0.10, "breaker_switch" if idx == 2 else "receipt_tick", -13.0, variant=idx + 5)
    ch3_cues = [c for c in cues if c["chapter"] == 3]
    if ch3_cues:
        add_foley(ch3_cues[0]["t1"] - 0.10, "stamp_thump", -9.0, variant=1)

    stems_dir = ROOT / "audio/stems"
    stems_dir.mkdir(parents=True, exist_ok=True)
    voice_raw_wav = stems_dir / "voice_raw.wav"
    voice_wav = stems_dir / "voice.wav"
    foley_wav = stems_dir / "foley.wav"
    write_wav_stereo(voice_raw_wav, np.stack([voice_bus, voice_bus], axis=1))
    write_wav_stereo(foley_wav, np.stack([foley_bus, foley_bus], axis=1))

    # 3. Broadcast SM7B-style Vocal Chain on voice stem
    vocal_chain = (
        "highpass=f=85,"
        "equalizer=f=185:t=q:w=1.2:g=2.2,"
        "equalizer=f=380:t=q:w=1.4:g=-2.2,"
        "equalizer=f=3200:t=q:w=1.2:g=2.0,"
        "equalizer=f=8500:t=h:w=2000:g=1.2,"
        "deesser=i=0.35:s=0.5,"
        "acompressor=threshold=-20dB:ratio=2.8:attack=12:release=140:makeup=2.2"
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

    # 4. Prepare BGM stem with 2-4kHz vocal pocket + smooth sidechaincompress + Audio Drop
    bgm_src = AI_VIDEO / "017-multi-agent-quota-relay/audio/stems/music.wav"
    if not bgm_src.is_file():
        bgm_src = AI_VIDEO / "013-dual-machine-agent/audio/bgm_013.wav"

    drop_expr = "1"
    for dr in audio_drops:
        a, b = dr["t0"], dr["t1"]
        fade = 0.05
        drop_expr = f"if(between(t,{a:.3f},{b:.3f}),0,if(between(t,{a-fade:.3f},{a:.3f}),({a:.3f}-t)/{fade:.3f},if(between(t,{b:.3f},{b+fade:.3f}),(t-{b:.3f})/{fade:.3f},{drop_expr})))"

    fc = (
        f"[0:a]aloop=loop=-1:size=2e+09,atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
        f"equalizer=f=3000:t=h:w=2000:g=-3.5,"
        f"volume=-17.5dB,"
        f"volume='{drop_expr}':eval=frame,"
        f"afade=t=in:st=0:d=0.5,afade=t=out:st={max(0.0, total_dur-1.0):.3f}:d=1.0[bgm];"
        f"[1:a]asplit=2[vsc][vmain];"
        f"[bgm][vsc]sidechaincompress=threshold=0.025:ratio=3.2:attack=25:release=480:makeup=1[bgm_duck];"
        f"[vmain][bgm_duck][2:a]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,"
        f"loudnorm=I=-14.0:TP=-1.5:LRA=7[mix]"
    )
    out_mix = ROOT / "public/mix_017_vox_v4.wav"
    subprocess.run(
        [
            FF, "-y", "-loglevel", "error",
            "-i", str(bgm_src),
            "-i", str(voice_wav),
            "-i", str(foley_wav),
            "-filter_complex", fc,
            "-map", "[mix]",
            "-ar", str(SR), "-ac", "2",
            str(out_mix),
        ],
        check=True,
    )

    # Compute acoustic pacing report
    cps_list = []
    for c in cues:
        hanzi = len([ch for ch in c["text"] if "\u4e00" <= ch <= "\u9fff"])
        cps_list.append(hanzi / max(0.1, c["t1"] - c["t0"]))
    mean_cps = sum(cps_list) / max(1, len(cps_list))
    cps_ratio = max(cps_list) / max(0.1, min(cps_list))

    timeline = {
        "id": "017_vox_v4",
        "fps": FPS,
        "durationSec": total_dur,
        "durationFrames": int(math.ceil(total_dur * FPS)),
        "chapters": [
            {"index": 0, "label": "实录现场", **chapter_spans[0]},
            {"index": 1, "label": "单口混烧", **chapter_spans[1]},
            {"index": 2, "label": "三轨分流", **chapter_spans[2]},
            {"index": 3, "label": "零中断实测", **chapter_spans[3]},
        ],
        "chapterTransitions": chapter_transitions,
        "audioDrops": audio_drops,
        "cues": cues,
        "subtitles": subtitles,
        "foleyEvents": foley_log,
    }
    (ROOT / "src/timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")

    ep["durationSec"] = total_dur
    ep["audio"]["cues"] = [{"id": c["id"], "t0": c["t0"], "t1": c["t1"], "text": c["text"]} for c in cues]
    (ROOT / "episode.json").write_text(json.dumps(ep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"MIX_V4.1_DONE duration={total_dur:.2f}s ({timeline['durationFrames']}f) "
        f"cues={len(cues)} subs={len(subtitles)} mean_cps={mean_cps:.2f} cps_ratio={cps_ratio:.2f}x -> {out_mix}"
    )


if __name__ == "__main__":
    main()
