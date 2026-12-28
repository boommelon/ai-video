import json
import os
import sys
import time
import subprocess

sys.path.insert(0, r"E:\tools\tts\CosyVoice")
sys.path.insert(0, r"E:\tools\tts\CosyVoice\third_party\Matcha-TTS")

import torch
import torchaudio
from cosyvoice.cli.cosyvoice import AutoModel

FFMPEG = r"E:\tools\video-ops\venv\Scripts\ffmpeg.exe"
WORK = r"E:\tools\b006_render\audio"
os.makedirs(WORK, exist_ok=True)
OUT_DIR = os.path.join(WORK, "lines")
os.makedirs(OUT_DIR, exist_ok=True)

# Convert ref mp3s to 24kHz mono wav
for name in ["chen_ref", "lin_ref", "nav_L08"]:
    mp3 = os.path.join(WORK, "refs", f"{name}.mp3")
    wav = os.path.join(WORK, "refs", f"{name}.wav")
    if os.path.exists(mp3):
        subprocess.run([FFMPEG, "-y", "-i", mp3, "-ar", "24000", "-ac", "1", wav], check=True)

CHEN_WAV = os.path.join(WORK, "refs", "chen_ref.wav")
LIN_WAV = os.path.join(WORK, "refs", "lin_ref.wav")

LINES = [
    ("L01_chen", CHEN_WAV, "哎小林，回呢？走，捎你一程。", "请用自然松弛、热情客套的成年中国男性下班随口打招呼语气说，语速自然，不要播音腔"),
    ("L02_lin",  LIN_WAV,  "不了不了陈哥，就两站地铁，不麻烦您。", "请用年轻中国男生礼貌推辞、客气略急的日常聊天口吻说，自然松弛"),
    ("L03_chen", CHEN_WAV, "客气啥，这么大雨，走吧走吧！", "请用热情大方、顺口客套催促的成年男性日常口语说，自然随意"),
    ("L04_lin",  LIN_WAV,  "那行，太谢谢陈哥了！", "请用稍微不好意思但礼貌答应感谢的年轻男生日常口吻说"),
    ("L05_chen", CHEN_WAV, "你住哪片啊？", "请用轻松随口一问的成年男性日常口吻说"),
    ("L06_lin",  LIN_WAV,  "往东，锦绣花园。", "请用自然平静的年轻男生日常回答口吻说"),
    ("L07_chen", CHEN_WAV, "导航去锦绣花园。", "请用略显克制、平淡无波、像对车机语音助手发指令的成年男性口吻说"),
    ("L09_chen", CHEN_WAV, "你们组最近，还挺忙吧？", "请用车里冷场尴尬、干巴巴没话找话的成年男性缓慢平淡口吻说"),
    ("L10_lin",  LIN_WAV,  "嗯，还行，正常下班。", "请用拘谨客气、不太熟的年轻男生简短平淡口吻说"),
    ("L11_chen", CHEN_WAV, "嗯，早点回挺好。", "请用话题聊死、略微敷衍收尾的成年男性低沉平淡口吻说"),
    ("L12_lin",  LIN_WAV,  "陈哥，要不前面地铁口放我就行，不耽误您回家。", "请用小心翼翼试探、客气体贴的年轻男生日常口吻说"),
    ("L13_chen", CHEN_WAV, "那哪行，下着雨呢，都开这儿了，直接送楼下。", "请用死要面子、嘴上热心硬撑客套的成年男性略快日常口吻说"),
    ("L14_lin",  LIN_WAV,  "行，太谢谢陈哥了。", "请用无奈礼貌妥协的年轻男生轻声平淡口吻说"),
    ("L15_lin",  LIN_WAV,  "今天真太麻烦陈哥了，改天请你吃饭！", "请用终于到地方如释重负、热情客气告别的年轻男生自然口吻说"),
    ("L16_chen", CHEN_WAV, "客气啥，必须的，快进去吧雨大！", "请用如释重负、格外热情爽朗挥手告别的成年男性自然口吻说"),
]

os.chdir(r"E:\tools\tts\CosyVoice")
t0 = time.time()
model = AutoModel(model_dir="pretrained_models/Fun-CosyVoice3-0.5B", fp16=True)
print(f"MODEL_LOADED in {time.time() - t0:.1f}s", flush=True)

meta = []
for lid, ref_wav, text, instr in LINES:
    ts = time.time()
    torch.manual_seed(2026)
    parts = []
    gen = model.inference_instruct2(text, f"You are a helpful assistant. {instr}<|endofprompt|>", ref_wav, stream=False)
    for j in gen:
        parts.append(j["tts_speech"])
    wav = torch.cat(parts, dim=1)
    out_wav = os.path.join(OUT_DIR, f"{lid}.wav")
    torchaudio.save(out_wav, wav, model.sample_rate)
    dur = wav.shape[1] / model.sample_rate
    meta.append({"id": lid, "text": text, "dur_s": round(dur, 3), "sr": model.sample_rate, "gen_s": round(time.time() - ts, 2)})
    print(f"OK {lid}: {dur:.2f}s ({time.time() - ts:.1f}s)", flush=True)

# Also copy nav_L08.wav into lines/
nav_src = os.path.join(WORK, "refs", "nav_L08.wav")
nav_dst = os.path.join(OUT_DIR, "L08_nav.wav")
wav_nav, sr_nav = torchaudio.load(nav_src)
torchaudio.save(nav_dst, wav_nav, sr_nav)
meta.append({"id": "L08_nav", "text": "开始导航，前方拥堵2.4公里，预计用时28分钟。", "dur_s": round(wav_nav.shape[1]/sr_nav, 3), "sr": sr_nav, "gen_s": 0.0})

# Build one concatenated preview mp3 with 0.6s silence between lines for easy listening audit
concat_parts = []
sr_target = model.sample_rate
for item in sorted(meta, key=lambda x: x["id"]):
    w, sr = torchaudio.load(os.path.join(OUT_DIR, f"{item['id']}.wav"))
    if sr != sr_target:
        w = torchaudio.functional.resample(w, sr, sr_target)
    if w.shape[0] > 1:
        w = w.mean(dim=0, keepdim=True)
    # peak normalize each line gently to -3dB for audition
    pk = w.abs().max().item()
    if pk > 1e-4:
        w = w * (0.7 / pk)
    concat_parts.append(w)
    concat_parts.append(torch.zeros((1, int(sr_target * 0.55))))

all_wav = torch.cat(concat_parts, dim=1)
aud_wav = os.path.join(WORK, "all_lines_audition.wav")
aud_mp3 = os.path.join(WORK, "all_lines_audition.mp3")
torchaudio.save(aud_wav, all_wav, sr_target)
subprocess.run([FFMPEG, "-y", "-i", aud_wav, "-b:a", "128k", aud_mp3], check=True)

with open(os.path.join(WORK, "lines_meta.json"), "w", encoding="utf-8") as f:
    json.dump(sorted(meta, key=lambda x: x["id"]), f, ensure_ascii=False, indent=2)

print("ALL_VOICES_DONE", flush=True)
