"""Offline source inspection and silent motion rehearsals. No scoring or edit decisions."""

import re
import subprocess
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .action_board import PHASES
    from .media_tools import find_ffmpeg
else:
    from action_board import PHASES
    from media_tools import find_ffmpeg


def _decode(path, *output):
    proc = subprocess.run(
        [
            find_ffmpeg(),
            "-nostdin",
            "-hide_banner",
            "-nostats",
            "-xerror",
            "-copyts",
            "-threads",
            "1",
            "-i",
            str(path.resolve()),
            "-map",
            "0:v:0",
            "-fps_mode",
            "passthrough",
            "-threads",
            "1",
            *output,
        ],
        capture_output=True,
        check=False,
    )
    if proc.returncode:
        raise ValueError(proc.stderr[-600:].decode(errors="replace") or "video decode failed")
    return proc.stderr


def count_frames(path, fps, aspect, *, size=None):
    return inspect_video(path, fps, aspect, size=size)[0]


def inspect_video(path, fps, aspect=None, *, size=None):
    """Check the native clock and return frame count and constant raster dimensions."""
    # Preserve PTS at microsecond precision. A nominal fps or frame count alone
    # cannot catch a missing frame followed by a duplicated presentation time.
    if aspect is not None:
        aw, ah = map(int, str(aspect).split(":"))
    log = _decode(path, "-vf", "settb=AVTB,showinfo=checksum=0", "-f", "null", "-")
    pattern = rb"showinfo[^\n]+?\bn:\s*(\d+)\s+pts:\s*(-?\d+)[^\n]*?sar:(\d+)/(\d+) s:(\d+)x(\d+)"
    n = 0
    for row in re.findall(pattern, log):
        ordinal, pts, sn, sd, w, h = map(int, row)
        if ordinal != n or abs(pts - n * 1e6 / fps) > 100:
            raise ValueError(f"F{n} 时间戳与 {fps:g} fps 不符，请核对起点或变帧率")
        if size is None:
            size = (w, h)
        if (w, h) != tuple(size):
            raise ValueError(f"F{n} size {w}x{h} != {size}")
        if (sn and sn != sd) or (aspect is not None and w * ah != h * aw):
            raise ValueError(f"F{n} 画幅 {w}×{h} 不符，请先转为方形像素并按 {aspect} 裁片")
        n += 1
    if not n:
        raise ValueError("no decoded frames")
    return n, tuple(size)


def extract_samples(path, folder, targets, *, fps=None, edge=None):
    """Decode by display ordinal once. Do not reuse a previous PNG on a miss."""
    folder.mkdir()
    if not targets or targets != sorted(set(targets)) or any(type(f) is not int or f < 0 for f in targets):
        raise ValueError("expected increasing nonnegative sample frames")
    expr = "+".join(f"eq(n,{frame})" for frame in targets)
    graph = f"select='{expr}',settb=AVTB,showinfo=checksum=0"
    if edge:
        graph += f",scale={edge}:{edge}:force_original_aspect_ratio=decrease:flags=area"
    log = _decode(path, "-vf", graph, "-frames:v", str(len(targets)), str(folder / "%06d.png"))
    stamps = re.findall(rb"showinfo[^\n]+?\bn:\s*\d+\s+pts:\s*(-?\d+)", log)
    paths = sorted(folder.glob("*.png"))
    if len(paths) != len(targets) or len(stamps) != len(targets):
        raise ValueError(f"missing planned frames: got {len(paths)} of {len(targets)}")
    times = [int(stamp)/1e6 for stamp in stamps]
    if fps is not None:
        for frame, t in zip(targets, times, strict=True):
            if abs(t - frame/fps) > .0001:
                raise ValueError(f"F{frame}: presentation time disagrees with shotlist fps or start")
    return paths, times


def source_strip(path, start, stop, beats, sheet, fps):
    """Use the same tile geometry as final visual review. Include both cut edges."""
    if __package__:
        from .visual_review import _build_contact_sheet
    else:
        from visual_review import _build_contact_sheet
    from PIL import Image

    marks = {"in": start, **{k: beats[k] for k in PHASES}, "out": stop - 1}
    targets = sorted(set(marks.values()))
    with TemporaryDirectory() as tmp:
        paths, _ = extract_samples(path, Path(tmp)/"frames", targets, fps=fps, edge=480)
        files = dict(zip(targets, paths, strict=True))
        images, labels = [], []
        for name, n in marks.items():
            with Image.open(files[n]) as im:
                images.append((n / fps, im.convert("RGB")))
            labels.append(f"F{n}   {name}")
        _build_contact_sheet(images, sheet, cols=3, labels=labels)


def encode_run(group, root, target, fps, aspect):
    # Trim in source frame order. Never let a default CFR conversion synthesize
    # exposures. Check the final muxed clock before releasing any review files.
    ratio = Fraction(aspect.replace(":", "/"))
    w, h = ratio.numerator, ratio.denominator
    scale = 2 * (320 // max(w, h))
    if not scale:
        raise ValueError("unsupported rehearsal aspect ratio")
    inputs, filters = [], []
    for i, take in enumerate(group):
        inputs.extend(["-threads", "1", "-i", str((root / take["file"]).resolve())])
        filters.append(
            f"[{i}:v:0]trim=start_frame={take['start']}:end_frame={take['stop_exclusive']},"
            f"setpts=PTS-STARTPTS,scale={w * scale}:{h * scale},setsar=1[v{i}]"
        )
    pads = "".join(f"[v{i}]" for i in range(len(group)))
    filters.append(f"{pads}concat=n={len(group)}:v=1:a=0[picture]")
    args = [
        find_ffmpeg(),
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        *inputs,
        "-filter_complex_threads",
        "1",
        "-filter_complex",
        ";".join(filters),
        "-map",
        "[picture]",
        "-an",
        "-fps_mode",
        "passthrough",
        "-threads",
        "1",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-movflags",
        "+faststart",
        str(target),
    ]
    proc = subprocess.run(args, check=False, capture_output=True)
    if proc.returncode:
        raise ValueError(proc.stderr[-600:].decode(errors="replace"))
    n = count_frames(target, fps, aspect)
    if n != sum(take["stop_exclusive"] - take["start"] for take in group):
        raise ValueError("rehearsal frame count mismatch")
    return n
