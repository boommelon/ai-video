from pathlib import Path
import json
from scipy import signal
import numpy as np
from scipy.io import wavfile
from cuts import plan
from foley import Foley, N, R, time, read, unique, bp, norm


def build(cut):
    H, E = cut.seconds("contact"), cut.seconds("resolve")
    mix = Foley(cut)
    Y, fx = mix.track, mix.fx
    add, air, stone = mix.add, mix.air, mix.stone
    rng = mix.rng
    M = read(unique("jrock_candidates/02*.mp3"), 2)
    D = 25.044
    for t in [0.15, 0.89]:
        add(t, fx["Plank"], 0.21)
        stone(t, 0.3, 0.08)
        add(t, fx["Punch"], 0.28)
    air(0.15, 1.85, 0.14, 150, 1800)
    air(1.44, 0.62, 0.10, 1500, 5100, -0.4)
    add(cut.seconds("approach"), fx["Metal"], 0.15)
    add(cut.seconds("approach"), fx["Punch"], 0.27)
    air(2.13, 0.8, 0.13, 250, 2350, 0.35)
    air(3.37, 0.64, 0.34, 90, 1250)
    air(3.58, 0.42, 0.21, 1300, 5700)
    add(H, fx["Metal"], 0.61)
    add(H, fx["Bell"], 0.13)
    add(H + 0.015, fx["Plank"], 0.40)
    add(H + 0.015, fx["Punch"], 0.53)
    x = time(0.3)
    add(
        H + 0.03,
        np.sin(2 * np.pi * (67 * x - 38 * x * x)) * np.exp(-10 * x) * np.minimum(1, x * 600),
        0.70,
    )
    stone(H + 0.15, 0.57, 0.16)
    air(H + 0.15, 1.01, 0.24, 50, 680)
    air(4.31, 1.49, 0.14, 740, 4600, 0.4)
    stone(5.87, 0.84, 0.13)
    add(5.91, fx["Plank"], 0.27)
    air(6.46, 0.46, 0.29, 110, 1850, -0.3)
    Y[N(E) - 96 : N(E)] *= np.linspace(1, 0, 96)[:, None]
    Y[N(E) :] = 0
    B = M[N(D) - N(H) : N(D) - N(H) + N(E)].astype(float)
    B[:144] *= np.linspace(0, 1, 144)[:, None]
    B[N(H) - 5760 : N(H)] *= 10 ** (-3 * np.linspace(0, 1, 5760)[:, None] / 20)
    B[-72:] *= np.linspace(1, 0, 72)[:, None]
    for c in range(2):
        z = bp(B[-N(0.24) :, c], 3600, 14500)
        ir = rng.normal(size=N(0.25)) * np.exp(-time(0.25) * 18)
        tail = signal.fftconvolve(z, ir)[len(z) : len(z) + N(0.25)]
        Y[N(E) : N(E) + len(tail), c] = 0.14 * norm(tail) * np.linspace(1, 0, len(tail))
    air(E, 1.71, 0.026, 180, 940)
    air(7.48, 0.70, 0.064, 750, 5500)
    air(7.94, 0.32, 0.041, 460, 3900)
    Y[N(8.6) :] = 0

    def rms(x):
        power = np.mean(x**2)
        return float(10 * np.log10(power)) if power > 0 else None

    stats = {"source_drop_s": D, "hit_s": H, "S4_s": E, "start_s": D - H, "drop_sample": N(H)}
    for name, t, u in [("rise", 0, H), ("drop", H, E)]:
        i, j = N(t), N(u)
        stats[name] = {"music_rms_dBFS": rms(B[i:j]), "fx_rms_dBFS": rms(Y[i:j])}
    Path("proof").mkdir(exist_ok=True)
    Path("proof/short_mix.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    Y[: N(E)] += B
    wavfile.write("rockmix.wav", R, Y.astype("float32"))
    return "rockmix.wav"


if __name__ == "__main__":
    build(plan(short=True))
