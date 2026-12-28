#!/usr/bin/env python3
"""Generate 3 bold, groovy, Persona 5 / Spider-Verse BGM candidates via ACE-Step 1.5 full 5Hz-LM-1.7B."""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/runner/assistant-home/work/ai-video/_lib")
from ace_step_pro import build_job, dispatch_jobs_to_windows

jobs = [
    build_job(
        filename="c1_persona_acid_jazz_120.flac",
        caption=(
            "stylish Japanese Shibuya acid jazz funk instrumental, Persona 5 heist groove, "
            "crunchy syncopated slap bassline, punchy crisp acoustic breakbeat drums, "
            "punchy brass horn stabs, funky wah electric guitar riff, groovy Rhodes electric piano chords, "
            "cool rebellious swagger, dynamic buildup and satisfying drop, wide studio master, 120 bpm"
        ),
        bpm=120,
        keyscale="F minor",
        duration=30.0,
        seed=501,
        instrumental=True,
    ),
    build_job(
        filename="c2_spiderverse_boombap_brass_104.flac",
        caption=(
            "playful gritty hip-hop boom bap instrumental, Spider-Verse comic energy, "
            "heavy punchy vinyl kick and cracking snare, catchy bouncy brass horn riff hook, "
            "fat sliding sub bass, cheeky cowbell and turntable vinyl scratch fills, "
            "confident head-nodding swagger groove, crisp modern master, 104 bpm"
        ),
        bpm=104,
        keyscale="C minor",
        duration=30.0,
        seed=502,
        instrumental=True,
    ),
    build_job(
        filename="c3_electro_swing_heist_122.flac",
        caption=(
            "cheeky playful cartoon heist electro-swing funk instrumental, nu-disco bounce, "
            "snappy four-on-the-floor kick with crisp claps, groovy bouncy upright bassline, "
            "bold brass section hits, bright funky clavinet riff, clever mischievous vibe, "
            "energetic chorus drop, punchy clean mix, 122 bpm"
        ),
        bpm=122,
        keyscale="G minor",
        duration=30.0,
        seed=503,
        instrumental=True,
    ),
]

out_json = Path("/home/runner/assistant-home/work/ai-video/b-vibe/b004-dimension-breakout/audio/comic_bgm_jobs.json")
out_json.write_text(json.dumps({"out_dir": r"E:\tools\music\out_b004_comic", "jobs": jobs}, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"[comic-bgm] Dispatching 3 ACE-Step 1.5 full-power jobs to render-host RTX 3060...", flush=True)
stdout = dispatch_jobs_to_windows(jobs, r"E:\tools\music\out_b004_comic")
print(stdout)
