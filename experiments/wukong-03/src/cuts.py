"""The two edits of the same action. No media or optional imports at plan time."""

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "_lib"))
from action_cut import Cut, Span

CONTACT = (0.735, 0.347)  # Historical mark in the uncropped 9:16 source, not a detector.


def plan(short=False, *, study=False, hit_source=0):
    if study and short:
        raise ValueError("the 49-frame hood study belongs to the long cut")
    # The short cut eases back to real time before impact. Keep actual sampling,
    # including round-to-even, rather than the old unused RATE2 constant.
    approach = (
        (Span("approach", "raw_s2", 32, 32, 1.25), Span("brace", "raw_s2", 72, 14))
        if short
        else (Span("approach", "raw_s2", 26, 44, 1.20),)
    )
    return Cut(
        24,
        (
            Span("launch", "raw_s1", 8, 50, 1.25),
            *approach,
            Span("contact", "raw_s3", hit_source, 3, freeze=True, transient=True),
            Span("recoil", "raw_s3", hit_source + 1, 66, 1.46),
            Span("resolve", "raw_s4", 3, 54, 1.75)
            if short
            else Span("resolve", "hood_study" if study else "raw_s4", 0, 49),
            Span("black", "black", 0, 3 if short else 4, freeze=True),
        ),
    )


def variant(base, *, readable=False, rescue=()):
    """Keep cut points, sound cues and source endpoints identical to the base."""
    pins = list(rescue)
    if readable:
        recoil = next(s for s in base.spans if s.name == "recoil")
        first = recoil.native_head(6)
        pins.extend((first.source, k) for k in first.sampling[:6])
        base = replace(base, spans=tuple(first if s == recoil else s for s in base.spans))
    return base.rescue(pins) if pins else base, pins


def changes(base, cut):
    return [
        {"frame": i, "source": span.source, "before": a, "after": b}
        for i, ((span, _, a), (_, _, b)) in enumerate(zip(base.samples(), cut.samples(), strict=True))
        if a != b
    ]


def metadata(cut, contact, prefix, poses, *, base=None, clean=False):
    events = dict(cut.summary(), contact=contact, poses=poses)
    if base is not None:
        # Show the tradeoff. A preserved pose can displace a different frame.
        was = {(s.source, k) for s, _, k in base.samples()}
        now = {(s.source, k) for s, _, k in cut.samples()}
        events.update(
            clean_impact=clean,
            changes=changes(base, cut),
            prefix=prefix,
            gained=sorted(now - was),
            lost=sorted(was - now),
        )
    return events


def main(short=False):
    parser = argparse.ArgumentParser(description=__doc__)
    task = parser.add_mutually_exclusive_group()
    task.add_argument("--plan", action="store_true", help="print the edit without reading media")
    task.add_argument("--compare", action="store_true", help="only make a before/after contact sheet")
    task.add_argument(
        "--verify", action="store_true", help="verify a completed export against this exact edit"
    )
    parser.add_argument("--study", action="store_true", help="replace S4 with the long-cut hood study")
    parser.add_argument(
        "--contact",
        nargs=2,
        type=float,
        default=CONTACT,
        metavar=("X", "Y"),
        help="normalized contact point from the top left",
    )
    parser.add_argument("--hit-source", type=int, default=0, help="first contact frame in raw_s3")
    parser.add_argument(
        "--rescue",
        nargs=2,
        action="append",
        default=[],
        metavar=("SOURCE", "FRAME"),
        help="retime within this shot to keep a skipped pose, repeat for multiple poses",
    )
    parser.add_argument(
        "--clean-impact",
        action="store_true",
        help="keep the contact hold but remove ink, punch-in and camera shake",
    )
    parser.add_argument(
        "--readable",
        action="store_true",
        help="clean impact and play the first six recoil frames at 1x",
    )
    parser.add_argument(
        "--keep",
        nargs=2,
        action="append",
        default=[],
        metavar=("SOURCE", "FRAME"),
        help="fail if an annotated source pose is cut or skipped, repeat for more poses",
    )
    parser.add_argument("--mix", type=Path, help="use an existing 48 kHz stereo WAV")
    args = parser.parse_args()
    if not all(0 <= value < 1 for value in args.contact):
        parser.error("contact coordinates must be in [0, 1)")
    try:
        base = plan(short, study=args.study, hit_source=args.hit_source)
        cut, pins = variant(base, readable=args.readable, rescue=[(name, int(k)) for name, k in args.rescue])
        poses = {f"{name} F{int(k)}": cut.locate(name, int(k)) for name, k in [*pins, *args.keep]}
    except ValueError as exc:
        parser.error(str(exc))
    clean = args.readable or args.clean_impact
    prefix = "short_" if short else ""
    if args.readable:
        prefix += "readable_"
    elif clean:
        prefix += "clean_"
    if args.rescue:
        prefix += "rescue_"
    original = base if clean or args.rescue else None
    if args.plan:
        events = metadata(cut, args.contact, prefix, poses, base=original, clean=clean)
        print(json.dumps(events, indent=2))
        return
    if original is not None and not args.compare and args.mix is None:
        parser.error("use --mix with a reviewed WAV for alternate edits, or --compare for a silent sheet")

    try:
        import render_cut
    except ModuleNotFoundError as exc:
        parser.error(f"{exc}. Install numpy, scipy, Pillow, imageio-ffmpeg and opencv-python-headless")
    folder = "review" if args.study else "out"
    if args.verify:
        mix = args.mix or Path("rockmix.wav" if short else "premix.wav")
        receipt = render_cut.Receipt(cut, args.contact, clean, prefix, Path(folder), mix)
        try:
            print(json.dumps(receipt.verify(), indent=2))
        except (ValueError, OSError, RuntimeError) as exc:
            parser.error(str(exc))
    elif args.compare:
        render_cut.compare(cut, args.contact, prefix, poses, base=original, clean=clean)
    else:
        inputs = render_cut.source_hashes(cut)
        render_cut.preflight(cut)
        if args.mix is None:
            # Legacy commands build a fresh mix. Importing an editor never does.
            if short:
                from rock import build
            else:
                from mix import build
            args.mix = build(cut)
        render_cut.encode(
            cut,
            args.contact,
            prefix,
            args.mix,
            folder,
            poses,
            base=original,
            clean=clean,
            inputs=inputs,
        )
