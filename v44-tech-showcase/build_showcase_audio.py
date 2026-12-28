#!/usr/bin/env python3
"""build_showcase_audio.py — Generate 15.0s V4.4 4-Layer Adaptive Cinema Soundscape.

Uses `_lib/soundscape_v44.py`:
- Act 1 (0.0-4.5s, dark): 3D hardware + orbital dolly_airflow + servo_microstep
- Act 2 (4.5-9.5s, dark): WhipPan + 3D terrain/fiber data_stream_grains + riser_sweep
- Pre-pivot Vacuum (8.96-9.48s): 0.52s clean evacuation (< -60 dBFS)
- Act 3 (9.5-15.0s, paper): 12fps paper_rip + 1->3 morph_elastic_charge + PathFollower grains + f395 sub_boom
"""
from __future__ import annotations

import pathlib
import sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
LIB_DIR = ROOT.parent / "_lib"
sys.path.insert(0, str(LIB_DIR))

import soundscape_v44 as ss  # noqa: E402


def main() -> int:
    dur_s = 15.0
    total_samples = int(round(dur_s * ss.SR))
    out_wav = ROOT / "public" / "showcase_v44.wav"

    shots = [
        {"id": "Act1_3D_Hardware", "t0": 0.0, "t1": 4.5, "surface": "dark"},
        {"id": "Act2_3D_Terrain_Fiber", "t0": 4.5, "t1": 9.5, "surface": "dark"},
        {"id": "Act3_Paper_Morph_Fluid", "t0": 9.5, "t1": 15.0, "surface": "paper"},
    ]

    # 0.52s pre-pivot vacuum right before the 9.50s PaperRipWipe
    audio_drops = [{"t0": 8.96, "t1": 9.48}]

    tension_segments = [
        (0.0, 2.2, 0.28),
        (2.2, 4.5, 0.58),
        (4.5, 8.96, 0.88),
        (9.5, 13.15, 0.76),
        (13.15, 15.0, 0.45),
    ]

    sfx_events = [
        {"kind": "dolly_airflow", "t_peak": 1.15, "duration_s": 0.65, "gain": 0.92, "pan": -0.15},
        {"kind": "servo_microstep", "t_peak": 2.15, "duration_s": 0.30, "gain": 0.88, "pan": 0.22},
        {"kind": "whip_whoosh", "t_peak": 4.55, "gain": 0.95},
        {"kind": "data_stream_grains", "t_peak": 6.45, "duration_s": 0.55, "gain": 0.92, "pan": -0.20},
        {"kind": "dolly_airflow", "t_peak": 7.80, "duration_s": 0.58, "gain": 0.85, "pan": 0.18},
        {"kind": "riser_sweep", "t_peak": 8.88, "gain": 0.88},
        {"kind": "paper_rip", "t_peak": 9.54, "gain": 0.96},
        {"kind": "morph_elastic_charge", "t_peak": 10.95, "duration_s": 0.52, "gain": 0.96},
        {"kind": "data_stream_grains", "t_peak": 12.15, "duration_s": 0.50, "gain": 0.90, "pan": 0.15},
        {"kind": "sub_boom", "t_peak": 13.17, "gain": 0.98},
    ]

    bed_lr = ss.synth_layer1_adaptive_bed(total_samples, shots, audio_drops, seed=4411) * 1.65
    pulse_lr = ss.synth_layer2_dynamic_pulse(total_samples, tension_segments, audio_drops, bpm=118.0, seed=4412) * 1.45
    foley_lr = ss.render_layer3_foley(total_samples, sfx_events, apply_aac_priming=True) * 0.62

    # Audit dark vs paper spectral centroid contrast on Layer 1 bed
    dark_slice = bed_lr[int(1.0 * ss.SR) : int(4.2 * ss.SR)]
    paper_slice = bed_lr[int(10.0 * ss.SR) : int(14.0 * ss.SR)]
    c_dark = ss.spectral_centroid_hz(dark_slice)
    c_paper = ss.spectral_centroid_hz(paper_slice)
    centroid_diff = c_paper - c_dark

    # Audit pre-pivot vacuum silence depth inside [9.02, 9.42]
    d0 = int(9.02 * ss.SR)
    d1 = int(9.42 * ss.SR)
    drop_vacuum_db = ss.rms_dbfs(bed_lr[d0:d1] + pulse_lr[d0:d1])

    res = ss.mix_soundscape_v44(
        out_wav=out_wav,
        bed_lr=bed_lr,
        pulse_lr=pulse_lr,
        foley_lr=foley_lr,
        voice_wav=None,
        target_i=-14.0,
        target_tp=-1.5,
        target_lra=7.0,
    )

    final_audio = ss.read_wav_stereo(out_wav)
    max_abs = float(np.max(np.abs(final_audio)))
    clipped = int(np.sum(np.abs(final_audio) >= 0.9999))
    audit = res["audit"]

    print("=== V4.4 TECH SHOWCASE AUDIO AUDIT ===")
    print(f"Output WAV           : {out_wav} ({dur_s:.1f}s, {ss.SR}Hz stereo)")
    print(f"Integrated Loudness  : {audit['integrated_lufs']:.2f} LUFS (target -14.0)")
    print(f"True Peak            : {audit['true_peak_dbtp']:.2f} dBTP (limit <= -1.50)")
    print(f"Loudness Range (LRA) : {audit['lra_lu']:.2f} LU")
    print(f"Max Sample / Clipped : {max_abs:.5f} / {clipped} samples")
    print(f"Dark vs Paper Bed SC : dark={c_dark:.1f} Hz, paper={c_paper:.1f} Hz, diff=+{centroid_diff:.1f} Hz")
    print(f"Pre-Pivot Vacuum     : {drop_vacuum_db:.2f} dBFS (limit < -60.0 dBFS)")

    ok = (
        -14.5 <= audit["integrated_lufs"] <= -13.5
        and audit["true_peak_dbtp"] <= -1.45
        and clipped == 0
        and drop_vacuum_db < -60.0
        and centroid_diff >= 120.0
    )
    print(f"OVERALL              : {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
