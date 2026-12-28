"""Look-ahead gain for a background bus, driven by isolated voice or timed lines."""
import math
import numpy as np


def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"Expected a finite nonnegative number, got {value!r}")
    return value


def _active_ranges(voice, rate, threshold):
    """10 ms RMS on the isolated voice, retaining the last partial block."""
    if voice.ndim != 1 or not np.isfinite(voice).all():
        raise ValueError("Expected finite mono voice samples")
    hop = max(1, round(rate * 0.01))
    starts = np.arange(0, len(voice), hop)
    energy = np.add.reduceat(np.square(voice, dtype=np.float64), starts)
    active = energy > threshold ** 2 * np.minimum(hop, len(voice) - starts)
    edges = np.flatnonzero(np.diff(active, prepend=False, append=False)) * hop
    return [(int(a), min(int(b), len(voice))) for a, b in edges.reshape(-1, 2)]


def background_gain(samples, rate, *, depth, voice=None, lines=None,
                    attack_ms=60, hold_ms=150, release_ms=240, threshold=0.015):
    """Return linear per-sample gain. Use an isolated track OR (start, end) seconds.

    Start each fade before speech. A brief gap keeps the background down.
    Fades overlap by taking the lower gain, so concurrent speakers never stack.
    """
    if type(samples) is not int or type(rate) is not int or min(samples, rate) <= 0:
        raise ValueError("Expected positive sample count and sample rate")
    if (voice is None) == (lines is None):
        raise ValueError("Choose either mono voice samples or timed dialogue")
    if _number(depth) > 1 or _number(threshold) > 1:
        raise ValueError("depth and threshold must be in [0, 1]")
    attack, hold, release = [round(_number(ms) * rate / 1000)
                             for ms in (attack_ms, hold_ms, release_ms)]
    if voice is not None:
        if np.shape(voice) != (samples,):
            raise ValueError("Voice must match the mix clock")
        spans = _active_ranges(np.asarray(voice), rate, threshold)
    else:
        spans = sorted((round(_number(a) * rate), round(_number(b) * rate)) for a, b in lines)

    runs = []
    for a, b in spans:
        if not 0 <= a < b <= samples:
            raise ValueError(f"Speech lies outside the {samples}-sample mix: {a}..{b}")
        end = min(samples, b + hold)
        if runs and a <= runs[-1][1]:
            runs[-1][1] = max(end, runs[-1][1])
        else:
            runs.append([a, end])

    gain = np.ones(samples, dtype=np.float32)
    for a, b in runs:
        gain[a:b] = 1 - depth
        if attack and a:
            left = max(0, a - attack)
            fade = (a - np.arange(left, a)) / attack
            gain[left:a] = np.minimum(gain[left:a], 1 - depth + depth * fade)
        if release and b < samples:
            right = min(samples, b + release)
            fade = np.arange(1, right - b + 1) / release
            gain[b:right] = np.minimum(gain[b:right], 1 - depth + depth * fade)
    return gain
