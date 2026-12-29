"""Build optional WebVTT from the edit clock, without modifying the picture."""
import argparse
from html import escape
import json
import math
from pathlib import Path

from caption_layout import Cue, PROFILES, paginate
from edit_map import normalize_timeline
from media_tools import stage_outputs


def _time(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"Expected nonnegative seconds, got {value!r}")
    return value


def _label(text):
    if not isinstance(text, str) or not text.strip() or "\0" in text:
        raise ValueError("Expected a nonempty caption")
    # Escape after wrapping. Measure the display text, not the length of "&amp;".
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def _stamp(ms):
    minutes, tail = divmod(ms, 60_000)
    hours, minutes = divmod(minutes, 60)
    seconds, millis = divmod(tail, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{millis:03}"


def _render(timeline, sounds, layout, stamps):
    """Keep dialogue overlaps, adding only explicitly authored sound labels."""
    if not isinstance(timeline, dict) or (sounds is not None and not isinstance(sounds, list)):
        raise ValueError("Expected a timeline object and an optional list of sounds")
    timeline = normalize_timeline(timeline)
    seconds = timeline.get("durationSec", timeline.get("total_duration_s"))
    if seconds is None:
        frames = timeline.get("durationFrames", timeline.get("total_frames"))
        fps = timeline.get("fps")
        if not all(type(value) is int and value > 0 for value in (frames, fps)):
            raise ValueError("Expected duration in seconds or frame count with fps")
        seconds = frames / fps
    duration = _time(seconds)
    rows = []

    def add(start, end, payload, source, prefix="", keywords=(), sound=False):
        a, b = round(_time(start) * 1000), round(_time(end) * 1000)
        if a >= b or end > duration + 1e-9:
            raise ValueError(f"Invalid caption interval {start}..{end} in {duration}s")
        rows.append(Cue(a, b, payload, source, prefix, keywords, sound))

    sources = []
    for key in ("cues", "subtitles", "dialogue"):
        if not isinstance(timeline.get(key, []), list):
            raise ValueError(f"Expected an array for {key}")
        if timeline.get(key):
            sources.append(key)
    if len(sources) > 1:
        raise ValueError(f"Ambiguous subtitle tracks: {sources}")
    if sources:
        key = sources[0]
        first, last = ("start_s", "end_s") if key == "dialogue" else ("t0", "t1")
        previous = 0
        for i, item in enumerate(timeline[key]):
            if not isinstance(item, dict):
                raise ValueError("Expected caption object")
            start = _time(item.get(first))
            if start < previous:
                raise ValueError(f"Caption starts out of order at {start}s")
            previous = start
            prefix = f"【{_label(item['speaker'])}】" if "speaker" in item else ""
            terms = item.get("keywords", []) if layout else []
            if not isinstance(terms, list):
                raise ValueError(f"{key}[{i}]: expected keyword array")
            add(start, item.get(last), _label(item.get("text")), f"{key}[{i}]", prefix, tuple(terms))

    for i, sound in enumerate(sounds or []):
        if not isinstance(sound, dict):
            raise ValueError("Expected sound object")
        if set(sound) == {"event", "duration_s", "text"}:
            events, name = timeline.get("sound_events", timeline.get("events")), sound["event"]
            if not isinstance(events, dict) or not isinstance(name, str) or name not in events:
                raise ValueError(f"Missing sound event {name!r}")
            start = _time(events[name])
            end = start + _time(sound["duration_s"])
        elif set(sound) == {"t0", "t1", "text"}:
            start, end = sound["t0"], sound["t1"]
        else:
            raise ValueError("Use event + duration_s or t0 + t1 with sound text")
        add(start, end, f"［{_label(sound['text'])}］", f"sounds[{i}]", sound=True)

    if not rows:
        raise ValueError("No captions. Supply timed text or describe the relevant sounds.")
    rows.sort(key=lambda cue: cue.start)
    if layout is None:
        if stamps is not None:
            raise ValueError("Use --layout with --stamps")
        pages = [(cue.start, cue.end, cue.speaker + cue.text, "") for cue in rows]
        report = None
    else:
        pages, report = paginate(rows, layout, stamps)
    text = "WEBVTT\n\n" + "".join(
        f"{_stamp(a)} --> {_stamp(b)}{settings}\n{escape(payload, quote=False)}\n\n"
        for a, b, payload, settings in pages
    )
    return text, report


def webvtt(timeline: dict, sounds: list | None = None, *, layout=None, stamps=None) -> str:
    """Return plain WebVTT by default. Request a layout to paginate long lines."""
    return _render(timeline, sounds, layout, stamps)[0]


def export(timeline: Path, output: Path, sounds: Path | None = None, *, replace=False,
           layout=None, stamps: Path | None = None):
    if output.suffix.lower() != ".vtt" or any(
        output.resolve() == src.resolve() for src in (timeline, sounds, stamps) if src is not None
    ):
        raise ValueError("Pick a separate .vtt destination")
    labels = json.loads(sounds.read_text(encoding="utf-8-sig")) if sounds else []
    if labels is None:
        raise ValueError("Expected a list of sound labels")
    clock = json.loads(stamps.read_text(encoding="utf-8-sig")) if stamps else None
    if stamps and clock is None:
        raise ValueError("Expected character stamps")
    text, report = _render(json.loads(timeline.read_text(encoding="utf-8-sig")), labels, layout, clock)
    with stage_outputs([output], replace=replace) as files:
        files[output].write_text(text, encoding="utf-8", newline="\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sounds", type=Path, help="JSON list of narrative sounds")
    parser.add_argument("--layout", choices=PROFILES, help="Reflow Chinese subtitles for a target aspect")
    parser.add_argument("--stamps", type=Path, help="Optional char_stamps.json for page changes")
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    try:
        report = export(args.timeline, args.output, args.sounds, replace=args.replace,
                        layout=args.layout, stamps=args.stamps)
        if report:
            print(json.dumps(report, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
