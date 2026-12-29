"""Render a paper edit without calling a generator or mutating production state."""
from pathlib import Path
from tempfile import TemporaryDirectory

from action_select_media import inspect_video
from canvas_delivery import SR, packet_clock, run, validate_mix
from production_media import render_picture
from production_spec import local
from vibe_preview import digest


def _clock(path, n, fps):
    packets = run("-v", "error", "-xerror", "-copyts", "-i", path, "-map", "0",
                  "-c", "copy", "-f", "framecrc", "-")
    log = packets.stdout.decode()
    packet_clock(log, n, fps)
    return "#codec_id 1: aac" in log.splitlines()


def _audio(source, folder, report, fps):
    """Stream PCM from disk. Cut on sample boundaries, keep the picture grid."""
    samples = SR // fps
    raw, trimmed = folder/"full.pcm", folder/"cut.pcm"
    run("-v", "error", "-xerror", "-i", source, "-map", "0:a:0", "-vn",
        "-f", "f32le", raw)
    stride = 8  # two float32 channels
    if raw.stat().st_size < report["source_frames"] * samples * stride:
        raise ValueError("decoded audio does not cover the full source")
    with raw.open("rb") as src, trimmed.open("wb") as dst:
        for s in report["spans"]:
            a, b = s["start"] * samples, s["end"] * samples
            first, last = round(s["audio_in"] * SR), round(s["audio_out"] * SR)
            if not a <= first < last <= b:
                raise ValueError("audio selection outside the picture clock")
            dst.write(bytes((first - a) * stride))
            src.seek(first * stride)
            remaining = (last - first) * stride
            while remaining:
                block = src.read(min(remaining, 1024 * 1024))
                if not block:
                    raise ValueError("truncated source audio")
                dst.write(block)
                remaining -= len(block)
            dst.write(bytes((b - last) * stride))
    return trimmed


def inspect_master(root, args, frames, fps):
    src = local(root, args.video)
    count, size = inspect_video(src, fps)
    if count != frames:
        raise ValueError(f"timeline requires {frames} frames, found {count}")
    if args.silent:
        return size, False
    if SR % fps:
        raise ValueError("audio recuts require an integer number of samples per frame")
    if args.mix:
        validate_mix(local(root, args.mix), count, fps)
        return size, False
    try:
        aac = _clock(src, count, fps)
    except ValueError as exc:
        raise ValueError(f"expected aligned embedded audio, use --mix or --silent: {exc}") from exc
    return size, aac


def assemble(root, args, report, timeline, dest):
    fps = report.get("fps", timeline.get("fps"))
    n = report.get("frames", timeline.get("durationFrames"))
    size, aac = inspect_master(root, args, report["source_frames"], fps)
    copy_audio = aac and "picture" in report
    hashes = report.get("inputs") or {args.video: digest(local(root, args.video))}
    board = dict(fps=fps, aspect_ratio=f"{size[0]}:{size[1]}", shots=[])
    for i, s in enumerate(report.get("picture", report["spans"])):
        name = s.get("file") or args.video
        board["shots"].append(dict(shot_id=str(i), src_clip=name, src_clip_id=hashes[name],
                                   src_start_frame=s.get("source_start", s["start"]),
                                   duration_frames=s["end"]-s["start"]))
    if args.silent:
        render_picture(board, root, dest, size)
        return dict(size=size, audio="silent")

    source = local(root, args.mix or args.video)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp)
        picture = folder/"picture.mp4"
        if copy_audio:
            audio, codec = ["-i", source], ["-c:a", "copy"]
        else:
            pcm = _audio(source, folder, report, fps)
            audio = ["-f", "f32le", "-ar", SR, "-ac", 2, "-i", pcm]
            codec = ["-c:a", "aac", "-b:a", "192k"]
        render_picture(board, root, picture, size)
        run("-v", "error", "-xerror", "-i", picture, *audio, "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", *codec, "-movflags", "+faststart", "-movie_timescale", SR, dest)
        _clock(dest, n, fps)
    result = dict(size=size, audio="mix" if args.mix else "embedded", samples=n*(SR//fps))
    if copy_audio:
        result["audio_copy"] = True
    return result
