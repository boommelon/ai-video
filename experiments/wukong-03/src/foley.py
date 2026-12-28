"""Shared, deterministic local foley for the two edits. No asset I/O on import."""

from pathlib import Path
import subprocess

import numpy as np
from scipy import signal

from media_tools import find_ffmpeg

FF = find_ffmpeg()

R = 48000


def N(t):
    return round(t * R)


def time(t):
    return np.arange(N(t)) / R


def unique(pattern):
    paths = sorted(Path(".").glob(pattern))
    if len(paths) != 1:
        raise ValueError(f"expected exactly one local file for {pattern}, got {len(paths)}")
    return paths[0]


def read(file, channels=1):
    raw = subprocess.check_output(
        [
            FF,
            "-nostdin",
            "-v",
            "error",
            "-i",
            file,
            "-ac",
            str(channels),
            "-ar",
            str(R),
            "-f",
            "f32le",
            "-",
        ]
    )
    samples = np.frombuffer(raw, np.float32).reshape(-1, channels)
    if not len(samples):
        raise ValueError(f"empty audio: {file}")
    return samples[:, 0] if channels == 1 else samples


def bp(y, low, high):
    return signal.sosfilt(signal.butter(3, [low, high], fs=R, btype="bandpass", output="sos"), y)


def norm(y):
    return y / (np.max(abs(y)) + 1e-8)


def sample(name, low, high):
    data = bp(read(unique(f"impact{name}*.ogg")), low, high)
    return norm(data[np.argmax(abs(data) > 0.07 * np.max(abs(data))) :])


class Foley:
    def __init__(self, cut):
        self.rng = np.random.default_rng(321)
        self.track = np.zeros((N(cut.frames / cut.fps), 2))
        self.fx = {
            name: sample(name, lo, hi)
            for name, lo, hi in [
                ("Mining", 130, 9500),
                ("Plank", 160, 5000),
                ("Metal", 2100, 6400),
                ("Punch", 60, 2200),
                ("Bell", 1200, 7500),
            ]
        }

    def add(self, t, sound, gain, pan=0):
        start = N(t)
        target = self.track[start : start + len(sound)]
        target += gain * sound[: len(target), None] * np.sqrt([1 - pan, 1 + pan])

    def air(self, t, duration, gain, low, high, pan=0):
        x = time(duration)
        noise = norm(bp(self.rng.normal(size=len(x)), low, high))
        self.add(t, noise * np.sin(np.pi * x / duration) ** 2, gain, pan)

    def stone(self, t, duration, gain):
        for _ in range(32):
            u = self.rng.random()
            name = self.rng.choice(["Mining", "Plank", "Punch"])
            sound = self.fx[name][:: self.rng.integers(1, 4)][: N(0.18)]
            self.add(
                t + duration * u * u,
                sound * np.exp(-time(0.18)[: len(sound)] * 24),
                gain * (1 - u),
                self.rng.uniform(-0.85, 0.85),
            )
