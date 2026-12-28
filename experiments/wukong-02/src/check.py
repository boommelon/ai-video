"""Audit a render.py trace, or run the 9:16 scene and set sightlines offline with Node."""

import argparse
import json
import math
import subprocess
from pathlib import Path

BEATS = json.loads(Path(__file__).with_name("beats.json").read_text(encoding="utf-8"))
SWING, APEX = BEATS["swing"], BEATS["apex"]
CONTACT, COMPRESSION = BEATS["contact"], BEATS["compression"]
COUNTER, RELEASE = BEATS["counter"], BEATS["release"]  # RELEASE is first frame off the palm
WIDE = BEATS["wide"]
EPSILON = 1e-4
MARGIN = 0.05  # framing choice for this shot, in fractions of the frame
ARM_REACH = 2 * 0.397  # two equal links in fighter.js
RIG_FIELDS = {
    "bodyScreen",
    "headScreen",
    "palm",
    "dent",
    "pelvis",
    "grips",
    "shoulders",
    "feet",
    "fighterBounds",
}


def load_trace(path=None):
    if path is not None:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    script = Path(__file__).with_name("motion.js")
    return json.loads(subprocess.check_output(["node", str(script), "--sightlines"]))


def _vector(xyz):
    return (
        isinstance(xyz, list)
        and len(xyz) == 3
        and all(type(v) in (int, float) and math.isfinite(v) for v in xyz)
    )


def _validate(frames):
    if not isinstance(frames, list) or len(frames) != BEATS["frames"]:
        raise ValueError(f"expected {BEATS['frames']} frames")
    for f, row in enumerate(frames):
        if not isinstance(row, dict) or type(row.get("f")) is not int or row["f"] != f:
            raise ValueError(f"F{f}: missing or out of order")
    # An old trace has no rig data. Never fall back to legacy checks for a
    # partially written trace or when a single sightline record went missing.
    rays = any("occluded" in row for row in frames)
    bounds = any("fighterBounds" in row for row in frames)
    rig = rays or any(RIG_FIELDS.intersection(row) for row in frames)
    vectors = ("local", "screen", "tip")
    if rig:
        vectors += ("headScreen", "bodyScreen", "pelvis", "palm")
    for f, row in enumerate(frames):
        for name in vectors:
            if not _vector(row.get(name)):
                raise ValueError(f"F{f}: invalid {name} coordinates")
        if rays and not isinstance(row.get("occluded"), dict):
            raise ValueError(f"F{f}: missing sightlines")
        if rig:
            dent = row.get("dent")
            if type(dent) not in (int, float) or not math.isfinite(dent) or dent < 0:
                raise ValueError(f"F{f}: invalid palm dent")
            pairs = ["grips", "shoulders", "feet"]
            if bounds and f >= WIDE:
                pairs.append("fighterBounds")
            for name in pairs:
                pair = row.get(name)
                if not isinstance(pair, list) or len(pair) != 2 or not all(map(_vector, pair)):
                    raise ValueError(f"F{f}: invalid {name} coordinates")
    return rig


def _framing(f, point, label):
    x, y, z = point
    if max(abs(x), abs(y)) > 1 - 2 * MARGIN or not -1 <= z <= 1:
        raise ValueError(f"F{f}: {label} outside framing margin (NDC {x:.3f}, {y:.3f}, {z:.3f})")


def _grip(row):
    """Both hands must stay on the shaft in the same order, not stretch to catch it."""
    far, near = row["grips"]
    tip, f = row["tip"], row["f"]
    reach = [math.dist(a, b) for a, b in zip(row["shoulders"], row["grips"], strict=True)]
    if max(reach) > ARM_REACH + EPSILON:
        raise ValueError(f"F{f}: shoulder-to-grip distance exceeds arm reach")
    span, length = math.dist(far, near), math.dist(far, tip)
    if not EPSILON < span < length:
        raise ValueError(f"F{f}: invalid grip spacing")
    point = [a + (t - a) * span / length for a, t in zip(far, tip, strict=True)]
    if math.dist(near, point) > EPSILON:
        raise ValueError(f"F{f}: grips off the staff axis or reversed")
    return reach


def _performance(frames):
    """Separate dent, second effort and reversal using the same clock as foley."""
    for row in frames[SWING:WIDE]:
        f = row["f"]
        if not CONTACT < f < RELEASE and row["dent"] > EPSILON:
            raise ValueError(f"F{f}: palm dent outside contact")
        if CONTACT <= f < RELEASE and math.dist(row["palm"], row["tip"]) > EPSILON:
            raise ValueError(f"F{f}: world palm and tip disagree")

    dent = [r["dent"] for r in frames]
    rest = min(range(COMPRESSION + 1, COUNTER), key=dent.__getitem__)
    second = max(dent[rest : COUNTER + 1])
    if not (
        dent[COMPRESSION] > second > dent[rest] + EPSILON
        and dent[COMPRESSION] == max(dent[CONTACT:COUNTER])
        and dent[RELEASE - 1] < second
    ):
        raise ValueError("expected two distinct palm dents before the counter")
    hip = [row["pelvis"][1] for row in frames]
    if not (hip[CONTACT] < hip[COMPRESSION] > hip[rest] < hip[COUNTER] > hip[RELEASE - 1]):
        raise ValueError("expected pelvis to rise, settle, drive and reverse")

    # Elbow flexion shortens the distance between shoulder and wrist. No elbow
    # coordinates are exported, so this cannot verify which way the joint bends.
    reach = {f: _grip(frames[f]) for f in range(SWING, WIDE)}
    for i in range(2):
        if not (
            reach[CONTACT][i]
            > reach[COMPRESSION][i]
            < reach[rest][i]
            > reach[COUNTER][i]
            < reach[RELEASE - 1][i]
        ):
            raise ValueError(f"arm {i}: expected elbow flexion on both efforts")
    span = [math.dist(*row["grips"]) for row in frames]
    if not span[SWING] > span[CONTACT] < span[WIDE - 1]:
        raise ValueError("expected closer grip on contact and reopening on recoil")
    for f in range(CONTACT + 1, RELEASE):
        for hand, initial in zip(frames[f]["grips"], frames[CONTACT]["grips"], strict=True):
            if (
                abs(math.dist(hand, frames[f]["tip"]) - math.dist(initial, frames[CONTACT]["tip"]))
                > EPSILON
            ):
                raise ValueError(f"F{f}: grip slid along the planted staff")


def audit(frames):
    """The staff travels along world +X. Local coordinates are relative to the palm."""
    rig = _validate(frames)
    gaps = [math.hypot(*row["local"]) for row in frames]
    world_x = [row["tip"][0] for row in frames]
    # The wide shot continues beyond the end of the separation constraint.
    # Keep pre-rig exports on their historical, shorter inspection interval.
    for f in range(0 if rig else APEX - 1, len(frames) if rig else RELEASE + 3):
        row = frames[f]
        _framing(f, row["screen"], "staff tip")
        if rig:
            _framing(f, row["bodyScreen"], "waist")
            _framing(f, row["headScreen"], "head")
            for foot in row["feet"]:
                _framing(f, foot, "foot")
            if f >= WIDE and "fighterBounds" in row:
                lo, hi = row["fighterBounds"]
                if any(a >= b for a, b in zip(lo, hi, strict=True)):
                    raise ValueError(f"F{f}: invalid fighterBounds extent")
                _framing(f, lo, "fighter mesh")
                _framing(f, hi, "fighter mesh")
        if row.get("occluded"):
            raise ValueError(f"F{f}: occluded by opaque set geometry: {row['occluded']}")
    # A camera locked to the tip can erase the swing despite valid world motion.
    start = frames[APEX]["screen"]
    apex = frames[CONTACT - 2]["screen"]
    strike = frames[CONTACT]["screen"]
    if not (start[0] < apex[0] < strike[0] and start[1] < apex[1] > strike[1]):
        raise ValueError("expected a rising then falling arc towards screen right")
    for f in range(APEX - 1, CONTACT):
        if not (
            frames[f]["local"][0] < -EPSILON and gaps[f] > gaps[f + 1] and world_x[f] < world_x[f + 1]
        ):
            raise ValueError(f"F{f}: staff must advance and close the gap before impact")
    for f in range(CONTACT, RELEASE):
        if gaps[f] >= EPSILON:
            raise ValueError(f"F{f}: lost contact, gap {gaps[f]:.6g}")
    # A frozen pair can satisfy a perfect contact constraint.
    if not world_x[CONTACT] < world_x[COUNTER] > world_x[RELEASE - 1]:
        raise ValueError("expected compression and counter-push during contact")
    for f in range(RELEASE, WIDE if rig else RELEASE + 3):
        if not (
            frames[f]["local"][0] < -EPSILON and gaps[f] > gaps[f - 1] and world_x[f] < world_x[f - 1]
        ):
            raise ValueError(f"F{f}: expected separation and recoil")
    if rig:
        _performance(frames)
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
    for row in frames[APEX - 2 : WIDE]:
        x, y, _ = row["screen"]
        print(
            row["f"],
            [round(v, 3) for v in row["local"]],
            [round((1 + x) * 50, 2), round((1 - y) * 50, 2)],
        )
    print(f"Max gap on {CONTACT}-{RELEASE - 1}", max_gap)
    if "dent" not in frames[0]:
        print("Legacy trace: no rig checks and only three frames of recoil checked.")
    elif "fighterBounds" not in frames[WIDE]:
        print("Legacy rig: whole-shot landmarks checked, wide mesh bounds unavailable.")
    else:
        print(
            f"F0-{len(frames) - 1} landmarks and F{WIDE}-{len(frames) - 1} fighter mesh inside margin."
        )
    if "occluded" not in frames[0]:
        print(
            "Set sightlines not measured in this trace. Run check.py without a trace to test the scene."
        )
    else:
        print(
            f"F0-{len(frames) - 1} clear of opaque set blockers. Check crowd, FX and self-occlusion visually."
        )


if __name__ == "__main__":
    main()
