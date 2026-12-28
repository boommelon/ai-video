"""Bucketed Style-Aware Audit v3 (Step 4).

Separates quality verification into two orthogonal tiers:
1. Global Safety Redlines: stream integrity, not dead screen, -14 ± 1.5 LUFS and
   true peak <= -1 dBTP, voice SNR clarity (when voiced), mobile UI edge safety (works on BOTH
   dark and light canvases), legible subtitle contrast (when subtitled), DSL integrity.
2. Cluster Bucket Validation: compares the video's v3 metrics against the target
   emergent cluster's [P10, P90] distribution in style_atlas_v1.json (with
   duration-normalized audio_drop_per_min and discrete cuts/min resolution awareness).

Usage (on build-host):
  ~/.venvs/tools/bin/python _lib/audit_v3.py <video.mp4> --recipe recipe.json [--voice voice_metrics.json] [--timeline timeline.json] [--out audit_v3.json]
"""
import argparse
import json
import math
import os
import pathlib
import re
import subprocess
import sys
from typing import Any

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
_CANDIDATE_TOOLS = [
    HERE.parent.parent / "video-ops/tools",
    pathlib.Path.home() / "assistant-home/work/video-ops/tools",
    pathlib.Path("/home/runner/assistant-home/work/video-ops/tools"),
]
TOOLS_DIR = next((str(p) for p in _CANDIDATE_TOOLS if p.is_dir()), str(_CANDIDATE_TOOLS[0]))
import shutil  # noqa: E402
FF = (
    os.environ.get("FFMPEG")
    or next((p for p in (os.path.expanduser("~/bin/ffmpeg"), "/home/runner/bin/ffmpeg", shutil.which("ffmpeg")) if p and os.path.isfile(p)), "ffmpeg")
)
os.environ.setdefault("FFMPEG", FF)
_ff_dir = os.path.dirname(FF)
if _ff_dir and _ff_dir not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _ff_dir + os.pathsep + os.environ.get("PATH", "")

if os.path.isdir(TOOLS_DIR):
    sys.path.insert(0, TOOLS_DIR)
    import align_zh  # noqa: E402
    import av_feats_v2 as AV2  # noqa: E402
    if hasattr(AV2, "FF") and not os.path.isfile(getattr(AV2, "FF", "")):
        AV2.FF = FF
    if hasattr(AV2, "FFP"):
        _ffp = os.path.join(_ff_dir, "ffprobe")
        if os.path.isfile(_ffp):
            AV2.FFP = _ffp
else:
    AV2 = None
    align_zh = None


def find_file(name: str, explicit: str | None = None) -> pathlib.Path | None:
    if explicit:
        p = pathlib.Path(explicit).expanduser()
        return p if p.exists() else None
    for c in (
        HERE / name,
        HERE.parent / name,
        pathlib.Path.home() / "assistant-home/work/ai-video" / name,
        pathlib.Path(r"E:\tools\video-ops\v3") / name,
    ):
        if c.exists():
            return c
    return None


def measure_loudness(path: str) -> tuple[float | None, float | None]:
    """Measure the complete first audio stream once, before any normalization."""
    try:
        proc = subprocess.run(
            [FF, "-nostdin", "-nostats", "-hide_banner", "-xerror", "-threads", "1",
             "-i", path, "-map", "0:a:0", "-vn",
             "-af", "loudnorm=I=-14:TP=-1:LRA=9:print_format=json", "-f", "null", "-"],
            capture_output=True, text=True, errors="replace",
        )
        blocks = re.findall(r'\{[^{}]*"input_i"\s*:[^{}]*\}', proc.stderr)
        if proc.returncode or not blocks:
            return None, None
        stats = json.loads(blocks[-1])
    except (OSError, subprocess.SubprocessError, ValueError):
        return None, None

    def reading(key: str) -> float | None:
        try:
            value = float(stats.get(key))
        except (TypeError, ValueError, OverflowError):
            return None
        return value if math.isfinite(value) else None

    return reading("input_i"), reading("input_tp")


def measure_lufs(path: str) -> float | None:
    """Compatibility entry point for callers that only use integrated loudness."""
    return measure_loudness(path)[0]


def rgb_to_lab(rgb_uint8: np.ndarray) -> np.ndarray:
    arr = rgb_uint8.astype(np.float32) / 255.0
    lin = np.where(arr > 0.04045, ((arr + 0.055) / 1.055) ** 2.4, arr / 12.92)
    M = np.array([
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ], dtype=np.float32)
    xyz = (lin @ M.T) / np.array([0.95047, 1.00000, 1.08883], dtype=np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(xyz), (903.3 * xyz + 16.0) / 116.0)
    return np.stack([116.0 * f[..., 1] - 16.0, 500.0 * (f[..., 0] - f[..., 1]), 200.0 * (f[..., 1] - f[..., 2])], axis=-1)


def compute_first_frame_signals(mp4: str) -> dict[str, Any]:
    """Extract frame 0 (0.0s) to guard against blank/white/black default cover frames."""
    w, h = 160, 90
    raw = subprocess.run(
        [FF, "-loglevel", "error", "-i", mp4, "-frames:v", "1",
         "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True,
    ).stdout
    if len(raw) < w * h * 3:
        return {}
    img = np.frombuffer(raw[: w * h * 3], np.uint8).reshape(h, w, 3)
    gray = img.mean(axis=-1) / 255.0
    gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    grad = np.sqrt(gx * gx + gy * gy)
    return {
        "first_frame_std": round(float(gray.std()), 4),
        "first_frame_edge": round(float((grad > 0.05).mean()), 4),
        "first_frame_mean": round(float(gray.mean()), 4),
    }


def compute_v3_signals(mp4: str, width: int, height: int, dur: float) -> dict[str, Any]:
    """Matches extract_obj_v3.py exact measurement logic."""
    fps_v3, w_v3, sr = 4, 160, 16000
    hh = max(8, int(round(w_v3 * height / max(width, 1) / 2)) * 2)
    raw = subprocess.run(
        [FF, "-loglevel", "error", "-t", "180", "-i", mp4,
         "-vf", f"fps={fps_v3},scale={w_v3}:{hh}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True,
    ).stdout
    n = len(raw) // (hh * w_v3 * 3)
    vis_out: dict[str, Any] = {}
    if n >= 2:
        F = np.frombuffer(raw[: n * hh * w_v3 * 3], np.uint8).reshape(n, hh, w_v3, 3)
        gray = F.mean(axis=-1) / 255.0
        gx = np.abs(np.diff(gray, axis=2, prepend=gray[:, :, :1]))
        gy = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1, :]))
        grad = np.sqrt(gx * gx + gy * gy)
        neg_space = float((grad < 0.035).mean())

        sub_idx = np.linspace(0, n - 1, min(n, 24), dtype=int)
        lab = rgb_to_lab(F[sub_idx])
        diffs = np.abs(F[1:].astype(np.float32) - F[:-1].astype(np.float32)).mean(axis=(1, 2, 3))
        cut_thresh = max(18.0, float(np.percentile(diffs, 92)) * 0.85)
        cuts = diffs > cut_thresh
        mid = len(cuts) // 2
        if mid > 2:
            c1 = float(cuts[:mid].sum()) / max((mid / fps_v3) / 60.0, 1e-4)
            c2 = float(cuts[mid:].sum()) / max(((len(cuts) - mid) / fps_v3) / 60.0, 1e-4)
            shot_slope = round(c2 - c1, 2)
        else:
            shot_slope = 0.0

        # Strip bottom 24% subtitle band to detect 'micro-label flicker on frozen backdrop' paradox
        h_st = max(4, int(hh * 0.76))
        st_f = F[:, :h_st, :, :].astype(np.float32) / 255.0
        gh, gw = max(1, h_st // 4), max(1, w_v3 // 4)
        st_diffs = np.abs(st_f[1:] - st_f[:-1]).mean(axis=-1)
        still_steps = 0
        micro_flickers = 0
        macro_shifts = 0
        active_shares: list[float] = []
        last_ev_t = -99.0
        for ti in range(st_diffs.shape[0]):
            dmat = st_diffs[ti]
            g_means = [
                float(dmat[r * gh : (r + 1) * gh, c * gw : (c + 1) * gw].mean())
                for r in range(4) for c in range(4)
            ]
            mx_c = max(g_means)
            mn_a = float(dmat.mean())
            act_c = sum(1 for gm in g_means if gm >= 0.010)
            active_shares.append(act_c / 16.0)
            if mx_c < 0.006 and mn_a < 0.0025:
                still_steps += 1
            ts = (ti + 1) / fps_v3
            if mx_c >= 0.040 and (ts - last_ev_t) >= 0.5:
                last_ev_t = ts
                if act_c <= 2 and mn_a < 0.020:
                    micro_flickers += 1
                elif act_c >= 5 or mn_a >= 0.032:
                    macro_shifts += 1
        eff_min = max((n / fps_v3) / 60.0, 1e-4)
        vis_out = {
            "negative_space_ratio": round(neg_space, 4),
            "lab_L_mean": round(float(lab[..., 0].mean()), 2),
            "lab_a_mean": round(float(lab[..., 1].mean()), 2),
            "lab_b_mean": round(float(lab[..., 2].mean()), 2),
            "shot_pace_slope": shot_slope,
            "stage_fully_still_ratio": round(still_steps / max(st_diffs.shape[0], 1), 4),
            "micro_flicker_per_min": round(micro_flickers / eff_min, 2),
            "macro_stage_shift_per_min": round(macro_shifts / eff_min, 2),
            "spatial_active_grid_ratio": round(float(np.mean(active_shares)) if active_shares else 0.0, 4),
        }

    raw_a = subprocess.run(
        [FF, "-loglevel", "error", "-t", "180", "-i", mp4, "-map", "0:a:0", "-vn",
         "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True,
    ).stdout
    drops = 0
    if len(raw_a) >= sr * 4:
        y = np.frombuffer(raw_a, np.float32)
        win = int(sr * 0.1)
        m = len(y) // win
        if m >= 10:
            frames = y[: m * win].reshape(m, win)
            rms = np.sqrt((frames * frames).mean(axis=1) + 1e-10)
            db = 20.0 * np.log10(rms)
            i = 5
            while i < m - 2:
                prev_db = float(db[i - 5 : i].mean())
                if prev_db > -35.0 and db[i] < prev_db - 12.0:
                    j = i
                    while j < m and db[j] < prev_db - 10.0:
                        j += 1
                    if 2 <= (j - i) <= 20:
                        drops += 1
                    i = j + 2
                else:
                    i += 1
    dur_eff = max(1.0, min(float(dur), 180.0))
    vis_out["audio_drop_count"] = drops
    vis_out["audio_drop_per_min"] = round(drops / (dur_eff / 60.0), 2)
    return vis_out


def compute_asr_signals(mp4: str, dur: float, asr_json: str | None = None, skip_asr: bool = False) -> dict[str, Any]:
    if skip_asr:
        return {}
    if asr_json and os.path.exists(asr_json):
        entry = json.loads(pathlib.Path(asr_json).read_text(encoding="utf-8"))
        segs = entry.get("segs", [])
    else:
        if align_zh is None:
            return {}
        from faster_whisper import BatchedInferencePipeline, WhisperModel
        y = align_zh.load16k(mp4)
        model = BatchedInferencePipeline(model=WhisperModel("small", device="cpu", compute_type="int8"))
        raw_segs, _ = model.transcribe(y, batch_size=8)
        segs = [[round(s.start, 1), round(s.end, 1), s.text.strip()] for s in raw_segs]

    txt = "".join(s[2] for s in segs)
    zh_chars = sum(1 for c in txt if "\u4e00" <= c <= "\u9fff")
    speech_dur = sum(max(0.0, float(s[1]) - float(s[0])) for s in segs)
    asr_rate_active = round(zh_chars / max(speech_dur, 1.0), 3) if speech_dur > 0 else 0.0

    gaps = [float(segs[i][0]) - float(segs[i - 1][1]) for i in range(1, len(segs)) if float(segs[i][0]) - float(segs[i - 1][1]) > 0.05]
    long_gaps = [g for g in gaps if g >= 0.5]
    total_dur = max(float(dur or 1.0), 1.0)
    return {
        "asr_zh_chars": zh_chars,
        "asr_rate_active": asr_rate_active,
        "pause_gt_0_5s_ratio": round(sum(long_gaps) / total_dur, 4),
        "pause_gt_0_5s_count": len(long_gaps),
        "asr_segs": segs,
    }


def pct_range(vals: list[float]) -> dict[str, float] | None:
    clean = sorted(float(v) for v in vals if v is not None and not math.isnan(v))
    if not clean:
        return None
    n = len(clean)

    def q(p: float) -> float:
        idx = (n - 1) * p
        lo, hi = int(math.floor(idx)), int(math.ceil(idx))
        return round(clean[lo] + (clean[hi] - clean[lo]) * (idx - lo), 3)

    return {"n": n, "p10": q(0.10), "p50": q(0.50), "p90": q(0.90)}


def resolve_bucket(recipe_path: str | None, cluster_id: int | None, atlas_path: str | None, feat_path: str | None) -> tuple[dict[str, Any], dict[str, Any] | None]:
    recipe = json.loads(pathlib.Path(recipe_path).read_text(encoding="utf-8")) if recipe_path else None
    if recipe and cluster_id is None:
        cluster_id = recipe["selected_cluster"]["cluster_id"]
    if recipe and "bucket_targets" in recipe:
        return recipe["bucket_targets"], recipe

    ap = find_file("style_atlas_v1.json", atlas_path)
    if not ap or cluster_id is None:
        raise ValueError("Provide --recipe or (--cluster-id with style_atlas_v1.json)")
    atlas = json.loads(ap.read_text(encoding="utf-8"))
    cl = next((c for c in atlas["clusters"] if c["cluster_id"] == cluster_id), None)
    if not cl:
        raise ValueError(f"Cluster #{cluster_id} not found in {ap}")
    bucket = dict(cl["param_ranges"])

    fp = find_file("feature_table_v3.jsonl", feat_path)
    if fp and "audio_drop_per_min" not in bucket:
        mems = {r["id"]: r for r in (json.loads(l) for l in fp.read_text(encoding="utf-8").splitlines() if l.strip()) if r["id"] in cl["member_ids"]}
        rates = []
        for m in mems.values():
            d = float((m.get("meta") or {}).get("duration_sec") or 0)
            dc = (m.get("obj") or {}).get("audio_drop_count")
            if d > 3 and dc is not None:
                rates.append(float(dc) / (min(d, 180.0) / 60.0))
        if rates:
            bucket["audio_drop_per_min"] = pct_range(rates)
    return bucket, recipe


def ppt_checks(f, profile, strict):
    if not strict or profile != "a_line_16x9":
        return []
    checks = []
    def number(k):
        v = f.get(k)
        return isinstance(v, (int, float)) and math.isfinite(v) and v >= 0
    for k, limit in [("v_static_ratio", .60), ("v_max_static_run", 10.0),
                     ("first_cut_t", 3.0), ("v_scene_diversity", .25)]:
        lower = k == "v_scene_diversity"
        ok = number(k) and (f[k] >= limit if lower else f[k] <= limit)
        checks.append(dict(metric=k, value=f.get(k), rule=(">= " if lower else "<= ") + str(limit),
                           ok=bool(ok), tier="safety_redline"))
    keys = ["stage_fully_still_ratio", "micro_flicker_per_min", "macro_stage_shift_per_min"]
    ok = all(map(number, keys)) and (f[keys[0]] <= .25 or f[keys[1]] <= 1.5 * f[keys[2]])
    checks.append(dict(metric="stage_frozen_micro_flicker", value={k:f.get(k) for k in keys},
                       rule="still <= 0.25 or micro <= 1.5 * macro", ok=bool(ok), tier="safety_redline"))
    return checks


def audio_checks(lu, tp, *, limits=(-15.5, -12.5), has_audio=True):
    """Shared delivery redlines for independently metered files."""
    checks = []

    def add_safe(metric, val, rule, ok, note):
        checks.append(dict(tier="safety_redline", metric=metric, value=val, rule=rule, ok=bool(ok), note=note))

    # Profiles may tighten the delivery limits, but cannot relax them.
    lo, hi = limits
    lufs_lo, lufs_hi = max(-15.5, float(lo)), min(-12.5, float(hi))
    missing = "no usable audio stream" if not has_audio else "no finite FFmpeg loudnorm input reading"
    add_safe("lufs", lu, f"{lufs_lo} <= LUFS <= {lufs_hi}", has_audio and lu is not None and lufs_lo <= lu <= lufs_hi,
             missing if lu is None else "")
    add_safe("true_peak_dbtp", tp, "<= -1.0 dBTP", has_audio and tp is not None and math.isfinite(tp) and tp <= -1.0,
             missing if tp is None else "")
    return checks


def audit(
    mp4: str,
    recipe_path: str | None = None,
    cluster_id: int | None = None,
    atlas_path: str | None = None,
    feat_path: str | None = None,
    voice_json: str | None = None,
    timeline_json: str | None = None,
    asr_json: str | None = None,
    skip_asr: bool = False,
    profile: str = "auto",
    vibe_paradigm: str = "auto",
    strict: bool = False,
    strict_ppt: bool = False,
) -> dict[str, Any]:
    if AV2 is None:
        raise RuntimeError(f"av_feats_v2 not found in {TOOLS_DIR}")

    genre_cfg: dict[str, Any] | None = None
    if profile not in ("auto", "a_line_16x9", "b_line_9x16", "tier1_only"):
        from profiles.loader import load_profile as _load_genre_profile
        genre_cfg = _load_genre_profile(profile)

    use_bucket = (profile == "auto") and (recipe_path is not None or cluster_id is not None)
    if use_bucket:
        bucket, recipe = resolve_bucket(recipe_path, cluster_id, atlas_path, feat_path)
        cid = recipe["selected_cluster"]["cluster_id"] if recipe else cluster_id
        clabel = recipe["selected_cluster"]["auto_label"] if recipe else f"Cluster #{cid}"
    elif genre_cfg is not None:
        bucket, recipe = {}, None
        cid = None
        clabel = f"genre:{genre_cfg['id']}"
    else:
        bucket, recipe = {}, None
        cid = None
        clabel = f"profile:{profile}" if profile != "auto" else "tier1_only"

    vid, av, err = AV2.one(mp4)
    if err:
        raise RuntimeError(f"av_feats_v2 failed: {err}")
    dur = float(av.get("dur_file") or 0)
    v3_sig = compute_v3_signals(mp4, int(av["width"]), int(av["height"]), dur)
    ff_sig = compute_first_frame_signals(mp4)
    has_audio = av.get("a_has") == 1
    lu, tp = measure_loudness(mp4) if has_audio else (None, None)
    asr_sig = compute_asr_signals(mp4, dur, asr_json=asr_json, skip_asr=skip_asr or lu is None)
    feats = {**av, **v3_sig, **ff_sig, **{k: v for k, v in asr_sig.items() if k != "asr_segs"}}

    # --- Tier 1: Global Safety Redlines ---
    safety: list[dict[str, Any]] = []

    def add_safe(metric: str, val: Any, rule: str, ok: bool, note: str = ""):
        safety.append({"tier": "safety_redline", "metric": metric, "value": val, "rule": rule, "ok": bool(ok), "note": note})

    add_safe("stream_valid", {"dur": dur, "a_has": feats.get("a_has")}, "positive duration and audio", math.isfinite(dur) and dur > 0 and has_audio)
    add_safe(
        "not_dead_screen",
        {"v_bright_std_t": round(feats["v_bright_std_t"], 4), "v_motion": round(feats["v_motion"], 4)},
        "v_bright_std_t >= 0.001 or v_motion >= 0.0005",
        feats["v_bright_std_t"] >= 0.001 or feats["v_motion"] >= 0.0005,
    )
    if "first_frame_std" in feats:
        ff_ok = (feats["first_frame_std"] >= 0.035) or (feats["first_frame_edge"] >= 0.006)
        add_safe(
            "first_frame_not_blank",
            {"std": feats["first_frame_std"], "edge": feats["first_frame_edge"], "mean": feats["first_frame_mean"]},
            "std >= 0.035 or edge >= 0.006",
            ff_ok,
            "prevents blank platform default cover",
        )
    if profile == "a_line_16x9":
        add_safe("aspect_16x9", f"{int(av['width'])}x{int(av['height'])}", "width > height", int(av["width"]) > int(av["height"]), "A-line horizontal")
    elif profile == "b_line_9x16":
        add_safe("aspect_9x16", f"{int(av['width'])}x{int(av['height'])}", "height > width", int(av["height"]) > int(av["width"]), "B-line vertical")
    elif genre_cfg is not None:
        if genre_cfg.get("aspect") == "16:9":
            add_safe("aspect_16x9", f"{int(av['width'])}x{int(av['height'])}", "width > height", int(av["width"]) > int(av["height"]), f"{genre_cfg['id']} horizontal")
        elif genre_cfg.get("aspect") == "9:16":
            add_safe("aspect_9x16", f"{int(av['width'])}x{int(av['height'])}", "height > width", int(av["height"]) > int(av["width"]), f"{genre_cfg['id']} vertical")

    sr = (genre_cfg or {}).get("safety_redlines") or {}
    snr_min = float(sr.get("voice_snr_min_db", 5.0))
    sil_max = float(sr.get("a_silence_max", 0.45))

    safety.extend(audio_checks(lu, tp, limits=sr.get("lufs_range", [-15.5, -12.5]), has_audio=has_audio))
    # Keep the original RMS statistic for profiles that explicitly request it.
    if "a_db_p95_max" in sr:
        p95, p95_max = feats.get("a_db_p95"), float(sr["a_db_p95_max"])
        add_safe("a_db_p95", p95, f"<= {p95_max} dB", p95 is not None and p95 <= p95_max, "10 ms RMS p95")

    voiced_expected = (
        profile == "a_line_16x9"
        or bool((genre_cfg or {}).get("voiced_expected", False))
        or bool(voice_json and os.path.exists(voice_json))
        or ((bucket.get("asr_rate_active") or {}).get("p50") or 0.0) >= 2.0
    )
    if voiced_expected:
        add_safe("voice_clarity_snr", round(feats.get("a_voice_snr_proxy", 0.0), 2), f">= {snr_min} dB", feats.get("a_voice_snr_proxy", 0.0) >= snr_min)
        add_safe("a_silence", round(feats.get("a_silence", 1.0), 3), f"<= {sil_max}", feats.get("a_silence", 1.0) <= sil_max)

    if feats.get("vertical") == 1 or profile == "b_line_9x16":
        # Universal edge clutter guard works for BOTH dark and light canvases
        add_safe("v_ui_right_edge", feats["v_ui_right_edge"], "<= 0.045", feats["v_ui_right_edge"] <= 0.045, "vertical UI right edge clear")
        add_safe("v_ui_bot_edge", feats["v_ui_bot_edge"], "<= 0.055", feats["v_ui_bot_edge"] <= 0.055, "vertical UI bottom edge clear")
        if feats["v_bright"] < 0.55:
            add_safe("v_ui_right_bright_ratio", round(feats["v_ui_right_bright_ratio"], 4), "<= 0.06", feats["v_ui_right_bright_ratio"] <= 0.06, "dark-bg right guard")
            add_safe("v_ui_bot_bright_ratio", round(feats["v_ui_bot_bright_ratio"], 4), "<= 0.05", feats["v_ui_bot_bright_ratio"] <= 0.05, "dark-bg bot guard")

    sub_mode = ((recipe or {}).get("dimensions", {}).get("typography_cover", {}).get("subtitle_mode")) or "auto"
    has_cues = False
    dsl_errors: list[str] = []
    if timeline_json and os.path.exists(timeline_json):
        tl = json.loads(pathlib.Path(timeline_json).read_text(encoding="utf-8"))
        segs = tl.get("segments", [])
        for i in range(len(segs) - 1):
            if segs[i]["t"] >= segs[i + 1]["t"]:
                dsl_errors.append(f"segment order error at {segs[i]['id']}")
        cues = tl.get("cues", [])
        has_cues = len(cues) > 0
        for i in range(len(cues) - 1):
            if cues[i]["t1"] > cues[i + 1]["t0"] + 1e-3:
                dsl_errors.append(f"cue overlap {cues[i]['id']} -> {cues[i+1]['id']}")
        tl_dur = tl.get("durationSec")
        if tl_dur is not None and abs(float(tl_dur) - dur) > 1.5:
            dsl_errors.append(f"duration mismatch video={dur:.2f}s vs timeline={float(tl_dur):.2f}s")
        add_safe("dsl_integrity", len(dsl_errors), "0 errors", len(dsl_errors) == 0, "; ".join(dsl_errors))

    if sub_mode != "none" and (has_cues or voiced_expected):
        if genre_cfg is not None:
            sub_min = float(sr.get("v_sub_contrast_min", 0.22))
        else:
            sub_min = 0.20 if (profile == "a_line_16x9" and feats.get("v_bright", 0.0) >= 0.75) else 0.25
        add_safe("v_sub_contrast", round(feats["v_sub_contrast"], 4), f">= {sub_min}", feats["v_sub_contrast"] >= sub_min, "readable subtitle contrast")

    # --- Tier 2: Cluster Bucket [P10, P90] Validation ---
    bucket_checks: list[dict[str, Any]] = []

    def add_bucket(metric: str, val: float | int, lo: float, hi: float, note: str = ""):
        ok = lo <= float(val) <= hi
        bucket_checks.append({
            "tier": "cluster_bucket",
            "metric": metric,
            "value": round(float(val), 4),
            "p10": lo,
            "p90": hi,
            "rule": f"[{lo}, {hi}]",
            "ok": bool(ok),
            "note": note,
        })

    vr = bucket.get("vertical_ratio")
    if vr is not None:
        if vr >= 0.8:
            add_bucket("vertical", feats["vertical"], 1, 1, "vertical cluster")
        elif vr <= 0.2:
            add_bucket("vertical", feats["vertical"], 0, 0, "horizontal cluster")

    core_metrics = [
        "v_bright", "v_dark_ratio", "negative_space_ratio",
        "cuts_per_min", "v_motion", "v_static_ratio",
        "a_bpm", "a_voice_snr_proxy", "asr_rate_active", "pause_gt_0_5s_ratio",
    ]
    for m in core_metrics:
        rg = bucket.get(m)
        if not rg or m not in feats or feats[m] is None:
            continue
        lo, hi = float(rg["p10"]), float(rg["p90"])
        note = ""
        if m == "cuts_per_min":
            # Discrete single-take resolution: in a 25s clip, 1 cut = 2.4/min, so 0 < p10 < 60/dur means 0 cuts is valid
            min_pos_cpm = 60.0 / max(dur, 1.0)
            if 0.0 < lo < min_pos_cpm:
                lo = 0.0
                note = "discrete 0-cut floor"
        add_bucket(m, feats[m], lo, hi, note)

    if "audio_drop_per_min" in bucket and bucket["audio_drop_per_min"]:
        rg = bucket["audio_drop_per_min"]
        add_bucket("audio_drop_per_min", feats["audio_drop_per_min"], float(rg["p10"]), float(rg["p90"]), "duration-normalized")
    elif "audio_drop_count" in bucket and bucket["audio_drop_count"]:
        rg = bucket["audio_drop_count"]
        add_bucket("audio_drop_count", feats["audio_drop_count"], float(rg["p10"]), float(rg["p90"]))

    if "shot_pace_slope" in bucket and bucket["shot_pace_slope"] and feats.get("cuts", 0) >= 2:
        rg = bucket["shot_pace_slope"]
        add_bucket("shot_pace_slope", feats["shot_pace_slope"], float(rg["p10"]), float(rg["p90"]))

    # --- Tier 2 (V4): Dynamic Genre Profile Sweet-Spot Validation ---
    if genre_cfg is not None:
        pacing = genre_cfg.get("pacing") or {}
        palette = genre_cfg.get("palette_90_8_2") or {}

        def add_genre_check(metric: str, val: float, lo: float, hi: float, note: str = ""):
            ok = lo <= float(val) <= hi
            bucket_checks.append({
                "tier": "genre_profile",
                "metric": metric,
                "value": round(float(val), 4),
                "p10": lo,
                "p90": hi,
                "rule": f"[{lo}, {hi}]",
                "ok": bool(ok),
                "note": note,
            })

        if "cuts_per_min" in pacing and "cuts_per_min" in feats:
            lo, hi = float(pacing["cuts_per_min"][0]), float(pacing["cuts_per_min"][1])
            min_pos_cpm = 60.0 / max(dur, 1.0)
            note = f"{genre_cfg['id']} cut cadence"
            if 0.0 < lo < min_pos_cpm:
                lo = 0.0
                note += " (short-clip 0-cut floor)"
            add_genre_check("cuts_per_min", float(feats["cuts_per_min"]), lo, hi, note)
        if "v_static_ratio" in pacing and "v_static_ratio" in feats:
            lo, hi = float(pacing["v_static_ratio"][0]), float(pacing["v_static_ratio"][1])
            add_genre_check("v_static_ratio", float(feats["v_static_ratio"]), lo, hi, "readable dwell sweet-spot")
        if "v_max_static_run_s" in pacing and "v_max_static_run" in feats and dur >= 15.0:
            lo, hi = float(pacing["v_max_static_run_s"][0]), float(pacing["v_max_static_run_s"][1])
            add_genre_check("v_max_static_run", float(feats["v_max_static_run"]), lo, hi, "controlled pause lock")
        if "first_cut_t_s" in pacing and "first_cut_t" in feats and dur >= 15.0:
            lo, hi = float(pacing["first_cut_t_s"][0]), float(pacing["first_cut_t_s"][1])
            add_genre_check("first_cut_t", float(feats["first_cut_t"]), lo, hi, "profile-calibrated opening hold")
        if "hsv_sat_range" in palette and "v_sat" in feats:
            lo, hi = float(palette["hsv_sat_range"][0]), float(palette["hsv_sat_range"][1])
            add_genre_check("v_sat", float(feats["v_sat"]), lo, hi, "90/8/2 saturation restraint")

    voice_info = None
    if voice_json and os.path.exists(voice_json):
        voice_info = json.loads(pathlib.Path(voice_json).read_text(encoding="utf-8"))

    # --- Tier 1.5: Non-blocking Anti-PPT & Pacing Advisory Warnings ---
    # A-line calibrated on Top-12 narrative benchmarks; B-line calibrated on Top-17 cross-genre Vibe benchmarks
    # with dual kinetic paradigms: 'one_shot_sim' (zero-cut physics/emergence) vs 'beat_cut_vibe' (beat-locked cuts).
    advisory_warnings: list[dict[str, Any]] = []
    is_a_line = (profile == "a_line_16x9")
    is_b_line = (profile == "b_line_9x16")

    if genre_cfg is not None:
        # Dynamic Genre Profile mode: do NOT apply legacy 2s/3s first_cut_t hard-cut advisories.
        # Mirror any out-of-sweet-spot genre checks as non-blocking advisories for transparent diagnostics.
        for gc in bucket_checks:
            if gc.get("tier") == "genre_profile" and not gc["ok"]:
                advisory_warnings.append({
                    "metric": gc["metric"],
                    "value": gc["value"],
                    "threshold": gc["rule"],
                    "note": f"Outside {genre_cfg['id']} sweet-spot ({gc.get('note', '')})",
                })
    elif is_b_line and vibe_paradigm == "one_shot_sim":
        # One-shot generative / physics simulation paradigm (e.g. bouncing-ball music, 500 pendulums, Game of Life):
        # Do NOT penalize 0 hard cuts; instead guard high whitespace, center focus, and event-driven audio density.
        if "negative_space_ratio" in feats and float(feats.get("negative_space_ratio", 0.0)) < 0.55:
            advisory_warnings.append({
                "metric": "negative_space_ratio",
                "value": round(float(feats["negative_space_ratio"]), 4),
                "threshold": ">= 0.55",
                "note": "One-shot Vibe simulation works best with clean negative space (Top-17 P50=0.85)",
            })
        if "v_center_fg_ratio" in feats and float(feats.get("v_center_fg_ratio", 0.0)) < 0.80:
            advisory_warnings.append({
                "metric": "v_center_fg_ratio",
                "value": round(float(feats["v_center_fg_ratio"]), 3),
                "threshold": ">= 0.80",
                "note": "Keep the physical hero centered with clean margins (Top-17 one-shot P50=1.64)",
            })
        if has_audio and "a_onset_rate" in feats and float(feats.get("a_onset_rate", 0.0)) < 1.2:
            advisory_warnings.append({
                "metric": "a_onset_rate",
                "value": round(float(feats["a_onset_rate"]), 3),
                "threshold": ">= 1.2/s",
                "note": "One-shot simulation needs crisp physical sound-on-event cadence (Top-17 P50=2.19/s)",
            })
    elif is_a_line or (is_b_line and vibe_paradigm == "beat_cut_vibe"):
        static_thresh = 0.40
        if float(feats.get("v_static_ratio", 0.0)) > static_thresh:
            advisory_warnings.append({
                "metric": "v_static_ratio",
                "value": round(float(feats["v_static_ratio"]), 4),
                "threshold": f"<= {static_thresh:.2f}",
                "note": "High static frame ratio (PPT feel): add continuous micro-motion, evidence zoom-in, or focus cuts (G3/G8)",
            })
        max_run_thresh = 8.0 if is_a_line else 9.0
        if (is_a_line or is_b_line) and dur >= 20.0 and "v_max_static_run" in feats and float(feats.get("v_max_static_run", 0.0)) > max_run_thresh:
            advisory_warnings.append({
                "metric": "v_max_static_run",
                "value": round(float(feats["v_max_static_run"]), 2),
                "threshold": f"<= {max_run_thresh:.1f}s",
                "note": f"Continuous static stretch > {max_run_thresh:.0f}s: break long cards with visual focus shift",
            })
        motion_thresh = 0.010 if is_b_line else (0.005 if is_a_line else 0.002)
        if float(feats.get("v_motion_3s", 0.0)) < motion_thresh:
            advisory_warnings.append({
                "metric": "v_motion_3s",
                "value": round(float(feats["v_motion_3s"]), 5),
                "threshold": f">= {motion_thresh}",
                "note": "Low first-3s motion: strengthen opening hook animation (G1)",
            })
        first_cut_thresh = 2.0 if is_a_line else (3.0 if is_b_line else 12.0)
        if dur >= 20.0 and float(feats.get("first_cut_t", 0.0)) > first_cut_thresh:
            advisory_warnings.append({
                "metric": "first_cut_t",
                "value": round(float(feats["first_cut_t"]), 2),
                "threshold": f"<= {first_cut_thresh:.1f}s",
                "note": "Slow first scene cut: top beat-cut benchmarks cut within 1.0-3.0s (G1)",
            })
        cpm_thresh = 8.0 if is_a_line else (3.0 if is_b_line else 0.0)
        if cpm_thresh > 0.0 and dur >= 20.0 and "cuts_per_min" in feats and float(feats.get("cuts_per_min", 0.0)) < cpm_thresh:
            advisory_warnings.append({
                "metric": "cuts_per_min",
                "value": round(float(feats["cuts_per_min"]), 2),
                "threshold": f">= {cpm_thresh:.1f}/min",
                "note": f"Low visual cut cadence: aim for >= {cpm_thresh:.0f} visual focus cuts/min",
            })
        if is_b_line and int(feats.get("cuts", 0)) >= 3 and "cut_on_beat" in feats and float(feats.get("cut_on_beat", 0.0)) < 0.20:
            advisory_warnings.append({
                "metric": "cut_on_beat",
                "value": round(float(feats["cut_on_beat"]), 3),
                "threshold": ">= 0.20",
                "note": "Beat-cut B-line videos should lock transitions to musical beats (Top-17 beat-cut P50=0.35)",
            })
        if is_b_line and "negative_space_ratio" in feats and float(feats.get("negative_space_ratio", 0.0)) < 0.50:
            advisory_warnings.append({
                "metric": "negative_space_ratio",
                "value": round(float(feats["negative_space_ratio"]), 4),
                "threshold": ">= 0.50",
                "note": "Top B-line Vibe videos maintain generous whitespace (Top-17 P50=0.83)",
            })
        if is_a_line and dur >= 20.0 and "v_scene_diversity" in feats and float(feats.get("v_scene_diversity", 0.0)) < 0.45:
            advisory_warnings.append({
                "metric": "v_scene_diversity",
                "value": round(float(feats["v_scene_diversity"]), 3),
                "threshold": ">= 0.45",
                "note": "Low cross-scene visual diversity: mix screen recordings, evidence zooms, and dynamic diagrams (G4)",
            })
        if is_a_line and dur >= 20.0 and float(feats.get("stage_fully_still_ratio", 0.0)) > 0.25 and float(feats.get("micro_flicker_per_min", 0.0)) > float(feats.get("macro_stage_shift_per_min", 0.0)) * 1.5:
            advisory_warnings.append({
                "metric": "stage_frozen_micro_flicker",
                "value": {
                    "stage_fully_still_ratio": feats.get("stage_fully_still_ratio"),
                    "micro_flicker_per_min": feats.get("micro_flicker_per_min"),
                    "macro_stage_shift_per_min": feats.get("macro_stage_shift_per_min"),
                },
                "threshold": "stage_still <= 0.25 or macro_shifts >= micro_flickers",
                "note": "Visual paradox (tiny badge flickers on frozen backdrop): drive camera zoom, pan, or full-stage state transitions instead of blinking labels (G3/G8)",
            })

    # --- Tier 1.5b: Voice Micro-Prosody Advisory (Top-12 benchmark calibrated) ---
    if is_a_line and isinstance(voice_info, dict):
        if "run_rate_cv" in voice_info and float(voice_info["run_rate_cv"]) < 0.16:
            advisory_warnings.append({
                "metric": "voice_run_rate_cv",
                "value": round(float(voice_info["run_rate_cv"]), 3),
                "threshold": ">= 0.16",
                "note": "Monotone speech rate (top-12 mean 0.214): split into micro-chunks with varied `prosody` speeds (G11)",
            })
        if "pause_cv" in voice_info and float(voice_info["pause_cv"]) < 0.50:
            advisory_warnings.append({
                "metric": "voice_pause_cv",
                "value": round(float(voice_info["pause_cv"]), 3),
                "threshold": ">= 0.50",
                "note": "Uniform pause lengths (top-12 zh mean 0.839): contrast tight 0.14s gaps with 0.70-0.90s twist pauses (G11)",
            })
        if "pause_long_min" in voice_info and float(voice_info["pause_long_min"]) < 1.5:
            advisory_warnings.append({
                "metric": "voice_pause_long_min",
                "value": round(float(voice_info["pause_long_min"]), 2),
                "threshold": ">= 1.5/min",
                "note": "Too few dramatic breath pauses >0.6s (top-12 zh mean 4.61/min): raise pause_policy.max_gap to 1.15 (G11)",
            })
        if "art_rate" in voice_info and float(voice_info["art_rate"]) > 6.0:
            advisory_warnings.append({
                "metric": "voice_art_rate",
                "value": round(float(voice_info["art_rate"]), 2),
                "threshold": "<= 6.0 chars/s",
                "note": "Rushed articulation rate: slow down key hook/twist/payoff chunks to speed 0.88-0.95 (G11)",
            })
        if "phrase_f0_std_st" in voice_info and float(voice_info["phrase_f0_std_st"]) < 2.5:
            advisory_warnings.append({
                "metric": "voice_phrase_f0_std_st",
                "value": round(float(voice_info["phrase_f0_std_st"]), 2),
                "threshold": ">= 2.5 st",
                "note": "Flat phrase pitch contour (top-12 zh mean 3.24 st): use distinct per-chunk `prosody` instructs (G11)",
            })

    # Old A-line composition and cut thresholds are opt-in, even for --strict.
    for item in ppt_checks(feats, profile, True):
        if strict_ppt:
            safety.append(item)
        elif not item["ok"] and not any(w["metric"] == item["metric"] for w in advisory_warnings):
            advisory_warnings.append(dict(metric=item["metric"], value=item["value"],
                                          threshold=item["rule"], note="Legacy A-line pacing reference"))
    all_checks = safety + bucket_checks
    safe_pass = sum(1 for c in safety if c["ok"])
    buck_pass = sum(1 for c in bucket_checks if c["ok"])
    return {
        "_segments": asr_sig.get("asr_segs", []),
        "id": vid,
        "cluster_id": cid,
        "cluster_label": clabel,
        "summary": {
            "safety_passed": safe_pass,
            "safety_total": len(safety),
            "bucket_passed": buck_pass,
            "bucket_total": len(bucket_checks),
            "total_passed": safe_pass + buck_pass,
            "total_checks": len(all_checks),
            "advisory_warnings": len(advisory_warnings),
            "lufs": lu,
            "true_peak_dbtp": tp,
        },
        "failed_checks": [c for c in all_checks if not c["ok"]],
        "advisory_warnings": advisory_warnings,
        "safety_checks": safety,
        "bucket_checks": bucket_checks,
        "voice_metrics": voice_info,
        "features": {k: v for k, v in feats.items() if k != "asr_segs"},
    }


def is_faststart(path: pathlib.Path) -> bool:
    """Find top-level moov before mdat. Skip payloads including extended-size boxes."""
    end = path.stat().st_size
    found_moov = False
    with path.open("rb") as f:
        while (start := f.tell()) + 8 <= end:
            header = f.read(8)
            size, kind = int.from_bytes(header[:4], "big"), header[4:]
            if size == 1:
                size = int.from_bytes(f.read(8), "big")
                if size < 16:
                    return False
            elif size == 0:
                size = end - start
            if size < 8 or start + size > end:
                return False
            if kind == b"mdat":
                return found_moov
            if kind == b"moov":
                found_moov = True
            f.seek(start + size)
    return False


def delivery_checks(master: dict, preview: dict, path: pathlib.Path) -> list[dict]:
    """Add pair-specific checks and the independently measured preview safety results."""
    a, b = master["features"], preview["features"]
    w, h = a["width"], a["height"]
    pw, ph = b["width"], b["height"]
    checks = [dict(c, metric="preview." + c["metric"]) for c in preview["safety_checks"]]

    def add(metric, value, rule, ok):
        checks.append(dict(tier="safety_redline", metric=metric, value=value, rule=rule, ok=bool(ok)))

    size = path.stat().st_size
    fast = is_faststart(path)
    delta = round(abs(a["dur_file"] - b["dur_file"]), 3)
    add("master.resolution", [w, h], "1920x1080 or 1080x1920", sorted((w, h)) == [1080, 1920])
    add("preview.bytes", size, "<= 3000000", size <= 3_000_000)
    add("preview.faststart", fast, "moov before mdat", fast)
    # Allow a one-pixel rounding difference and container/AAC padding.
    add("preview.aspect", [pw, ph], "same aspect as master", abs(pw*h - ph*w) <= max(w, h))
    add("preview.duration", delta, "duration difference <= 0.10s", delta <= 0.10)
    return checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--preview", type=pathlib.Path, help="Check delivery pair, including final preview audio, size and faststart")
    ap.add_argument("--recipe", default=None)
    ap.add_argument("--cluster-id", type=int, default=None)
    ap.add_argument("--atlas", default=None)
    ap.add_argument("--features", default=None)
    ap.add_argument("--voice", default=None)
    ap.add_argument("--timeline", default=None)
    ap.add_argument("--asr-json", default=None)
    ap.add_argument("--skip-asr", action="store_true")
    ap.add_argument(
        "--profile",
        default="auto",
        help="Legacy profile (auto|a_line_16x9|b_line_9x16|tier1_only) or V4 genre profile name/path (e.g. vox_cxy)",
    )
    ap.add_argument("--genre-profile", default=None, help="Alias for --profile when passing a V4 genre JSON name/path")
    ap.add_argument("--vibe-paradigm", choices=["auto", "one_shot_sim", "beat_cut_vibe"], default="auto")
    ap.add_argument("--strict", action="store_true", help="Exit with code 2 if any Tier 1 safety_redline check fails")
    ap.add_argument("--strict-ppt", action="store_true", help="Enable --strict and legacy A-line pacing and framing checks")
    ap.add_argument("--stamps")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.preview is not None:
        if not args.preview.is_file() or args.preview.samefile(args.video):
            ap.error("--preview requires a separate, existing preview file")

    resolved_profile = args.genre_profile or args.profile
    rep = audit(
        args.video,
        recipe_path=args.recipe,
        cluster_id=args.cluster_id,
        atlas_path=args.atlas,
        feat_path=args.features,
        voice_json=args.voice,
        timeline_json=args.timeline,
        asr_json=args.asr_json,
        skip_asr=args.skip_asr,
        profile=resolved_profile,
        vibe_paradigm=args.vibe_paradigm,
        strict=args.strict or args.strict_ppt,
        strict_ppt=args.strict_ppt,
    )
    speech=rep.pop("_segments",[])
    failures=[c for c in rep['safety_checks'] if not c['ok']]
    if failures:
        from camera_plan import accents,intervals,surgery,emit
        w,h,d,_=AV2.probe(args.video)
        runs=intervals(AV2.frames(args.video,w,h),AV2.FPS)
        tl=args.timeline if args.timeline and os.path.exists(args.timeline) else None
        stamp=args.stamps or args.asr_json
        if not stamp and tl:stamp=pathlib.Path(tl).resolve().parents[1]/'audio/char_stamps.json'
        events=accents(stamp,tl,speech)
        fps=json.loads(pathlib.Path(tl).read_text()).get('fps',30) if tl else 30
        rep['surgery']=surgery(failures,d,runs,events,rep['features'].get('first_cut_t'),fps)
        emit(rep['surgery'],args.out or args.video)
    if args.preview is not None:
        small = audit(str(args.preview), profile=resolved_profile, skip_asr=True,
                      voice_json=args.voice, timeline_json=args.timeline,
                      vibe_paradigm=args.vibe_paradigm, strict=args.strict, strict_ppt=args.strict_ppt)
        extra = delivery_checks(rep, small, args.preview)
        rep["preview"] = {"path": str(args.preview), "summary": small["summary"]}
        rep["safety_checks"].extend(extra)
        rep["failed_checks"].extend(c for c in extra if not c["ok"])
        for key in ("safety_total", "total_checks"):
            rep["summary"][key] += len(extra)
        for key in ("safety_passed", "total_passed"):
            rep["summary"][key] += sum(c["ok"] for c in extra)
        print(f"[preview] LUFS={small['summary']['lufs']} | dBTP={small['summary']['true_peak_dbtp']}")
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    s = rep["summary"]
    label = f"Cluster #{rep['cluster_id']} {rep['cluster_label']}" if rep["cluster_id"] is not None else rep["cluster_label"]
    print(
        f"[{rep['id']}] audit_v3 ({label}): "
        f"Safety {s['safety_passed']}/{s['safety_total']} | Bucket {s['bucket_passed']}/{s['bucket_total']} "
        f"| Total {s['total_passed']}/{s['total_checks']} | LUFS={s['lufs']} | dBTP={s['true_peak_dbtp']}"
    )
    if rep["failed_checks"]:
        print("Failed items:")
        for c in rep["failed_checks"]:
            print(f"  - [{c['tier']}] {c['metric']} = {c['value']} (need {c['rule']}) {c.get('note', '')}")
    if rep.get("advisory_warnings"):
        print("Advisory warnings (non-blocking):")
        for w in rep["advisory_warnings"]:
            print(f"  ! {w['metric']} = {w['value']} (target {w['threshold']}) — {w['note']}")
    if (args.strict or args.strict_ppt) and s["safety_passed"] < s["safety_total"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
