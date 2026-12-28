"""Opt-in geometric review and foley cues. Never renders, mixes or edits a plan."""
import argparse
import json
from math import isfinite
from pathlib import Path

# Same vocabulary as _lib/soundscape_v44.synth_sfx. Test against source without importing DSP.
KINDS = {"dolly_airflow", "servo_microstep", "morph_elastic_charge", "data_stream_grains",
         "riser_sweep", "sub_boom", "whip_whoosh", "paper_rip", "shutter_slam"}
EDGES = {"left": (0, 0), "right": (0, 1), "cx": (0, .5),
         "top": (1, 0), "bottom": (1, 1), "cy": (1, .5)}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def number(v):
    return type(v) in (float, int) and isfinite(v)


def valid_box(b):
    return len(b) == 4 and all(map(number, b)) and min(b[2:]) > 0


def validate(data):
    w, h = data["canvas"]
    check(valid_box([0, 0, w, h]), "invalid canvas")
    check(number(data["fps"]) and data["fps"] > 0, "invalid fps")
    check(type(data["frames"]) is int and data["frames"] > 0, "invalid frames")
    ids = set()
    for t in data["tracks"]:
        name = t["id"]
        check(isinstance(name, str) and name and name not in ids, "invalid/duplicate track")
        ids.add(name)
        check(t["role"] in ("actor", "solid", "text", "peak"), f"{name}: unknown role")
        check("clip" not in t or valid_box(t["clip"]), f"{name}: invalid clip")
        check(t["keys"], f"{name}: no keys")
        prev = -1
        for f, *box in t["keys"]:
            check(type(f) is int and prev < f < data["frames"], f"{name}: invalid key frame")
            check(valid_box(box), f"{name}: invalid geometry")
            prev = f
    names = set()
    for r in data.get("rules", []):
        name = r["id"]
        check(isinstance(name, str) and name and name not in names, "invalid/duplicate rule")
        names.add(name)
        check(r["track"] in ids, f"{name}: unknown track")
        check(r["kind"] in KINDS, f"{name}: unsupported sound")
        check(r["edge"] in EDGES and number(r["at"]), f"{name}: invalid crossing")
        check(type(r["direction"]) is int and r["direction"] in (1, -1), f"{name}: direction")
        check(number(r["gain"]) and r["gain"] >= 0, f"{name}: invalid gain")
        gap = r.get("gap_frames", 0)
        check(type(gap) is int and gap >= 0, f"{name}: invalid gap_frames")


def boxes(keys):
    """Inclusive global keyframes. Use exact key values on the boundaries."""
    for (start, *a), (end, *b) in zip(keys, keys[1:]):
        for frame in range(start, end):
            u = (frame - start) / (end - start)
            yield [x + (y - x) * u for x, y in zip(a, b)]
    yield keys[-1][1:]


def rect(box):
    x, y, w, h = box
    return x, y, x + w, y + h


def intersection(a, b):
    x, y, r, d = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    if x < r and y < d:
        return x, y, r, d


def area(a):
    return (a[2] - a[0]) * (a[3] - a[1])


def difference(a, mask):
    """Disjoint exposed strips. Overlapping masks cannot hide the same area twice."""
    hit = intersection(a, mask)
    if not hit:
        yield a
        return
    x, y, r, d = a
    left, top, right, bottom = hit
    for strip in ((x, y, r, top), (x, bottom, r, d),
                  (x, top, left, bottom), (right, top, r, bottom)):
        if area(strip) > 0:
            yield strip


def visibility(data, raw):
    canvas = (0, 0, *data["canvas"])
    masks, visible = [], {}
    for t in reversed(data["tracks"]):
        name = t["id"]
        if name not in raw:
            continue
        box = intersection(rect(raw[name]), canvas)
        if box and "clip" in t:
            box = intersection(box, rect(t["clip"]))
        if not box:
            continue
        pieces, blocked = [box], []
        for other, mask in masks:
            if any(intersection(p, mask) for p in pieces):
                blocked.append(other)
                pieces = [piece for p in pieces for piece in difference(p, mask)]
        if t["role"] == "solid":
            masks.append((name, box))
        if pieces or t["role"] == "peak":
            visible[name] = (box, pieces, tuple(blocked))
    return visible


def findings(raw, live, roles):
    texts = []
    for name, (box, pieces, blocked) in live.items():
        total = area(rect(raw[name]))
        if roles[name] == "peak" and blocked:
            yield "peak_hidden", (name, *blocked), 1 - sum(map(area, pieces)) / area(box), box
        if roles[name] not in ("text", "peak") or not pieces:
            continue
        if roles[name] == "text":
            if area(box) < total * (1 - 1e-9):
                yield "text_clipped", (name,), 1 - area(box) / total, box
            if blocked:
                yield "text_fragment", (name, *blocked), 1 - sum(map(area, pieces)) / area(box), box
        for other, exposed in texts:
            overlaps = [hit for a in exposed for b in pieces if (hit := intersection(a, b))]
            if overlaps:
                fraction = sum(map(area, overlaps)) / min(sum(map(area, exposed)), sum(map(area, pieces)))
                code = "text_overlap" if roles[name] == "text" else "peak_label_overlap"
                yield code, (other, name), fraction, max(overlaps, key=area)
        if roles[name] == "text":
            texts.append((name, pieces))


def side(box, rule):
    axis, u = EDGES[rule["edge"]]
    return (box[axis] + u * box[axis + 2] - rule["at"]) * rule["direction"]


def inspect_trace(data):
    validate(data)
    streams = {t["id"]: boxes(t["keys"]) for t in data["tracks"]}
    roles = {t["id"]: t["role"] for t in data["tracks"]}
    previous, last, recent = {}, {}, {}
    warnings, events, suppressed = [], [], []
    for frame in range(data["frames"]):
        raw = {t["id"]: next(streams[t["id"]]) for t in data["tracks"]
               if t["keys"][0][0] <= frame <= t["keys"][-1][0]}
        live = visibility(data, raw)
        for code, ids, fraction, box in findings(raw, live, roles):
            row = recent.get((code, ids))
            if not row or row["end"] != frame:
                row = dict(code=code, ids=list(ids), start=frame, fraction=-1)
                recent[code, ids] = row
                warnings.append(row)
            row["end"] = frame + 1
            if fraction > row["fraction"]:
                row.update(fraction=fraction, worst_frame=frame, box_xyxy=list(box))
        for r in data.get("rules", []):
            key, name = r["id"], r["track"]
            if name not in raw or name not in previous:
                continue
            if not side(previous[name], r) < 0 <= side(raw[name], r):
                continue
            reason = None
            if name not in live or not live[name][1]:
                reason = "hidden"
            elif key in last and frame - last[key] < r.get("gap_frames", 0):
                reason = "gap_frames"
            elif r["gain"] == 0:
                reason = "muted"
            if reason:
                suppressed.append(dict(rule=key, frame=frame, reason=reason))
                continue
            events.append(dict(frame=frame, t_peak=frame / data["fps"], source=name, rule=key,
                               kind=r["kind"], gain=r["gain"]))
            last[key] = frame
        previous = raw
    return dict(fps=data["fps"], frames=data["frames"], events=events,
                warnings=warnings, suppressed=suppressed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    try:
        report = inspect_trace(json.loads(args.trace.read_text(encoding="utf-8-sig")))
    except (ValueError, TypeError, KeyError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
