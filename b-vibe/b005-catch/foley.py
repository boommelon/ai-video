"""《接住了》动作声。各声源以接触帧为零点，响度与位置交给混音。"""
import numpy as np
from scipy.signal import butter, sosfilt


def sounds(sr=48000) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(50128)
    bank = {}

    def clock(d):
        return np.arange(round(sr * d)) / sr

    def grain(t, lo, hi):
        # 提前激励滤波器，截取稳态纹理。保留真实的摩擦起音。
        filt = butter(2, [lo, min(hi, .47 * sr)], fs=sr, btype='band', output='sos')
        a = sosfilt(filt, rng.standard_normal(len(t) + sr // 24))[-len(t):]
        return a / np.std(a)

    def breathe(t, interval):
        u = np.arange(0, t[-1] + 2 * interval, interval)
        return np.interp(t, u, rng.uniform(.42, 1.31, len(u)))

    def add(x, start, y, level):
        i = round(sr * start)
        n = min(len(x) - i, len(y))
        x[i:i+n] += level * y[:n]

    def save(kind, x):
        # 约 0.2 ms 软化前沿，最后 22 ms 回到零。
        n = round(.022 * sr)
        x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n))**2
        x[:10] *= np.linspace(.13, 1, 10)
        bank[kind] = x / np.max(np.abs(x))

    def hit(d, modes, noise_band, decay, roughness, give=0.):
        t = clock(d)
        x = roughness * grain(t, *noise_band) * np.exp(-t / decay)
        # 被压缩的软物体在接触后先卸力，金属件保持固有频率。
        travel = t - give * .014 * np.expm1(-t / .014)
        for frequency, weight, tau in modes:
            x += weight * np.exp(-t / tau) * np.sin(
                2 * np.pi * frequency * travel + rng.uniform(.02, .37))
        return x

    def brush(d, low, high, speed, depth):
        t = clock(d)
        slow = breathe(t, .046 / speed)
        fine = breathe(t, .0035 / speed)
        weave = grain(t, low, high) * (.36 + .64 * fine)
        nap = grain(t, 1.35 * high, 2.7 * high) * fine**2
        return (weave + depth * nap) * slow

    def rush(d, first, last, crest, hair):
        # 宽频气流跨频带渐移，越过两层绒毛时高频细丝先后擦过。
        t = clock(d)
        u = t / d
        center = first * (last / first)**(u * u * (3 - 2*u))
        x = np.zeros_like(t)
        for f in np.geomspace(112, 3000, 8):
            x += grain(t, .69*f, 1.35*f) * np.exp(-1.7 * np.log2(center/f)**2)
        env = np.interp(u, [0, .1, crest, .91, 1], [.16, .32, 1., .28, 0])
        return env * (x * (.71 + .29*breathe(t, .061)) +
                      hair * brush(d, 1560, 2930, .8, .18))

    # 三枚爪尖在石沿上逐个失去抓力。
    t = clock(.318)
    x = .26 * brush(.318, 1460, 3220, 1.35, .39) * (1 - t/.318)
    for at, pitch, level in [(0, 895, 1.), (.037, 1117, .75), (.106, 795, .55)]:
        y = hit(.152, [(pitch, .62, .013), (pitch * 2.47, .29, .009)],
                (1280, 6050), .022, .49)
        add(x, at, y, level)
    save('scratch', x)

    # 蹬地、前后爪接地和尾尖叩地共用同一块地板的短共鸣。
    floor = [(157, .68, .047), (281, .43, .028), (426, .20, .021)]
    x = rush(.41, 410, 1620, .39, .19)
    add(x, 0, hit(.13, floor, (560, 3280), .016, .63, .24), 1.54)
    save('spring', x)

    x = hit(.32, floor + [(91, .65, .057)], (235, 1810), .025, .63, .41)
    add(x, .031, hit(.20, floor, (520, 2290), .024, .62, .27), .61)
    add(x, .053, brush(.20, 620, 1540, .7, .29) * np.exp(-clock(.20)/.063), .27)
    save('thump', x)
    x = hit(.169, [(281, .54, .019), (426, .41, .015), (747, .23, .009)],
            (441, 2850), .012, .49, .14)
    add(x, .008, hit(.121, [(157, .32, .024)], (760, 3900), .009, .36), .78)
    save('pat', x)

    # 同一枚红点，脱扣时有余音，绳子绷住时轻碰，压回槽后被爪垫闷住。
    tag = [(1193, .38, .103), (1817, .31, .075), (3012, .23, .047),
           (3097, .16, .034), (5086, .104, .021)]
    latch = [(593, .63, .015), (932, .42, .011), (2261, .27, .006)]
    x = hit(.44, latch, (690, 5100), .009, .53)
    add(x, .016, hit(.42, tag, (1680, 6900), .007, .43), 1.02)
    save('metal', x)
    save('tink', hit(.367, tag, (1900, 5690), .005, .45))
    x = hit(.226, tag, (1680, 6530), .006, .62) * np.exp(-clock(.226) / .026)
    add(x, .013, hit(.183, latch, (815, 4800), .008, .53), 1.36)
    add(x, .024, hit(.142, [(347, .39, .022)], (210, 1835), .016, .26), .96)
    save('snap', x)

    # 身体撑开时先听到毛发分开，然后是大团空气移动。
    x = rush(1.82, 1060, 156, .65, .17)
    add(x, 0, hit(.198, floor, (240, 1350), .034, .54, .28), .87)
    add(x, .37, rush(1.36, 410, 1400, .47, .14), .34)
    save('bloom', x)
    x = rush(1.108, 192, 1360, .54, .23)
    add(x, 0, hit(.21, [(208, .75, .035)], (275, 1530), .024, .37, .16), 1.)
    save('shrink', x)
    x = rush(.487, 1950, 484, .77, .12)
    add(x, 0, hit(.12, [(897, .39, .012)], (1350, 4620), .012, .53), 1.42)
    save('fall', x)

    # 软着陆和较浅的第二次回弹，各有独立的绒毛摩擦。
    for name, d, f, pressure in [('poof', .348, 117, .69), ('poof2', .274, 168, .44)]:
        x = hit(d, [(f, .94, .047), (f*1.86, .59, .031), (f*3.27, .39, .019)],
                (134, 1040), .038, .66, pressure)
        add(x, .006, rush(d-.01, 560, 1480, .24, .37), .64)
        save(name, x)
    t = clock(1.318)
    x = brush(1.318, 516, 1650, .89, .39)
    x *= np.interp(t, [0, .12, .31, .53, .88, 1.18, 1.318],
                   [.49, .86, .37, 1., .55, .84, 0])
    add(x, 0, hit(.16, [(341, .51, .022)], (695, 2890), .018, .49), 1.36)
    add(x, .26, rush(.84, 2100, 673, .53, .14), .55)
    save('rustle', x)
    return bank
