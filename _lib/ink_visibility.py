"""Opt-in review of actual ink under source-over compositing.

Submit post-transform, *unclipped* alpha masks in drawing order, back to front.
Use uint8 (0..255, including PIL L), bool or float (0..1), shape (h, w).
Clip and safe rectangles are absolute pixel (left, top, right, bottom), half open.
Supply a new clip per frame as needed. Use separate IDs across scenes.

    audit = InkAudit((1080, 1920), safe=(0, 0, 918, 1536))
    audit.add(4, [Layer("word", glyph, 30, 80, protect=True),
                  Layer("panel", fill, opacity=0.75)])
    print(audit.report())

Ratios are fractions of the original mask's alpha mass. Safe area checks use
surviving ink only. Protect only during required reading intervals. No preset,
colour/contrast test, codec simulation or inference about unsubmitted layers.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from numbers import Integral, Real
from typing import Iterable

import numpy as np

Box = tuple[int, int, int, int]


@dataclass(frozen=True)
class Layer:
    id: str
    mask: object
    x: int = 0
    y: int = 0
    protect: bool = False
    clip: Box | None = None
    opacity: float = 1.0


def _integer(n):
    if isinstance(n, bool) or not isinstance(n, Integral):
        raise ValueError("integer pixel/frame coordinate required")
    return int(n)


def _box(coords):
    x, y, r, b = map(_integer, coords)
    if x > r or y > b:
        raise ValueError("inverted xyxy rectangle")
    return x, y, r, b


def _intersection(a, b):
    x, y, r, d = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return (x, y, r, d) if x < r and y < d else None


def _slice(origin, rect):
    x, y = origin[:2]
    return np.s_[rect[1]-y:rect[3]-y, rect[0]-x:rect[2]-x]


def _bounds(mask):
    """Tight bounds without allocating indices for every covered pixel."""
    rows = np.flatnonzero(mask.any(axis=1))
    if rows.size:
        cols = np.flatnonzero(mask.any(axis=0))
        return int(cols[0]), int(rows[0]), int(cols[-1])+1, int(rows[-1])+1


def _prepare(layer, canvas):
    x, y = _integer(layer.x), _integer(layer.y)
    clip = canvas if layer.clip is None else _box(layer.clip)
    if not isinstance(layer.opacity, Real) or not 0 <= layer.opacity <= 1:
        raise ValueError(f"{layer.id}: opacity must be in [0,1]")
    mask = np.asarray(layer.mask)
    if mask.ndim != 2 or not mask.size:
        raise ValueError(f"{layer.id}: expected a non-empty 2D alpha mask")
    if mask.dtype.kind == "f":
        if not (0 <= mask.min() and mask.max() <= 1):
            raise ValueError(f"{layer.id}: alpha must be in [0,1]")
    elif mask.dtype not in (np.uint8, np.bool_):
        raise ValueError(f"{layer.id}: expected bool, uint8 or floating point mask")

    # Drop empty padding before allocating scratch arrays. Keep offscreen ink
    # in the denominator even when no drawable rectangle survives.
    bounds = _bounds(mask)
    if not bounds:
        return layer.id, None, None, None, 0.
    a, b, r, d = bounds
    ink = mask[b:d, a:r].astype(np.float64, copy=False)
    if mask.dtype == np.uint8:
        ink /= 255
    rect = x+a, y+b, x+r, y+d
    draw = _intersection(rect, clip)
    return layer.id, ink, rect, draw and _intersection(draw, canvas), float(layer.opacity)


def _measure(target, above, safe):
    _, raw, rect, draw, opacity = target
    if raw is None:
        return 0., [("empty", 1., None, [])]
    total = float(raw.sum())
    findings = []

    def loss(code, delta, blockers=()):
        bounds = _bounds(delta)
        if bounds:
            box = [v + rect[i % 2] for i, v in enumerate(bounds)]
            findings.append((code, float(delta.sum()) / total, box, list(blockers)))

    ink = np.zeros_like(raw)
    if draw:
        inside = _slice(rect, draw)
        ink[inside] = raw[inside]
    if draw != rect:
        loss("clipped", raw - ink)
    if opacity < 1:
        loss("faded", ink * (1 - opacity))
        ink *= opacity

    remaining = ink.copy()
    blockers = []
    # Frontmost first, so an already obscured layer gets no credit for the
    # occlusion. Each pixel keeps the product of all upper transmittances.
    for name, mask, origin, window, alpha in reversed(above):
        if not (draw and window and alpha):
            continue
        hit = _intersection(draw, window)
        if hit:
            pixels = remaining[_slice(rect, hit)]
            blocked = pixels * mask[_slice(origin, hit)] * alpha
            if blocked.any():
                blockers.append(name)
                pixels -= blocked
    if blockers:
        loss("occluded", ink - remaining, blockers)
    visible = float(remaining.sum()) / total
    if safe and draw and visible:
        inside = _intersection(draw, safe)
        if inside != draw:
            if inside:
                remaining[_slice(rect, inside)] = 0
            loss("unsafe", remaining)
    return visible, findings


class InkAudit:
    """Stream frames in increasing order. Reports keep no image data."""

    def __init__(self, canvas: tuple[int, int], *, safe: Box | None = None):
        self.canvas = _box((0, 0, *canvas))
        self.safe = None if safe is None else _box(safe)
        if min(self.canvas[2:]) <= 0 or (self.safe and _intersection(self.canvas, self.safe) != self.safe):
            raise ValueError("positive canvas and nonempty safe area within it required")
        self._last = -1
        self._frames = 0
        self._objects = {}
        self._recent = {}
        self._warnings = []

    def add(self, frame: int, layers: Iterable[Layer], *, expected: Iterable[str] = ()):
        """Also protect expected IDs and flag them if omitted from this frame."""
        frame = _integer(frame)
        if frame <= self._last:
            raise ValueError("frames must be nonnegative and strictly increasing")
        if isinstance(expected, str):
            raise ValueError("pass an iterable of IDs, e.g. expected=['word']")
        layers = list(layers)
        names = [layer.id for layer in layers]
        required = list(expected)
        if not all(isinstance(n, str) and n.strip() for n in names + required):
            raise ValueError("nonempty string IDs required")
        if len(set(names)) != len(names):
            raise ValueError("duplicate layer ID in frame")
        stack = [_prepare(layer, self.canvas) for layer in layers]
        for i, layer in enumerate(layers):
            if layer.protect or layer.id in required:
                self._record(frame, layer.id, *_measure(stack[i], stack[i+1:], self.safe))
        for name in sorted(set(required) - set(names)):
            self._record(frame, name, 0., [("missing", 1., None, [])])
        self._last = frame
        self._frames += 1

    def _record(self, frame, name, visible, findings):
        obj = self._objects.setdefault(name, dict(frames=0, hidden_frames=0,
                                                  min_visible=visible, worst_frame=frame))
        obj["frames"] += 1
        obj["hidden_frames"] += int(visible == 0)
        if visible < obj["min_visible"]:
            obj.update(min_visible=visible, worst_frame=frame)
        for code, fraction, box, blockers in findings:
            row = self._recent.get((name, code))
            if row is None or row["end"] != frame:
                row = dict(id=name, code=code, start=frame, fraction=-1.)
                self._recent[name, code] = row
                self._warnings.append(row)
            row["end"] = frame + 1
            if fraction > row["fraction"]:
                row.update(fraction=fraction, worst_frame=frame, box_xyxy=box, blocked_by=blockers)

    def report(self):
        """JSON-ready snapshot. Each warning spans [start,end), details at worst_frame."""
        return dict(canvas=list(self.canvas[2:]), safe=list(self.safe) if self.safe else None,
                    frames=self._frames, objects=deepcopy(self._objects), warnings=deepcopy(self._warnings))
