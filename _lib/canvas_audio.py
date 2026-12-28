"""Sample-accurate event placement. Voice synthesis belongs to each film."""
import numpy as np

SR = 48000


def axis(duration):
    return np.arange(round(duration * SR)) / SR


def track(duration, release_samples=0):
    """Return a stereo buffer and put(time_s, mono, gain, pan) with equal-power pan."""
    out = np.zeros((round(duration * SR), 2))

    def put(at, x, level, pan=0):
        j = round(at * SR)
        a, b = max(0, -j), min(len(x), len(out) - j)
        if b <= a:
            return
        angle = (np.broadcast_to(pan, x.shape)[a:b]+1) * np.pi / 4
        s = x[a:b] * level
        if release_samples:
            s *= np.minimum(1, (len(x)-np.arange(a, b))/release_samples)
        out[j+a:j+b, 0] += np.cos(angle)*s
        out[j+a:j+b, 1] += np.sin(angle)*s

    return out, put
