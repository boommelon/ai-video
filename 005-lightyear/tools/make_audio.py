"""005 音频：配乐（ACE-Step）+ numpy 合成音效 → 归一到 -14 LUFS。
用法：python tools/make_audio.py audio/bgm.wav audio/mix_v1.wav
时间点与 src/tl.ts 对齐：参宿四“熄灭”时配乐压低 8 dB，随后重新亮起（重击 + 钟声 + 闪光）；
光子到达月亮/太阳、明朝印章、4000 光年泡泡、全部亮起、两句金句各配一个音效；场景切换配风声，读数跳动配滴答。
v1.1：反转提前到 1.3 秒（压低 0.3–1.3 秒）；48–55 秒铺 A 小调主音+五音低音 pad（FFT 测得 bgm_01 后段 A/G/C/E、低频峰 110 Hz）；去掉 53.7 秒转场风声（结尾不再切场景）。
"""
import subprocess, sys, json
import numpy as np

FF = '/home/runner/bin/ffmpeg'
SR, TOTAL = 48000, 56.0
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


# 配乐：开头 0.3 秒淡入，结尾 2.4 秒淡出（盖住黑屏）；参宿四“熄灭”时（0.3–1.3 秒）压低 8 dB，1.3 秒重亮时恢复
g = np.minimum(env(0, 0.3, 0, 1), env(TOTAL - 2.4, TOTAL, 1, 0))
g *= np.interp(t, [0.25, 0.6, 1.25, 1.35], [1, db(-8), db(-8), 1])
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


def pad(t0, t1, fade=2.0, fs=(73.42, 110.0)):  # 低音 pad：默认 D2+A2，轻微失谐 + 二次谐波，t0 起 fade 秒淡入、t1 后 fade 秒淡出
    s = np.zeros(n)
    for f in fs:
        for d in (-0.4, 0.4):
            s += np.sin(2 * np.pi * (f + d) * t) + 0.3 * np.sin(2 * np.pi * 2 * (f + d) * t + 0.7)
    s *= np.clip(np.minimum((t - t0) / fade, (t1 + fade - t) / fade), 0, 1)
    return s / np.abs(s).max()


def tick():
    tt = np.arange(int(SR * 0.012)) / SR
    return np.sin(2 * np.pi * 3200 * tt) * np.exp(-tt * 500)


put(boom(2.4, 40, 34), 0.0, -14)          # 开场低频
put(shimmer(), 0.05, -24)                  # 星空闪烁
put(thump(), 1.28, -6)                     # 参宿四重新亮起：低频重击
put(ping(), 1.32, -18)                     # 起音
put(shimmer(), 1.35, -16)                  # 闪光
put(ping(1.0), 12.48, -24)                 # 光子到达地球（月光 1.28 秒）
put(ping(1.0), 16.6, -24)                  # 光子到达地球（阳光 8 分 19 秒）
put(thump(), 25.5, -8)                     # “明”印章盖下
put(thump(), 28.6, -14)                    # v1.2：“会不会不在了？”孤星心跳两下
put(thump(), 29.6, -15)
put(shimmer(), 30.8, -22)                  # 4000 光年泡泡出现
put(shimmer(), 38.2, -16)                  # 所有星都还亮着
put(ping(1.0), 38.25, -20)                 # v1.2：“大概率 0 颗”弹出的清脆一声
put(boom(3.0, 30, 38, harm=1.0), 38.2, -12)
put(boom(3.2, 30, 38, harm=1.0), 41.8, -9) # 金句 1
put(thump(), 49.8, -10)                    # 金句 2
sfx += pad(46.0, 53.0, 2.0, (55.0, 82.41)) * db(-22)  # 金句 2 低音铺底：A1+E2；v1.3 提前到仙女座出现就进，让 250 万年接上抒情
put(shimmer(), 49.85, -18)
for at in [4.3, 10.7, 13.8, 17.1, 27.7, 41.6, 46.0, 49.7]:
    put(whoosh(), at - 0.35, -22)          # 镜头推拉转场
for a, b, step in [(4.5, 6.5, 0.08), (7.7, 10.3, 0.1), (11.2, 12.48, 0.08), (14.2, 16.6, 0.1), (24.1, 25.7, 0.08), (46.3, 48.2, 0.1)]:
    for at in np.arange(a, b, step): put(tick(), at, -33 if a > 40 else -30)  # 读数在跳；v1.3 仙女座段 -3 dB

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
