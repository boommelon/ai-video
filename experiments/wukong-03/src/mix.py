import numpy as np
from scipy.io import wavfile
from cuts import plan
from foley import Foley, N, R, time, read, unique


def build(cut):
    H, E = cut.seconds("contact"), cut.seconds("resolve")
    mix = Foley(cut)
    Y, fx = mix.track, mix.fx
    add, air, stone = mix.add, mix.air, mix.stone
    M = read(unique("music.wav"), 2)
    S = H - 0.2
    Y[: N(S)] = M[N(3.071 - cut.seconds("approach")) :][: N(S)] * np.linspace(0.49, 0.76, N(S))[:, None]
    Y[N(H) : N(E)] = M[N(6.715) :][: N(E) - N(H)] * 0.77
    for t in [0.16, 1.11]:
        add(t, fx["Plank"], 0.41)
        stone(t, 0.38, 0.15)
        add(t, fx["Punch"], 0.47)
    air(0.11, 1.95, 0.25, 120, 1400)
    air(1.41, 0.67, 0.16, 1300, 6100, -0.4)
    add(cut.seconds("approach"), fx["Metal"], 0.24)
    add(cut.seconds("approach"), fx["Punch"], 0.42)
    air(2.12, 0.85, 0.22, 250, 2300, 0.35)
    air(3.21, 0.58, 0.55, 75, 1100)
    air(3.34, 0.43, 0.25, 1600, 5800)
    Y[N(S) - 240 : N(S)] *= np.linspace(1, 0, 240)[:, None]
    Y[N(S) : N(H)] = 0
    add(H, fx["Metal"], 0.8)
    add(H, fx["Bell"], 0.22)
    add(H + 0.015, fx["Plank"], 0.69)
    add(H + 0.015, fx["Punch"], 0.73)
    x = time(0.3)
    add(
        H + 0.03,
        np.sin(2 * np.pi * (72 * x - 42 * x * x)) * np.exp(-10 * x) * np.minimum(1, x * 600),
        0.94,
    )
    stone(H + 0.15, 0.58, 0.28)
    air(H + 0.15, 1.05, 0.54, 45, 680)
    air(4.23, 1.45, 0.22, 740, 4600, 0.4)
    stone(5.31, 1.1, 0.22)
    add(5.31, fx["Plank"], 0.4)
    air(6.29, 0.55, 0.47, 100, 1850, -0.34)
    Y[N(E) - 144 : N(E)] *= np.linspace(1, 0, 144)[:, None]
    Y[N(E) :] = 0
    air(E, 1.87, 0.029, 180, 940)
    air(7.18, 0.44, 0.059, 780, 5200)
    air(7.43, 0.26, 0.033, 450, 3900)
    Y[N(8.3) :] *= np.clip(1 - time(0.7) / 0.36, 0, 1)[:, None]
    wavfile.write("premix.wav", R, np.tanh(Y * 1.23).astype("float32"))
    return "premix.wav"


if __name__ == "__main__":
    build(plan(short=False))
