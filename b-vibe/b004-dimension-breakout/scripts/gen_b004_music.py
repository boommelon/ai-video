#!/usr/bin/env python3
"""Dispatch 3 full-power ACE-Step 1.5 (5Hz-LM-1.7B + shift=3.0) 128 BPM tracks for b004."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "_lib"))
from ace_step_pro import build_job, dispatch_jobs_to_windows

WIN_OUT = r"E:\tools\music\out_b004"

jobs = [
    build_job(
        filename="b004_v1_cyber_breakout_arp.flac",
        caption=(
            "cinematic cyberpunk electronic score, Daft Punk meets Hans Zimmer, "
            "tight anxious pulsing analog bass intro building tension, dramatic transition into "
            "soaring crystalline synth arpeggios, punchy sidechained four-on-the-floor kick, "
            "crisp glassy percussion plucks, massive triumphant euphoric drop, wide IMAX master, 128 bpm"
        ),
        instrumental=True,
        bpm=128,
        keyscale="D minor",
        duration=30.0,
        seed=401,
        shift=3.0,
    ),
    build_job(
        filename="b004_v2_neoclassical_synth_drop.flac",
        caption=(
            "epic modern electronic neoclassical hybrid, tense staccato cello and ticking pulse opening, "
            "sudden breath pause into blazing luminous supersaw and piano arpeggio drop, "
            "deep sub bass glide, sparkling bell harmonics, breakthrough triumph energy, clean studio master, 128 bpm"
        ),
        instrumental=True,
        bpm=128,
        keyscale="D minor",
        duration=30.0,
        seed=402,
        shift=3.0,
    ),
    build_job(
        filename="b004_v3_crystal_arcade_groove.flac",
        caption=(
            "futuristic glossy melodic techno and crystal marimba groove, sleek dark minimal intro, "
            "explosive precision synth lead and crisp glassy plucks, heavy punchy sub kick, "
            "rising euphoric chord progression, ultra clean high contrast modern electronic master, 128 bpm"
        ),
        instrumental=True,
        bpm=128,
        keyscale="D minor",
        duration=30.0,
        seed=403,
        shift=3.0,
    ),
]

print(dispatch_jobs_to_windows(jobs, WIN_OUT))
