"""Check a render.py trace, or run the real 9:16 scene offline with Node."""

import argparse
import json
import math
from pathlib import Path
import subprocess


CONTACT = 108
RELEASE = 123  # first frame off the palm
EPSILON = 1e-4
MARGIN = 0.05  # framing choice for this shot, in fractions of the frame


def load_trace(path=None):
    if path is not None:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    script = Path(__file__).with_name("motion.js")
    return json.loads(subprocess.check_output(["node", str(script)]))


def audit(frames):
    """The staff travels along world +X. Local coordinates are relative to the palm."""
    if not isinstance(frames, list) or len(frames) != 192:
        raise ValueError("expected 192 frames")
    for f, row in enumerate(frames):
        if not isinstance(row, dict) or row.get("f") != f:
            raise ValueError(f"F{f}: missing or out of order")
        for name in ("local", "screen", "tip"):
            xyz = row.get(name)
            if not (
                isinstance(xyz, list)
                and len(xyz) == 3
                and all(type(v) in (int, float) and math.isfinite(v) for v in xyz)
            ):
                raise ValueError(f"F{f}: invalid {name} coordinates")

    gaps = [math.hypot(*row["local"]) for row in frames]
    world_x = [row["tip"][0] for row in frames]
    # Keep the backswing, strike and first three frames of recoil in the frustum.
    # The exit on the following beat is deliberate.
    for f in range(102, RELEASE + 3):
        x, y, z = frames[f]["screen"]
        if max(abs(x), abs(y)) > 1 - 2 * MARGIN or not -1 <= z <= 1:
            raise ValueError(f"F{f}: staff tip outside framing margin (NDC {x:.3f}, {y:.3f}, {z:.3f})")
    # A camera locked to the tip can erase the swing despite valid world motion.
    start = frames[103]["screen"]
    apex = frames[106]["screen"]
    strike = frames[CONTACT]["screen"]
    if not (start[0] < apex[0] < strike[0] and start[1] < apex[1] > strike[1]):
        raise ValueError("expected a rising then falling arc towards screen right")
    for f in range(102, CONTACT):
        if not (
            frames[f]["local"][0] < -EPSILON and gaps[f] > gaps[f + 1] and world_x[f] < world_x[f + 1]
        ):
            raise ValueError(f"F{f}: staff must advance and close the gap before impact")
    for f in range(CONTACT, RELEASE):
        if gaps[f] >= EPSILON:
            raise ValueError(f"F{f}: lost contact, gap {gaps[f]:.6g}")
    # A frozen pair can satisfy a perfect contact constraint.
    if not world_x[CONTACT] < world_x[119] > world_x[RELEASE - 1]:
        raise ValueError("expected compression and counter-push during contact")
    for f in range(RELEASE, RELEASE + 3):
        if not (
            frames[f]["local"][0] < -EPSILON and gaps[f] > gaps[f - 1] and world_x[f] < world_x[f - 1]
        ):
            raise ValueError(f"F{f}: expected separation and recoil")
    return max(gaps[CONTACT:RELEASE])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, nargs="?", help="render.py JSON (default: run Node)")
    args = parser.parse_args()
    try:
        frames = load_trace(args.trace)
        max_gap = audit(frames)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print("Frame   local tip XYZ   screen (%)")
    for row in frames[101:126]:
        x, y, _ = row["screen"]
        print(
            row["f"],
            [round(v, 3) for v in row["local"]],
            [round((1 + x) * 50, 2), round((1 - y) * 50, 2)],
        )
    print("Max gap on 108-122", max_gap)


if __name__ == "__main__":
    main()
