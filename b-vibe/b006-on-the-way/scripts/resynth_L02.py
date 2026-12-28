import os, sys, time
sys.path.insert(0, r"E:\tools\tts\CosyVoice")
sys.path.insert(0, r"E:\tools\tts\CosyVoice\third_party\Matcha-TTS")
import torch, torchaudio
from cosyvoice.cli.cosyvoice import AutoModel

os.chdir(r"E:\tools\tts\CosyVoice")
m = AutoModel(model_dir="pretrained_models/Fun-CosyVoice3-0.5B", fp16=True)
torch.manual_seed(2028)
text = "不用不用陈哥，就两站地铁，不麻烦您。"
instr = "请用年轻中国男生礼貌推辞、客气略快的日常聊天口吻说，自然松弛"
ref_wav = r"E:\tools\b006_render\audio\refs\lin_ref.wav"
parts = [j["tts_speech"] for j in m.inference_instruct2(text, f"You are a helpful assistant. {instr}<|endofprompt|>", ref_wav, stream=False)]
wav = torch.cat(parts, dim=1)
out_wav = r"E:\tools\b006_render\audio\lines\L02_lin.wav"
torchaudio.save(out_wav, wav, m.sample_rate)
print("RESYNTH_L02_DONE", round(wav.shape[1] / m.sample_rate, 3))
