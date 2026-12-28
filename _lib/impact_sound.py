"""Deterministic contact foley from picture-space events. See docs/IMPACT_SOUND.md."""
from collections.abc import Mapping
from fractions import Fraction
from math import isfinite, sqrt
from numbers import Integral, Real
from zlib import crc32

import numpy as np

if __package__:
    from .contact_mix import mix
else:
    from contact_mix import mix


# Inharmonic modes (Hz, relative amplitude, e-folding seconds), texture band (Hz).
_SURFACES = {
    "wood": (((335, .82, .039), (873, .66, .026), (1971, .43, .014),
              (3541, .22, .008)), (340, 3600)),
    "metal": (((794, .38, .109), (1731, .62, .128), (2683, .64, .087),
               (2791, .38, .074), (4271, .55, .055), (6547, .32, .032)), (1250, 8700)),
    "cloth": (((123, .60, .015), (226, .28, .011), (513, .14, .006)), (100, 1450)),
}
_NORMAL_FRACTION = {"miss": 0., "slide": 0., "block": .96, "hit": 1., "land": 1.}
_CEILING = .8


def _number(x, field, integer=False):
    if isinstance(x, bool) or not isinstance(x, Integral if integer else Real) or not isfinite(x):
        raise ValueError(f"invalid {field}")
    return int(x) if integer else float(x)


def _event(raw, frames, step):
    if not isinstance(raw, Mapping):
        raise ValueError("expected an event mapping")
    e = {k: raw.get(k) for k in ("id", "kind", "material")}
    e["contact_id"] = raw.get("contact_id", e["id"])
    if any(not isinstance(x, str) or not x.strip() for x in e.values()):
        raise ValueError("id, contact_id, kind and material require nonempty strings")
    kind = e["kind"]
    if kind not in _NORMAL_FRACTION or e["material"] not in _SURFACES:
        raise ValueError("unknown kind or material")
    f = _number(raw.get("frame"), "frame", True)
    d = _number(raw.get("duration_frames"), "duration_frames", True)
    speed = _number(raw.get("speed"), "speed")
    pan = _number(raw.get("pan"), "pan")
    normal = _number(raw.get("normal_speed", speed * _NORMAL_FRACTION[kind]), "normal_speed")
    if not 0 <= f < frames or d < 1:
        raise ValueError("frame outside picture or nonpositive duration_frames")
    if speed <= 0 or abs(normal) > speed or abs(pan) > 1:
        raise ValueError("require speed > 0, abs(normal_speed) <= speed and abs(pan) <= 1")
    slip = speed * sqrt(max(0., 1. - (normal / speed)**2))
    return dict(e, frame=f, duration_frames=d, sample=round(f * step),
                end_sample=round(min(frames, f + d) * step), pan=pan, speed=speed,
                normal_speed=normal, slip_speed=slip)


def _runs(events):
    """Preserve independent strikes. Stitch overlapping/touching observations of a hold."""
    runs, active, seen = [], {}, {}
    for e in sorted(events, key=lambda e: (e["frame"], e["id"])):
        key = e["contact_id"], e["frame"]
        if key in seen:
            if seen[key] != e:
                raise ValueError(f"conflicting observations for {key!r}")
            e["status"] = "duplicate"
            continue
        seen[key] = e.copy()
        prior = active.pop(e["contact_id"], None)
        if prior and e["sample"] <= prior["end"]:
            first = prior["points"][0]
            if (e["kind"] in ("block", "slide") and e["kind"] == first["kind"]
                    and e["material"] == first["material"]
                    and e["normal_speed"] >= 0):
                prior["points"].append(e)
                prior["end"] = max(prior["end"], e["end_sample"])
                active[e["contact_id"]] = prior
                e["status"] = "continued"
                continue
            # Separation or a changed contact supersedes a predicted hold.
            prior["end"] = e["sample"]
        if e["kind"] == "miss" or e["normal_speed"] < 0:
            e["status"] = "miss" if e["kind"] == "miss" else "separating"
            continue
        run = dict(points=[e], end=e["end_sample"])
        runs.append(run)
        active[e["contact_id"]] = run
        e["status"] = "start"
    return runs


def _grain(rng, n, rate, low, high):
    """Windowed bandpass FIR with unit noise gain and a primed noise history."""
    high = min(high, .45 * rate)
    low = min(low, high * .6)
    t = np.arange(-48, 49) / rate
    kernel = (high * np.sinc(2 * high * t) - low * np.sinc(2 * low * t)) * np.hanning(len(t))
    kernel /= np.sqrt(np.sum(kernel**2))
    return np.convolve(rng.standard_normal(n + len(t) - 1), kernel, mode="valid")


def _impact(e, rate, available, rng):
    modes, band = _SURFACES[e["material"]]
    land = e["kind"] == "land"
    damping = {"land": .74, "block": .57, "hit": 1.}[e["kind"]]
    tau = max(max(m[2] for m in modes) * damping, .048 if land else .018)
    length = max(1, round(6 * tau * rate))
    t = np.arange(min(available, length)) / rate
    v = e["normal_speed"]
    drive = v / (v + 3.)
    # Short compression pulse, noisy edge, then the object's free response.
    width = {"metal": .00016, "wood": .00034, "cloth": .0012}[e["material"]]
    pulse = t / (width * (1.3 - .6 * drive))
    x = 1.2 * (1 - pulse**2) * np.exp(-.5 * pulse**2)
    x += (.12 + .23 * drive) * _grain(rng, len(t), rate, *band) * np.exp(-t / (.003 + width * 5))
    for hz, level, decay in modes:
        if hz < .46 * rate:
            brightness = 1. - (.8 - .8 * drive) * min(hz / 2800, 1.)
            x += level * brightness * np.sin(2 * np.pi * hz * t) * np.exp(-t / (decay * damping))
    if land:
        x = .65 * x + 1.15 * np.sin(2 * np.pi * (83 * t - .9 * np.expm1(-90*t))) * np.exp(-t/.048)
    x *= np.minimum(1., (t + 1 / rate) / (.4 * width))
    return .32 * drive * x, length - len(t)


def _friction(points, n, rate, seed):
    """Vary texture with slip and traverse irregularities by distance traveled."""
    i = np.arange(n)
    knots = [e["sample"] - points[0]["sample"] for e in points]
    speeds = np.array([e["slip_speed"] for e in points])
    drive = np.interp(i, knots, speeds / (speeds + 2.))
    low, high = _SURFACES[points[0]["material"]][1]
    # Independent streams keep the preceding texture intact when a cut moves.
    coarse = _grain(np.random.default_rng([seed, 1]), n, rate, low * .4, high * .42)
    fine = _grain(np.random.default_rng([seed, 2]), n, rate, low, high)
    distance = np.cumsum(np.interp(i, knots, np.minimum(speeds, 16.))) / rate
    ridges = distance / .037
    roughness = np.random.default_rng([seed, 3]).uniform(.42, 1.28, int(ridges[-1]) + 2)
    texture = np.interp(ridges, np.arange(len(roughness)), roughness)
    attack = np.minimum(1., i / max(1, min(.014 * rate, n / 3)))
    return .072 * drive * texture * attack * ((1 - drive) * coarse + drive * fine)


def _prepare(events, frames, fps, rate):
    frames = _number(frames, "frames", True)
    rate = _number(rate, "rate", True)
    if frames < 1 or not 0 < _number(fps, "fps") <= rate:
        raise ValueError("require frames > 0 and 0 < fps <= rate")
    step = rate / Fraction(str(fps))
    samples = round(frames * step)
    rows = [_event(e, frames, step) for e in events]
    cues, bank = [], {}

    def add(e, layer, mono, pan, trimmed=0):
        # The last picture sample is silent even when a resonance was cut short.
        fade = min(round(.005 * rate), len(mono) // 3)
        if fade:
            mono[-fade:] *= np.arange(fade - 1, -1, -1) / fade
        key = f"{e['id']}@{e['frame']}/{layer}"
        if key in bank:
            raise ValueError("reuse of id and frame across contacts")
        bank[key] = mono
        cues.append(dict(object=e["contact_id"], ordinal=len(cues), frame=e["frame"],
                         kind=key, gain=1., pan=pan, source=layer, audible=True,
                         id=e["id"], material=e["material"], decay_cut_samples=trimmed))

    for run in _runs(rows):
        points = run["points"]
        e = points[0]
        seed = crc32(f"{e['id']}@{e['frame']}".encode())
        if e["kind"] != "slide" and e["normal_speed"] > 0:
            x, cut = _impact(e, rate, samples - e["sample"], np.random.default_rng(seed))
            add(e, "impact", x, e["pan"], cut)
        if any(p["slip_speed"] > 0 for p in points):
            x = _friction(points, run["end"] - e["sample"], rate, seed)
            pans = [p["pan"] for p in points]
            if min(pans) == max(pans):
                add(e, "friction", x, e["pan"])
            else:
                knots = [p["sample"] - e["sample"] for p in points]
                pan = np.interp(np.arange(len(x)), knots, pans)
                for side, sign in (("left", -1), ("right", 1)):
                    add(e, "friction_" + side, x * np.sqrt((1 + sign * pan) / 2), sign)
    return cues, bank, rows, samples


def dry_stems(events, frames, fps, rate=48000):
    """Return contact_mix cues and replaceable mono PCM keyed by cue['kind']."""
    cues, bank, _, _ = _prepare(events, frames, fps, rate)
    return cues, bank


def render(events, frames, fps, rate=48000):
    """Return float64 stereo PCM and a JSON report. See dry_stems for pre-gain audio."""
    cues, bank, rows, n = _prepare(events, frames, fps, rate)
    pcm, stems = mix(np.zeros((n, 2)), cues, bank, fps=fps, sr=rate)
    for stem in stems:
        stem["peak_sample"] = stem["sample"] + int(np.argmax(np.abs(bank[stem["kind"]])))
    anchors = sorted({s["frame"] for s in stems if s["source"] == "impact" and s["status"] == "mixed"})
    peak = float(np.max(np.abs(pcm)))
    gain = _CEILING / peak if peak > _CEILING else 1.
    pcm *= gain
    return pcm, dict(samples=n, rate=int(rate), fps=str(fps), events=rows, stems=stems,
                     anchors=anchors, peak_before=peak, gain=gain, sample_peak=float(np.max(np.abs(pcm))))
