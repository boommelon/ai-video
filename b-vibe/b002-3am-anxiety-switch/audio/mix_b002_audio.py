#!/usr/bin/env python3
"""
b002 声画共时钟混音器 (128 BPM · 22.50s · -14.0 LUFS)
- 主乐：render-host ACE-Step 1.5 生成的 128 BPM 俏皮轻电音 (.flac)
- 物理拟音：video-ops/bakeoff/sfx/ 真实采样 (开关咔哒 / 弹回 / 拍扁 / 啵啵分裂 / 盖被)
- 情绪结构：
  * 0.00 - 15.94s: 满活力 128 BPM 俏皮轻电音 + 精准踩拍 SFX
  * 15.94 - 16.55s: 0.45s 戏剧性抽空静音 + 柔和布料拉被子声
  * 16.55 - 22.50s: 低通暖化 (1600Hz cozy warm pillow filter) + 轻柔淡出
"""
import argparse
import subprocess
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, filtfilt

SR = 48000
BPM = 128.0
BEAT = 60.0 / BPM  # 0.46875s
DURATION = 48 * BEAT  # 22.50s
N = int(round(DURATION * SR))

FFMPEG = "/home/runner/bin/ffmpeg"
SFX_DIR = Path("/home/runner/assistant-home/work/video-ops/bakeoff/sfx")
ROOT = Path(__file__).resolve().parent


def load_audio(path: Path) -> np.ndarray:
    """用 ffmpeg 解码任意音频为 48kHz stereo float32"""
    cmd = [
        FFMPEG, "-v", "error", "-i", str(path),
        "-f", "f32le", "-acodec", "pcm_f32le", "-ar", str(SR), "-ac", "2", "-"
    ]
    raw = subprocess.check_output(cmd)
    arr = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()
    return arr


def add_sfx(buf: np.ndarray, sfx: np.ndarray, t_sec: float, gain: float = 0.85, pan: float = 0.0):
    i0 = int(round(t_sec * SR))
    if i0 < 0 or i0 >= len(buf):
        return
    i1 = min(len(buf), i0 + len(sfx))
    seg = sfx[: i1 - i0]
    g_l = gain * (1.0 - max(0.0, pan) * 0.5)
    g_r = gain * (1.0 - max(0.0, -pan) * 0.5)
    buf[i0:i1, 0] += seg[:, 0] * g_l
    buf[i0:i1, 1] += seg[:, 1] * g_r


def synth_blanket_whoosh(dur: float = 0.65) -> np.ndarray:
    """柔和温暖的棉被拂过空气声（粉红带通噪声包络）"""
    n = int(dur * SR)
    rng = np.random.default_rng(77)
    noise = rng.standard_normal((n, 2)).astype(np.float32)
    b, a = butter(2, [220 / (SR / 2), 1400 / (SR / 2)], btype="band")
    out = filtfilt(b, a, noise, axis=0)
    t = np.linspace(0, 1, n)[:, None]
    env = np.sin(t * np.pi) ** 1.5
    return (out * env * 0.45).astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bgm", type=Path, required=True)
    ap.add_argument("--out-wav", type=Path, default=ROOT / "b002_mix.wav")
    ap.add_argument("--out-mp3", type=Path, default=ROOT / "b002_sample.mp3")
    args = ap.parse_args()

    bgm_raw = load_audio(args.bgm)
    if len(bgm_raw) < N:
        bgm = np.zeros((N, 2), dtype=np.float32)
        bgm[: len(bgm_raw)] = bgm_raw
    else:
        bgm = bgm_raw[:N].copy()

    # 制作 Act 6 温暖棉被低通版本（营造“拉上被子世界变柔和”的听觉反差）
    b_lp, a_lp = butter(3, 1500 / (SR / 2), btype="low")
    bgm_warm = filtfilt(b_lp, a_lp, bgm, axis=0).astype(np.float32) * 0.72

    # 构造时间包络：0..34拍(15.94s) 满能量 -> 34..35.4拍 抽空静音 -> 35.4..48拍 暖被柔和律动 + 结尾淡出
    t_arr = np.arange(N) / SR
    mix = np.zeros((N, 2), dtype=np.float32)

    t_drop_start = 34.0 * BEAT   # 15.9375s
    t_drop_end = 35.4 * BEAT     # 16.59375s
    t_warm_in = 36.0 * BEAT      # 16.875s

    for i in range(N):
        t = t_arr[i]
        if t < t_drop_start:
            mix[i] = bgm[i] * 0.88
        elif t < t_drop_end:
            # 快速淡出到极致抽空（只留 2% 空气感）
            u = min(1.0, (t - t_drop_start) / 0.08)
            mix[i] = bgm[i] * (0.88 * (1.0 - u) + 0.02 * u)
        elif t < t_warm_in:
            u = (t - t_drop_end) / (t_warm_in - t_drop_end)
            mix[i] = bgm_warm[i] * u
        else:
            # 温暖模式 + 最后 1.2 秒温柔淡出
            fade = 1.0 if t < DURATION - 1.2 else max(0.0, (DURATION - t) / 1.2)
            mix[i] = bgm_warm[i] * fade

    # 叠加真实物理采样库音效（全部精准锚定在画面的关键节拍上！）
    sfx_switch = load_audio(SFX_DIR / "interface-sounds/Audio/switch_001.ogg")
    sfx_toggle = load_audio(SFX_DIR / "interface-sounds/Audio/toggle_003.ogg")
    sfx_pop = load_audio(SFX_DIR / "interface-sounds/Audio/drop_004.ogg")
    sfx_slap = load_audio(SFX_DIR / "interface-sounds/Audio/maximize_001.ogg")
    sfx_split = load_audio(SFX_DIR / "interface-sounds/Audio/select_005.ogg")
    sfx_chime = load_audio(SFX_DIR / "interface-sounds/Audio/glass_003.ogg")
    sfx_whoosh = synth_blanket_whoosh(0.65)

    # Act 1: 两次戳开关 & 弹回啪！
    add_sfx(mix, sfx_switch, 1.0 * BEAT, 0.95)
    add_sfx(mix, sfx_toggle, 1.5 * BEAT, 1.05, pan=-0.2)
    add_sfx(mix, sfx_switch, 4.9 * BEAT, 0.95)
    add_sfx(mix, sfx_toggle, 5.5 * BEAT, 1.15, pan=-0.2)

    # Act 2: 小怪兽啵地冒头 + 拍 12 一巴掌拍扁！
    add_sfx(mix, sfx_pop, 8.2 * BEAT, 1.10)
    add_sfx(mix, sfx_slap, 12.0 * BEAT, 1.25)

    # Act 3: 拍 16 / 18 / 20 连环分裂 2 -> 4 -> 8
    add_sfx(mix, sfx_pop, 16.0 * BEAT, 1.05, pan=-0.25)
    add_sfx(mix, sfx_split, 16.12 * BEAT, 0.95, pan=0.25)
    add_sfx(mix, sfx_pop, 18.0 * BEAT, 1.10, pan=-0.25)
    add_sfx(mix, sfx_split, 18.12 * BEAT, 1.00, pan=0.25)
    add_sfx(mix, sfx_pop, 20.0 * BEAT, 1.15)
    add_sfx(mix, sfx_split, 20.12 * BEAT, 1.05)

    # Act 5: 抽空拉起暖棉被
    add_sfx(mix, sfx_whoosh, 34.15 * BEAT, 1.15)

    # Act 6: 小夜灯亮起柔和风铃
    add_sfx(mix, sfx_chime, 36.2 * BEAT, 0.65)

    # 软限幅防削波 + 先写临时 wav 再用 ffmpeg loudnorm 锁定 -14.0 LUFS / -1.5 dBTP
    mix = np.tanh(mix * 1.1) * 0.92
    tmp_wav = ROOT / "_tmp_raw.wav"
    wavfile.write(tmp_wav, SR, (np.clip(mix, -1.0, 1.0) * 32767).astype(np.int16))

    subprocess.run([
        FFMPEG, "-y", "-v", "warning", "-i", str(tmp_wav),
        "-af", "loudnorm=I=-14.0:TP=-1.5:LRA=9",
        "-ar", str(SR), "-ac", "2", str(args.out_wav)
    ], check=True)
    subprocess.run([
        FFMPEG, "-y", "-v", "warning", "-i", str(args.out_wav),
        "-c:a", "libmp3lame", "-b:a", "128k", str(args.out_mp3)
    ], check=True)
    tmp_wav.unlink(missing_ok=True)
    print("MIXED OK:", args.out_wav, args.out_mp3)


if __name__ == "__main__":
    main()
