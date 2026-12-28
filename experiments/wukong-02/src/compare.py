"""Compare two sets of render.py test PNGs without cropping the frame."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def compare(before, after, frames, output):
    cols = len(frames)
    w, h, line = 270, 480, 38
    panel = Image.new("RGB", (cols * w, 2 * (h + line)), "#112034")
    text = ImageDraw.Draw(panel)
    for row, (label, folder) in enumerate([("A", before), ("B", after)]):
        for col, frame in enumerate(frames):
            x, y = w * col, (h + line) * row
            with Image.open(folder / f"test{frame}.png") as im:
                if im.width * h != im.height * w:
                    raise ValueError("expected 9:16 frame")
                panel.paste(im.resize((w, h), Image.Resampling.LANCZOS), (x, y + line))
            text.text((x + 12, y + 8), f"{label}   /   F{frame:03}", fill="#fcdd93", font_size=17)
    with output.open("xb") as out:
        panel.save(out, format="PNG")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("frames", nargs="+", type=int)
    args = parser.parse_args()
    compare(args.before, args.after, args.frames, args.output)
