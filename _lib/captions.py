"""Build optional WebVTT from the edit clock, without modifying the picture."""
import argparse
from html import escape
import json
import math
from pathlib import Path

from media_tools import stage_outputs


def _time(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"Expected nonnegative seconds, got {value!r}")
    return value


def _label(text):
    if not isinstance(text, str) or not text.strip() or "\0" in text:
        raise ValueError("Expected a nonempty caption")
    # No markup or new cue blocks from the payload. Preserve authored line breaks.
    return "\n".join(escape(line.strip(), quote=False) for line in text.splitlines() if line.strip())


def _stamp(ms):
    minutes, tail = divmod(ms, 60_000)
    hours, minutes = divmod(minutes, 60)
    seconds, millis = divmod(tail, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{millis:03}"


def webvtt(timeline: dict, sounds: list | None = None) -> str:
    """Keep dialogue overlaps, adding only explicitly authored sound labels."""
    if not isinstance(timeline, dict) or (sounds is not None and not isinstance(sounds, list)):
        raise ValueError("Expected a timeline object and an optional list of sounds")
    duration = _time(timeline.get("durationSec", timeline.get("total_duration_s")))
    rows = []

    def add(start, end, payload):
        a, b = round(_time(start) * 1000), round(_time(end) * 1000)
        if a >= b or end > duration + 1e-9:
            raise ValueError(f"Invalid caption interval {start}..{end} in {duration}s")
        rows.append((a, b, payload))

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
        for item in timeline[key]:
            if not isinstance(item, dict):
                raise ValueError("Expected caption object")
            start = _time(item.get(first))
            if start < previous:
                raise ValueError(f"Caption starts out of order at {start}s")
            previous = start
            prefix = f"【{_label(item['speaker'])}】" if "speaker" in item else ""
            add(start, item.get(last), prefix + _label(item.get("text")))

    for sound in sounds or []:
        if not isinstance(sound, dict):
            raise ValueError("Expected sound object")
        if set(sound) == {"event", "duration_s", "text"}:
            events, name = timeline.get("events"), sound["event"]
            if not isinstance(events, dict) or not isinstance(name, str) or name not in events:
                raise ValueError(f"Missing sound event {name!r}")
            start = _time(events[name])
            end = start + _time(sound["duration_s"])
        elif set(sound) == {"t0", "t1", "text"}:
            start, end = sound["t0"], sound["t1"]
        else:
            raise ValueError("Use event + duration_s or t0 + t1 with sound text")
        add(start, end, f"［{_label(sound['text'])}］")

    if not rows:
        raise ValueError("No captions. Supply timed text or describe the relevant sounds.")
    rows.sort(key=lambda row: row[0])
    return "WEBVTT\n\n" + "".join(
        f"{_stamp(a)} --> {_stamp(b)}\n{payload}\n\n" for a, b, payload in rows
    )


def export(timeline: Path, output: Path, sounds: Path | None = None, *, replace=False):
    if output.suffix.lower() != ".vtt" or any(
        output.resolve() == src.resolve() for src in (timeline, sounds) if src is not None
    ):
        raise ValueError("Pick a separate .vtt destination")
    labels = json.loads(sounds.read_text(encoding="utf-8-sig")) if sounds else []
    if labels is None:
        raise ValueError("Expected a list of sound labels")
    text = webvtt(json.loads(timeline.read_text(encoding="utf-8-sig")), labels)
    with stage_outputs([output], replace=replace) as files:
        files[output].write_text(text, encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sounds", type=Path, help="JSON list of narrative sounds")
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    try:
        export(args.timeline, args.output, args.sounds, replace=args.replace)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
