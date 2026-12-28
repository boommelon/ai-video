"""Sparse proof rendering for Studio. All labels lie outside the image area."""
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from edit_map import compile_edit, samples
from media_tools import find_chrome, find_ffmpeg


def render_stills(project, episode, stills, total, cli, browser_options):
    entry = episode.get("entry", "src/index.ts")
    name = episode["composition"]
    modules = project / "node_modules/@remotion"
    # Keep CLI config overrides for projects with their own Remotion config.
    if (any(project.glob("remotion.config.*")) or
            not all((modules / name).is_dir() for name in ("renderer", "bundler"))):
        if not total:
            raise ValueError("CLI-only stills need src/timeline.json with the composition duration")
        for frame, path in stills:
            subprocess.run([str(cli), "still", entry, name, str(path), f"--frame={frame}",
                            "--gl=swangle", *browser_options, "--log=error"], cwd=project, check=True)
        return stills
    with TemporaryDirectory() as tmp:
        manifest = Path(tmp) / "frames.json"
        request = dict(folder=str(stills[0][1].parent.resolve()), manifest=str(manifest), entry=entry, composition=name, fps=episode.get("fps", 30),
                       browser=str(find_chrome()), bundle=str(Path(tmp) / "bundle"), total=total,
                       stills=[dict(frame=f, output=str(p.resolve())) for f, p in stills])
        subprocess.run(["node", str(Path(__file__).with_name("studio_stills.cjs"))],
                       input=json.dumps(request).encode(), cwd=project, check=True)
        if not total:
            return [(s["frame"], Path(s["output"])) for s in json.loads(manifest.read_text())]
        return stills


def sheet(project, episode, output, cli=None, browser_options=()):
    from PIL import Image, ImageDraw

    timeline = project / "src/timeline.json"
    fps = episode.get("fps", 30)
    edit = None
    if timeline.is_file():
        doc = json.loads(timeline.read_text(encoding="utf-8-sig"))
        if doc.get("durationSec") or doc.get("durationFrames") or doc.get("total_frames"):
            edit = compile_edit(doc, fps=fps)
    total = edit["frames"] if edit else None
    decoded = episode.get("_decoded", False)
    if decoded:
        video = project / episode.get("output_mp4", f"out/{episode['id']}.mp4")
        # Count the actual CFR MP4 packets, even without ffprobe on PATH.
        ff = find_ffmpeg()
        packets = subprocess.check_output([
            ff, "-nostdin", "-v", "error", "-i", str(video), "-map", "0:v:0",
            "-c:v", "copy", "-f", "framecrc", "-",
        ])
        actual = sum(bool(line) and not line.startswith(b"#") for line in packets.splitlines())
        if not actual or total and total != actual:
            raise ValueError(f"QA frame count mismatch: expected {total}, got {actual}")
        total = actual
    shots = edit["shots"] if edit else ()
    if decoded and episode.get("_edl"):
        rows = json.loads(Path(episode["_edl"]).read_text(encoding="utf-8"))
        shots = [dict(start=math.ceil((r["t"]-1e-5)*fps), end=math.ceil((r["end"]-1e-5)*fps))
                 for r in rows]
    frames = samples(total or 1, shots)
    output.parent.mkdir(parents=True, exist_ok=True)
    stills = [(fr, output.parent/f"qa_{i:02d}_f{fr}.png") for i, fr in enumerate(frames)]
    if decoded:
        for fr, path in stills:
            png = subprocess.check_output([
                ff, "-nostdin", "-v", "error", "-ss", str(fr/fps), "-i", str(video),
                "-frames:v", "1", "-c:v", "png", "-f", "image2pipe", "-",
            ])
            if not png:
                raise ValueError(f"Missing QA frame {fr} in {video}")
            path.write_bytes(png)
    else:
        stills = render_stills(project, episode, stills, total, cli, browser_options)
        frames = [f for f, _ in stills]

    with Image.open(stills[0][1]) as first:
        cols, w, h = (4, 360, 640) if first.height > first.width else (2, 640, 360)
    cols = min(cols, len(frames))
    rows = (len(frames)+cols-1)//cols
    board = Image.new("RGB", (cols*w, rows*(h+28)), (15, 23, 42))
    draw = ImageDraw.Draw(board)
    for i, (fr, path) in enumerate(stills):
        x, y = i%cols*w, i//cols*(h+28)
        with Image.open(path) as picture:
            picture.thumbnail((w, h), Image.Resampling.LANCZOS)
            board.paste(picture, (x+(w-picture.width)//2, y+(h-picture.height)//2))
        draw.text((x+10, y+h+6), f"#{i+1}   F{fr}   {fr/fps:.3f}s", fill=(94, 234, 212))
    board.save(output, quality=92, subsampling=0)
    return frames
