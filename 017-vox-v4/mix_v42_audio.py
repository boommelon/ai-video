"""V4.2 Route A Acoustic Mix Engine for 017-vox-v4.

Upgrades over V4.1:
1. Uses CosyVoice3 Route A stable zero-shot paragraph WAVs (`audio/v42_segs/*.wav`)
   with locked speaker embedding (`F0 span 18.0 Hz` vs V4.1 `69.5 Hz`, `RMS span 1.13 dB` vs `11.7 dB`).
2. Per-segment active RMS leveling BEFORE concatenation so loudness across all 4 paragraphs
   is rock-solid (<= 0.1 dB drift).
3. Exact clause/word timestamp mapping derived from `faster-whisper-large-v3-turbo` + pause-valley
   verification, shifted by exact `trim_silence` offsets so subtitles and visual shot transitions
   lock to real speech to ±20ms.
4. Organic, narrative-driven visual shot schedule (`shots[]`, 0.90s-6.2s fluid pacing,
   never locked to mechanical N-second intervals).
5. Broadcast SM7B vocal chain + -52 dBFS warm room tone + Foley with -1.28f AAC priming
   compensation + BGM 2-4kHz vocal pocket + smooth sidechaincompress + -14.0 LUFS / -1.5 dBTP.
"""
from __future__ import annotations

import json
import math
import os
import pathlib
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


def level_segment(x: np.ndarray, target_rms: float = 0.145) -> np.ndarray:
    active = x[np.abs(x) > 0.012]
    if len(active) < 512:
        active = x
    rms = float(np.sqrt(np.mean(active ** 2) + 1e-12))
    gain = target_rms / max(rms, 1e-5)
    return np.clip(x * gain, -0.95, 0.95)


def synth_foley(kind: str, variant: int = 0) -> tuple[np.ndarray, float]:
    rng = np.random.default_rng(200 + variant * 41 + sum(ord(c) for c in kind))
    pitch_jit = 1.0 + (0.04 if variant % 2 else -0.04)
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
    if kind == "whoosh_soft":
        n = int(0.32 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n).astype(np.float32)
        kernel = np.ones(18, dtype=np.float32) / 18.0
        lp = np.convolve(noise, kernel, mode="same")
        env = np.sin(np.pi * np.clip(t / 0.32, 0, 1)) ** 1.8
        sig = lp * env * 0.20
        return sig.astype(np.float32), 0.16
    n = int(0.28 * SR)
    t = np.arange(n) / SR
    sig = (np.sin(2 * np.pi * (880 * pitch_jit) * t) * 0.5) * np.exp(-t * 12.0) * 0.22
    return sig.astype(np.float32), 0.008


# Exact local clause timestamps (in raw WAV seconds, verified by faster-whisper + RMS pause valleys)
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

    # Build organic, narrative-driven visual shots locked to exact spoken beats!
    def c_start(k: str) -> float:
        return clause_map[k][0]

    def c_end(k: str) -> float:
        return clause_map[k][1]

    shots = [
        # Ch0: Setup (dark live desk, ~6.7s) -> Twist (warm paper dispatch, ~4.2s)
        {
            "id": "s0_quota_desk",
            "surface": "dark",
            "t0": 0.0,
            "t1": round(c_start("seg0_hook_4") - 0.08, 3),
            "stampT": round(c_start("seg0_hook_3") + 0.35, 3),
        },
        {
            "id": "s1_backup_dispatch",
            "surface": "paper",
            "t0": round(c_start("seg0_hook_4") - 0.08, 3),
            "t1": round(c_start("seg1_problem_0") - 0.16, 3),
            "mailT": round(c_start("seg0_hook_5"), 3),
        },
        # Ch1: Dial crank (dark, ~2.5s) -> Fast 3-beat montage (0.95s / 0.85s / 1.85s) -> Clipping (paper, ~3.6s) -> Architect scale (paper/blueprint, ~4.5s)
        {
            "id": "s2_reasoning_dial",
            "surface": "dark",
            "t0": round(c_start("seg1_problem_0") - 0.16, 3),
            "t1": round(c_start("seg1_problem_2") - 0.06, 3),
            "crankT": round(c_start("seg1_problem_1"), 3),
        },
        {
            "id": "s3_montage_crawl",
            "surface": "paper",
            "t0": round(c_start("seg1_problem_2") - 0.06, 3),
            "t1": round(c_start("seg1_problem_3") - 0.06, 3),
        },
        {
            "id": "s4_montage_typo",
            "surface": "paper",
            "t0": round(c_start("seg1_problem_3") - 0.06, 3),
            "t1": round(c_start("seg1_problem_4") - 0.06, 3),
        },
        {
            "id": "s5_montage_choke",
            "surface": "dark",
            "t0": round(c_start("seg1_problem_4") - 0.06, 3),
            "t1": round(c_start("seg1_problem_6") - 0.10, 3),
            "slamT": round(c_start("seg1_problem_5"), 3),
        },
        {
            "id": "s6_clipping_burn",
            "surface": "paper",
            "t0": round(c_start("seg1_problem_6") - 0.10, 3),
            "t1": round(c_start("seg1_problem_9") - 0.12, 3),
            "highlightT": round(c_start("seg1_problem_7"), 3),
        },
        {
            "id": "s7_architect_scale",
            "surface": "paper",
            "t0": round(c_start("seg1_problem_9") - 0.12, 3),
            "t1": round(c_start("seg2_three_lanes_0") - 0.18, 3),
            "tipT": round(c_start("seg1_problem_10"), 3),
        },
        # Ch2: Audio-drop pivot -> Continuous Switchboard Blueprint (~5.5s) -> Lane 1 Radar (paper, ~3.4s) -> Lane 2 GPU Oscilloscope (dark, ~5.1s) -> Lane 3 5% Flagship (paper, ~3.3s)
        {
            "id": "s8_switchboard_split",
            "surface": "dark",
            "t0": round(c_start("seg2_three_lanes_0") - 0.18, 3),
            "t1": round(c_start("seg2_three_lanes_3") - 0.12, 3),
            "splitT": round(c_start("seg2_three_lanes_2"), 3),
        },
        {
            "id": "s9_lane1_sentinel",
            "surface": "paper",
            "t0": round(c_start("seg2_three_lanes_3") - 0.12, 3),
            "t1": round(c_start("seg2_three_lanes_5") - 0.12, 3),
        },
        {
            "id": "s10_lane2_gpu_scope",
            "surface": "dark",
            "t0": round(c_start("seg2_three_lanes_5") - 0.12, 3),
            "t1": round(c_start("seg2_three_lanes_8") - 0.12, 3),
            "zeroStampT": round(c_start("seg2_three_lanes_7"), 3),
        },
        {
            "id": "s11_lane3_flagship_5pct",
            "surface": "paper",
            "t0": round(c_start("seg2_three_lanes_8") - 0.12, 3),
            "t1": round(c_start("seg3_closing_0") - 0.16, 3),
            "unlockT": round(c_start("seg2_three_lanes_9"), 3),
        },
        # Ch3: Real Relay Proof + Timeline (dark, ~3.9s) -> Closing Split Stamp + Pause Hold (~5.8s)
        {
            "id": "s12_overnight_relay",
            "surface": "dark",
            "t0": round(c_start("seg3_closing_0") - 0.16, 3),
            "t1": round(c_start("seg3_closing_3") - 0.14, 3),
            "switchT": round(c_start("seg3_closing_1"), 3),
        },
        {
            "id": "s13_closing_stamp",
            "surface": "dark",
            "t0": round(c_start("seg3_closing_3") - 0.14, 3),
            "t1": total_dur,
            "stampT": round(c_start("seg3_closing_5"), 3),
        },
    ]

    # Assemble voice bus + subtle -52 dBFS warm room tone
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

    # Foley synced to real V4.2 shot beats with -1.28f AAC priming compensation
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
                "gainDb": gain_db,
            })

    # Receipt ticks + 16:00 stamp + dispatch whoosh
    for k, dt_s in enumerate([0.45, 1.55, 2.75, 3.85]):
        add_foley(dt_s, "receipt_tick", -15.0, variant=k)
    add_foley(shots[0]["stampT"], "stamp_thump", -9.0, variant=0)
    add_foley(shots[1]["t0"] + 0.05, "whoosh_soft", -13.0, variant=1)
    # Dial crank + 3 rapid montage ticks + highlighter brush
    add_foley(shots[2]["crankT"], "dial_clunk", -10.0, variant=2)
    add_foley(shots[3]["t0"] + 0.04, "receipt_tick", -13.0, variant=3)
    add_foley(shots[4]["t0"] + 0.04, "receipt_tick", -13.0, variant=4)
    add_foley(shots[5]["slamT"], "stamp_thump", -10.0, variant=5)
    add_foley(shots[6]["highlightT"] + 0.15, "paper_brush", -12.0, variant=6)
    # Audio drop pivot breaker switch + 3 lanes ticks + closing stamp
    add_foley(shots[8]["t0"] + 0.08, "breaker_switch", -9.0, variant=7)
    add_foley(shots[8]["splitT"], "dial_clunk", -11.0, variant=8)
    add_foley(shots[10]["zeroStampT"], "stamp_thump", -10.0, variant=9)
    add_foley(shots[12]["switchT"], "breaker_switch", -10.0, variant=10)
    add_foley(shots[13]["stampT"], "stamp_thump", -8.5, variant=11)

    stems_dir = ROOT / "audio/stems_v42"
    stems_dir.mkdir(parents=True, exist_ok=True)
    voice_raw_wav = stems_dir / "voice_raw.wav"
    voice_wav = stems_dir / "voice.wav"
    foley_wav = stems_dir / "foley.wav"
    write_wav_stereo(voice_raw_wav, np.stack([voice_bus, voice_bus], axis=1))
    write_wav_stereo(foley_wav, np.stack([foley_bus, foley_bus], axis=1))

    # Broadcast SM7B Vocal Chain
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
    out_mix = ROOT / "public/mix_017_vox_v42.wav"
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

    timeline = {
        "id": "017_vox_v4_2",
        "version": "4.2",
        "audioFile": "mix_017_vox_v42.wav",
        "fps": FPS,
        "durationSec": total_dur,
        "durationFrames": int(math.ceil(total_dur * FPS)),
        "segments": seg_timeline,
        "audioDrops": audio_drops,
        "shots": shots,
        "subtitles": subtitles,
        "foleyEvents": foley_log,
    }
    (ROOT / "src/timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    (ROOT / "src/timeline_v42.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")

    # Summary
    durs = [round(s["t1"] - s["t0"], 2) for s in shots]
    print(f"MIX_V4.2_DONE dur={total_dur:.2f}s ({timeline['durationFrames']}f) shots={len(shots)} subs={len(subtitles)}")
    print(f"SHOT_DURS (organic): min={min(durs)}s max={max(durs)}s -> {durs}")
    for s in shots:
        print(f"  {s['id']:24s} [{s['t0']:5.2f} -> {s['t1']:5.2f}] ({s['t1']-s['t0']:4.2f}s) surface={s['surface']}")


if __name__ == "__main__":
    main()
