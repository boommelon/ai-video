#!/usr/bin/env python3
"""Plan a measured local v2/v3 cut. Use --metadata-only when offline."""
import argparse
from hashlib import file_digest, sha256
import json, math, os
from pathlib import Path, PureWindowsPath
import re, shutil, subprocess, sys
from urllib.parse import urlsplit

SR = 48000
LICENSES = {
    "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC0 1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
}
METER = "loudnorm=I=-14:TP=-2:LRA=11:print_format=json"

class BridgeError(ValueError):
    """No valid local asset, cut, mastering solution or timeline."""

def catalog(version=3):
    root = Path(__file__).resolve().parents[1]
    name = f"music_bank_measured_v{version}.json"
    return Path(os.getenv("AI_VIDEO_CATALOG_DIR", root / "data")) / name

def recording(t):
    if t.get("audio_path"):
        return t["audio_path"]
    name = PureWindowsPath(t["relative_track_path"])
    if name.anchor or ".." in name.parts or ":" in str(name) or name.name != t["measurement"]["input"]["filename"]:
        raise ValueError("unsafe recording name")
    tools = Path(__file__).resolve().anchor
    if t["license_name"].startswith("NCS"):
        root = os.getenv("NCS_AUDIO_DIR") or Path(tools, "tools/music/ncs")
    else:
        root = Path(os.getenv("VIRAL_BANK_DIR") or Path(tools, "tools/music/viral_bank"))
        if len(name.parts) == 1 and root.name != "tracks":
            root /= "tracks"
    return str(Path(root, *name.parts))

def _finite(x):
    return type(x) in (int, float) and math.isfinite(x)

def _rights(t, commercial_only):
    if (t.get("tier") != "A" or t.get("license_tier") != "A"
            or t.get("workflow") == "clean_plus_native" or t.get("native_mount_only")
            or t.get("native_mount_required")
            or t.get("needs_measurement") is not False or t.get("availability") != "local_decoded"):
        return None
    name, src = t.get("license_name"), urlsplit(t["source"])
    if (src.scheme != "https" or not src.hostname or not t.get("attribution_text", "").strip()
            or t["attribution_text"] != t.get("credit")):
        return None
    ncs = src.hostname == "ncs.io" or src.hostname.endswith(".ncs.io")
    if (not ncs and "ncs" not in str(t.get("license_policy", "")).lower()
            and t.get("commercial_template_safe") is True and name in LICENSES
            and t.get("license") == name and t.get("license_url") == LICENSES[name]
            and t.get("license_verified") is not False):
        return "commercial_template_safe"
    if (commercial_only is False and ncs and t.get("commercial_template_safe") is False
            and name == "NCS Free Creator (conditional)" and t.get("license") == "NCS conditional"
            and t.get("license_url") == "https://ncs.io/usage-policy"):
        return "ncs_conditional"
    return None

def _eligible(t, mood, archetype, bucket, track_id, commercial_only):
    rights = _rights(t, commercial_only)
    if (not rights or (track_id and t["id"] != track_id) or (bucket and t.get("bucket") != bucket)
            or (archetype and archetype not in t.get("recommended_archetypes", []))):
        return None
    if mood:
        vibe = t.get("vibe", "")
        tags = (vibe if isinstance(vibe, list) else re.split(r"[,|/]", vibe)) + [t.get("bucket"), t.get("genre")]
        if mood.strip().casefold() not in {v.strip().casefold() for v in tags if v}:
            return None
    m = t["measurement"]
    if (m["sample_rate"] != SR or m["full_decode"] != {"exit_code": 0, "error_bytes": 0}
            or not _finite(m["duration_s"]) or not re.fullmatch("[a-f0-9]{64}", t["file_sha256"])
            or t["file_sha256"] != m["input"]["audio_sha256"]):
        return None
    return rights

def _attack(e):
    return (isinstance(e, dict) and e.get("verified_onset") is True
            and e.get("is_intro_ramp") is False and e.get("is_rhythmic_rest_only") is False
            and _finite(e.get("t")) and e["t"] >= 1.2)

def _cut(t, rights, n, twist_s):
    m = t["measurement"]
    events = [d for d in m["drop_candidates"] if _attack(d)]
    choices = []
    for d in events:
        if (not 3.5 <= d["t"] <= m["duration_s"] - 3
                or not all(_finite(d.get(k)) for k in ("macro_drop_db", "macro_mobile_drop_db", "combined_score"))
                or d["macro_drop_db"] < 3 or d["macro_mobile_drop_db"] < 2.5):
            continue
        start = round((d["t"] - twist_s) * SR)
        if 0 <= start and start + n <= round(m["duration_s"] * SR):
            choices.append((d, start))
    if not choices:
        return None
    d, start = max(choices, key=lambda p: (p[0]["combined_score"], -p[0]["t"]))
    end, offset = start + n, round(d["t"] * SR) - start
    block = t["attribution_text"]
    if rights == "commercial_template_safe":
        block += f"\nSource: {t['source']}\n{t['license_url']}\nChanges: excerpt, level mastering and sync to picture."
    else:
        block += "\nConditional reference only. Separate clearance required for commercial templates."
    plan = {k: t[k] for k in ("id", "title", "artist", "license_name", "license_url", "source",
                              "audio_path", "file_sha256", "commercial_template_safe")}
    plan.update(rights=rights, bucket=t.get("bucket"), attribution_block=block, sample_rate=SR,
                trim_start_sample=start, trim_end_sample=end, trim_start_s=start / SR, trim_end_s=end / SR,
                duration_s=n / SR, twist_s=twist_s, drop_s=d["t"], timeline_drop_s=offset / SR,
                anchor_error_ms=abs(offset / SR - twist_s) * 1000, drop_event=d,
                target_lufs=-14, pre_encode_ceiling_dbtp=-2, local_master_verified=False,
                audio_analysis=dict(duration_s=n / SR, drop_candidates=[{"t": offset / SR}],
                    onsets_s=sorted((round(e["t"] * SR) - start) / SR for e in events
                                    if start < round(e["t"] * SR) < end)))
    if rights == "commercial_template_safe":
        plan["trim_filter"] = (
            f"aresample={SR},aformat=sample_fmts=flt:channel_layouts=stereo,"
            f"atrim=start_sample={start}:end_sample={end},asetpts=PTS-STARTPTS")
    return plan

def query(bank, duration_s, twist_s, *, mood=None, archetype=None, bucket=None,
          track_id=None, commercial_only=True):
    """Return ranked metadata plans, at most one per local master. Never read audio."""
    if type(commercial_only) is not bool:
        raise BridgeError("commercial_only must be boolean")
    if (not _finite(duration_s) or not _finite(twist_s)
            or not 0 < round(twist_s * SR) < round(duration_s * SR)):
        raise BridgeError("twist must be inside a positive duration on the 48 kHz grid")
    try:
        raw = Path(bank).read_bytes()
        data = json.loads(raw)
    except (OSError, ValueError) as exc:
        raise BridgeError(f"cannot open bank {bank}: {exc}") from exc
    if (not isinstance(data, dict) or data.get("schema") not in ("music_bank_measured_v2", "music_bank_measured_v3")
            or not isinstance(data.get("tracks"), list)):
        raise BridgeError("expected a measured v2 or v3 bank with tracks")
    plans = []
    for t in data["tracks"]:
        try:
            rights = _eligible(t, mood, archetype, bucket, track_id, commercial_only)
            if rights:
                t["audio_path"] = recording(t)
                if plan := _cut(t, rights, round(duration_s * SR), twist_s):
                    plans.append(plan)
        except (KeyError, TypeError, AttributeError, ValueError, OverflowError):
            continue  # Fail closed for malformed track records.
    if not plans:
        raise BridgeError("no licensed, measured full-length match above both macro thresholds")
    plans.sort(key=lambda p: (-p["drop_event"]["combined_score"], p["id"]))
    unique, digest = {}, sha256(raw).hexdigest()
    for p in plans:
        p["bank_sha256"] = digest
        unique.setdefault(p["file_sha256"], p)
    return list(unique.values())

def snap(plan, shotlist=None, *, fps=30, tolerance_s=.03, anatomy=None):
    """Delegate to the project's unmodified snap_shotlist and its timeline guard."""
    if anatomy is None:
        try:
            from importlib import import_module
            anatomy = import_module(".audio_anatomy", __package__) if __package__ else import_module("audio_anatomy")
        except ImportError as exc:
            raise BridgeError(f"make ai-video/_lib importable for snapping: {exc}") from exc
    if shotlist is None:
        shotlist = dict(project_id="music_bridge", fps=fps, aspect_ratio="9:16", shots=[
            dict(duration_s=plan["twist_s"]), dict(duration_s=plan["duration_s"] - plan["twist_s"])])
    if not isinstance(shotlist, dict) or not _finite(shotlist.get("fps")) or shotlist["fps"] <= 0:
        raise BridgeError("shotlist requires positive fps")
    fps = shotlist["fps"]
    result = anatomy.snap_shotlist(shotlist, plan["audio_analysis"], tolerance_s=tolerance_s)
    frames = result["audio_plan"]["boundaries_frames"]
    if abs(frames[-1] / fps - plan["duration_s"]) > .0005:
        raise BridgeError("picture duration differs from the trimmed window on this frame grid")
    for cut, frame in zip(result["audio_plan"]["cuts"], frames[1:-1]):
        if (cut["snapped"] is True and abs(cut["snapped_s"] - plan["timeline_drop_s"]) <= .000501
                and abs(cut["provisional_s"] - plan["twist_s"]) <= .030001):
            delta = abs(frame / fps - plan["timeline_drop_s"]) * 1000
            if delta <= 30 and abs(frame / fps - plan["twist_s"]) <= .03:
                return dict(shotlist=result, reveal_frame=frame, frame_anchor_error_ms=delta)
    raise BridgeError("no protected reveal boundary within 30 ms on this frame grid")

def _executable():
    ff = os.getenv("FFMPEG") or shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        return get_ffmpeg_exe()
    except (ImportError, RuntimeError) as exc:
        raise BridgeError("FFmpeg offline. Set FFMPEG or use --metadata-only") from exc

def _measure(command, graph, n):
    args = command + ["-filter_complex", f"[0:a:0]{graph},asplit=2[out][m];[m]{METER},anullsink",
                      "-map", "[out]", "-f", "f32le", "pipe:1"]
    proc = subprocess.run(args, capture_output=True, timeout=180)
    if proc.returncode or len(proc.stdout) != n * 8:
        raise BridgeError("FFmpeg failed or changed the sample count: " + proc.stderr[-300:].decode(errors="replace"))
    log = proc.stderr
    try:
        stats = json.loads(log[log.rindex(b"{"):log.rindex(b"}")+1])
        levels = float(stats["input_i"]), float(stats["input_tp"])
        if all(map(math.isfinite, levels)):
            return levels
    except (ValueError, KeyError, TypeError):
        pass
    raise BridgeError("missing/nonfinite window loudness or true peak")

def _calibrate(meter, before):
    """Wave 2 fixed gain first, then latency-compensated 4x limiting if needed."""
    lufs, tp = before
    gain = round(-14 - lufs, 2)
    if tp + gain <= -2.01:
        graph = f"volume={gain:.2f}dB:precision=double,aformat=sample_fmts=flt"
        out, peak = meter(graph)
        if abs(out + 14) <= .1 and peak <= -2.01:
            return graph, out, peak
    for limit in (.72, .66, .60):
        drive = round(-13.7 - lufs, 2)
        for _ in range(4):
            body = (f"volume={drive:.2f}dB:precision=double,aresample=192000,"
                    f"alimiter=limit={limit}:attack=5:release=60:level=0:latency=1,aresample=48000")
            mid, peak = meter(body + ",aformat=sample_fmts=flt")
            makeup = round(-14 - mid, 2)
            if peak + makeup > -2.01:
                drive += max(.5, peak + makeup + 2.3)
                continue
            graph = body + f",volume={makeup:.2f}dB:precision=double,aformat=sample_fmts=flt"
            out, peak = meter(graph)
            if abs(out + 14) <= .1 and peak <= -2.01:
                return graph, out, peak
            drive += makeup
    raise BridgeError("cannot certify -14 ±0.1 LUFS / ≤-2 dBTP on this window")

def master_plan(plan, ffmpeg=None):
    """Check SHA-256, meter the exact PCM window, remeasure the proposed master. No output files."""
    if (plan.get("rights") != "commercial_template_safe" or plan.get("commercial_template_safe") is not True
            or plan.get("license_name") not in LICENSES or LICENSES[plan["license_name"]] != plan.get("license_url")):
        raise BridgeError("only commercial-safe rows may be mastered")
    path = Path(plan["audio_path"])
    if not path.is_file():
        raise BridgeError(f"local audio offline or missing: {path}. Use --metadata-only for lookup")
    kind = path.suffix[1:].lower()
    if kind not in ("mp3", "flac", "wav"):
        raise BridgeError("expected a local MP3, FLAC or WAV file")
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != plan["file_sha256"]:
            raise BridgeError(f"master SHA-256 mismatch: {path}")
    cmd = [ffmpeg or _executable(), "-nostdin", "-hide_banner", "-nostats", "-xerror", "-n",
           "-protocol_whitelist", "file", "-format_whitelist", kind, "-i", str(path.resolve())]
    n, trim = plan["trim_end_sample"] - plan["trim_start_sample"], plan["trim_filter"]
    before = _measure(cmd, trim, n)
    graph, lufs, peak = _calibrate(lambda g: _measure(cmd, trim + "," + g, n), before)
    render = cmd + ["-map", "0:a:0", "-af", trim + "," + graph, "-ar", str(SR), "-ac", "2",
                    "-c:a", "pcm_f32le", "-map_metadata", "-1", "master.wav"]
    return dict(plan, local_master_verified=True, cut_lufs=before[0], cut_dbtp=before[1],
                master_lufs=lufs, master_dbtp=peak, mastering_filter=graph, ffmpeg_argv=render)

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bank", type=Path, default=os.getenv("AI_VIDEO_MUSIC_BANK") or catalog())
    for flag in ("--duration-s", "--twist-s"):
        ap.add_argument(flag, type=float, required=True)
    for key in ("mood", "archetype", "bucket", "track-id"):
        ap.add_argument("--" + key)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--commercial-only", dest="commercial", action="store_true", default=True)
    mode.add_argument("--include-conditional", dest="commercial", action="store_false", help="metadata only")
    ap.add_argument("--metadata-only", action="store_true")
    ap.add_argument("--snap", action="store_true", help="snap a two-shot reveal with audio_anatomy")
    ap.add_argument("--shotlist", type=Path, help="snap existing unbound shots instead")
    ap.add_argument("--fps", type=float, default=30, help="two-shot FPS, ignored when a shotlist supplies FPS")
    ap.add_argument("--tolerance-s", type=float, default=.03, help="other cuts only, reveal stays within 30 ms")
    try:
        a = ap.parse_args(argv)
        if not a.commercial and not a.metadata_only:
            raise BridgeError("--include-conditional requires --metadata-only")
        matches = query(a.bank, a.duration_s, a.twist_s, mood=a.mood, archetype=a.archetype, bucket=a.bucket,
                        track_id=a.track_id, commercial_only=a.commercial)
        p = matches[0]
        if not a.metadata_only:
            p = master_plan(next((r for r in matches if Path(r["audio_path"]).is_file()), p))
        if a.snap or a.shotlist:
            shots = json.loads(a.shotlist.read_bytes()) if a.shotlist else None
            p.update(snap(p, shots, fps=a.fps, tolerance_s=a.tolerance_s))
        print(json.dumps(p, ensure_ascii=False, allow_nan=False, indent=2))
        return 0
    except (ValueError, TypeError, KeyError, OSError, OverflowError, subprocess.SubprocessError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
