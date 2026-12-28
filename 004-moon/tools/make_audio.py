"""004 音频：配乐 bgm_02 + numpy 合成音效 → 归一到 -14 LUFS。
用法：python tools/make_audio.py audio/bgm_02.wav audio/mix_v3.wav
时间点与 src/tl.ts 对齐（HOOK=3.2，v1 内容整体后移 3.2 秒）。
v3：开头金环 0.75 秒“炸”出（shimmer 加到 -16 dB + 清脆起音）；日食段缩到 4.5 秒；总长 54 秒，最后约 1.4 秒黑屏只留配乐余音。
v3.1：起音 ping 降八度（1175 Hz）、衰减拉长、-18 dB，0.6 秒补低频重击；38.2–46 秒铺 D 小调主音+五音低音 pad（FFT 测得 bgm_02 为 D 小调，
      42–47 秒低音在 F/D）；43.0 秒日全食 boom 改成 -5 dB、约 40 Hz 的 sub-drop。
v3.2：sub-drop 叠二、三次谐波（约 80/120 Hz），手机外放也听得到。
"""
import subprocess, sys, json
import numpy as np

FF = '/home/runner/bin/ffmpeg'
SR, TOTAL = 48000, 54.0
D = 3.2
bgm_path, out = sys.argv[1:3]
n = int(SR * TOTAL)
t = np.arange(n) / SR
rng = np.random.default_rng(4)

bgm = np.frombuffer(subprocess.run([FF, '-loglevel', 'error', '-i', bgm_path, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'],
                                   capture_output=True, check=True).stdout, np.float32).reshape(-1, 2)[:n].astype(float)
bgm = np.pad(bgm, ((0, n - len(bgm)), (0, 0)))
db = lambda x: 10 ** (x / 20)


def env(t0, t1, a, b):  # 线性包络
    return np.interp(t, [t0, t1], [a, b])


# 配乐：开头 0.3 秒淡入，结尾 2.4 秒淡出（盖住黑屏）；日全食那一刻（43.0 秒）压低 18 dB 0.6 秒
g = np.minimum(env(0, 0.3, 0, 1), env(TOTAL - 2.4, TOTAL, 1, 0))
tot = 38.8 + D + 1.0
g *= np.interp(t, [tot - 0.15, tot, tot + 0.6, tot + 1.1], [1, db(-18), db(-18), 1])
mus = bgm * g[:, None]

sfx = np.zeros(n)


def put(sig, at, gain_db):
    i = int(at * SR); j = min(n, i + len(sig))
    sfx[i:j] += sig[:j - i] * db(gain_db)


def boom(dur=2.8, f0=52, f1=30, harm=0.0):  # f0+f1 起、衰减到 f1 的下滑正弦；harm>0 叠二、三次谐波（手机外放放不出 40 Hz）
    tt = np.arange(int(SR * dur)) / SR
    f = f0 * np.exp(-tt * 0.6) + f1
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = (np.sin(ph) + harm * (0.7 * np.sin(2 * ph) + 0.45 * np.sin(3 * ph)) * np.exp(-tt * 0.6)) * np.exp(-tt * 1.6)
    s += 0.25 * rng.standard_normal(len(tt)) * np.exp(-tt * 18)  # 起音的一点噪声
    return s / np.abs(s).max()


def shimmer(dur=2.2):
    tt = np.arange(int(SR * dur)) / SR
    s = sum(np.sin(2 * np.pi * f * tt + k) for k, f in enumerate([1760, 2637, 3520, 4186]))
    return s / 4 * np.minimum(tt / 0.05, 1) * np.exp(-tt * 2.2)


def whoosh(dur=0.7):
    m = int(SR * dur); x = rng.standard_normal(m)
    X = np.fft.rfft(x); fr = np.fft.rfftfreq(m, 1 / SR)
    X *= np.exp(-((np.log(fr + 1) - np.log(900)) ** 2) / 1.2)  # 以 900 Hz 为中心的柔和带通
    s = np.fft.irfft(X, m); w = np.sin(np.pi * np.arange(m) / m) ** 2
    s = s * w; return s / np.abs(s).max()


def ping(dur=1.4):  # 起音：钟声（v3.1 降到 1175 Hz、衰减拉长，不再像提示音）+ 一点点击噪声
    tt = np.arange(int(SR * dur)) / SR
    s = np.sin(2 * np.pi * 1175 * tt) + 0.4 * np.sin(2 * np.pi * 2350 * tt + 1) + 0.25 * np.sin(2 * np.pi * 3525 * tt + 2)
    s = s * np.exp(-tt * 3) + 0.4 * rng.standard_normal(len(tt)) * np.exp(-tt * 300)
    return s / np.abs(s).max()


def thump(dur=0.5):  # 低频重击：60→40 Hz 快速衰减
    tt = np.arange(int(SR * dur)) / SR
    f = 20 * np.exp(-tt * 8) + 40
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(tt / 0.004, 1) * np.exp(-tt * 9)


def pad(t0, t1, fade=2.0):  # 低音 pad：D2+A2，轻微失谐 + 二次谐波，t0 起 fade 秒淡入、t1 后 fade 秒淡出
    s = np.zeros(n)
    for f in [73.42, 110.0]:
        for d in (-0.4, 0.4):
            s += np.sin(2 * np.pi * (f + d) * t) + 0.3 * np.sin(2 * np.pi * 2 * (f + d) * t + 0.7)
    s *= np.clip(np.minimum((t - t0) / fade, (t1 + fade - t) / fade), 0, 1)
    return s / np.abs(s).max()


def tick():
    tt = np.arange(int(SR * 0.012)) / SR
    return np.sin(2 * np.pi * 3200 * tt) * np.exp(-tt * 500)


put(boom(), 0.0, -9)                      # 开场：日全食
put(thump(), 0.6, -6)                     # 金环炸出前的低频重击
put(ping(), 0.72, -18)                    # 金环炸出的起音
put(shimmer(), 0.75, -16)                 # 金环露出
put(boom(3.2, 30, 38, harm=1.0), tot, -5) # 正片里的日全食瞬间：sub-drop（约 68→40 Hz）+ 80/120 Hz 谐波
sfx += pad(38.2, 46.0) * db(-24)          # 高潮低音 pad
put(shimmer(), 38.8 + D + 2.9, -20)       # 正片里只剩金环
for at in [D, 10.2 + D, 17.0 + D, 28.0 + D, 34.6 + D, 38.8 + D, 43.3 + D, 47.3 + D]:
    put(whoosh(), at - 0.35, -22)         # 镜头推拉转场
for a, b, step in [(3.9 + D, 5.6 + D, 0.12), (7.2 + D, 8.6 + D, 0.1), (11.0 + D, 16.5 + D, 0.2), (31.4 + D, 34.2 + D, 0.15)]:
    for at in np.arange(a, b, step): put(tick(), at, -30)  # 读数在跳

mix = mus + sfx[:, None]
tmp = out + '.tmp.wav'
pcm = (np.clip(mix, -1, 1) * 32767).astype('<i2').tobytes()
subprocess.run([FF, '-y', '-loglevel', 'error', '-f', 's16le', '-ar', str(SR), '-ac', '2', '-i', '-', tmp], input=pcm, check=True)
# 两遍 loudnorm 到 -14 LUFS
r = subprocess.run([FF, '-hide_banner', '-i', tmp, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
m = json.loads(r[r.rindex('{'):r.rindex('}') + 1])
af = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
      f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,alimiter=limit=0.89:level=false")
subprocess.run([FF, '-y', '-loglevel', 'error', '-i', tmp, '-af', af, '-ar', str(SR), out], check=True)
print('ok', out)
