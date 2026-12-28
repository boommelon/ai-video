"""V4.2 Route A Voice Synthesis & Alignment (CosyVoice3 Stable Zero-Shot + faster-whisper-large-v3-turbo).

Solves V4.1 timbre drift (F0 130.5->200Hz, RMS 11.7dB spread):
1. Abandons per-sentence `inference_instruct2` (which shifts vocal tract formants & F0).
2. Uses `add_zero_shot_spk` ONCE to lock speaker embedding (`ref_yunxi.wav` + exact prompt text).
3. Synthesizes 4 natural paragraph blocks via `inference_zero_shot(..., zero_shot_spk_id=...)`
   so natural prosody, emphasis, and breath flow seamlessly across sentences.
4. Runs `faster-whisper-large-v3-turbo` on render-host GPU for exact word-level timestamps.
5. Pulls back WAVs + word timestamps and runs local acoustic consistency audit.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
SEG_DIR = ROOT / "audio/v42_segs"
SEG_DIR.mkdir(parents=True, exist_ok=True)
FF = os.path.expanduser("~/bin/ffmpeg")

SEGMENTS = [
    {
        "id": "seg0_hook",
        "chapter": 0,
        "speed": 1.05,
        "text": "你有没有遇到过？活干到一半，主力额度直接飙到百分百。今天下午四点，我就撞上了。但我没停手，三封岗位邮件照常发出，因为另一条线接了班。",
        "sentences": [
            {"id": "c01_q", "text": "你有没有遇到过？活干到一半，主力额度直接飙到百分百。"},
            {"id": "c02_me", "text": "今天下午四点，我就撞上了。"},
            {"id": "c03_twist", "text": "但我没停手，三封岗位邮件照常发出，因为另一条线接了班。"},
        ],
    },
    {
        "id": "seg1_problem",
        "chapter": 1,
        "speed": 1.04,
        "text": "很多人一开新模型，就把推理拉满。扫网页、改错字、审架构，全塞一个窗口。社区实测，才跑五小时就烧空一半额度。你让总设计师天天去抄表，预算怎么可能不半天见底？",
        "sentences": [
            {"id": "c04_ch1_lead", "text": "很多人一开新模型，就把推理拉满。"},
            {"id": "c05_ch1_mix", "text": "扫网页、改错字、审架构，全塞一个窗口。"},
            {"id": "c06_ch1_clip", "text": "社区实测，才跑五小时就烧空一半额度。"},
            {"id": "c07_ch1_analogy", "text": "你让总设计师天天去抄表，预算怎么可能不半天见底？"},
        ],
    },
    {
        "id": "seg2_three_lanes",
        "chapter": 2,
        "speed": 1.04,
        "text": "真正不断电的工作台，不靠押注一个神仙模型。我把活拆成三条轨。每两小时扫网页筛邮箱，交给轻量哨兵。费算力的配音和七百条打标，叫醒家里六G显卡，零云端额度。只有最后百分之五的硬骨头，才请旗舰出山。",
        "sentences": [
            {"id": "c08_ch2_core", "text": "真正不断电的工作台，不靠押注一个神仙模型。"},
            {"id": "c09_ch2_split", "text": "我把活拆成三条轨。"},
            {"id": "c10_ch2_lane1", "text": "每两小时扫网页筛邮箱，交给轻量哨兵。"},
            {"id": "c11_ch2_lane2", "text": "费算力的配音和七百条打标，叫醒家里六G显卡，零云端额度。"},
            {"id": "c12_ch2_lane3", "text": "只有最后百分之五的硬骨头，才请旗舰出山。"},
        ],
    },
    {
        "id": "seg3_closing",
        "chapter": 3,
        "speed": 1.02,
        "text": "撞上限流，自动切备用号，整晚零中断。下次额度再撞红墙，别当场熄火了，拆开三条轨，错峰接力。",
        "sentences": [
            {"id": "c13_ch3_relay", "text": "撞上限流，自动切备用号，整晚零中断。"},
            {"id": "c14_ch3_end", "text": "下次额度再撞红墙，别当场熄火了，拆开三条轨，错峰接力。"},
        ],
    },
]

REMOTE_COSY_SCRIPT = r'''
import json, os, sys, time
sys.path.insert(0, os.getcwd())
sys.path.append('third_party/Matcha-TTS')
import torch, torchaudio
from cosyvoice.cli.cosyvoice import AutoModel

cfg = json.loads(open('out_v42_route_a/config.json', encoding='utf-8').read())
prompt_text_raw = open('p_yunxi.txt', encoding='utf-8').read().strip()
prompt_text = f"You are a helpful assistant.<|endofprompt|>{prompt_text_raw}"
prompt_wav = 'ref_yunxi.wav'

t0 = time.time()
m = AutoModel(model_dir='pretrained_models/Fun-CosyVoice3-0.5B', fp16=True)
print(f"MODEL_LOADED in {time.time()-t0:.1f}s sr={m.sample_rate}", flush=True)

spk_id = 'spk_yunxi_v42'
ok = m.add_zero_shot_spk(prompt_text, prompt_wav, spk_id)
print(f"ADD_SPK={ok} id={spk_id}", flush=True)

stats = []
for idx, seg in enumerate(cfg['segments']):
    torch.manual_seed(20261214)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(20261214)
    ts = time.time()
    parts = []
    for j in m.inference_zero_shot(
        seg['text'], '', '',
        zero_shot_spk_id=spk_id,
        stream=False,
        speed=float(seg.get('speed', 1.04)),
    ):
        parts.append(j['tts_speech'])
    wav = torch.cat(parts, dim=1)
    out_p = f"out_v42_route_a/{seg['id']}.wav"
    torchaudio.save(out_p, wav, m.sample_rate)
    dur = wav.shape[1] / m.sample_rate
    stats.append({"id": seg["id"], "dur_s": round(dur, 3), "synth_s": round(time.time()-ts, 2), "parts": len(parts)})
    print(f"SYNTH {seg['id']}: dur={dur:.2f}s parts={len(parts)} ({time.time()-ts:.1f}s)", flush=True)

open('out_v42_route_a/synth_stats.json', 'w', encoding='utf-8').write(json.dumps(stats, ensure_ascii=False, indent=2))
print("ALL_SYNTH_DONE", flush=True)
'''

REMOTE_WHISPER_SCRIPT = r'''
import json, os, glob
os.environ['HF_HOME'] = r'E:\tools\video-ops\hf'
from faster_whisper import WhisperModel

snaps = glob.glob(r'E:\tools\video-ops\hf\hub\models--mobiuslabsgmbh--faster-whisper-large-v3-turbo\snapshots\*')
model_path = snaps[0] if snaps else 'large-v3-turbo'
print(f"LOADING_WHISPER {model_path}", flush=True)
model = WhisperModel(model_path, device='cuda', compute_type='float16', local_files_only=True)

cfg = json.loads(open(r'E:\tools\tts\CosyVoice\out_v42_route_a\config.json', encoding='utf-8').read())
out = {}
for seg in cfg['segments']:
    wav_p = rf"E:\tools\tts\CosyVoice\out_v42_route_a\{seg['id']}.wav"
    segments, info = model.transcribe(
        wav_p,
        language='zh',
        word_timestamps=True,
        initial_prompt=seg['text'],
        vad_filter=False,
    )
    words = []
    segs_list = []
    for s in segments:
        segs_list.append({"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()})
        if s.words:
            for w in s.words:
                words.append({"start": round(w.start, 3), "end": round(w.end, 3), "word": w.word})
    out[seg['id']] = {"duration": round(info.duration, 3), "segments": segs_list, "words": words}
    print(f"ALIGNED {seg['id']}: dur={info.duration:.2f}s words={len(words)}", flush=True)

open(r'E:\tools\tts\CosyVoice\out_v42_route_a\whisper_words.json', 'w', encoding='utf-8').write(
    json.dumps(out, ensure_ascii=False, indent=2)
)
print("ALL_ALIGN_DONE", flush=True)
'''


def read_wav_mono(path: pathlib.Path, sr: int = 24000) -> np.ndarray:
    raw = subprocess.run(
        [FF, "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def measure_acoustics(wav: np.ndarray, sr: int = 24000) -> dict:
    active = wav[np.abs(wav) > 0.012]
    if len(active) < 512:
        active = wav
    rms = float(np.sqrt(np.mean(active ** 2) + 1e-12))
    rms_db = 20.0 * np.log10(rms + 1e-12)
    # Autocorrelation F0 on voiced frames (30ms hop 10ms)
    frame_len = int(0.03 * sr)
    hop = int(0.01 * sr)
    f0s = []
    min_lag = int(sr / 300)
    max_lag = int(sr / 80)
    for i in range(0, len(wav) - frame_len, hop):
        fr = wav[i : i + frame_len]
        if np.sqrt(np.mean(fr ** 2)) < 0.018:
            continue
        fr = fr - np.mean(fr)
        ac = np.correlate(fr, fr, mode="full")[frame_len - 1 :]
        if ac[0] <= 1e-9:
            continue
        seg = ac[min_lag : min(max_lag, len(ac))]
        if len(seg) == 0:
            continue
        pk = int(np.argmax(seg))
        if seg[pk] / ac[0] > 0.35:
            f0s.append(sr / (min_lag + pk))
    f0_med = float(np.median(f0s)) if f0s else 0.0
    # Spectral centroid & hi/lo energy ratio
    n_fft = 2048
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    spec_sum = np.zeros_like(freqs)
    cnt = 0
    for i in range(0, len(active) - n_fft, n_fft // 2):
        mag = np.abs(np.fft.rfft(active[i : i + n_fft] * np.hanning(n_fft)))
        spec_sum += mag
        cnt += 1
    if cnt > 0:
        spec_avg = spec_sum / cnt
        cent = float(np.sum(freqs * spec_avg) / (np.sum(spec_avg) + 1e-9))
        lo = float(np.sum(spec_avg[(freqs >= 100) & (freqs < 1000)] ** 2))
        hi = float(np.sum(spec_avg[(freqs >= 1000) & (freqs < 6000)] ** 2))
        hi_lo = hi / (lo + 1e-9)
    else:
        cent, hi_lo = 0.0, 0.0
    return {
        "dur_s": round(len(wav) / sr, 3),
        "rms_dB": round(rms_db, 2),
        "F0_Hz": round(f0_med, 1),
        "cent_Hz": round(cent, 0),
        "hi_lo": round(hi_lo, 2),
    }


def main() -> None:
    # 1. Write local staging files
    cfg_path = SEG_DIR / "config.json"
    cfg_path.write_text(json.dumps({"segments": SEGMENTS}, ensure_ascii=False, indent=2), encoding="utf-8")
    (SEG_DIR / "run_v42_route_a.py").write_text(REMOTE_COSY_SCRIPT.strip() + "\n", encoding="utf-8")
    (SEG_DIR / "align_v42_whisper.py").write_text(REMOTE_WHISPER_SCRIPT.strip() + "\n", encoding="utf-8")

    # 2. Create remote dir and upload scripts
    subprocess.run(
        ["ssh", "render-host", 'powershell.exe -NoProfile -Command "New-Item -ItemType Directory -Force -Path E:\\tools\\tts\\CosyVoice\\out_v42_route_a | Out-Null"'],
        check=True,
    )
    sftp_cmds = "\n".join([
        f"put {cfg_path} /E:/tools/tts/CosyVoice/out_v42_route_a/config.json",
        f"put {SEG_DIR / 'run_v42_route_a.py'} /E:/tools/tts/CosyVoice/out_v42_route_a/run_v42_route_a.py",
        f"put {SEG_DIR / 'align_v42_whisper.py'} /E:/tools/tts/CosyVoice/out_v42_route_a/align_v42_whisper.py",
    ])
    subprocess.run(["sftp", "-b", "-", "render-host"], input=sftp_cmds.encode("utf-8"), check=True)

    # 3. Run CosyVoice3 synthesis on render-host
    print(">>> Running CosyVoice3 stable zero-shot synthesis on render-host...", flush=True)
    subprocess.run(
        [
            "ssh", "render-host",
            'powershell.exe -NoProfile -Command "Set-Location E:\\tools\\tts\\CosyVoice; & E:\\tools\\tts\\CosyVoice\\.venv\\Scripts\\python.exe out_v42_route_a\\run_v42_route_a.py"',
        ],
        check=True,
    )

    # 4. Run faster-whisper word-level alignment on render-host
    print(">>> Running faster-whisper-large-v3-turbo word alignment on render-host...", flush=True)
    subprocess.run(
        [
            "ssh", "render-host",
            'powershell.exe -NoProfile -Command "& E:\\tools\\video-ops\\vm\\Scripts\\python.exe E:\\tools\\tts\\CosyVoice\\out_v42_route_a\\align_v42_whisper.py"',
        ],
        check=True,
    )

    # 5. Pull back WAVs and whisper_words.json
    get_cmds = [
        f"get /E:/tools/tts/CosyVoice/out_v42_route_a/whisper_words.json {SEG_DIR / 'whisper_words.json'}",
        f"get /E:/tools/tts/CosyVoice/out_v42_route_a/synth_stats.json {SEG_DIR / 'synth_stats.json'}",
    ]
    for seg in SEGMENTS:
        get_cmds.append(f"get /E:/tools/tts/CosyVoice/out_v42_route_a/{seg['id']}.wav {SEG_DIR / (seg['id'] + '.wav')}")
    subprocess.run(["sftp", "-b", "-", "render-host"], input=("\n".join(get_cmds)).encode("utf-8"), check=True)

    # 6. Acoustic consistency report
    print("\n=== V4.2 Route A Acoustic Consistency Report ===", flush=True)
    report = {}
    f0s, rmss = [], []
    for seg in SEGMENTS:
        wav = read_wav_mono(SEG_DIR / f"{seg['id']}.wav")
        m = measure_acoustics(wav)
        report[seg["id"]] = m
        f0s.append(m["F0_Hz"])
        rmss.append(m["rms_dB"])
        print(f"  {seg['id']:18s} | dur={m['dur_s']:5.2f}s | rms={m['rms_dB']:6.2f} dB | F0={m['F0_Hz']:5.1f} Hz | cent={m['cent_Hz']:5.0f} Hz | hi/lo={m['hi_lo']:.2f}")
    f0_span = max(f0s) - min(f0s)
    rms_span = max(rmss) - min(rmss)
    print(f"  >>> SUMMARY: F0 span = {f0_span:.1f} Hz (V4.1 was 69.5 Hz!), RMS span = {rms_span:.2f} dB (V4.1 was 11.7 dB!)")
    (SEG_DIR / "acoustic_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
