#!/usr/bin/env python3
"""ACE-Step 1.5 Full-Power Client & Spec (_lib/ace_step_pro.py · V5.2).

Locks in the V5.2 mandatory ACE-Step 1.5 defaults discovered in Clico V7/V9:
  - DiT: `acestep-v15-turbo` (offload_to_cpu=True, offload_dit_to_cpu=True for 6GB RTX 3060)
  - Composer LM: `acestep-5Hz-lm-1.7B` (thinking=True, use_cot_caption=True — NEVER shell thinking=False)
  - Turbo shift: `shift=3.0`
  - Default duration: `30.0s` full arrangement -> slice via `_lib/audio_anatomy.py` to match picture
  - Fast lossless transfer: `audio_format="flac"`
  - Explicit `vocal_language` ("en" / "zh") whenever `instrumental=False`

Can either emit a Windows job JSON (`--write-job`), run dry-run validation (`--dry-run`),
or dispatch to `render-host` (`E:\\tools\\music\\ace_pro_full.py`) over SSH.
"""
from __future__ import annotations

import argparse
import base64
import json
import pathlib
import subprocess
import sys
from typing import Any

DEFAULT_DIT_CONFIG = "acestep-v15-turbo"
DEFAULT_LM_MODEL = "acestep-5Hz-lm-1.7B"
DEFAULT_SHIFT = 3.0
DEFAULT_STEPS = 8
DEFAULT_DURATION_S = 30.0
DEFAULT_AUDIO_FORMAT = "flac"
WIN_SCRIPT = r"E:\tools\music\ace_pro_full.py"
WIN_PYTHON = r"E:\tools\music\ACE-Step-1.5\.venv\Scripts\python.exe"


def build_job(
    *,
    filename: str,
    caption: str,
    lyrics: str = "[Instrumental]",
    instrumental: bool = True,
    bpm: int = 128,
    keyscale: str = "C minor",
    duration: float = DEFAULT_DURATION_S,
    seed: int = 101,
    vocal_language: str | None = None,
    shift: float = DEFAULT_SHIFT,
    inference_steps: int = DEFAULT_STEPS,
    thinking: bool = True,
    use_cot_caption: bool = True,
    timesignature: str = "4/4",
) -> dict[str, Any]:
    if not thinking:
        raise ValueError("V5.2 floor forbids shell-mode thinking=False; initialize 5Hz-LM-1.7B with thinking=True.")
    if shift < 2.5:
        raise ValueError(f"V5.2 floor requires turbo shift >= 2.5 (recommended 3.0), got {shift}")
    if duration < 20.0:
        raise ValueError(
            f"Generate >= 20s (default 30s) full arrangement so ACE-Step builds proper intro/drop, then cut to picture; got {duration}s"
        )
    if not instrumental and not vocal_language:
        raise ValueError("Explicit vocal_language ('en' or 'zh') is mandatory when instrumental=False.")

    job: dict[str, Any] = {
        "filename": filename,
        "caption": caption,
        "lyrics": lyrics if not instrumental else "[Instrumental]",
        "instrumental": bool(instrumental),
        "bpm": int(bpm),
        "keyscale": keyscale,
        "timesignature": timesignature,
        "duration": float(duration),
        "seed": int(seed),
        "shift": float(shift),
        "inference_steps": int(inference_steps),
        "thinking": True,
        "use_cot_metas": False,
        "use_cot_caption": bool(use_cot_caption),
        "use_cot_lyrics": False,
        "audio_format": DEFAULT_AUDIO_FORMAT,
    }
    if not instrumental:
        job["vocal_language"] = vocal_language
    return job


def run_remote_dry_run() -> str:
    ps = f'& "{WIN_PYTHON}" -X utf8 "{WIN_SCRIPT}" --dry-run'
    enc = base64.b64encode(ps.encode("utf-16le")).decode("ascii")
    res = subprocess.run(
        ["ssh", "render-host", "powershell.exe", "-NoProfile", "-EncodedCommand", enc],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout


def dispatch_jobs_to_windows(jobs: list[dict[str, Any]], win_out_dir: str) -> str:
    payload = json.dumps({"out_dir": win_out_dir, "jobs": jobs}, ensure_ascii=False)
    b64_json = base64.b64encode(payload.encode("utf-8")).decode("ascii")
    ps = (
        f'$tmp = Join-Path $env:TEMP "ace_jobs_$(Get-Date -Format yyyyMMdd_HHmmss).json"; '
        f'[IO.File]::WriteAllBytes($tmp, [Convert]::FromBase64String("{b64_json}")); '
        f'& "{WIN_PYTHON}" -X utf8 "{WIN_SCRIPT}" --jobs-json $tmp'
    )
    enc = base64.b64encode(ps.encode("utf-16le")).decode("ascii")
    res = subprocess.run(
        ["ssh", "render-host", "powershell.exe", "-NoProfile", "-EncodedCommand", enc],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout


def main() -> None:
    ap = argparse.ArgumentParser(description="V5.2 ACE-Step 1.5 Full-Power Client (5Hz-LM-1.7B + shift=3.0)")
    ap.add_argument("--dry-run", action="store_true", help="Verify render-host ACE-Step 1.5 full-power environment")
    ap.add_argument("--write-job", metavar="OUT_JSON", help="Write a validated single-track job JSON locally")
    ap.add_argument("--dispatch", metavar="JOBS_JSON", help="Dispatch an existing jobs JSON to render-host GPU")
    ap.add_argument("--win-out-dir", default=r"E:\tools\music\out_v52", help="Windows output directory for --dispatch")
    ap.add_argument("--filename", default="track_01.flac")
    ap.add_argument("--caption", default="high energy cinematic hip-hop brass beat, heavy 808, crisp snare")
    ap.add_argument("--lyrics", default="[Instrumental]")
    ap.add_argument("--vocal-language", default=None, choices=["en", "zh"])
    ap.add_argument("--bpm", type=int, default=128)
    ap.add_argument("--keyscale", default="C minor")
    ap.add_argument("--duration", type=float, default=DEFAULT_DURATION_S)
    ap.add_argument("--seed", type=int, default=101)
    args = ap.parse_args()

    if args.dry_run:
        print(run_remote_dry_run())
        return

    if args.write_job:
        is_inst = args.vocal_language is None and args.lyrics.strip().lower() == "[instrumental]"
        job = build_job(
            filename=args.filename,
            caption=args.caption,
            lyrics=args.lyrics,
            instrumental=is_inst,
            bpm=args.bpm,
            keyscale=args.keyscale,
            duration=args.duration,
            seed=args.seed,
            vocal_language=args.vocal_language,
        )
        p = pathlib.Path(args.write_job)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"out_dir": args.win_out_dir, "jobs": [job]}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote validated ACE-Step full-power job -> {p}")
        return

    if args.dispatch:
        data = json.loads(pathlib.Path(args.dispatch).read_text(encoding="utf-8"))
        jobs = data["jobs"] if isinstance(data, dict) and "jobs" in data else data
        win_dir = data.get("out_dir", args.win_out_dir) if isinstance(data, dict) else args.win_out_dir
        # Re-validate every job before burning GPU time
        validated = [
            build_job(
                filename=j["filename"],
                caption=j["caption"],
                lyrics=j.get("lyrics", "[Instrumental]"),
                instrumental=bool(j.get("instrumental", True)),
                bpm=int(j.get("bpm", 128)),
                keyscale=j.get("keyscale", "C minor"),
                duration=float(j.get("duration", DEFAULT_DURATION_S)),
                seed=int(j.get("seed", 101)),
                vocal_language=j.get("vocal_language"),
                shift=float(j.get("shift", DEFAULT_SHIFT)),
                inference_steps=int(j.get("inference_steps", DEFAULT_STEPS)),
                thinking=bool(j.get("thinking", True)),
                use_cot_caption=bool(j.get("use_cot_caption", True)),
                timesignature=j.get("timesignature", "4/4"),
            )
            for j in jobs
        ]
        print(dispatch_jobs_to_windows(validated, win_dir))
        return

    ap.print_help()


if __name__ == "__main__":
    main()
