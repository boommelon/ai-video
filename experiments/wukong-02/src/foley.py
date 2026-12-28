"""Original, score-free foley for the eight-second shot. Read the renderer's actual motion."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io.wavfile import write
from scipy.signal import butter, sosfilt

import check

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "_lib"))
from canvas_audio import SR, axis, track
from canvas_delivery import event_peaks, export_cut, fingerprint
from contact_mix import mix

FPS, FRAMES = check.BEATS["fps"], check.BEATS["frames"]
TAKEOFF, GATES = check.BEATS["launch"], check.BEATS["gates"]
TOLERANCE_MS = 15


def noise(rng, t, lo, hi):
    filters = butter(2, (lo, hi), btype="bandpass", fs=SR, output="sos")
    x = sosfilt(filters, rng.standard_normal(len(t)))
    return x / np.sqrt(np.mean(x * x))


def impact(rng, material):
    """An onset, a short descending pressure pulse, then a material-specific decay."""
    t = axis(0.85)
    phase = 2 * np.pi * np.cumsum(54 + 112 * np.exp(-36 * t) + 202 * np.exp(-225 * t)) / SR
    body = (np.sin(phase) + 0.3 * np.sin(2.3 * phase)) * np.exp(-9 * t)
    if material == "staff":
        # Inharmonic metal vibration interrupted by the hand closing on the shaft.
        ring = sum(
            np.sin(2 * np.pi * f * t) * np.exp(-d * t)
            for f, d in [(691, 10), (1221, 13), (2817, 19), (5831, 28)]
        )
        x = 0.68 * body + 0.27 * ring + 1.7 * noise(rng, t, 750, 11200) * np.exp(-90 * t)
    elif material == "palm":
        x = 1.03 * body + 0.65 * noise(rng, t, 92, 560) * np.exp(-12 * t)
        x += 2.2 * noise(rng, t, 550, 3050) * np.exp(-115 * t)
    else:
        x = 0.75 * body + 0.6 * noise(rng, t, 69, 510) * np.exp(-6 * t)
        x += 1.8 * noise(rng, t, 320, 6500) * np.exp(-82 * t)
        # Falling chips of different sizes. Leave the first fracture exposed.
        for _ in range(22):
            delay = rng.uniform(0.045, 0.53)
            age = np.maximum(t - delay, 0)
            f = rng.uniform(470, 3270)
            x += 0.28 * np.sin(2 * np.pi * f * age) * np.exp(-85 * age) * (1 - delay)
    return np.tanh(x) * np.minimum(1, t / 0.0005) * np.minimum(1, (0.85 - t) / 0.08)


def movement(rng, trace, pan):
    """Continuous air and friction, kept out of the short impact windows."""
    bed, put = track(FRAMES / FPS, release_samples=240)
    t = axis(FRAMES / FPS)
    wind = np.interp(
        t * FPS,
        [0, 26, 34, 39, 78, 95, 102, 124, 135, 168, 191],
        [0.06, 0.19, 0.04, 0.26, 0.42, 0.13, 0.014, 0.014, 0.24, 0.17, 0.015],
    )
    for side in (-0.8, 0.8):
        put(0, wind * noise(rng, t, 95, 1040), 0.51, side)

    def follow(first, stop, energy, lo, hi, level):
        # Sample absolute motion at frame boundaries, smooth between them.
        secs = axis((stop - first) / FPS)
        frames = np.arange(first, stop + 1)
        f = first + secs * FPS
        env = np.interp(f, frames, energy)
        env *= np.minimum(1, np.minimum(f - first, stop - f) * 1.8)
        put(first / FPS, noise(rng, secs, lo, hi) * env, level, np.interp(f, frames, pan[frames]))

    hit, squeeze, turn, off = check.CONTACT, check.COMPRESSION, check.COUNTER, check.RELEASE
    tip = np.array([row["tip"] for row in trace])
    speed = np.linalg.norm(np.gradient(tip, axis=0), axis=1)
    follow(hit - 8, hit, np.clip(speed[hit - 8 : hit + 1] / 2, 0, 1), 480, 5800, 0.32)
    # While locked, the tip travels with the palm. Its motion drives the rasp.
    load = np.abs(tip[hit : off + 1, 0] - tip[hit, 0])
    weight = np.interp(np.arange(hit, off + 1), [hit, squeeze, turn, off], [0, 1, 0.38, 0])
    follow(hit, off, weight * np.clip(load, 0.14, 1), 100, 620, 0.24)
    follow(turn, off, np.clip(speed[turn : off + 1], 0, 1), 210, 1800, 0.27)
    gap = np.array([abs(row["local"][0]) for row in trace[off : off + 9]])
    follow(off, off + 8, np.clip(np.gradient(gap) / 2, 0, 1), 90, 1150, 0.37)
    return bed


def synthesize(trace):
    check.audit(trace)
    rng = np.random.default_rng(20261228)
    pan = np.clip([row["screen"][0] for row in trace], -0.82, 0.82)
    bed = movement(rng, trace, pan)
    events, sounds = [], {}

    def cue(name, frame, material, gain, balance, ordinal=0):
        kind = f"{name}_{ordinal}"
        sounds[kind] = impact(rng, material)
        events.append(
            {
                "object": name,
                "ordinal": ordinal,
                "frame": frame,
                "kind": kind,
                "gain": gain,
                "pan": float(balance),
                "audible": True,
                "source": material,
            }
        )

    cue("platform", TAKEOFF, "stone", 0.77, -0.15)
    cue("contact", check.CONTACT, "staff", 1.4, pan[check.CONTACT])
    cue("release", check.RELEASE, "palm", 1.2, pan[check.RELEASE])
    for i, f in enumerate(GATES):
        cue("gate", f, "stone", 0.64 + 0.12 * i, [-0.28, 0.28, 0][i], i)
    wet, rows = mix(bed, events, sounds, fps=FPS, sr=SR)
    if any(row["status"] != "mixed" for row in rows):
        raise ValueError("missing foley cue")
    # Delayed reflections extend into the wide shot without moving the attack.
    for delay, level in [(1723, 0.126), (3512, -0.077)]:
        wet[delay:] += wet[:-delay, ::-1] * level
    wet[-2400:] *= np.linspace(1, 0, 2400)[:, None]
    pcm = 0.93 * np.tanh(wet)
    anchors = [r["frame"] for r in rows]
    peaks = event_peaks(pcm, [f / FPS for f in anchors], TOLERANCE_MS)
    return pcm, {
        "frames": FRAMES,
        "fps": FPS,
        "anchors": anchors,
        "contacts": rows,
        "compression": check.COMPRESSION,
        "counter": check.COUNTER,
        "mix_peaks": peaks,
    }


def verify_source(video, trace_path):
    manifest = video.with_suffix(".pair.json")
    if not manifest.is_file():
        raise ValueError(f"rerender with render.py to obtain {manifest.name}")
    pair = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(pair, dict) or pair.get("trace_sha256") != fingerprint(trace_path):
        raise ValueError("motion trace does not match this render")
    if pair.get("beats") != check.BEATS:
        raise ValueError("render uses a different action clock")
    digest = fingerprint(video)
    if pair.get("picture_sha256") != digest:
        raise ValueError("picture does not match this render")
    return digest


def build(trace_path, out, video=None):
    if out.exists() or out.is_symlink():
        raise ValueError(f"use a new take directory: {out}")
    if video and trace_path.resolve() != video.with_suffix(".json").resolve():
        raise ValueError("use a picture and motion trace from the same render")
    digest = fingerprint(trace_path)
    source = verify_source(video, trace_path) if video else None
    pcm, events = synthesize(check.load_trace(trace_path))
    events["trace_sha256"] = digest
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as directory:
        stage = Path(directory) / "take"
        stage.mkdir()
        audio = stage / "foley.wav"
        write(audio, SR, np.round(pcm * 32767).astype(np.int16))
        events["mix_sha256"] = fingerprint(audio)
        if video:
            events["picture_sha256"] = source
            export_cut(
                video,
                audio,
                FRAMES,
                FPS,
                folder=stage,
                proof=stage,
                times=[f / FPS for f in events["anchors"]],
                tolerance_ms=TOLERANCE_MS,
            )
            if verify_source(video, trace_path) != source:
                raise ValueError("render changed while exporting")
        if fingerprint(trace_path) != events["trace_sha256"]:
            raise ValueError("trace changed while exporting")
        (stage / "events.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
        stage.rename(out)
    return events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, help="complete render.py motion JSON")
    parser.add_argument("--out", required=True, type=Path, help="new take directory")
    parser.add_argument("--video", type=Path, help="also export and check a 1080p pair")
    args = parser.parse_args()
    try:
        events = build(args.trace, args.out, args.video)
    except (ValueError, RuntimeError, OSError) as exc:
        parser.error(str(exc))
    print(args.out, "verified hit frames", events["anchors"])


if __name__ == "__main__":
    main()
