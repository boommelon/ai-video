"""Reproduce the motion study and the small table consumed by gesture_timing.

Input is the public CC BY 4.0 segmenta-karate-data release by Robalino,
Goethel and Vilas-Boas. No network access. See docs/staging/TIMING.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import ezc3d
import numpy as np
from scipy.signal import savgol_filter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_lib"))
from gesture_timing import exposure_keys  # noqa: E402

SOURCE = "https://github.com/johandres17/segmenta-karate-data/tree/e664c7ef078d22f6452f6f76158d64052b83ef06"
HZ = 180
PARTS = {"reach": "r_hand", "withdraw": "l_hand", "drive": "r_uarm", "turn": "l_uarm"}
GRID = np.linspace(0., 1., 17)


def trials(root):
    checks = (root / "checksums.sha256").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(checks).hexdigest() != "4f13d4a11f90ed069a60792c705b6dd16e74af35d77ff57e76d8a79d84d84604":
        raise ValueError("use the documented dataset version")
    files = {path: digest for digest, path in (line.split() for line in checks.decode().splitlines())}
    for i in range(3, 15):
        person = f"ID{i:03}"
        for group in ("KIB", "KOK", "ZEN"):
            for trial in range(1, 6):
                filename = f"{person}_{group}_T{trial}_pose_0.c3d"
                path = f"data/{person}/{filename}"
                file = root / path
                if not file.exists():
                    file = root / "poses" / filename
                if hashlib.sha256(file.read_bytes()).hexdigest() != files[path]:
                    raise ValueError(f"unexpected file: {file}")
                data = ezc3d.c3d(str(file))
                params = data["parameters"]
                channels = params["ROTATION"]
                if channels["RATE"]["value"][0] != HZ or params["POINT"]["UNITS"]["value"] != ["m"]:
                    raise ValueError("unexpected sample rate or units")
                labels = channels["LABELS"]["value"]
                indices = [labels.index(f"{part}_4X4") for part in PARTS.values()]
                positions = data["data"]["rotations"][:3, 3].transpose(1, 2, 0)[indices]
                if not np.isfinite(positions).all():
                    raise ValueError(f"missing positions: {file}")
                yield i, group, positions


def envelope(track, window, threshold):
    smoothed = savgol_filter(track, window, 3, axis=1)
    velocity = np.linalg.norm(np.gradient(smoothed[0], axis=0), axis=1) * HZ
    peak = int(velocity.argmax())
    low = velocity < threshold * velocity[peak]
    a = int(np.flatnonzero(low[:peak])[-1])
    b = int(np.flatnonzero(low[peak:])[0]) + peak
    moving = smoothed[:, a:b+1]
    chord = moving[:, -1] - moving[:, 0]
    spans = np.linalg.norm(chord, axis=1)
    if np.any(spans < .001):
        raise ValueError("ambiguous chord")
    progress = np.sum((moving-moving[:, :1]) * chord[:, None], axis=2) / spans[:, None]**2
    curves = [np.interp(GRID, np.linspace(0, 1, b-a+1), p) for p in progress]
    return np.stack(curves), spans, b-a, (peak-a)/(b-a), moving[0]


def fit(tracks):
    y = np.median(tracks, axis=0)
    return np.maximum.accumulate(np.clip(y, 0, 1), axis=-1).round(5)


def evaluate(curves, lengths, people):
    ids = np.unique(people)
    # A person, not a frame or a repetition, is the held-out unit.
    predictions = np.empty_like(curves)
    for i in ids:
        predictions[people == i] = fit(curves[people != i])
    t = GRID
    losses = {}
    for label, profile in {
        "linear": t,
        "smooth": t*t*(3-2*t),
        "minimum_jerk": t**3*(10-15*t+6*t*t),
        "held_out": predictions,
    }.items():
        mm = np.abs(curves - profile).mean(axis=-1) * lengths * 1000
        losses[label] = np.stack([mm[people == i].mean(axis=0) for i in ids])
    summary = {}
    for k, name in enumerate(PARTS):
        delta = losses["smooth"][:, k] - losses["held_out"][:, k]
        summary[name] = {
            "mean_abs_mm": {key: round(float(x[:, k].mean()), 3) for key, x in losses.items()},
            "better_than_smooth_people": int((delta > 0).sum()),
            "per_person_delta_mm": delta.round(3).tolist(),
        }
    return summary


def loss(samples, keys):
    at = np.arange(len(samples))
    seen = np.take(keys, np.searchsorted(keys, at, side="right") - 1)
    return float(np.mean(np.sum((samples-samples[seen])**2, axis=1)))


def drawings(paths):
    """One drawing every two 24fps frames on average. Also retain the last frame."""
    rows = []
    for p in paths:
        # Evaluate only at the 24Hz instants in the gesture. No endpoint stretching.
        t = np.arange(0, len(p)-1+1e-6, HZ / 24)
        samples = np.stack([np.interp(t, np.arange(len(p)), v) for v in p.T], axis=1)
        n = len(t)
        regular = sorted(set(range(0, n, 2)) | {n-1})
        adaptive = exposure_keys(samples.tolist(), len(regular), max_hold=3)

        rows.append((loss(samples, regular), loss(samples, adaptive), len(regular)))
    table = np.array(rows)
    return dict(rms_mm=(1000*np.sqrt(table[:, :2].mean(axis=0))).round(3).tolist(),
                improved=int((table[:, 0]-table[:, 1] > 1e-12).sum()), keys=int(table[:, 2].sum()))


def study(records, window=15, threshold=.1):
    people, groups, tracks = zip(*records, strict=True)
    segments = [envelope(p, window, threshold) for p in tracks]
    curves, lengths, durations, peaks, paths = zip(*segments, strict=True)
    curves = np.stack(curves)
    timing = dict(source=SOURCE, attribution="Robalino, Goethel & Vilas-Boas, CC BY 4.0",
                  method="Normalized progress, 17 phases, pooled medians, monotone projection",
                  progress=dict(zip(PARTS, fit(curves).tolist(), strict=True)))
    ms = np.array(durations)*1000/HZ
    summary = dict(window=window, threshold=threshold, trials=len(tracks), frames=sum(p.shape[1] for p in tracks),
                   duration_ms=np.percentile(ms, [10, 50, 90]).round(3).tolist(),
                   medians_ms={g: round(float(np.median(ms[np.array(groups)==g])),3)
                               for g in sorted(set(groups))},
                   median_peak_phase=round(float(np.median(peaks)), 4),
                   errors=evaluate(curves, np.stack(lengths), np.array(people)), drawings=drawings(paths))
    return timing, summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("--curves", type=Path, help="write the pooled curves to a new JSON file")
    args = ap.parse_args()
    data = list(trials(args.root))
    timing, result = study(data)
    if args.curves:
        with args.curves.open("x", encoding="utf8") as f:
            json.dump(timing, f, indent=2)
            f.write("\n")
    checks = [study(data, w, h)[1] for w, h in [(11, .1), (19, .1), (15, .15), (15, .05)]]
    print(json.dumps(dict(primary=result, sensitivity=checks), indent=2))
