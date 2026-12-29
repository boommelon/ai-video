"""Explicit, picture-only conform. The map points from output frames to source ordinals."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from fractions import Fraction
from itertools import groupby
import math


def _rate(rate):
    try:
        value = Fraction(str(rate))
        if value <= 0 or not math.isfinite(float(value)):
            raise ValueError
        return value
    except (ValueError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError("expected positive source fps, e.g. 24 or 24000/1001") from exc


def cadence(count, source_fps, fps, pins=()):
    """Sample at display interval centres. Protect short exposures without stretching time."""
    if type(count) is not int or count < 1 or type(fps) is not int or fps < 1:
        raise ValueError("expected positive integer frame count and target fps")
    if (any(type(p) is not int or not 0 <= p < count for p in pins)
            or len(set(pins)) != len(pins)):
        raise ValueError(f"expected distinct pinned source frames in [0,{count})")
    ratio = fps / _rate(source_fps)
    a, b = ratio.numerator, ratio.denominator
    n = count * a // b  # Never extend the source by rounding up a partial last interval.
    if not n:
        raise ValueError("source does not cover one full target frame")
    if (a + b - 1) // b > max(1, fps * .40):
        raise ValueError("source cadence would require a hold over 0.40 seconds")

    # A source frame can be assigned only to an overlapping target interval.
    # Reserve room backwards for later pins before choosing the closest centre.
    # This is linear after sorting. For up-conversion each source is already present.
    ordinals = [((2*j + 1)*b - 1) // (2*a) for j in range(n)]
    if a >= b:
        # Rounding the total down may otherwise drop a final source exposure
        # (e.g. 20 frames at 24 -> 25 fps). Reserve one slot per remaining source.
        ordinals = [max(i, count-n+j) for j, i in enumerate(ordinals)]
    else:
        windows = []
        upper = n
        for i in sorted(pins, reverse=True):
            low = i * a // b
            upper = min(upper - 1, ((i+1)*a - 1) // b)
            if upper < low:
                raise ValueError(f"cannot preserve source F{i} and all later pins at {fps} fps")
            windows.append((i, low, upper))
        previous = -1
        for i, low, high in reversed(windows):
            preferred = (2*i + 1)*a // (2*b)
            j = min(high, max(previous+1, low, preferred))
            ordinals[j] = i
            previous = j
    if any(x > y for x, y in zip(ordinals, ordinals[1:])):
        raise ValueError("non-monotone exposure map")
    locations = []
    for i in sorted(pins):
        start, stop = bisect_left(ordinals, i), bisect_right(ordinals, i)
        if start == stop:
            raise ValueError(f"source F{i} has no complete target exposure")
        locations.append(dict(source=i, start=start, stop_exclusive=stop))
    return ordinals, locations


def _transfer(source, output, size, fps, count, ordinals):
    from camera_engine import frames_at_rate
    from production_media import picture_writer

    with picture_writer(output, size, fps) as pipe:
        with frames_at_rate(source, size, fps, count=count, native_start=0) as read:
            i = -1
            for ordinal, repeats in groupby(ordinals):
                while i < ordinal:
                    image = read()
                    i += 1
                    if image is None:
                        raise ValueError(f"source ended before F{i}")
                rgb = image.tobytes()
                for _ in repeats:
                    pipe.write(rgb)


def ingest(root, args):
    """Keep the original file. Never present the new silent picture as a finished edit."""
    from action_select_media import inspect_video
    from media_tools import stage_outputs
    from production_spec import local
    from vibe_preview import digest, encoded

    source = local(root, args.file)
    dest = local(root, args.out)
    if dest.suffix != ".mp4" or any(n < 2 or n % 2 for n in args.size):
        raise ValueError("ingest needs an unused .mp4 and positive even dimensions")
    receipt = dest.with_suffix(".ingest.json")
    rate = _rate(args.from_fps)
    original = digest(source)
    count, size = inspect_video(source, float(rate))
    ordinals, locations = cadence(count, rate, args.fps, args.pin)
    with stage_outputs([dest, receipt]) as staged:
        _transfer(source, staged[dest], args.size, args.fps, count, ordinals)
        frames, _ = inspect_video(staged[dest], args.fps, size=args.size)
        if frames != len(ordinals) or digest(source) != original:
            raise ValueError("frame count mismatch or original take changed")
        info = dict(source=source.relative_to(root).as_posix(), source_sha256=original,
                    source_frames=count, source_fps=str(rate), source_size=size,
                    picture=args.out, sha256=digest(staged[dest]), size=args.size, fps=args.fps,
                    frames=frames, dropped=count-len(set(ordinals)), pins=locations,
                    silent=True, needs_visual_review=True)
        staged[receipt].write_bytes(encoded(dict(info, source_ordinals=ordinals)))
    return dict(info, receipt=receipt.relative_to(root).as_posix())
