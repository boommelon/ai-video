"""The two edits of the same action. No media or optional imports at plan time."""

import argparse
import json
from pathlib import Path
import sys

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


def main(short=False):
    parser = argparse.ArgumentParser(description=__doc__)
    task = parser.add_mutually_exclusive_group()
    task.add_argument("--plan", action="store_true", help="print the edit without reading media")
    task.add_argument("--compare", action="store_true", help="only make a before/after contact sheet")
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
        cut = plan(short, study=args.study, hit_source=args.hit_source)
        poses = {f"{name} F{int(k)}": cut.locate(name, int(k)) for name, k in args.keep}
    except ValueError as exc:
        parser.error(str(exc))
    if args.plan:
        print(json.dumps(dict(cut.summary(), contact=args.contact, poses=poses), indent=2))
        return

    try:
        import render_cut
    except ModuleNotFoundError as exc:
        parser.error(f"{exc}. Install numpy, scipy, Pillow, imageio-ffmpeg and opencv-python-headless")
    prefix = "short_" if short else ""
    if args.compare:
        render_cut.compare(cut, args.contact, prefix, poses)
    else:
        render_cut.preflight(cut)
        if args.mix is None:
            # Legacy commands build a fresh mix. Importing an editor never does.
            if short:
                from rock import build
            else:
                from mix import build
            args.mix = build(cut)
        render_cut.encode(cut, args.contact, prefix, args.mix, "review" if args.study else "out", poses)
