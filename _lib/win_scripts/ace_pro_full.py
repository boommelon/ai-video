r"""V5.2 Standard Full-Power ACE-Step 1.5 Runner (E:\tools\music\ace_pro_full.py).

Defaults locked per V5.2 MASTER_DIRECTOR_SOP:
  - DiT: acestep-v15-turbo (offload_to_cpu=True, offload_dit_to_cpu=True for 6GB RTX 3060)
  - Composer LM: acestep-5Hz-lm-1.7B (thinking=True, use_cot_caption=True)
  - Turbo shift: 3.0 | inference_steps: 8 | duration: 30.0s | audio_format: flac

Usage (with E:\tools\music\ACE-Step-1.5\.venv\Scripts\python.exe -X utf8):
  python -X utf8 E:\tools\music\ace_pro_full.py --dry-run
  python -X utf8 E:\tools\music\ace_pro_full.py --jobs-json jobs.json
  python -X utf8 E:\tools\music\ace_pro_full.py --out-dir E:\tools\music\out_v52 --filename beat.flac --caption "..." --bpm 132 --keyscale "E minor"
"""
import argparse
import json
import os
import sys
import time
import traceback

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
os.environ["PYTHONIOENCODING"] = "utf-8"

ACE_ROOT = r"E:\tools\music\ACE-Step-1.5"
DEFAULT_DIT = "acestep-v15-turbo"
DEFAULT_LM = "acestep-5Hz-lm-1.7B"
DEFAULT_SHIFT = 3.0
DEFAULT_DURATION = 30.0


def check_env():
    sys.path.insert(0, ACE_ROOT)
    import torch
    ckpt_dir = os.path.join(ACE_ROOT, "checkpoints")
    dit_dir = os.path.join(ckpt_dir, DEFAULT_DIT)
    lm_dir = os.path.join(ckpt_dir, DEFAULT_LM)
    info = {
        "ace_root": ACE_ROOT,
        "cuda_available": torch.cuda.is_available(),
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
        "dit_checkpoint_ok": os.path.isdir(dit_dir),
        "lm_1_7b_checkpoint_ok": os.path.isdir(lm_dir),
        "default_dit": DEFAULT_DIT,
        "default_lm": DEFAULT_LM,
        "default_shift": DEFAULT_SHIFT,
        "default_duration_s": DEFAULT_DURATION,
        "default_thinking": True,
        "default_audio_format": "flac",
    }
    print(json.dumps(info, ensure_ascii=False, indent=2), flush=True)
    if not (info["dit_checkpoint_ok"] and info["lm_1_7b_checkpoint_ok"]):
        sys.exit(2)


def run_jobs(out_dir, jobs):
    sys.path.insert(0, ACE_ROOT)
    os.chdir(ACE_ROOT)
    import torch
    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler
    from acestep.inference import GenerationParams, GenerationConfig, generate_music

    os.makedirs(out_dir, exist_ok=True)
    print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU", flush=True)

    dit = AceStepHandler()
    msg, ok = dit.initialize_service(
        project_root=ACE_ROOT,
        config_path=DEFAULT_DIT,
        device="auto",
        offload_to_cpu=True,
        offload_dit_to_cpu=True,
    )
    print("DIT INIT:", ok, flush=True)
    if not ok:
        print("DIT INIT FAIL:", msg, flush=True)
        sys.exit(1)

    llm = LLMHandler()
    lm_msg, lm_ok = llm.initialize(
        checkpoint_dir=os.path.join(ACE_ROOT, "checkpoints"),
        lm_model_path=DEFAULT_LM,
        backend="pt",
        device="auto",
        offload_to_cpu=True,
    )
    print("LM 5Hz-1.7B INIT:", lm_ok, flush=True)
    if not lm_ok:
        print("ABORT: 5Hz-LM-1.7B failed to initialize; V5.2 forbids shell thinking=False fallback:", lm_msg, flush=True)
        sys.exit(2)

    results = []
    for j in jobs:
        fname = j["filename"]
        is_inst = bool(j.get("instrumental", True))
        bpm = int(j.get("bpm", 128))
        key = str(j.get("keyscale", "C minor"))
        dur = float(j.get("duration", DEFAULT_DURATION))
        shift = float(j.get("shift", DEFAULT_SHIFT))
        steps = int(j.get("inference_steps", 8))
        seed = int(j.get("seed", 101))
        cap = str(j["caption"])
        lyr = "[Instrumental]" if is_inst else str(j.get("lyrics") or "")
        fmt = str(j.get("audio_format", "flac"))

        if shift < 2.5:
            raise ValueError(f"{fname}: shift={shift} < 2.5 (V5.2 requires shift=3.0)")
        if not is_inst and not j.get("vocal_language"):
            raise ValueError(f"{fname}: vocal_language ('en'/'zh') is required when instrumental=False")

        t0 = time.time()
        print(f">>> GENERATING {fname} (LM=1.7B, thinking=True, shift={shift}, dur={dur}s, bpm={bpm}, key={key})...", flush=True)
        kw = dict(
            task_type="text2music",
            thinking=True,
            use_cot_metas=False,
            use_cot_caption=bool(j.get("use_cot_caption", True)),
            use_cot_lyrics=False,
            caption=cap,
            lyrics=lyr,
            instrumental=is_inst,
            bpm=bpm,
            keyscale=key,
            timesignature=str(j.get("timesignature", "4/4")),
            duration=dur,
            inference_steps=steps,
            shift=shift,
            seed=seed,
        )
        if not is_inst:
            kw["vocal_language"] = str(j["vocal_language"])

        try:
            p = GenerationParams(**kw)
            r = generate_music(
                dit, llm, params=p,
                config=GenerationConfig(batch_size=1, audio_format=fmt, use_random_seed=(seed < 0)),
                save_dir=out_dir,
            )
            if r.success and r.audios:
                dst = os.path.join(out_dir, fname)
                if os.path.exists(dst):
                    os.remove(dst)
                os.replace(r.audios[0]["path"], dst)
                dt = round(time.time() - t0, 1)
                print(f"OK {dst} in {dt}s", flush=True)
                results.append({"filename": fname, "path": dst, "ok": True, "elapsed_s": dt})
            else:
                print(f"FAIL {fname}: {r.status_message} | {r.error}", flush=True)
                results.append({"filename": fname, "ok": False, "error": str(r.error or r.status_message)})
        except Exception as e:
            print(f"ERR {fname}: {e}", flush=True)
            traceback.print_exc()
            results.append({"filename": fname, "ok": False, "error": str(e)})

    log_path = os.path.join(out_dir, "ace_pro_full_log.json")
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"LOG WRITTEN: {log_path}", flush=True)


def main():
    ap = argparse.ArgumentParser(description="V5.2 Full-Power ACE-Step 1.5 Runner")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--jobs-json", default=None)
    ap.add_argument("--out-dir", default=r"E:\tools\music\out_v52")
    ap.add_argument("--filename", default="track_01.flac")
    ap.add_argument("--caption", default=None)
    ap.add_argument("--lyrics", default="[Instrumental]")
    ap.add_argument("--vocal-language", default=None)
    ap.add_argument("--bpm", type=int, default=128)
    ap.add_argument("--keyscale", default="C minor")
    ap.add_argument("--duration", type=float, default=DEFAULT_DURATION)
    ap.add_argument("--shift", type=float, default=DEFAULT_SHIFT)
    ap.add_argument("--seed", type=int, default=101)
    args = ap.parse_args()

    if args.dry_run:
        check_env()
        return

    if args.jobs_json:
        with open(args.jobs_json, "r", encoding="utf-8") as f:
            data = json.load(f)
        out_dir = data.get("out_dir", args.out_dir) if isinstance(data, dict) else args.out_dir
        jobs = data["jobs"] if isinstance(data, dict) and "jobs" in data else data
        run_jobs(out_dir, jobs)
        return

    if not args.caption:
        ap.error("Provide --dry-run, --jobs-json, or --caption")
    is_inst = args.vocal_language is None and args.lyrics.strip().lower() == "[instrumental]"
    job = {
        "filename": args.filename,
        "caption": args.caption,
        "lyrics": args.lyrics,
        "instrumental": is_inst,
        "vocal_language": args.vocal_language,
        "bpm": args.bpm,
        "keyscale": args.keyscale,
        "duration": args.duration,
        "shift": args.shift,
        "seed": args.seed,
    }
    run_jobs(args.out_dir, [job])


if __name__ == "__main__":
    main()
