"""用 numpy 合成 45 秒背景音乐：80 BPM（每小节 3 秒），33 秒处重拍冲击。输出 public/bgm.wav"""
import numpy as np, wave
SR, DUR, BAR = 44100, 45.0, 3.0
t = np.arange(int(SR * DUR)) / SR
L = np.zeros_like(t); R = np.zeros_like(t)
def hz(n): return 440 * 2 ** ((n - 69) / 12)
chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]  # Am F C G
def env(n, a, r):
    e = np.ones(n); a = int(a * SR); r = int(r * SR)
    e[:a] = np.linspace(0, 1, a); e[-r:] *= np.linspace(1, 0, r); return e
def add(sig, start, gl=1.0, gr=1.0):
    i = int(start * SR); j = min(i + len(sig), len(t)); L[i:j] += sig[:j - i] * gl; R[i:j] += sig[:j - i] * gr
def drop_gain(s):  # 段落音量：30-33 秒收住，33 秒后全开，42 秒后淡出
    return 0.55 if 30 <= s < 33 else 1.0
for b in range(15):
    s = b * BAR; ch = chords[b % 4]; n = int(BAR * 1.15 * SR); tt = np.arange(n) / SR
    pad = sum(np.sin(2 * np.pi * hz(m) * tt + k) * 0.5 + np.sin(2 * np.pi * hz(m) * 1.003 * tt) * 0.5 for k, m in enumerate(ch))
    pad += 0.25 * sum(np.sin(2 * np.pi * hz(m + 12) * tt) for m in ch)
    add(pad * env(n, 0.8, 1.0) * 0.05 * drop_gain(s), s, 1.0, 0.9)
    if b >= 3 and not (10 <= b < 11):  # 9 秒起有分解和弦，30-33 秒留白
        notes = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[1] + 24] * 2
        for k, m in enumerate(notes):
            n2 = int(0.9 * SR); tt2 = np.arange(n2) / SR
            pl = (np.sin(2 * np.pi * hz(m) * tt2) + 0.3 * np.sin(4 * np.pi * hz(m) * tt2)) * np.exp(-tt2 * 4.5)
            add(pl * 0.06 * (1.25 if b >= 11 else 1), s + k * 0.375, 0.7 + 0.3 * (k % 2), 1.0 - 0.3 * (k % 2))
        n3 = int(BAR * SR); tt3 = np.arange(n3) / SR  # 低音
        add(np.sin(2 * np.pi * hz(ch[0] - 24) * tt3) * env(n3, 0.05, 0.4) * 0.12, s)
    if b >= 3 and b != 10:  # 鼓：每拍 0.75 秒，1、3 拍底鼓
        for beat in range(4):
            bt = s + beat * 0.75
            if beat in (0, 2) or b >= 11:
                n4 = int(0.35 * SR); tt4 = np.arange(n4) / SR
                f = 50 + 70 * np.exp(-tt4 * 30)
                add(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt4 * 9) * (0.32 if beat in (0, 2) else 0.14), bt)
# 30-33 秒：上升噪声（铺垫重拍）
n5 = int(3 * SR); tt5 = np.arange(n5) / SR
noise = np.random.default_rng(1).normal(0, 1, n5); noise = np.convolve(noise, np.ones(8) / 8, 'same')
add(noise * (tt5 / 3) ** 2.5 * 0.12, 30.0, 0.8, 1.0)
# 33 秒：冲击（低频轰 + 噪声爆）
n6 = int(4 * SR); tt6 = np.arange(n6) / SR
boom = np.sin(2 * np.pi * (38 + 40 * np.exp(-tt6 * 6)) * tt6) * np.exp(-tt6 * 1.3) * 0.55
boom += np.random.default_rng(2).normal(0, 1, n6) * np.exp(-tt6 * 7) * 0.08
add(boom, 33.0)
mix = np.stack([L, R], 1)
for d, g in [(0.23, 0.25), (0.37, 0.18), (0.61, 0.12)]:  # 简易混响
    k = int(d * SR); mix[k:] += mix[:-k][:, ::-1] * g
fade = np.ones(len(t)); fs = int(42 * SR); fade[fs:] = np.linspace(1, 0, len(t) - fs); fade[:int(0.5 * SR)] = np.linspace(0, 1, int(0.5 * SR))
mix *= fade[:, None]; mix /= np.abs(mix).max() * 1.12
with wave.open('public/bgm.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype('<i2').tobytes())
print('ok', len(t) / SR)
