"""Timing profiles and a pose budget for *drawn* motion, not for retiming footage."""
from __future__ import annotations

import json
from functools import lru_cache
from math import dist, inf, isfinite
from pathlib import Path


@lru_cache(maxsize=1)
def _profiles():
    return json.loads(Path(__file__).with_name("gesture_curves.json").read_bytes())["progress"]


def phase(t, curve):
    """Progress along a path, independent of its start, end, or duration."""
    if not 0 <= t <= 1:
        raise ValueError("phase outside [0,1]")
    if curve == "linear":
        return t
    if curve == "smooth":
        return t * t * (3 - 2 * t)
    if curve == "minimum_jerk":
        return t**3 * (10 - 15*t + 6*t*t)
    values = _profiles().get(curve)
    if not values:
        raise ValueError(f"unknown timing profile: {curve}")
    x = t * (len(values) - 1)
    i = min(int(x), len(values) - 2)
    return values[i] + (x - i) * (values[i+1] - values[i])


def minimum_drawings(n, pins, max_hold):
    """A drawing cannot span another pin or be held beyond the limit."""
    if type(n) is not int or n < 1 or type(max_hold) is not int or max_hold <= 0:
        raise ValueError("positive frame count and exposure limit required")
    cuts = sorted({0, n-1, *pins})
    if not all(type(f) is int and 0 <= f < n for f in cuts):
        raise ValueError("protected pose outside clip")
    return 1 + sum((b-a+max_hold-1)//max_hold for a,b in zip(cuts,cuts[1:]))


def exposure_keys(points, count, *, pin=(), max_hold=3):
    """Choose exactly count drawings, with the first and last always present.

    points[f] concatenates any screen coordinates the artist wants to preserve.
    The loss is squared displacement from the *last visible drawing*. No speed
    changes or synthetic in-betweens. Every original instant retains its time.
    """
    n = len(points)
    if type(count) is not int or not 1 <= count <= n:
        raise ValueError("drawing count outside clip")
    if type(max_hold) is not int or not 1 <= max_hold <= n:
        raise ValueError("invalid exposure limit")
    if not len(points[0]) or any(len(p) != len(points[0]) or
            any(type(x) not in (int, float) or not isfinite(x) for x in p) for p in points):
        raise ValueError("expected finite equal-length coordinates")
    required = {0, n-1}
    for f in pin:
        if type(f) is not int or not 0 <= f < n:
            raise ValueError(f"invalid protected pose: {f}")
        required.add(f)
    minimum = minimum_drawings(n, required, max_hold)
    if count < minimum:
        raise ValueError(f"need at least {minimum} drawings for protected poses and exposure limit")
    if count == n:
        return list(range(n))
    # Each edge i -> j displays i until j, never across a protected drawing.
    edges = []
    for i, p in enumerate(points):
        loss = 0.
        row = []
        for j in range(i+1, min(n, i+max_hold)+1):
            row.append((j, loss))
            if j in required or j == n:
                break
            loss += dist(p, points[j])**2
        edges.append(row)
    costs = {0: 0.}
    back = []
    for k in range(count):
        nxt, prev = {}, {}
        left = count-k-1
        for start, cost in costs.items():
            for stop, loss in edges[start]:
                if left <= n-stop <= left*max_hold and cost+loss < nxt.get(stop, inf):
                    nxt[stop] = cost+loss
                    prev[stop] = start
        back.append(prev)
        costs = nxt
        if not costs:
            raise ValueError("drawing budget cannot preserve pins and maximum exposure")
    end = n
    result = []
    for prev in reversed(back):
        end = prev[end]
        result.append(end)
    return result[::-1]
