"""接住了 · 16 秒原创室内乐。python score.py 在当前目录写出 score.wav。"""
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
N = 16 * SR
cuts = (1.60, 3.68, 8.60, 12.60)
rng = np.random.default_rng(50216)
mix = np.zeros((N, 2))
pi = np.pi


def ramp(x):
    return np.sin(.5 * pi * np.clip(x, 0, 1)) ** 2


def band(x, lo, hi):
    return signal.sosfilt(signal.butter(2, (lo, hi), fs=SR, btype='band',
                                         output='sos'), x)


# P 弦乐拨奏，C 单簧管，F 长笛，S 弓弦声部，K 钢片琴
def note(part, start, pitch, dur, gain, pan):
    i = round(SR * start)
    t = np.arange(min(round(dur * SR), N - i)) / SR
    f = 440 * 2 ** ((pitch - 69 + rng.normal(0, .023)) / 12)
    hit = part in 'PK'
    breath = rng.normal(size=t.size)
    drift = np.sin(2 * pi * rng.uniform(4.7, 5.6) * t + rng.uniform(0, 6))
    bend = (.007 if hit else -.009) * np.exp(-t / .025)
    if not hit:
        bend += drift * ramp(t / .22) * (.0049 if part == 'S' else .0028)
    phase = (2 * pi * f / SR) * np.cumsum(1 + bend)
    k = np.arange(1, min(29, int(11500 / f)) + 1)
    hz = k * f

    def peak(freq, width):
        return np.exp(-.5 * ((hz - freq) / width)**2)

    if part == 'P':
        a = (np.sin(k * .64) * np.sin(k * 1.12) / k**.93
             * (.7 + .7 * peak(410, 150) + .45 * peak(1240, 400)))
        rates = 3.5 + .0025 * hz
        k = k * np.sqrt(1 + .000055 * (k*k - 1))
        air = .61 * band(breath, 650, 5400) * np.exp(-t / .011)
    elif part == 'K':
        k = np.array([1., 2.003, 3.976, 5.32, 9.44])
        a = np.array([1., .14, .21, .10, .04]) * (f * k < 14500)
        rates = np.array([4., 8., 12., 23., 40.])
        air = .34 * band(breath, 1250, 6800) * np.exp(-t / .008)
    else:
        rates = np.zeros_like(hz)
        if part == 'C':
            a = np.where(k % 2, 1., .21) * (1 + peak(1250, 530)) / k**1.3
            air = .057 * band(breath, 800, 3200)
        elif part == 'F':
            a = (1 + .6 * peak(1600, 510)) / k**2.2
            air = .139 * band(breath, 1500, 6500)
        else:
            a = (.53 + peak(540, 170) + .55 * peak(2450, 600)) / k**1.19
            air = .070 * band(breath, 1150, 5800)
        a *= np.exp(-hz / 4900)

    tone = np.zeros_like(t)
    for h, level, r in zip(k, a / np.linalg.norm(a), rates):
        if abs(level) < .005:
            continue
        partial = np.sin(h * phase + rng.uniform(-pi, pi))
        if hit:
            partial *= np.exp(-r * t)
        tone += level * partial
    attack = {'P': .002, 'K': .0028, 'C': .031, 'F': .036, 'S': .14}[part]
    env = ramp(t / min(attack, dur * .26)) * ramp((dur - t) / min(.115, dur * .32))
    if not hit:
        env *= (.69 + .31 * np.sin(pi * t / dur)) * (1 + .037 * drift)
    x = gain * env * (tone + air)
    angle = pi * (1 + pan) / 4
    mix[i:i + t.size] += x[:, None] * np.array([np.cos(angle), np.sin(angle)])


def line(part, *events):
    for onset, pitch, dur, gain in events:
        note(part, onset, pitch, dur, gain, {'F': -.23, 'C': .17, 'K': .31}[part])


def pluck(start, *pitches, v=1.):
    for j, pitch in enumerate(pitches):
        note('P', start + j * .005, pitch, .69, v * (1. if j == 0 else .72),
             .19 if pitch < 55 else -.37)


def arco(start, dur, *pitches, v=.19):
    for j, pitch in enumerate(pitches):
        for sign in (-1, 1):
            note('S', start + .012*j + .006*sign, pitch + .055*sign, dur,
                 v * .67, .24 - j*.18 + .2*sign)


# 猫的下行三音和狗的逆向跳进。第二次起跳止在导音上。
pluck(0, 40, 59, 66)
line('F', (0, 79, .18, .63), (.147, 78, .14, .45), (.268, 76, .28, .53))
line('C', (.368, 59, .155, .48), (.513, 64, .19, .54), (.68, 67, .165, .64),
     (.907, 57, .145, .45), (1.05, 66, .15, .54), (1.17, 75, .24, .64))
pluck(.515, 47, 55, v=.6)
pluck(.90, 35, 54, 63, v=.79)
pluck(1.183, 47, 69, v=.68)

# 点坠下，摆幅收窄，和声在 3.22 s 悬停于 D 属七，为 3.68 s 切镜留气口。
pluck(1.60, 40, 55, 59, 64, v=1.18)
line('C', (1.61, 64, .25, .59), (1.832, 59, .23, .49), (2.03, 55, .31, .47))
pluck(2.055, 47, 64, v=.42)
line('K', (2.40, 88, .55, .62), (2.558, 83, .45, .53), (2.78, 79, .45, .44),
     (3.02, 83, .40, .38), (3.22, 81, .34, .34))
arco(2.43, .96, 48, 55, 64, v=.14)
pluck(2.78, 52, 59, v=.43)
pluck(3.22, 38, 57, 60, v=.64)
line('C', (3.22, 66, .34, .44))

# 大字的上行琶音紧贴 3.68 s 切镜起势，由木管接力推高至松手前。
pluck(3.68, 43, 50, 59, 67, v=1.22)
arco(3.70, .78, 43, 55, 59, v=.22)
arco(4.36, .66, 42, 57, 62, v=.235)
arco(4.92, .62, 40, 55, 59, 64, v=.255)
arco(5.46, .66, 36, 55, 60, 64, v=.265)
line('C', (3.69, 55, .26, .56), (3.92, 59, .25, .60), (4.14, 62, .32, .62),
     (4.42, 69, .36, .59), (4.74, 66, .30, .52), (5.00, 67, .52, .57),
     (5.48, 72, .56, .58))
line('F', (4.20, 71, .24, .34), (4.42, 69, .28, .39), (4.68, 74, .36, .48),
     (5.02, 76, .28, .50), (5.26, 78, .26, .53), (5.50, 79, .54, .63))
pluck(4.38, 42, 62, v=.66)
pluck(4.96, 40, 59, v=.74)
pluck(5.48, 36, 55, 64, v=.78)

# 失重下行紧跟 6.17 s 松手，6.90 s 准点接住，7.37 s 二次轻弹。
line('F', (6.17, 81, .17, .48), (6.33, 78, .16, .45),
     (6.49, 74, .16, .45), (6.65, 69, .19, .41))
pluck(6.90, 43, 55, 59, 64, v=1.08)
arco(6.92, 1.38, 43, 55, 59, v=.17)
line('C', (6.90, 62, .20, .56), (7.08, 67, .26, .52),
     (7.37, 64, .26, .46), (7.64, 67, .28, .44), (7.92, 62, .42, .40))
pluck(7.37, 50, 71, v=.58)
pluck(7.86, 47, 67, v=.42)

# 顺耳朵滑下，长笛逐级落到单簧管上。贴紧时留一个换气口。
pluck(8.60, 48, 55, 64, v=1.01)
line('K', (8.60, 83, .55, .45), (9.407, 81, .47, .31))
line('F', (8.612, 79, .32, .49), (8.875, 76, .32, .44), (9.167, 74, .27, .41),
     (9.399, 72, .32, .42), (9.66, 69, .22, .36), (9.843, 66, .29, .34))
line('C', (8.84, 52, .44, .29), (9.216, 55, .25, .31), (9.418, 57, .46, .32),
     (9.844, 62, .24, .3), (10.246, 67, .71, .46))
pluck(9.397, 38, 54, 60, v=.65)
arco(10.199, .91, 47, 55, 62, v=.164)
pluck(10.245, 43, 59, v=.54)
line('C', (11.208, 57, .257, .35), (11.412, 60, .26, .381),
     (11.639, 64, .4, .41), (12.05, 66, .346, .34))
pluck(11.20, 45, 55, v=.56)
pluck(11.63, 52, 67, v=.44)
pluck(12.05, 50, 60, v=.5)
line('K', (11.89, 76, .357, .21), (12.05, 81, .46, .43))

# 收小。开头的险情在大调中重述，最后只留一缕弦乐。
pluck(12.60, 43, 59, 62, 67, v=1.04)
line('F', (12.60, 79, .207, .53), (12.767, 78, .172, .39),
     (12.903, 76, .225, .41), (13.104, 74, .365, .38))
line('C', (12.998, 67, .315, .31), (13.287, 66, .34, .34),
     (13.583, 62, .396, .36), (13.963, 59, .88, .34))
pluck(13.276, 38, 57, 60, v=.57)
arco(13.297, .744, 50, 60, 66, v=.129)
arco(13.933, 2.04, 43, 55, 62, 69, v=.185)
pluck(13.992, 43, 62, v=.39)
line('K', (14.038, 79, 1.15, .31))

# 小厅早期反射和弥散声，左右声道独立。
dry = signal.sosfilt(signal.butter(2, 44, fs=SR, btype='high', output='sos'), mix, axis=0)
t = np.arange(round(.86 * SR)) / SR
for ch in (0, 1):
    ir = band(rng.normal(size=t.size), 145, 4950) * np.exp(-8.1*t) * ramp((t-.026)/.055)
    ir *= .189 / np.linalg.norm(ir)
    for dt, g in ((.012,.12), (.023,-.084), (.043,.082), (.069,.041)):
        ir[round(SR * (dt + rng.uniform(-.003,.003)))] += g
    src = dry[:, ch] + .29 * dry[:, 1-ch]
    mix[:, ch] = dry[:, ch] + signal.fftconvolve(src, ir)[:N]

# 在乐句之间连同残响一起收束，起音精确落在 20 ms 格点。
for cut in cuts:
    j = round(cut * SR)
    n = round(.26 * SR)
    mix[j-n:j] *= (.014 + .986 * ramp((np.arange(n, 0, -1)/SR - .148)/.112))[:, None]
    mix[j:j+96] *= (.014 + .986*ramp(np.arange(96)/96))[:, None]
mix *= ramp((16 - np.arange(N)/SR) / 1.05)[:, None]
mix *= .77 / np.max(np.abs(mix))
pcm = np.rint(mix * 32767).astype(np.int16)
wavfile.write('score.wav', SR, pcm)
for cut in cuts:
    j = round(cut * SR)
    a, b = np.split(pcm[j-960:j+960].astype(float), 2)
    print('%.2f s  onset %+.1f dB' % (cut, 10*np.log10((1+np.mean(b*b))/(1+np.mean(a*a)))))
