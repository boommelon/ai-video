"""Render the full shot, a blocking pass or specified frames on a local GPU."""

import argparse
import base64
from contextlib import ExitStack
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC.parents[2] / "_lib"))
from frame_cache import FrameCache, digest
from media_tools import find_ffmpeg, playwright_options

CLOCK = json.loads((SRC / "beats.json").read_text(encoding="utf-8"))
SCRIPTS = [
    "three.min.js",
    "fighter.js",
    "buddha.js",
    "world.js",
    "exchange.js",
    "shot.js",
]
MARKS = [
    0,
    17,
    32,
    40,
    49,
    60,
    68,
    81,
    85,
    94,
    102,
    103,
    104,
    106,
    107,
    108,
    111,
    114,
    119,
    122,
    123,
    124,
    127,
    131,
    134,
    149,
    161,
    176,
    190,
]


def render(
    width, mode, frames, *, blocking=False, lossless=False, alternate=False, cache=None
):
    h = width * 16 // 9
    movie = mode != "test"
    if width < 2 or (movie and (width % 2 or h % 2)):
        raise ValueError("use a positive width giving even dimensions for H.264")
    if not frames or any(f < 0 or f >= CLOCK["frames"] for f in frames):
        raise ValueError("frame numbers must be in [0, 192)")
    if movie and frames != list(range(frames[0], frames[-1] + 1)):
        raise ValueError("use test mode for non-contiguous frames")
    key = ("blocking_" if blocking else "") + mode
    marks = [f for f in frames if not movie or f in MARKS]
    sheet = Image.new("RGB", (5 * 218, max(1, (len(marks) + 4) // 5) * 404), "#11151f")
    data = []
    with TemporaryDirectory(dir=".") as temp, ExitStack() as stack:
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(
            headless=True,
            **playwright_options(pw.chromium),
            args=[
                "--enable-webgl",
                "--ignore-gpu-blocklist",
                "--enable-unsafe-swiftshader",
            ],
        )
        stack.callback(browser.close)
        page = browser.new_page(viewport=dict(width=width, height=h))
        scripts = {name: (SRC / name).read_text(encoding="utf-8") for name in SCRIPTS}
        page.evaluate("b => window.beats = b", CLOCK)
        failures = []
        page.on(
            "console",
            lambda msg: failures.append(msg.text) if msg.type == "error" else None,
        )
        for source in scripts.values():
            page.add_script_tag(content=source)
        options = dict(blocking=blocking, followRetreat=alternate)
        gpu = page.evaluate("args => init(...args)", [width, h, options])
        recipe = dict(
            width=width,
            height=h,
            options=options,
            lossless=lossless,
            clock=CLOCK,
            renderer=digest(__file__),
            browser=browser.version,
            gpu=gpu,
            scripts=scripts,
        )
        store = FrameCache(cache, recipe) if cache else None
        if movie:
            quality = (
                ["-crf", "20", "-maxrate", "3500k", "-bufsize", "2800k"]
                if alternate
                else ["-crf", "15"]
            )
            video = Path(temp) / "picture.mp4"
            cmd = [
                find_ffmpeg(),
                "-v",
                "error",
                "-xerror",
                "-f",
                "image2pipe",
                "-framerate",
                str(CLOCK["fps"]),
                "-i",
                "-",
                "-an",
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                *quality,
                "-movflags",
                "+faststart",
                str(video),
            ]
            enc = stack.enter_context(subprocess.Popen(cmd, stdin=subprocess.PIPE))
        for f in frames:
            saved = store.read(f) if store else None
            if saved:
                state, image = saved
            else:
                state = page.evaluate("args => draw(...args)", [f, lossless])
                if failures:
                    raise RuntimeError(f"F{f}: {failures[-1]}")
                if state["f"] != f:
                    raise ValueError(f"expected F{f}, got {state['f']}")
                image = base64.b64decode(
                    state.pop("frame").split(",")[1], validate=True
                )
                if not image:
                    raise ValueError(f"F{f}: empty frame")
                if store:
                    store.write(state, image)
            data.append(state)
            if movie:
                enc.stdin.write(image)
            if f in marks:
                suffix = ".png" if lossless else ".jpg"
                Path(f"{key}{f}{suffix}").write_bytes(image)
                j = marks.index(f)
                x, y = j % 5 * 218, j // 5 * 404
                with Image.open(io.BytesIO(image)) as frame:
                    sheet.paste(frame.resize((216, 384)), (x, y))
                ImageDraw.Draw(sheet).text((x, y + 384), str(f))
        if movie:
            enc.stdin.close()
            if enc.wait():
                raise RuntimeError("picture encoder failed")
            pair = dict(picture_sha256=digest(video), beats=CLOCK, options=options)
            video.replace(key + ".mp4")
        if store:
            print(f"{store.hits} cached, {len(data) - store.hits} rendered", flush=True)
    if marks:
        sheet.save(key + ".jpg", quality=90)
    trace = Path(key + ".json")
    trace.write_text(json.dumps(data, indent=1, allow_nan=False), encoding="utf-8")
    if movie:
        pair["trace_sha256"] = digest(trace)
        Path(key + ".pair.json").write_text(
            json.dumps(pair, indent=2), encoding="utf-8"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("width", type=int)
    parser.add_argument("mode", help="test for stills, otherwise the output stem")
    parser.add_argument("frames", type=int, nargs="*")
    parser.add_argument(
        "--blocking", action="store_true", help="isolate fighter and palm"
    )
    parser.add_argument(
        "--cache", type=Path, help="resume verified frames from this local folder"
    )
    parser.add_argument(
        "--png", action="store_true", help="lossless transfer from WebGL"
    )
    args = parser.parse_args()
    frames = args.frames or (
        MARKS if args.mode == "test" else list(range(CLOCK["frames"]))
    )
    render(
        args.width,
        args.mode,
        frames,
        blocking=args.blocking,
        lossless=args.png,
        cache=args.cache,
    )


if __name__ == "__main__":
    main()
