"""Opt-in, sample-aligned foley for contacts measured on the picture timeline.

Each event supplies object, ordinal, frame, kind, gain, pan, audible and source.
Object + ordinal identifies one contact across all shots. The optional merge
label groups only events on the same frame. Missing and muted events cannot
win a group. Rank by the peak of the usable mono signal after gain, first
event wins ties. No automatic merging, cut adjustment, ducking or limiting.

The caller supplies float PCM at one sample rate, with mono sample zero at
contact. The dry stereo duration is the picture duration. Measure loudness and
true peak separately on each final encode.
"""
from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from math import isfinite, sqrt
from numbers import Integral, Real

import numpy as np


def _name(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} requires a nonempty string")
    return value


def _number(value, field, *, integer=False):
    if isinstance(value, bool) or not isinstance(value, Integral if integer else Real):
        raise ValueError(f"invalid {field}")
    if integer:
        return int(value)
    if not isfinite(value):
        raise ValueError(f"nonfinite {field}")
    return float(value)


def _pcm(values, field, *, stereo=False):
    a = np.asarray(values)
    shape_ok = a.ndim == 2 and a.shape[1] == 2 if stereo else a.ndim == 1
    if not shape_ok or a.dtype.kind != "f" or not a.size:
        raise ValueError(f"{field} requires nonempty {'stereo' if stereo else 'mono'} float PCM")
    a = a.astype(np.float64, copy=False)
    if not np.isfinite(a).all():
        raise ValueError(f"{field} contains nonfinite PCM")
    return a


def _event(raw):
    if not isinstance(raw, Mapping):
        raise ValueError("expected a contact mapping")
    e = dict(raw)
    for field in ("object", "kind", "source"):
        _name(e.get(field), field)
    if "merge" in e:
        _name(e["merge"], "merge")
    for field in ("ordinal", "frame"):
        e[field] = _number(e.get(field), field, integer=True)
        if e[field] < 0:
            raise ValueError(f"negative {field}")
    for field in ("gain", "pan"):
        e[field] = _number(e.get(field), field)
    if e["gain"] < 0 or not -1 <= e["pan"] <= 1:
        raise ValueError("requires gain >= 0 and pan in [-1,1]")
    if not isinstance(e.get("audible"), (bool, np.bool_)):
        raise ValueError("audible must be boolean")
    e["audible"] = bool(e["audible"])
    return e


def mix(dry, events, sounds, *, fps, sr):
    """Return (unclipped float64 stereo copy, JSON-ready rows in input order).

    Frame zero maps to sample zero. Round each absolute contact to the nearest
    sample (ties to even). Pan is equal power, -1 hard left and +1 hard right.
    length and tail_trimmed count samples used and cut off for a mixed voice.
    Both are zero for events that did not enter the mix.
    """
    sr = _number(sr, "sr", integer=True)
    if sr <= 0 or _number(fps, "fps") <= 0:
        raise ValueError("positive sr and fps required")
    step = sr / Fraction(str(fps))
    stereo = _pcm(dry, "dry", stereo=True).copy()
    bank = {_name(k, "kind"): _pcm(v, k) for k, v in sounds.items()}
    seen, groups, rows = {}, {}, []

    for raw in events:
        e = _event(raw)
        key = e["object"], e["ordinal"]
        sample = round(e["frame"] * step)
        row = dict(e, sample=sample, length=0, tail_trimmed=0, status="mixed")
        rows.append(row)
        if key in seen:
            if seen[key] != e:
                raise ValueError(f"conflicting contact {key!r}")
            row["status"] = "duplicate"
            continue
        seen[key] = e
        if not e["audible"] or e["gain"] == 0:
            row["status"] = "muted"
        elif e["kind"] not in bank:
            row["status"] = "missing"
        elif sample >= len(stereo):
            row["status"] = "out_of_range"
        else:
            usable = bank[e["kind"]][:len(stereo)-sample]
            peak = float(np.abs(usable).max()) * e["gain"]
            if not isfinite(peak):
                raise ValueError(f"contact {key!r} overflows float PCM")
            if peak == 0:
                row["status"] = "muted"
            elif "merge" in e:
                group = e["frame"], e["merge"]
                winner = groups.get(group)
                if winner and winner[0] >= peak:
                    row["status"] = "merged"
                else:
                    if winner:
                        winner[1]["status"] = "merged"
                    groups[group] = peak, row

    for row in rows:
        if row["status"] != "mixed":
            continue
        start, pan = row["sample"], row["pan"]
        sound = bank[row["kind"]]
        n = min(len(sound), len(stereo) - start)
        gains = np.array([sqrt((1-pan)/2), sqrt((1+pan)/2)]) * row["gain"]
        try:
            with np.errstate(over="raise", invalid="raise"):
                stereo[start:start+n] += sound[:n, None] * gains
        except FloatingPointError as error:
            raise ValueError("mixed signal overflows float PCM") from error
        row.update(length=n, tail_trimmed=len(sound)-n)
    return stereo, rows
