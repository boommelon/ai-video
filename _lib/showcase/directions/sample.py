"""Build a two-shot audition with music and pictures sharing one frame clock."""
import argparse
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import audio_anatomy


def make_plan(groove: Path) -> dict:
    plan = json.loads((HERE / "shotlist.json").read_text(encoding="utf-8"))
    shots = [s for s in plan["shots"] if s["shot_id"] in ("receipt", "edit")]
    plan.update(shots=shots, project_id="kitchen_5s", purpose="小样，合看凭据与改稿")
    analysis, _, _ = audio_anatomy.analyze_audio(groove)
    return audio_anatomy.snap_shotlist(plan, analysis)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, default=HERE.parent / "out/directions/synced")
    parser.add_argument("--groove", type=Path, help="Reuse an existing WAV excerpt")
    args = parser.parse_args()
    out = args.out_dir
    out.mkdir(exist_ok=True, parents=True)
    groove = out / "groove.wav"
    if args.groove:
        if args.groove.resolve() != groove.resolve():
            shutil.copyfile(args.groove, groove)
    else:
        audio_path = HERE.parents[2] / "b-vibe/b004-dimension-breakout/audio/comic_bgm/c1_persona_acid_jazz_120.flac"
        audio_anatomy.cut_audio_to_shots(
            audio_path, [dict(src_t0=8, src_t1=13, label="kitchen")], groove,
            out_mp3=out / "groove.mp3", true_peak=-1.8,
        )
    plan = make_plan(groove)
    (out / "sample_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(plan["audio_plan"])


if __name__ == "__main__":
    main()
