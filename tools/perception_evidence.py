"""Plan a same-shot timing comparison for an independent action layer."""

import argparse
from bisect import bisect_left
from fractions import Fraction
import json
from math import ceil, sqrt


def study():
    """Recalculate published summaries. Sources and assumptions in ACTION_PERCEPTION.md."""
    # Scholl & Nakayama (2002), experiment 1, Figure 1 and Results.
    people, repeats = 14, 20
    total = people * repeats
    counts = {}
    for condition, tenths in (("alone", 107), ("launch", 921)):
        # Integer trial totals compatible with rounding to 0.1 percentage point.
        matches = [k for k in range(total + 1)
                   if 2 * abs(1000 * k - tenths * total) <= total]
        counts[condition], = matches
    increase = counts["launch"] - counts["alone"]
    # A person without a strict majority reversal can add at most half the trials.
    half = repeats // 2
    return {
        "scholl_2002_exp1": {
            "participants": people,
            "trials_per_condition": total,
            "compatible_launch_counts": counts,
            "launch_minus_alone_pp": round(100 * increase / total, 3),
            "min_people_increased": ceil(increase / repeats),
            "min_people_switched_majority": ceil((increase - people * half) / half),
        },
        # Choi & Scholl (2006), section 3.2, each contrast vs +360 ms.
        "choi_2006_exp2_paired_dz": {
            str(ms): round(t / sqrt(12), 3)
            for ms, t in [(90, 2.37), (180, 3.58), (270, 2.03)]
        },
    }


def plan(*, fps, shot, target, layer, others=(), step=1):
    """Keep fixed contacts still. Move [in, hit, ..., out) by whole steps."""
    try:
        rate = Fraction(str(fps))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("expected a positive frame rate") from exc
    if rate <= 0:
        raise ValueError("expected a positive frame rate")
    fixed = [target, *others]
    if any(type(f) is not int or f < 0 for f in (*shot, *fixed, *layer, step)) or not step:
        raise ValueError("expected nonnegative integer frames and a positive step")
    start, stop = shot
    if not all(start <= f < stop for f in fixed):
        raise ValueError("fixed contacts must be inside [start, stop)")
    if len(layer) < 3:
        raise ValueError("layer needs in, at least one hit and exclusive out")
    first, *hits, end = layer
    if not (start <= first <= hits[0] and hits[-1] < end <= stop
            and all(a < b for a, b in zip(hits, hits[1:]))):
        raise ValueError("expected an ordered layer fully inside the shot")

    # Every cross-layer coincidence occurs at a shift of fixed - moving.
    # Between consecutive coincidences clearance peaks at the midpoint.
    coincidences = sorted({a - b for a in fixed for b in hits})
    low, high = -((first - start) // step), (stop - end) // step
    sync = target - hits[0]
    candidates = {low, high, 0, sync // step}
    for left, right in zip(coincidences, coincidences[1:]):
        middle = (left + right) // (2 * step)
        candidates.update((middle, middle + 1))
    shifts = [k * step for k in candidates if low <= k <= high]

    def clearance(shift):
        i = bisect_left(coincidences, shift)
        return min(abs(shift - c) for c in coincidences[max(0, i - 1):i + 1])

    def variant(shift):
        if shift is None:
            return None
        gap = clearance(shift)
        return {
            "shift_frames": shift,
            "layer": [f + shift for f in layer],
            "offset_ms": round(float((shift - sync) * 1000 / rate), 3),
            "gap_frames": gap,
            "gap_ms": round(float(gap * 1000 / rate), 3),
            "closest_fixed_moving": [[a, b + shift] for a in sorted(set(fixed))
                                     for b in hits if abs(a - b - shift) == gap],
        }

    def separated(side):
        options = (s for s in shifts if side * (s - sync) > 0 and clearance(s))
        return variant(max(options, key=lambda s: (clearance(s), -abs(s), -s), default=None))

    return {"current": variant(0), "sync": variant(sync if sync in shifts else None),
            "early": separated(-1), "late": separated(1)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("study", help="recalculate published contrasts")
    edit = sub.add_parser("plan", help="print alternative layer placements in output frames")
    edit.add_argument("--fps", required=True, help="e.g. 24 or 24000/1001")
    edit.add_argument("--shot", type=int, nargs=2, required=True, metavar=("START", "STOP"))
    edit.add_argument("--target", type=int, required=True, help="fixed impact to compare")
    edit.add_argument("--others", type=int, nargs="+", default=(), help="other fixed contacts")
    edit.add_argument("--layer", type=int, nargs="+", required=True, help="IN HIT [HIT ...] OUT")
    edit.add_argument("--step", type=int, default=1, help="shift increment in output frames")
    args = vars(parser.parse_args())
    try:
        result = study() if args.pop("action") == "study" else plan(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
