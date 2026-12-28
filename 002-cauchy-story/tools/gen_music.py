"""合成 75 秒配乐（80 BPM，每小节 3 秒）：
0-6 引子；6-30 烛光段（八音盒式稀疏音符）；30-48 加入心跳鼓和低音；48-54 推进；54 重拍；57-75 回落收尾。"""
import numpy as np, wave
SR, DUR, BAR = 44100, 75.0, 3.0
t = np.arange(int(SR * DUR)) / SR
L = np.zeros_like(t); R = np.zeros_like(t)
rng = np.random.default_rng(7)
def hz(n): return 440 * 2 ** ((n - 69) / 12)
chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]  # Am F C G
def env(n, a, r):
    e = np.ones(n); a = max(int(a * SR), 1); r = max(int(r * SR), 1)
    e[:a] = np.linspace(0, 1, a); e[-r:] *= np.linspace(1, 0, r); return e
def add(sig, start, gl=1.0, gr=1.0):
    i = int(start * SR); j = min(i + len(sig), len(t))
    if j > i: L[i:j] += sig[:j - i] * gl; R[i:j] += sig[:j - i] * gr
def pluck(m, amp, start, pan=0.5, dec=4.0):
    n = int(1.2 * SR); tt = np.arange(n) / SR
    s = (np.sin(2 * np.pi * hz(m) * tt) + 0.35 * np.sin(4 * np.pi * hz(m) * tt) + 0.12 * np.sin(6 * np.pi * hz(m) * tt)) * np.exp(-tt * dec)
    add(s * amp, start, 1 - pan * 0.6, 0.4 + pan * 0.6)
def kick(start, amp):
    n = int(0.35 * SR); tt = np.arange(n) / SR; fq = 48 + 70 * np.exp(-tt * 30)
    add(np.sin(2 * np.pi * np.cumsum(fq) / SR) * np.exp(-tt * 9) * amp, start)
for b in range(25):
    s = b * BAR; ch = chords[b % 4]; n = int(BAR * 1.2 * SR); tt = np.arange(n) / SR
    padamp = 0.035 if s < 6 else 0.045 if s < 30 else 0.05 if s < 48 else 0.06 if s < 57 else 0.045
    pad = sum(np.sin(2 * np.pi * hz(m) * tt + k) + np.sin(2 * np.pi * hz(m) * 1.004 * tt) for k, m in enumerate(ch)) * 0.5
    pad += 0.2 * sum(np.sin(2 * np.pi * hz(m + 12) * tt) for m in ch)
    add(pad * env(n, 0.9, 1.0) * padamp, s, 1.0, 0.92)
    if 6 <= s < 30 or 57 <= s < 72:  # 八音盒：四分音符，稀疏
        for k, m in enumerate([ch[0] + 24, ch[2] + 12, ch[1] + 24, ch[2] + 12]):
            if (b + k) % 3 != 2: pluck(m, 0.05, s + k * 0.75, pan=(k % 2), dec=3.0)
    if 30 <= s < 51 or 54 <= s < 57:  # 八分音符分解 + 低音 + 心跳鼓
        for k, m in enumerate([ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[1] + 24] * 2):
            pluck(m, 0.045 if s < 48 else 0.06, s + k * 0.375, pan=(k % 2), dec=5.0)
        n3 = int(BAR * SR); tt3 = np.arange(n3) / SR
        add(np.sin(2 * np.pi * hz(ch[0] - 24) * tt3) * env(n3, 0.05, 0.4) * 0.11, s)
        for beat in range(4):
            if beat in (0, 2) or s >= 48: kick(s + beat * 0.75, 0.3 if beat in (0, 2) else 0.15)
# 51-54：上升噪声铺垫；54：冲击
n5 = int(3 * SR); tt5 = np.arange(n5) / SR
nz = np.convolve(rng.normal(0, 1, n5), np.ones(8) / 8, 'same'); add(nz * (tt5 / 3) ** 2.5 * 0.13, 51.0, 0.8, 1.0)
n6 = int(4.5 * SR); tt6 = np.arange(n6) / SR
add(np.sin(2 * np.pi * (36 + 40 * np.exp(-tt6 * 6)) * tt6) * np.exp(-tt6 * 1.2) * 0.6 + rng.normal(0, 1, n6) * np.exp(-tt6 * 7) * 0.08, 54.0)
# 6 秒、30 秒两个段落起点各一记轻柔低音
for s0 in (6.0, 30.0):
    n7 = int(2.5 * SR); tt7 = np.arange(n7) / SR
    add(np.sin(2 * np.pi * 55 * tt7) * np.exp(-tt7 * 2.2) * 0.25, s0)
mix = np.stack([L, R], 1)
for d, g in [(0.23, 0.25), (0.37, 0.18), (0.61, 0.12), (0.97, 0.07)]:
    k = int(d * SR); mix[k:] += mix[:-k][:, ::-1] * g
fade = np.ones(len(t)); fs = int(71 * SR); fade[fs:] = np.linspace(1, 0, len(t) - fs); fade[:int(0.6 * SR)] = np.linspace(0, 1, int(0.6 * SR))
mix *= fade[:, None]; mix /= np.abs(mix).max() * 1.12
with wave.open('public/bgm.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype('<i2').tobytes())
print('ok', DUR)
