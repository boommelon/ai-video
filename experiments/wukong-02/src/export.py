"""Finish an existing score.wav using the original hd / draft output names.

For the motion-driven, score-free version with six checked cues use foley.py.
"""

import argparse
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from check import BEATS

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "_lib"))
from audit_v3 import audio_checks
from canvas_delivery import export_pair, inspect_file, normalize_mix, run

N, FPS = BEATS["frames"], BEATS["fps"]


def draft(video, mix, folder):
    movie = folder / "draft.mp4"
    audio = folder / "track.m4a"
    normalize_mix(mix, audio, N, FPS)
    run(
        "-i",
        video,
        "-i",
        audio,
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:a",
        "copy",
        "-vf",
        "scale=360:-2:flags=lanczos",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        19,
        "-maxrate",
        "2100k",
        "-bufsize",
        "3M",
        "-movflags",
        "+faststart",
        movie,
    )
    row = inspect_file(movie, N, FPS, ())
    if not row["faststart"] or not all(r["ok"] for r in audio_checks(row["lufs"], row["tp"])):
        raise ValueError(f"invalid draft, {row['lufs']} LUFS, {row['tp']} dBTP")
    return {str(movie): row}


def finish(stem, mix, *, replace=False):
    video = Path(stem + ".mp4")
    hd = stem == "hd"
    names = ("master", "preview") if hd else ("draft",)
    outputs = [Path(key + suffix) for key in names for suffix in (".mp4", "-level.json")]
    outputs.append(Path(names[-1] + ".mp3"))
    if hd:
        outputs.append(Path("control.mp4"))
    for path in outputs:
        if path.resolve() in {video.resolve(), mix.resolve()}:
            raise ValueError(f"output overlaps input: {path}")
        if path.is_symlink() or (path.exists() and not (replace and path.is_file())):
            raise ValueError(f"output exists or unsafe: {path}")

    with TemporaryDirectory(dir=".") as temp:
        folder = Path(temp)
        if hd:
            rows = export_pair(video, mix, folder / "master.mp4", folder / "preview.mp4", N, FPS)
            run(
                "-i",
                video,
                "-ss",
                2,
                "-t",
                4,
                "-an",
                "-vf",
                "scale=540:960",
                "-c:v",
                "libx264",
                "-crf",
                17,
                "-movflags",
                "+faststart",
                folder / "control.mp4",
            )
        else:
            rows = draft(video, mix, folder)
        run(
            "-i",
            folder / (names[-1] + ".mp4"),
            "-vn",
            "-ac",
            1,
            "-ar",
            24000,
            "-b:a",
            "96k",
            folder / (names[-1] + ".mp3"),
        )
        for name, row in rows.items():
            # Keep the legacy meter keys at their original paths.
            report = folder / (Path(name).stem + "-level.json")
            report.write_text(
                json.dumps(
                    {**row, "input_i": str(row["lufs"]), "input_tp": str(row["tp"])}, indent=2
                ),
                encoding="utf-8",
            )
        for dest in outputs:
            if replace:
                (folder / dest).replace(dest)
            else:
                os.link(folder / dest, dest)
        for name, row in rows.items():
            print(Path(name).name, row["lufs"], row["tp"], row["bytes"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stem", help="hd for a master and preview, or a draft input stem")
    parser.add_argument("--mix", type=Path, default=Path("score.wav"))
    parser.add_argument(
        "--replace", action="store_true", help="replace existing exports after checks"
    )
    args = parser.parse_args()
    try:
        finish(args.stem, args.mix, replace=args.replace)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
