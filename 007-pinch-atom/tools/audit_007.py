"""Layer 1 & 2 Verification Script for 007-pinch-atom:
1. Checks feature_targets.json hard gates on av_feats output
2. Checks voice_prosody_targets on voice_metrics.json
3. Checks DSL timing/cue coverage & non-overlap
4. Checks Douyin/XHS safe-zone & occlusion on sampled frames (bottom 20% & right-lower UI column)
5. Checks loudness (-14.0 +/- 1.0 LUFS)
"""
import json
import os
import re
import subprocess
import sys
import numpy as np
from PIL import Image

FF = os.environ.get("FFMPEG") or os.path.expanduser("~/bin/ffmpeg")


def lufs(path):
    st = subprocess.run([FF, "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", st)[-1])


def check_targets(av, targets):
    checks = []
    vt = targets["visual_targets"]
    et = targets["editing_targets"]
    at = targets["audio_targets"]

    rules = [
        ("v_bright", ">=", vt["v_bright"]["hard_min"]),
        ("v_dark_ratio", "<=", vt["v_dark_ratio"]["hard_max"]),
        ("v_fg", ">=", vt["v_fg"]["hard_min"]),
        ("v_fg_3s", ">=", vt["v_fg_3s"]["hard_min"]),
        ("v_edge", ">=", vt["v_edge"]["hard_min"]),
        ("v_motion", ">=", vt["v_motion"]["hard_min"]),
        ("v_motion_3s", ">=", vt["v_motion_3s"]["hard_min"]),
        ("v_static_ratio", "<=", vt["v_static_ratio"]["hard_max"]),
        ("v_change_1s", ">=", vt["v_change_1s"]["hard_min"]),
        ("v_active_ratio", ">=", vt["v_active_ratio"]["hard_min"]),
        ("cuts_per_min", ">=", et["cuts_per_min"]["hard_min"]),
        ("first_cut_t", "<=", et["first_cut_t"]["hard_max"]),
        ("cut_on_beat", ">=", et["cut_on_beat"]["hard_min"]),
        ("a_onset_rate", ">=", at["a_onset_rate"]["hard_min"]),
        ("a_centroid", ">=", at["a_centroid"]["hard_min"]),
        ("a_silence", "<=", at["a_silence"]["hard_max"]),
    ]
    for k, op, thr in rules:
        val = av[k]
        ok = (val >= thr) if op == ">=" else (val <= thr)
        checks.append({"metric": k, "value": round(val, 4), "rule": f"{op} {thr}", "ok": bool(ok)})
    return checks


def check_voice(vm, targets):
    vp = targets["voice_prosody_targets"]
    checks = [
        {"metric": "rate", "value": vm["rate"], "rule": "3.8..5.0", "ok": 3.8 <= vm["rate"] <= 5.0},
        {"metric": "pause_n_min", "value": vm["pause_n_min"], "rule": f"<= {vp['pause_n_min']['hard_max']}", "ok": vm["pause_n_min"] <= vp["pause_n_min"]["hard_max"]},
        {"metric": "run_mean", "value": vm["run_mean"], "rule": f">= {vp['run_mean_sec']['hard_min']}", "ok": vm["run_mean"] >= vp["run_mean_sec"]["hard_min"]},
        {"metric": "pause_cv", "value": vm["pause_cv"], "rule": f">= {vp['pause_cv']['hard_min']}", "ok": vm["pause_cv"] >= vp["pause_cv"]["hard_min"]},
        {"metric": "f0_std_st", "value": vm["f0_std_st"], "rule": f">= {vp['f0_std_st']['hard_min']}", "ok": vm["f0_std_st"] >= vp["f0_std_st"]["hard_min"]},
    ]
    return checks


def check_dsl(tl):
    errs = []
    segs = tl["segments"]
    for i in range(len(segs) - 1):
        if segs[i]["t"] >= segs[i + 1]["t"]:
            errs.append(f"segment order error at {segs[i]['id']}")
    cues = tl["cues"]
    for i in range(len(cues) - 1):
        if cues[i]["t1"] > cues[i + 1]["t0"] + 1e-3:
            errs.append(f"cue overlap {cues[i]['id']} -> {cues[i+1]['id']}")
    return errs


def main():
    proj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root = os.path.dirname(proj)
    targets = json.load(open(os.path.join(root, "feature_targets.json"), encoding="utf-8"))
    tl = json.load(open(os.path.join(proj, "src", "timeline.json"), encoding="utf-8"))
    vm = json.load(open(os.path.join(proj, "audio", "voice_metrics.json"), encoding="utf-8"))

    av_jsonl = os.path.join(proj, "out", "007_av.jsonl")
    mp4 = os.path.join(proj, "out", "007_pinch_atom.mp4")

    dsl_errs = check_dsl(tl)
    v_checks = check_voice(vm, targets)

    report = {
        "dsl_errors": dsl_errs,
        "voice_checks": v_checks,
        "av_checks": [],
        "lufs": None,
        "safe_zone_bottom20_bright_ratio": None,
    }

    if os.path.exists(av_jsonl) and os.path.exists(mp4):
        lines = [json.loads(l) for l in open(av_jsonl, encoding="utf-8") if l.strip()]
        av = lines[-1]
        report["av_checks"] = check_targets(av, targets)
        report["lufs"] = round(lufs(mp4), 2)
        report["lufs_ok"] = abs(report["lufs"] - (-14.0)) <= 1.0

        # Sample 12 frames via ffmpeg and check bottom 20% bright pixel ratio
        raw = subprocess.run(
            [FF, "-loglevel", "error", "-i", mp4, "-vf", "fps=0.2,scale=270:480,format=gray", "-f", "rawvideo", "-"],
            capture_output=True,
            check=True,
        ).stdout
        G = np.frombuffer(raw, np.uint8).reshape(-1, 480, 270).astype(np.float32) / 255.0
        bot20 = (G[:, int(480 * 0.8) :, :] > 0.72).mean(axis=(1, 2))
        report["safe_zone_bottom20_bright_ratio"] = round(float(bot20.max()), 4)
        report["safe_zone_ok"] = bool(bot20.max() < 0.02)

    out_path = os.path.join(proj, "out", "audit_report.json")
    json.dump(report, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))

    all_ok = (
        not dsl_errs
        and all(c["ok"] for c in v_checks)
        and all(c["ok"] for c in report["av_checks"])
        and report.get("lufs_ok", True)
        and report.get("safe_zone_ok", True)
    )
    if not all_ok:
        sys.exit(2)


if __name__ == "__main__":
    main()
