"""Inspect local cue energy and S2 motion. Run explicitly in the episode directory."""

from pathlib import Path

import cv2
import numpy as np

from cuts import plan
from foley import R, bp, read, unique
from render_cut import capture, source_path


def envelope(samples, low, high):
    filtered = bp(samples, low, high)
    width = R // 1000
    return np.mean(filtered[: len(filtered) // width * width].reshape(-1, width) ** 2, axis=1)


def main():
    # Existing local audition only. Do not load or generate music on import.
    samples = read(unique("jrock_candidates/02*.mp3"), 2)[: 32 * R]
    if len(samples) < 27.3 * R:
        raise ValueError("audition needs audio through 27.3 s")
    mid = samples.mean(1)
    energy = np.array(
        [
            envelope(mid, 35, 135),
            envelope(mid, 250, 3200),
            envelope(samples[:, 0] - samples[:, 1], 300, 4000),
            envelope(mid, 5200, 13000),
        ]
    )
    np.save("env.npy", energy)
    for ms in range(23600, 27300, 100):
        print(ms, *np.round(10 * np.log10(energy[:, ms : ms + 100].mean(1) + 1e-10)).astype(int))

    start = plan(short=True).summary()["minimum_frames"]["raw_s2"] - 9
    images = []
    with capture(source_path("raw_s2")) as clip:
        clip.set(cv2.CAP_PROP_POS_FRAMES, start)
        for i in range(start, start + 16):
            ok, image = clip.read()
            if not ok:
                raise ValueError(f"raw_s2 missing F{i}")
            images.append(cv2.resize(image, (153, 272), interpolation=cv2.INTER_AREA))
    Path("proof").mkdir(exist_ok=True)
    if not cv2.imwrite(
        "proof/ring.jpg", np.vstack([np.hstack(images[i : i + 4]) for i in range(0, 16, 4)])
    ):
        raise OSError("cannot write ring.jpg")


if __name__ == "__main__":
    main()
