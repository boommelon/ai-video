"""006 音频：开源配乐（CC-BY）+ numpy 合成音效 → 归一到 -14 LUFS。
用法：python tools/make_audio.py audio/cc/Clean_Soul.mp3 audio/mix_v1.1.wav [pad 根音 Hz=65.41] [bgm 起点秒=155]
"""
import subprocess, sys, json
import numpy as np

FF = '/home/runner/bin/ffmpeg'
SR, TOTAL = 48000, 53.6
bgm_path, out = sys.argv[1:3]
ROOT = float(sys.argv[3]) if len(sys.argv) > 3 else 65.41
SS = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
n = int(SR * TOTAL)
t = np.arange(n) / SR
rng = np.random.default_rng(4)

bgm = np.frombuffer(subprocess.run([FF, '-loglevel', 'error', '-ss', str(SS), '-t', str(TOTAL), '-i', bgm_path, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'],
                                   capture_output=True, check=True).stdout, np.float32).reshape(-1, 2)[:n].astype(float)
bgm = np.pad(bgm, ((0, n - len(bgm)), (0, 0)))
db = lambda x: 10 ** (x / 20)


def env(t0, t1, a, b):  # 线性包络
    return np.interp(t, [t0, t1], [a, b])


# 配乐：开头 0.3 秒淡入，结尾 2.2 秒淡出；25.9 秒压低 7 dB 留悬念，29.4 秒回来；38.6 秒起抬高 2.5 dB 推高潮
g = np.minimum(env(0, 0.3, 0, 1), env(TOTAL - 2.2, TOTAL, 1, 0))
g *= np.interp(t, [25.7, 26.1, 29.0, 29.8], [1, db(-7), db(-7), 1])
g *= np.interp(t, [38.2, 38.8, 51.5, 53.6], [1, db(2.5), db(2.5), 1])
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


def flick(dur=0.05):  # 纸牌拨动：很短的高频噪声
    m = int(SR * dur); x = rng.standard_normal(m)
    x = np.diff(np.concatenate([[0], x]))  # 一阶差分＝简单高通
    return x * np.exp(-np.arange(m) / SR * 90) / 3


def drop(dur=0.5):  # 墨水滴落：900→350 Hz 快速下滑
    tt = np.arange(int(SR * dur)) / SR
    f = 550 * np.exp(-tt * 25) + 350
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(tt / 0.003, 1) * np.exp(-tt * 9)


put(boom(2.4, 40, 34), 0.0, -14)                    # 开场低频
for at in np.arange(0.15, 3.9, 0.12): put(tick(), at, -30)   # “第 N 天”在跳
put(thump(), 1.4, -8)                               # “宇宙的规矩”
for i in range(52): put(flick(), 4.4 + i * 0.033, -26)        # 发牌
put(ping(), 6.25, -20)                              # 排整齐：1 种
put(boom(2.0, 60, 40, harm=1.0), 7.45, -10)         # 牌炸开
put(whoosh(0.9), 7.3, -16)
for at in np.arange(7.6, 9.6, 0.06): put(tick(), at, -32)    # 52! 的数字一位位出现
for at in np.arange(10.9, 13.4, 0.045): put(flick(0.03), at, -34)  # 一直在洗
put(thump(), 13.6, -10)                             # 乱牌定格
put(ping(1.0), 14.3, -20)
put(whoosh(0.6), 16.1, -18)                         # 隔板抽走
put(thump(), 19.1, -10)                             # 1877
put(shimmer(), 19.7, -20)                           # 公式浮现
put(boom(3.0, 30, 36), 22.5, -16)                   # 墓碑
put(thump(), 26.0, -9)                              # “那你，凭什么没有散架？”
# 体内心跳：和画面 beat=sin(7.5*(t+4.4))^8 的峰同相位
k0, k1 = int(30.4 * 7.5 / (2 * np.pi)), int(41.0 * 7.5 / (2 * np.pi))
for k in range(k0, k1 + 1):
    at = (np.pi / 2 + 2 * np.pi * k) / 7.5 - 4.4
    if 26.2 < at < 36.4: put(thump(), at - 0.03, -19)
put(ping(), 33.05, -18)                             # 灯泡亮起
put(shimmer(), 33.1, -20)
put(boom(3.2, 30, 38, harm=1.0), 38.6, -8)          # 金句 1
put(ping(1.6), 38.65, -15)                          # 清脆泛音：第一张牌飞回
put(shimmer(2.6), 38.9, -18)                        # 暖光扫过、牌归位
for at in (44.3, 45.4): put(ping(0.8), at, -24)     # “上次联系”跳变
put(thump(), 47.0, -10)                             # 金句 2
put(whoosh(1.2), 47.5, -18)                         # 消息飞过去
put(ping(), 48.8, -15)                              # 已发送
put(thump(0.6), 48.82, -11)                         # 细腻低频共鸣
put(shimmer(), 48.85, -17)
sfx += pad(45.4, 51.0, 2.0, (ROOT, ROOT * 1.5)) * db(-22)  # 金句 2 低音铺底：主音+五音
for at in [4.3, 10.6, 15.7, 19.1, 22.5, 25.9, 36.6, 43.0, 46.9]:
    put(whoosh(), at - 0.35, -22)                   # 镜头推拉转场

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
