#!/usr/bin/env python3
"""Unified AI-Video Studio Orchestrator (_lib/studio.py).

Single-source-of-truth (`episode.json`) + file-level state machine (`state.json`)
+ content-hashed incremental caching for both A-line (16:9 commercial) and
B-line (9:16 vibe) episodes.

Subcommands:
  init      Create a standard episode skeleton with episode.json
  promote   Promote a passed B-line idea-to-vibe run into a full production project
  status    Show current pipeline state, cache validity, and next recommended action
  production  Plan, reserve, repair and assemble local shot jobs
  edit-map    Compare cuts, visible cues, state changes and audience buckets
  recut       Assemble a new edit by caption or shot ID with synchronized audio
  frame-plan  Solve a protected-region camera path
  captions    Write switchable timed captions including authored sound cues
  tts       Incremental per-chunk CosyVoice3 synthesis on render-host RTX 3060
  audio     Align Chinese characters, synthesize/mix -14 LUFS master, lock timeline.json
  render    Render Remotion master MP4 (or stills) + generate 8-frame QA contact sheet
  audit     Run profile-aware audit_v3.py safety gate (with first-frame blank check)
  cover     Plan or generate local platform covers from artwork, shots or events
  direct    Prepare two prompt strategies and optional visual references
  stage     Plan and inspect motion, cuts and contact sound
  take-study Audit evidence from paired generations
  pose-read Extract joint coordinates locally from a clip
  pose-diff Compare a returned pose track with the rehearsal
  run       Run audio -> render -> audit -> cover sequentially (skipping cached stages)
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import wave
from datetime import datetime, timezone
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
AI_VIDEO_ROOT = HERE.parent
CLOUD_ROOT = pathlib.Path.home() / "assistant-home" / "work" / "ai-video"
DESIGNS = ("blank", "preset", "adaptive")
NODES = HERE / "node_modules"

sys.path.insert(0, str(HERE))
import design_genesis as DG  # noqa: E402
from mix_timeline import PictureEdit
from media_tools import find_chrome, stage_outputs  # noqa: E402
import narrative_templates as NT  # noqa: E402
import style_packs as SP  # noqa: E402


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_json(obj: Any) -> str:
    return sha256_bytes(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8"))


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: pathlib.Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: pathlib.Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as f:
        tmp = pathlib.Path(f.name)
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    tmp.replace(path)


def load_episode(proj: pathlib.Path) -> dict[str, Any]:
    ep_file = proj / "episode.json"
    if not ep_file.is_file():
        raise FileNotFoundError(f"Missing {ep_file}. Run `studio.py <dir> init` first.")
    return read_json(ep_file)


def load_state(proj: pathlib.Path) -> dict[str, Any]:
    st_file = proj / "state.json"
    if st_file.is_file():
        return read_json(st_file)
    return {"version": 1, "stages": {}}


def save_stage(proj: pathlib.Path, stage: str, record: dict[str, Any], *,
               destination: pathlib.Path | None = None) -> dict[str, Any]:
    st = load_state(proj)
    st.setdefault("stages", {})[stage] = {**record, "updated_at": utc_now()}
    write_json(destination or proj / "state.json", st)
    return st


def remotion_cli(proj: pathlib.Path) -> pathlib.Path:
    # Prefer a project's own pinned CLI. Resolve dependencies only for a render,
    # so init and cache hits also work on hosts without npm or symlink rights.
    local = proj / "node_modules"
    modules = local if local.is_dir() else NODES
    binary = modules / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion")
    if not binary.is_file():
        raise FileNotFoundError(f"Missing {binary}. Install project dependencies or run npm ci in {HERE}.")
    if modules == NODES and not local.is_dir():
        try:
            local.symlink_to(NODES, target_is_directory=True)
        except OSError as exc:
            raise OSError(f"Cannot link {local}. Install Remotion locally or enable directory links.") from exc
    return binary


def browser_options() -> list[str]:
    return [f"--browser-executable={find_chrome()}"] if os.getenv("CHROME_PATH") else []


# ---------------------------------------------------------------------------
# Stage 0: init & promote
# ---------------------------------------------------------------------------

def _check_new_project(proj: pathlib.Path) -> None:
    # A standalone copy of _lib has no project entry documents to check.
    if not proj.resolve().is_relative_to(AI_VIDEO_ROOT):
        return
    if AI_VIDEO_ROOT != CLOUD_ROOT and not any(
        (AI_VIDEO_ROOT / name).is_file() for name in
        ("AGENTS.md", "GEMINI.md", "CLAUDE.md", "制作进度.md", "docs/CREATIVE_PROTOCOLS.md")
    ):
        return
    from repo_hygiene import check_repo_hygiene
    report = check_repo_hygiene(AI_VIDEO_ROOT, include_legacy=False)
    if not report["ok"]:
        raise ValueError("repo_hygiene failed:\n" + "\n".join(report["errors"]))


def _cloud_workspace() -> bool:
    return os.name != "nt" and AI_VIDEO_ROOT == CLOUD_ROOT


def _require_render_host() -> None:
    if _cloud_workspace():
        raise RuntimeError("请将项目同步到 render-host 并在该机运行渲染或封面命令。")


def cmd_init(
    proj: pathlib.Path,
    line: str,
    ep_id: str,
    title: str,
    style: str | None = None,
    narrative: str | None = None,
    design: str = "blank",
    history_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    ep_file = proj / "episode.json"
    if ep_file.exists():
        raise FileExistsError(f"{ep_file} already exists; refusing to overwrite.")

    if design not in DESIGNS:
        raise ValueError(f"Unknown design mode {design!r}")
    _check_new_project(proj)
    line = line.upper()
    is_a = line == "A"
    w, h = (1920, 1080) if is_a else (1080, 1920)
    comp = "".join(p.capitalize() for p in ep_id.replace("-", "_").split("_") if p) or "EpisodeMain"

    # Adaptive adds a worksheet. Only preset asks the routers to choose.
    legacy = design == "preset"
    routing = SP.recommend_styles(title, line=line, history_path=history_path, top_k=3) if legacy else {}
    chosen_preset = style or routing.get("recommended")
    style_block = SP.build_episode_style_block(chosen_preset, routing=routing) if chosen_preset else {}
    nar_routing = NT.recommend_template(title, style_preset=chosen_preset) if legacy and is_a else {}
    chosen_narrative = narrative or nar_routing.get("recommended")
    narrative_block = NT.build_episode_narrative_block(chosen_narrative, routing=nar_routing) if chosen_narrative else None
    design_block = None
    if design == "adaptive":
        design_block = DG.build_adaptive_scaffold(title, line=line, narrative_id=chosen_narrative)
        if style_block:
            style_block["mode"] = "adaptive"

    episode = {
        "schema_version": 1,
        "id": ep_id,
        "line": "A" if is_a else "B",
        "title": title,
        "composition": comp,
        "entry": "src/index.ts",
        "width": w,
        "height": h,
        "fps": 30,
        "audit_profile": ("a_line_16x9" if legacy else "tier1_only") if is_a else "b_line_9x16",
        "output_mp4": f"out/{ep_id}.mp4",
        **({"style": style_block} if style_block else {}),
        **({"design_mode": design} if not legacy else {}),
        **({"design_system": design_block} if design_block else {}),
        **({"narrative": narrative_block} if narrative_block else {}),
        "tts": {
            "enabled": legacy and is_a,
            "remote_host": "render-host",
            "remote_cosy_dir": r"E:\tools\tts\CosyVoice",
            "remote_python": r"E:\tools\tts\CosyVoice\.venv\Scripts\python.exe",
            **({
                "prompt_wav": "ref_yunxi.wav",
                "instruct": "You are a helpful assistant. 干脆利落、带极客实战分享感与呼吸节奏的科技口播，咬字清晰自然，重点反转前微顿<|endofprompt|>",
            } if legacy else {}),
            "speed": 1.00,
            "chunks": [],
        },
        "audio": {
            **({k: style_block[k] for k in ("bgm_style", "bpm")} if style_block else {}),
            "bgm_gain_db": -25.0,
            "duck_depth": 0.72,
            "lead_in_sec": 0.12,
            "master_wav": f"audio/mix_{ep_id}.wav",
            "public_wav": f"public/mix_{ep_id}.wav",
            "pause_policy": {
                "mode": "adaptive",
                "min_gap": 0.04,
                "long_gap_threshold": 0.55,
                "long_gap_scale": 0.85,
                "max_gap": 1.15,
            } if legacy else {"mode": "preserve_natural"},
            "cues": [],
            "segments": [],
            "beats": [],
            "sfx": [],
        },
        "visual_beats": [],
        "cover": {
            **({
                "theme": style_block["cover_theme"],
                "badge": f"AI 实战极客 · {style_block['name']}" if is_a else "VIBE CODING",
                "accent": style_block["palette"]["accent"],
            } if style_block else {}),
            "headline": title,
            "subline": "",
            "assets": [],
            "platforms": ["bilibili", "xhs"] if is_a else ["douyin"],
        },
        "publish": {
            "bilibili": {"title": title, "desc": "", "tags": [], "pinned_comment": ""},
            "xhs": {"title": title[:20], "body": "", "tags": [], "pinned_comment": ""},
        },
    }
    write_json(ep_file, episode)
    for d in ("src", "public/assets", "audio/chunks", "check", "out"):
        (proj / d).mkdir(parents=True, exist_ok=True)
    if not (proj / "package.json").exists():
        write_json(proj / "package.json", {"name": ep_id, "version": "1.0.0", "private": True})
    if not (proj / "tsconfig.json").exists():
        write_json(
            proj / "tsconfig.json",
            {
                "compilerOptions": {
                    "target": "ES2022",
                    "module": "ESNext",
                    "moduleResolution": "Bundler",
                    "jsx": "react-jsx",
                    "strict": False,
                    "esModuleInterop": True,
                    "skipLibCheck": True,
                    "resolveJsonModule": True,
                }
            },
        )
    save_stage(proj, "init", {"status": "done", "episode_sha": sha256_file(ep_file), "style_preset": chosen_preset, "narrative_template": chosen_narrative})
    return {
        "ok": True,
        "project": str(proj),
        "episode": str(ep_file),
        "design_mode": design,
        "style": chosen_preset,
        "style_candidates": routing.get("candidates", []),
        "last_used_preset": routing.get("last_used_preset"),
        "narrative": chosen_narrative,
        "narrative_candidates": nar_routing["candidates"] if nar_routing else [],
    }


def cmd_design(proj: pathlib.Path, brief: bool = False) -> dict[str, Any]:
    """Audit an episode's adaptive design_system or emit a Director Design Brief."""
    ep = load_episode(proj)
    rep = DG.audit_design_system(ep)
    out: dict[str, Any] = {"id": ep.get("id"), **rep}
    if brief:
        out["brief"] = DG.format_director_brief(ep)
    return out


def cmd_narrative(proj: pathlib.Path, set_template: str | None = None) -> dict[str, Any]:
    """Inspect recommended narrative template & editing grammar, or switch template."""
    ep = load_episode(proj)
    style_preset = (ep.get("style") or {}).get("preset")
    routing = NT.recommend_template(ep.get("title", ep["id"]), style_preset=style_preset)
    if not set_template:
        return {
            "id": ep["id"],
            "current_narrative": ep.get("narrative"),
            "routing": routing,
            "available_templates": {k: v["name"] for k, v in NT.NARRATIVE_TEMPLATES.items()},
        }
    block = NT.build_episode_narrative_block(set_template, routing=routing)
    ep["narrative"] = block
    write_json(proj / "episode.json", ep)
    save_stage(proj, "narrative", {"status": "done", "template": set_template})
    return {"ok": True, "id": ep["id"], "narrative": block}


def cmd_style(
    proj: pathlib.Path,
    set_preset: str | None = None,
    history_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Inspect anti-collision style recommendations or switch this episode's style pack."""
    ep = load_episode(proj)
    line = ep.get("line", "A")
    routing = SP.recommend_styles(ep.get("title", ep["id"]), line=line, history_path=history_path, top_k=3)
    if not set_preset:
        return {
            "id": ep["id"],
            "current_style": ep.get("style"),
            "routing": routing,
        }
    style_block = SP.build_episode_style_block(set_preset, routing=routing)
    ep["style"] = style_block
    ep.setdefault("audio", {})["bgm_style"] = style_block["bgm_style"]
    ep["audio"]["bpm"] = style_block["bpm"]
    ep.setdefault("cover", {})["theme"] = style_block["cover_theme"]
    ep["cover"]["accent"] = style_block["palette"]["accent"]
    write_json(proj / "episode.json", ep)
    save_stage(proj, "style", {"status": "done", "preset": set_preset})
    return {"ok": True, "id": ep["id"], "style": style_block, "synced": ["audio.bgm_style", "audio.bpm", "cover.theme", "cover.accent"]}


def cmd_promote(proj: pathlib.Path, run_dir: pathlib.Path, design: str = "blank") -> dict[str, Any]:
    """Promote an owner-approved B-line idea-to-vibe run into a full production project."""
    from vibe_preview import inspect_run

    run_dir = run_dir.resolve()
    try:
        state = inspect_run(run_dir)
        rev = read_json(run_dir / "review.json")
    except (KeyError, TypeError, AttributeError, OSError) as exc:
        raise ValueError(f"Promote blocked: incomplete B-line run ({exc}). Restore inputs and run workflow.py next.") from exc
    if not state.approved(rev):
        raise ValueError("Promote blocked: need an owner selection and approval bound to the current "
                         "preview, shots and sources. Run workflow.py <run> next, render and review.")

    # Freeze just the reviewed files before creating a project. Other TSX drafts
    # in src/ must not silently become part of the promoted episode.
    sources = {}
    for name, shot in state.shots.items():
        src = run_dir / "src" / f"{name}.tsx"
        data = src.read_bytes()
        if sha256_bytes(data) != shot.source:
            raise ValueError(f"Promote blocked: source changed during promotion ({name}).")
        sources[src.name] = data

    sb = state.storyboard
    card = state.selected["card"]
    ep_id = card["id"]
    res = cmd_init(proj, "B", ep_id, card["title"], design=design)
    ep = load_episode(proj)
    ep["source_vibe_run"] = {
        "run_dir": str(run_dir),
        **state.review_key(),
        "revision": sb["revision"],
        "theme": card["theme"],
        "owner_review_note": rev.get("note", ""),
    }
    beats = sb.get("beats", [])
    if design != "preset":
        ep["visual_beats"] = beats
        if beats and beats[-1].get("end_s"):
            ep["audio"]["target_dur_s"] = beats[-1]["end_s"]
    ep["audio"]["segments"] = [
        {
            "id": b["shot_id"],
            "scene": b["shot_id"],
            "label": f"{b['shot_id']} // {b.get('action', '')[:36]}",
            "fixed_t": b["start_s"],
            **({"transitionSec": 0.25} if design == "preset" else {}),
        }
        for b in beats
    ]
    if isinstance(ep.get("design_system"), dict) and ep["design_system"].get("mode") == "adaptive":
        ep["design_system"]["story_primitives"] = [
            {
                "beat_id": b.get("shot_id") or f"b{idx}",
                "entity": b.get("subject") or b.get("prop") or card.get("metaphor") or card.get("title", ""),
                "physical_action": b.get("action") or "",
                "audio_cue": b.get("audio_cue") or "",
            }
            for idx, b in enumerate(beats, 1)
        ]
    write_json(proj / "episode.json", ep)

    # Copy approved roughcut shot TSX files into src/roughcut_shots/ as reference
    ref_dir = proj / "src" / "roughcut_shots"
    ref_dir.mkdir(parents=True, exist_ok=True)
    for filename, data in sources.items():
        (ref_dir / filename).write_bytes(data)

    save_stage(proj, "promote", {"status": "done", "from_run": str(run_dir), **state.review_key()})
    return {**res, "promoted_from": str(run_dir), "shots_copied": len(sources)}


# ---------------------------------------------------------------------------
# Stage 1: Incremental remote CosyVoice3 TTS
# ---------------------------------------------------------------------------

def _chunk_sig(tts_cfg: dict[str, Any], chunk: dict[str, Any]) -> str:
    import speech_batch as speech

    # Identity follows the sound. An edit may move a line or change its gap.
    return sha256_json({
        **speech.utterance(tts_cfg, chunk),
        "model": speech.MODEL,
        "runner": sha256_bytes(speech.RUNNER.encode()),
        "host": tts_cfg.get("remote_host", "render-host"),
        "root": tts_cfg.get("remote_cosy_dir", speech.COSY),
        "python": tts_cfg.get("remote_python", speech.PYTHON),
        "prompt": tts_cfg.get("prompt_wav", "ref_yunxi.wav"),
        "revision": tts_cfg.get("voice_revision"),
        "take": chunk.get("take"),
    })


def _sftp_batch(host: str, operation: str, files: list[tuple[str, str]]) -> None:
    def quote(path: str) -> str:
        if any(c in path for c in '\r\n"'):
            raise ValueError(f"Unsupported SFTP path: {path!r}")
        return f'"{path}"'

    batch = "".join(f"{operation} {quote(src)} {quote(dst)}\n" for src, dst in files)
    subprocess.run(["sftp", "-R", "2", "-B", "16384", "-b", "-", host],
                   input=batch.encode("utf-8"), check=True)


def cmd_tts(proj: pathlib.Path, force: bool = False) -> dict[str, Any]:
    import speech_batch as speech

    folder = proj / "audio/chunks"
    if folder.is_symlink() or folder.parent.is_symlink():
        raise ValueError("Expected a project-local speech directory")
    with speech.project_lock(folder):
        ep = load_episode(proj)
        cfg = ep.get("tts") or {}
        chunks = cfg.get("chunks") or []
        if not cfg.get("enabled", True) or not chunks:
            # A temporary disable must not erase provenance on re-enable.
            return {"stage": "tts", "status": "skipped"}
        speech.validate_chunks(chunks)
        state = load_state(proj)
        old = state["stages"].get("tts", {})
        cache = old.get("chunks", {}) if old.get("status") == "done" and not force else {}
        if not isinstance(cache, dict):
            cache = {}
        signatures = {ch["id"]: _chunk_sig(cfg, ch) for ch in chunks}

        def path(cid):
            return folder / f"{cid}.wav"

        def snapshot():
            return {cid: sha256_file(path(cid)) if path(cid).is_file() else None
                    for cid in signatures}

        before = snapshot()
        ready, valid = {}, set()
        wanted = set(signatures.values())
        for cid, previous in cache.items():
            if (not speech.valid_id(cid) or not isinstance(previous, dict)
                    or previous.get("sig") not in wanted):
                continue
            source = path(cid)
            if source.is_symlink() or not source.is_file() or sha256_file(source) != previous.get("wav_sha"):
                continue
            try:
                speech.pcm_info(source)
            except ValueError:
                continue
            ready[previous["sig"]] = (source, previous["wav_sha"])
            if previous["sig"] == signatures.get(cid):
                valid.add(cid)

        kept, pending = [], []
        for ch in chunks:
            cid = ch["id"]
            if cid in valid:
                kept.append(cid)
            else:
                pending.append(ch)

        if not pending and set(cache) == set(signatures):
            return {"stage": "tts", **old, "cached": kept, "synthesized": [], "reused": []}

        state_path = proj / "state.json"
        targets = [path(ch["id"]) for ch in pending] + [state_path]
        with stage_outputs(targets, replace=True) as files:
            jobs, copies, synthesized, reused = [], [], [], []
            for ch in pending:
                cid = ch["id"]
                sig = signatures[cid]
                dest = files[path(cid)]
                if sig in ready:
                    copies.append((cid, dest, ready[sig]))
                else:
                    jobs.append((ch, dest))
                    synthesized.append(cid)
                    ready[sig] = (dest, None)
            batch = speech.synthesize(cfg, jobs, _sftp_batch) if jobs else None
            for cid, dest, (src, digest) in copies:
                shutil.copyfile(src, dest)
                if digest and sha256_file(dest) != digest:
                    raise RuntimeError("Cached speech changed during reuse")
                reused.append(cid)
            records = {
                cid: {"sig": sig, "wav_sha": sha256_file(files.get(path(cid), path(cid)))}
                for cid, sig in signatures.items()
            }
            rec = dict(status="done", batch=batch, synthesized=synthesized, cached=kept,
                       reused=reused, chunks=records)
            save_stage(proj, "tts", rec, destination=files[state_path])
            if ep != load_episode(proj) or state != load_state(proj) or before != snapshot():
                raise RuntimeError("Speech inputs, project state or recordings changed during synthesis")
        return {"stage": "tts", **rec}


# ---------------------------------------------------------------------------
# Stage 2: Audio align + master mix + timeline lock
# ---------------------------------------------------------------------------

def _synth_apple_tech_bgm(out_path: pathlib.Path, dur_s: float, bpm: float = 104.0) -> None:
    import numpy as np

    sr = 48000
    n = int(round((dur_s + 1.0) * sr))
    L = np.zeros(n, dtype=np.float64)
    R = np.zeros(n, dtype=np.float64)

    def add_note(start_s: float, freq: float, d_s: float, amp: float, pan: float = 0.0):
        i0 = int(start_s * sr)
        ln = int(d_s * sr)
        if i0 >= n or i0 < 0:
            return
        ln = min(ln, n - i0)
        lt = np.arange(ln) / sr
        env = np.exp(-lt * 5.8) * (1.0 - np.exp(-lt * 160.0))
        sig = (np.sin(2 * np.pi * freq * lt) + 0.24 * np.sin(2 * np.pi * freq * 2 * lt)) * env * amp
        L[i0 : i0 + ln] += sig * np.sqrt(0.5 * (1.0 - pan))
        R[i0 : i0 + ln] += sig * np.sqrt(0.5 * (1.0 + pan))

    def add_soft_kick(start_s: float, amp: float = 0.22):
        i0 = int(start_s * sr)
        ln = min(int(0.20 * sr), n - i0)
        if ln <= 0:
            return
        lt = np.arange(ln) / sr
        freq = 48.0 + 96.0 * np.exp(-lt * 34.0)
        phase = 2 * np.pi * np.cumsum(freq) / sr
        sig = np.sin(phase) * np.exp(-lt * 15.0) * amp
        L[i0 : i0 + ln] += sig
        R[i0 : i0 + ln] += sig

    beat = 60.0 / bpm
    chords = [
        (261.63, 329.63, 392.00, 493.88),
        (220.00, 261.63, 329.63, 392.00),
        (174.61, 220.00, 261.63, 349.23),
        (196.00, 246.94, 293.66, 392.00),
    ]
    b_idx = 0
    cur = 0.0
    while cur < dur_s + 0.5:
        add_soft_kick(cur, 0.22 if b_idx % 2 == 0 else 0.13)
        chord = chords[(b_idx // 4) % len(chords)]
        if b_idx % 4 == 0:
            add_note(cur, chord[0] * 0.5, beat * 3.8, 0.14, pan=0.0)
        add_note(cur, chord[b_idx % len(chord)] * 2.0, 0.32, 0.075, pan=0.22 if b_idx % 2 else -0.22)
        if b_idx % 2 == 1:
            add_note(cur + beat * 0.5, chord[(b_idx + 1) % len(chord)] * 2.0, 0.22, 0.05, pan=-0.18)
        cur += beat
        b_idx += 1

    peak = max(np.max(np.abs(L)), np.max(np.abs(R)), 1e-6)
    gain = 0.72 / peak
    stereo = np.stack([L * gain, R * gain], axis=-1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _audio_files(proj, ep):
    from speech_batch import validate_chunks
    validate_chunks((ep.get("tts") or {}).get("chunks") or [])
    cfg = ep.get("audio") or {}
    style = cfg.get("bgm_style") or ("none" if ep.get("design_mode") in ("blank", "adaptive")
                                     else "apple_tech")
    chunks = (ep.get("tts") or {}).get("chunks") or []
    if not chunks and not cfg.get("external_bgm_wav") and style == "none" and not cfg.get("sfx"):
        return {}
    files = {"master": proj / cfg.get("master_wav", f"audio/mix_{ep['id']}.wav"),
             "public": proj / cfg.get("public_wav", f"public/mix_{ep['id']}.wav"),
             "timeline": proj / "src/timeline.json",
             **{k: proj / f"audio/stems/{k}.wav" for k in ("voice", "music", "sfx")}}
    if chunks:
        for name in ("voice_clean.wav", "voice_metrics.json", "char_stamps.json"):
            files[name] = proj / "audio" / name
    if style == "apple_tech" and not cfg.get("external_bgm_wav"):
        files["synth"] = proj / f"audio/bgm_{ep['id']}.wav"
    return files


def _audio_input(proj, ep):
    cfg = ep.get("audio") or {}
    external = cfg.get("external_bgm_wav")
    chunks = (ep.get("tts") or {}).get("chunks") or []
    inputs = {name: sha256_file(HERE / name) for name in
              ("studio.py", "build_proto_audio.py", "dialogue_duck.py", "narrative_templates.py", "mix_timeline.py")}
    return sha256_json({
        "engine": inputs,
        "episode": {k: ep.get(k) for k in ("id", "title", "fps", "width", "height",
                                               "design_mode", "tts", "audio")},
        "external": sha256_file(proj / external) if external else None,
        "chunks": {c["id"]: sha256_file(proj / "audio/chunks" / (c["id"] + ".wav")) for c in chunks},
    })


def _audio_current(record, key, outputs):
    return (record.get("status") == "done" and record.get("input_sha") == key
            and all(p.is_file() and sha256_file(p) == record.get("files", {}).get(k)
                    for k, p in outputs.items()))


def _changed_speech(proj, ep, stages):
    from speech_batch import validate_chunks
    cfg = ep.get("tts") or {}
    validate_chunks(cfg.get("chunks") or [])
    if not cfg.get("enabled", True):
        return []
    receipt = stages.get("tts", {})
    old = receipt.get("chunks", {}) if receipt.get("status") == "done" else {}
    changed = []
    for chunk in cfg.get("chunks") or []:
        cid = chunk["id"]
        path = proj / "audio/chunks" / (cid + ".wav")
        # Projects with manual source recordings have no synthesis receipt.
        if (not path.is_file() or "tts" in stages and (
                old.get(cid, {}).get("sig") != _chunk_sig(cfg, chunk)
                or old.get(cid, {}).get("wav_sha") != sha256_file(path))):
            changed.append(cid)
    return changed


def _retire_mix(proj, previous):
    """Detach a Studio-owned mix, preserving the edit and the old audio files."""
    timeline = proj / "src/timeline.json"
    if previous.get("status") != "done" or not timeline.is_file():
        return {"stage": "audio", "status": "skipped", "reason": "no audio selected"}
    if previous.get("timeline_sha") != sha256_file(timeline):
        raise ValueError("Timeline edited outside Studio. Review audioFile and hasAudio before detaching.")
    doc = read_json(timeline)
    doc.update(hasAudio=False, audioFile="", lufs=None)
    state = proj / "state.json"
    with stage_outputs([timeline, state], replace=True) as files:
        write_json(files[timeline], doc)
        record = dict(status="detached", timeline_sha=sha256_file(files[timeline]),
                      keep_edit=previous.get("keep_edit", False))
        save_stage(proj, "audio", record, destination=files[state])
    return {"stage": "audio", "status": "detached"}


def _mix_stale(proj, ep, previous):
    outputs = _audio_files(proj, ep)
    if not outputs:
        return previous.get("status") == "done" and (proj / "src/timeline.json").is_file()
    if not previous:
        # Existing media may be produced by an episode's own builder.
        return not (proj / "src/timeline.json").is_file()
    try:
        return not _audio_current(previous, _audio_input(proj, ep), outputs)
    except FileNotFoundError:
        return True


def cmd_audio(proj: pathlib.Path, force: bool = False) -> dict[str, Any]:
    ep = load_episode(proj)
    outputs = _audio_files(proj, ep)
    stages = load_state(proj)["stages"]
    if not outputs:
        return _retire_mix(proj, stages.get("audio", {}))
    stale = _changed_speech(proj, ep, stages)
    if stale:
        raise ValueError(f"Missing or stale speech: {stale}. Run tts before mixing.")
    inputs = _audio_input(proj, ep)
    previous = stages.get("audio", {})
    if not force and _audio_current(previous, inputs, outputs):
        return {"stage": "audio", "status": "cached", "timeline": str(outputs["timeline"]),
                "master_wav": str(outputs["master"])}
    state = proj / "state.json"
    targets = [*outputs.values(), state]
    sources = [proj / "episode.json", *(proj / "audio/chunks").glob("*.wav")]
    external = (ep.get("audio") or {}).get("external_bgm_wav")
    if external:
        sources.append(proj / external)
    resolved = {p.resolve() for p in targets}
    if len(resolved) != len(targets) or any(p.resolve() in resolved for p in sources):
        raise ValueError("Mix outputs must not overlap each other or project sources")
    from edit_map import compile_edit
    spec = proj / (ep.get("production") or {}).get("spec", "production.json")
    linked = spec.is_file() and (proj / read_json(spec).get("timeline", "")).resolve() == outputs["timeline"].resolve()
    picture = PictureEdit(outputs["timeline"], previous, linked=linked)
    with stage_outputs(targets, replace=True) as stage:
        timeline = _mix_episode(proj, ep, outputs, stage)
        if picture.edit is not None:
            original = compile_edit(picture.edit, fps=timeline["fps"])
            timeline = picture.attach(timeline, stage[outputs["master"]], edit_frames=original["frames"])
            current = compile_edit(timeline)
            if current["shots"] != original["shots"]:
                raise ValueError("Mix would change the edited shots or events")
        write_json(stage[outputs["timeline"]], timeline)
        hashes = {k: sha256_file(stage[p]) for k, p in outputs.items()}
        if hashes["master"] != hashes["public"] or inputs != _audio_input(proj, load_episode(proj)):
            raise RuntimeError("Mix inputs changed during the run. Run audio again.")
        rec = {"status": "done", "input_sha": inputs, "files": hashes, "lufs": timeline["lufs"],
               "duration_s": timeline["durationSec"], "master_sha": hashes["master"],
               "timeline_sha": hashes["timeline"], "keep_edit": picture.edit is not None}
        save_stage(proj, "audio", rec, destination=stage[state])
        picture.check_unchanged()
    return {"stage": "audio", **rec}


def _mix_episode(proj, ep, outputs, stage):
    import build_proto_audio as BPA

    audio_cfg = ep.get("audio") or {}
    blank = ep.get("design_mode") in ("blank", "adaptive")
    bgm_style = audio_cfg.get("bgm_style") or ("none" if blank else "apple_tech")
    external = audio_cfg.get("external_bgm_wav")
    if external:
        external = str(proj / external)
    tts_chunks = (ep.get("tts") or {}).get("chunks") or []
    if blank and not tts_chunks and not float(audio_cfg.get("target_dur_s") or 0) > 0:
        raise ValueError("Set audio.target_dur_s to the picture duration before mixing without narration.")
    public_wav = outputs["public"]
    tts_cfg = ep.get("tts") or {}
    chunks_arg = [(c["id"], c["text"], NT.resolve_chunk_prosody(tts_cfg, c)[2]) for c in tts_chunks]
    cue_specs = [(c["match"], c["display"], c.get("highlights", [])) for c in audio_cfg.get("cues", [])]

    voice_out, dur_total, cues, find_t = BPA.build_voice_and_align(
        str(proj),
        chunks_arg,
        cue_specs,
        pause_policy=audio_cfg.get("pause_policy"),
        lead_in_sec=float(audio_cfg.get("lead_in_sec", 0.12)),
        target_dur=audio_cfg.get("target_dur_s"),
        output_dir=stage[proj / "audio/voice_clean.wav"].parent if tts_chunks else None,
    )

    segments = []
    seg_ts: dict[str, float] = {}
    for seg in audio_cfg.get("segments", []):
        if "fixed_t" in seg:
            t_val = float(seg["fixed_t"])
        elif seg.get("anchor"):
            raw_t = find_t(seg["anchor"], float(seg.get("fallback_t", 0.0)))
            t_val = round(max(0.0, raw_t - float(seg.get("lead_s", 0.10))), 3)
        else:
            t_val = float(seg.get("t", 0.0))
        seg_ts[seg["id"]] = t_val
        segments.append(
            {
                "id": seg["id"],
                "t": t_val,
                "scene": seg.get("scene", seg["id"]),
                "label": seg.get("label", seg["id"]),
                "transitionSec": float(seg.get("transitionSec", 0.0 if blank else 0.32)),
            }
        )

    def resolve_t(item: dict[str, Any]) -> float:
        if "t" in item:
            return float(item["t"])
        if "seg" in item or "segment" in item:
            key = item.get("segment", item.get("seg"))
            if key not in seg_ts or item.get("seg", key) != key:
                raise ValueError(f"Unknown or conflicting segment: {item}")
            return round(seg_ts[key] + float(item.get("offset", 0.0)), 3)
        if "anchor" in item:
            return round(find_t(item["anchor"], float(item.get("fallback_t", 0.0))) + float(item.get("offset", 0.0)), 3)
        raise ValueError(f"Missing event time: {item}")

    beats = [
        {"t": resolve_t(b), "strength": float(b.get("strength", 0.9)), "kind": b.get("kind", "accent")}
        for b in audio_cfg.get("beats", [])
    ]
    sfx_events = []
    for s in audio_cfg.get("sfx", []):
        ev = {k: v for k, v in s.items() if k not in ("seg", "segment", "anchor", "fallback_t", "offset")}
        ev["t"] = resolve_t(s)
        sfx_events.append(ev)

    ext_bgm = external
    if bgm_style == "apple_tech" and not ext_bgm:
        bgm_path = stage[outputs["synth"]]
        _synth_apple_tech_bgm(bgm_path, dur_total, bpm=float(audio_cfg.get("bpm", 104.0)))
        ext_bgm = str(bgm_path)
        mix_style = "neopop_groove"
    else:
        mix_style = bgm_style

    lufs = BPA.synthesize_mix(
        voice_out,
        dur_total,
        segments,
        beats,
        str(stage[outputs["master"]]),
        audio_cfg={
            "bgm_style": mix_style,
            "bpm": float(audio_cfg.get("bpm", 104.0)),
            "bgm_gain_db": float(audio_cfg.get("bgm_gain_db", -25.0)),
            "ducking": audio_cfg.get("ducking", {}),
            "duck_depth": float(audio_cfg.get("duck_depth", 0.72)),
            "sfx_paradigm": audio_cfg.get("sfx_paradigm", "none" if blank else "ui_pop"),
        },
        sfx_events=sfx_events,
        bgm_wav=ext_bgm,
        stem_dir=stage[outputs["voice"]].parent,
    )
    shutil.copy2(stage[outputs["master"]], stage[outputs["public"]])

    timeline = {
        "id": ep["id"],
        "title": ep["title"],
        "fps": int(ep.get("fps", 30)),
        "width": int(ep.get("width", 1920)),
        "height": int(ep.get("height", 1080)),
        "durationSec": round(dur_total, 3),
        "audioFile": public_wav.relative_to(proj / "public").as_posix(),
        "hasAudio": True,
        "lufs": lufs,
        "segments": segments,
        "beats": beats,
        "cues": cues,
    }
    return timeline


# ---------------------------------------------------------------------------
# Stage 3: Render MP4 + 8-frame QA contact sheet
# ---------------------------------------------------------------------------

def camera_enabled(ep):
    # 默认关闭后期机械切镜，避免劫持 Remotion 原生动态渲染；仅在显式配置 "camera": true 时启用
    profile = ep.get("audit_profile", "a_line_16x9")
    eligible = profile == "a_line_16x9" or (
        profile == "tier1_only" and ep.get("design_mode") in ("blank", "adaptive")
    )
    return (ep.get("line", "A") == "A" and ep.get("camera") is True
            and eligible and ep.get("width", 1920) * 9 == ep.get("height", 1080) * 16)

def _camera_assets(proj, ep):
    """Match camera_engine's output-relative asset lookup, including legacy boards."""
    base = (proj / ep.get("output_mp4", f"out/{ep['id']}.mp4")).parent
    timeline = proj / "src/timeline.json"
    if not timeline.is_file():
        return
    if ep.get("camera_sheet"):
        rows = read_json(proj / ep["camera_sheet"])["edits"]
    else:
        rows = [c.get("camera") or {} for c in read_json(timeline).get("cues", [])]
    for row in rows:
        for key in ("clip", "left_clip", "right_clip"):
            if row.get(key):
                yield base / row[key]
    if ep.get("camera_shots"):
        for name in ("EvidenceVS.mp4", "EvidenceFullBleed.mp4", "quota.png"):
            yield base / name


def _src_tree_sha(proj: pathlib.Path) -> str:
    """Track project inputs, not timestamps, output files or publication copy."""
    episode = load_episode(proj)
    keys = ("composition", "entry", "production", "fps", "width", "height", "line", "camera", "camera_sheet", "camera_shots")
    config = {k: episode.get(k) for k in keys}
    if "production" not in episode:
        config.pop("production")
    config["camera_enabled"] = camera_enabled(episode)
    mix = load_state(proj).get("stages", {}).get("audio", {})
    if mix.get("input_sha"):
        config["studio_mix"] = mix["input_sha"]
    inputs = [proj / name for name in ("package.json", "tsconfig.json", "package-lock.json")]
    inputs.extend(proj.glob("remotion.config.*"))
    for tree in ("src", "public"):
        inputs.extend((proj / tree).rglob("*"))
    for path in (episode.get("entry"), episode.get("audio", {}).get("public_wav")):
        if path:
            inputs.append(proj / path)
    if camera_enabled(episode):
        inputs.extend(_camera_assets(proj, episode))
        inputs.extend([HERE / "camera_plan.py", HERE / "camera_engine.py"])
        if stamp := _voice_attachment(proj, "char_stamps.json"):
            inputs.append(stamp)
        inputs.extend(proj / episode[k] for k in ("camera_sheet", "camera_shots") if episode.get(k))
    # Episodes import shared components (including DirectorDsl) directly.
    # Conservatively invalidate on shared changes without evaluating TS imports.
    shared = [HERE / "edit_map.py", HERE / "studio_proof.py", HERE / "package-lock.json", HERE / "package.json", *(HERE / "src").rglob("*")]
    if "production" in episode:
        shared.extend([HERE / "production_delivery.py", HERE / "canvas_delivery.py"])
    files = {}
    for path in set(inputs + shared):
        if path.is_file():
            if path.is_relative_to(HERE):
                name = "_lib/" + path.relative_to(HERE).as_posix()
            else:
                name = (path.relative_to(proj) if path.is_relative_to(proj) else path).as_posix()
            files[name] = sha256_file(path)
    return sha256_json([config, files])


def _current_render(record, source, video, sheet, dynamic):
    if record.get("status") != "done" or record.get("frames_only") or record.get("src_sha") != source:
        return False
    outputs = [(video, "mp4_sha"), (sheet, "sheet_sha")]
    if dynamic:
        outputs.extend([(video.with_suffix(".source.mp4"), "source_sha"),
                        (video.with_suffix(".edl.json"), "edl_sha")])
    for name, sha in record.get("qa_sha", {}).items():
        still = sheet.parent / name
        if not still.is_file() or sha256_file(still) != sha:
            return False
    return all(path.is_file() and record.get(key) == sha256_file(path) for path, key in outputs)


def _render_stale(proj, ep, stages):
    # A completed mix or detach also changes what a master must contain,
    # even when an imported project never went through Studio init.
    managed_timeline = stages.get("audio", {}).get("timeline_sha")
    if (not managed_timeline and "production" not in ep
            and stages.keys().isdisjoint({"init", "render", "render_frames"})):
        return False
    master = proj / ep.get("output_mp4", f"out/{ep['id']}.mp4")
    sheet = proj / "check" / f"final_sheet_{ep['id']}.jpg"
    dynamic = camera_enabled(ep) and (proj / "src/timeline.json").is_file()
    return not _current_render(stages.get("render", {}), _src_tree_sha(proj), master, sheet, dynamic)


def _audio_issue(proj, ep, stages):
    # No Studio receipt means the episode may use a standalone recording.
    if "production" in ep or "tts" in stages or "audio" in stages:
        if _changed_speech(proj, ep, stages):
            return "Studio speech is stale. Run tts before mixing."
        if _mix_stale(proj, ep, stages.get("audio", {})):
            return "Studio mix is stale. Run audio before rendering."
    return None


def production_issue(proj, ep):
    """Validate inputs for ordinary Studio projects and queued production alike."""
    stages = load_state(proj).get("stages", {})
    if problem := _audio_issue(proj, ep, stages):
        return problem
    if "production" in ep:
        from production import picture_issue
        if problem := picture_issue(proj, ep):
            return problem
    if _render_stale(proj, ep, stages):
        label = "production" if "production" in ep else "Studio"
        return f"missing or stale {label} render"
    return None


def _make_contact_sheet(proj: pathlib.Path, ep: dict[str, Any], out_sheet: pathlib.Path) -> list[int]:
    from studio_proof import sheet

    if ep.get("_decoded"):
        return sheet(proj, ep, out_sheet)
    return sheet(proj, ep, out_sheet, remotion_cli(proj), browser_options())


def _voice_attachment(proj, name):
    """Ignore leftovers after removing Studio narration. Manual projects keep their files."""
    mix = load_state(proj).get("stages", {}).get("audio")
    path = proj / "audio" / name
    if not path.is_file():
        return None
    if mix is None:
        return path
    if mix.get("status") == "done" and mix.get("files", {}).get(name) == sha256_file(path):
        return path
    return None


def _render_camera(proj, ep, source, out_mp4, staged):
    from camera_engine import render

    # The compositor reads footage relative to the output folder. Keep that
    # lookup intact while giving the new picture and edit list unique names.
    with tempfile.NamedTemporaryFile(dir=out_mp4.parent, suffix=".mp4", delete=False) as tmp:
        movie = pathlib.Path(tmp.name)
    edits = movie.with_suffix(".edl.json")
    try:
        if edits.exists() or edits.is_symlink():
            raise FileExistsError(edits)
        try:
            render(source, movie, proj / "src/timeline.json", _voice_attachment(proj, "char_stamps.json"),
                   proj / ep["camera_sheet"] if ep.get("camera_sheet") else None,
                   proj / ep["camera_shots"] if ep.get("camera_shots") else None)
            movie.replace(staged[out_mp4])
            edits.replace(staged[out_mp4.with_suffix(".edl.json")])
        finally:
            edits.unlink(missing_ok=True)
    finally:
        movie.unlink(missing_ok=True)


def cmd_render(proj: pathlib.Path, frames_only: bool = False, force: bool = False) -> dict[str, Any]:
    ep = load_episode(proj)
    from production import picture_issue
    if problem := picture_issue(proj, ep):
        raise ValueError(f"Run production plan before rendering: {problem}")
    src_sha = _src_tree_sha(proj)
    out_mp4 = proj / ep.get("output_mp4", f"out/{ep['id']}.mp4")
    sheet_name = "frames_sheet" if frames_only else "final_sheet"
    out_sheet = proj / "check" / f"{sheet_name}_{ep['id']}.jpg"
    dynamic = not frames_only and camera_enabled(ep) and (proj / "src/timeline.json").is_file()
    stages = load_state(proj).get("stages", {})
    if not frames_only and (problem := _audio_issue(proj, ep, stages)):
        raise ValueError(problem)
    prev = stages.get("render", {})
    if not frames_only and not force and _current_render(prev, src_sha, out_mp4, out_sheet, dynamic):
        return {"stage": "render", "status": "cached", "mp4": str(out_mp4), "sheet": str(out_sheet)}

    _require_render_host()
    from production_delivery import direct, deliver
    use_picture = direct(ep)
    cli = None if use_picture else remotion_cli(proj)
    state = proj / "state.json"
    source = out_mp4.with_suffix(".source.mp4") if dynamic else out_mp4
    edits = out_mp4.with_suffix(".edl.json")
    targets = [] if frames_only else [out_mp4]
    if dynamic:
        targets.extend([source, edits])

    with stage_outputs([*targets, out_sheet, state], replace=True) as staged:
        qa_episode = dict(ep, _decoded=not frames_only)
        if use_picture:
            if not frames_only:
                deliver(proj, ep, staged[out_mp4])
            qa_episode.update(_decoded=True, output_mp4=ep["production"]["picture"] if frames_only
                              else str(staged[out_mp4].resolve()))
        elif not frames_only:
            log_path = out_mp4.parent / "render.log"
            with log_path.open("w", encoding="utf-8") as lf:
                subprocess.run(
                    [
                        str(cli),
                        "render",
                        ep.get("entry", "src/index.ts"),
                        ep["composition"],
                        str(staged[source]),
                        "--gl=swangle",
                        *browser_options(),
                    ],
                    cwd=str(proj),
                    stdout=lf,
                    stderr=subprocess.STDOUT,
                    check=True,
                )
            if dynamic:
                _render_camera(proj, ep, staged[source], out_mp4, staged)
                qa_episode["_edl"] = staged[edits]
            qa_episode["output_mp4"] = str(staged[out_mp4].resolve())

        frames = _make_contact_sheet(proj, qa_episode, staged[out_sheet])
        receipt = staged.pop(state)  # Publish the state only after the individual QA frames.
        for still in staged[out_sheet].parent.glob("qa_*.png"):
            staged[out_sheet.parent / (("draft_" if frames_only else "") + still.name)] = still
        rec = {
            "status": "done",
            "frames_only": frames_only,
            "src_sha": src_sha,
            "mp4": str(out_mp4) if not frames_only else None,
            "mp4_sha": sha256_file(staged[out_mp4]) if not frames_only else None,
            "sheet": str(out_sheet),
            "sheet_sha": sha256_file(staged[out_sheet]),
            "qa_frames": frames,
            "qa_sha": {p.name: sha256_file(f) for p, f in staged.items() if p.suffix == ".png"},
        }
        if dynamic:
            rec.update(source_sha=sha256_file(staged[source]), edl_sha=sha256_file(staged[edits]))
        if src_sha != _src_tree_sha(proj) or picture_issue(proj, ep):
            raise RuntimeError("Render inputs changed during the run. Run render again.")
        save_stage(proj, "render_frames" if frames_only else "render", rec, destination=receipt)
        staged[state] = receipt
    if not frames_only and out_mp4.is_file():
        preset = (ep.get("style") or {}).get("preset")
        if preset in SP.STYLE_PACKS:
            aspect = "16:9" if int(ep.get("width", 1920)) >= int(ep.get("height", 1080)) else "9:16"
            SP.record_style_history(ep["id"], ep.get("title", ep["id"]), preset, aspect=aspect)
    return {"stage": "render", **rec}


# ---------------------------------------------------------------------------
# Stage 4: Profile-aware audit_v3 safety gate
# ---------------------------------------------------------------------------

def _preview_path(proj, ep, master, requested=None):
    previous = load_state(proj).get("stages", {}).get("audit", {}).get("preview_mp4")
    named = requested or ep.get("preview_mp4") or previous
    if named:
        return proj / named
    sibling = master.with_name(master.stem + "_preview.mp4")
    return sibling if sibling.is_file() else None


def _audit_inputs(proj, ep, preview=None):
    from profiles.loader import resolve_profile_path

    master = proj / ep.get("output_mp4", f"out/{ep['id']}.mp4")
    small = _preview_path(proj, ep, master, preview)
    if small and small.samefile(master):
        raise ValueError("Audit requires a separate preview")
    profile = ep.get("audit_profile", "a_line_16x9")
    timeline = proj / "src/timeline.json"
    voice = _voice_attachment(proj, "voice_metrics.json")
    stamps = _voice_attachment(proj, "char_stamps.json")
    paths = {"timeline": timeline if timeline.is_file() else None, "voice": voice,
             "stamps": stamps, "policy": resolve_profile_path(profile),
             "audit": HERE / "audit_v3.py", "profiles": HERE / "profiles/loader.py"}
    relative = str(small.relative_to(proj) if small.is_relative_to(proj) else small) if small else None
    snapshot = dict(mp4_sha=sha256_file(master), preview_sha=sha256_file(small) if small else None,
                    preview_mp4=relative, profile=profile,
                    scope="delivery" if small else "master_only",
                    vibe=(ep.get("design_system") or {}).get("vibe_paradigm"),
                    sources={k: sha256_file(p) if p else None for k, p in paths.items()})
    return snapshot, master, small, paths


def _safety_passed(summary):
    return (isinstance(summary, dict) and type(summary.get("safety_total")) is int
            and type(summary.get("safety_passed")) is int
            and summary["safety_total"] == summary["safety_passed"] > 0)


def _audit_current(proj, ep, record):
    if record.get("status") != "pass":
        return False
    try:
        snapshot, _, small, _ = _audit_inputs(proj, ep)
        # Minimal legacy receipts can lead only to preview/manual review.
        # They carry no report or configuration evidence for publication.
        if ("sources" not in record and "report" not in record and "profile" not in record
                and (small is None or _skip_cover(ep))):
            return all(record.get(k) == snapshot[k] for k in ("mp4_sha", "preview_sha", "preview_mp4"))
        return (all(record.get(k) == value for k, value in snapshot.items())
                and _safety_passed(record.get("summary"))
                and (not small or _safety_passed(record.get("preview_summary")))
                and record.get("report_sha") == sha256_file(proj / "out/audit_v3.json"))
    except (OSError, ValueError):
        return False


def cmd_audit(proj: pathlib.Path, strict: bool = False, skip_asr: bool = True,
              preview: str | None = None) -> dict[str, Any]:
    ep = load_episode(proj)
    if problem := production_issue(proj, ep):
        raise ValueError(f"Cannot audit: {problem}")
    snapshot, master, small, paths = _audit_inputs(proj, ep, preview)
    out_json = proj / "out/audit_v3.json"
    state = proj / "state.json"
    cmd = [sys.executable, str(paths["audit"]), str(master), "--profile", snapshot["profile"]]
    if small:
        cmd += ["--preview", str(small)]
    if snapshot["vibe"] in ("one_shot_sim", "beat_cut_vibe"):
        cmd += ["--vibe-paradigm", snapshot["vibe"]]
    if skip_asr:
        cmd.append("--skip-asr")
    if strict:
        cmd.append("--strict")
    for key in ("voice", "timeline", "stamps"):
        if paths[key]:
            cmd += ["--" + key, str(paths[key])]

    with stage_outputs([out_json, state], replace=True) as staged:
        fresh = staged[out_json]
        if paths["timeline"] and not paths["stamps"]:
            # Otherwise audit_v3 auto-discovers a previous narration's timestamps.
            empty = fresh.parent / "no-speech.json"
            write_json(empty, [])
            cmd += ["--stamps", str(empty)]
        cp = subprocess.run(cmd + ["--out", str(fresh)], capture_output=True, text=True)
        try:
            rep = read_json(fresh) if fresh.is_file() else {}
        except (UnicodeError, json.JSONDecodeError):
            rep = {}
        if not isinstance(rep, dict) or not rep:
            rep = {"error": cp.stderr or "audit returned no report"}
            write_json(fresh, rep)
        summary = rep.get("summary", {})
        pair = rep.get("preview")
        alternate = pair.get("summary") if isinstance(pair, dict) else None
        passed = (cp.returncode == 0 and _safety_passed(summary)
                  and (small is None or _safety_passed(alternate)))
        rec = {**snapshot, "status": "pass" if passed else "fail",
               "preview_summary": alternate, "summary": summary, "skip_asr": skip_asr,
               "failed_checks": rep.get("failed_checks", []),
               "report": str(out_json), "report_sha": sha256_file(fresh)}
        receipt = staged.pop(state)
        for report in fresh.parent.glob("*.surgery.*"):
            staged[out_json.parent / report.name] = report
        save_stage(proj, "audit", rec, destination=receipt)
        staged[state] = receipt
        current = load_episode(proj)
        if (snapshot != _audit_inputs(proj, current, preview)[0]
                or current.get("production") != ep.get("production") or production_issue(proj, current)):
            raise RuntimeError("Audit inputs changed during the run. Run audit again.")
    if cp.returncode != 0 or not summary or (strict and not passed):
        raise RuntimeError(f"audit_v3 failed:\n{cp.stdout}\n{cp.stderr}")
    return {"stage": "audit", **rec}


# ---------------------------------------------------------------------------
# Stage 5: Aspect-matched cover generator
# ---------------------------------------------------------------------------

def _render_html_jpg(html: str, width: int, height: int, out_jpg: pathlib.Path) -> None:
    from PIL import Image

    chrome = find_chrome()
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tdp = pathlib.Path(td)
        html_p = tdp / "cover.html"
        png_p = tdp / "cover.png"
        html_p.write_text(html, encoding="utf-8")
        page = subprocess.run(
            [
                str(chrome),
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                f"--user-data-dir={tdp / 'profile'}",
                "--disable-background-networking",
                "--disable-sync",
                "--no-first-run",
                f"--window-size={width},{height}",
                "--force-device-scale-factor=1",
                "--hide-scrollbars",
                "--dump-dom",
                f"--screenshot={png_p}",
                html_p.resolve().as_uri(),
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        if b'<body data-cover="ready">' not in page.stdout:
            raise ValueError("Cover layout failed. Check image files and shorten the copy.")
        with Image.open(png_p) as image:
            if image.size != (width, height):
                raise ValueError(f"Unexpected cover size: {image.size}")
            image.convert("RGB").save(out_jpg, quality=94, subsampling=0)


def _cover_html(cov: dict[str, Any], width: int, height: int, asset_uris: list[str]) -> str:
    from html import escape
    from cover_edits import badge_ink

    theme = cov.get("theme", "daylight")
    accent = cov.get("accent", "#10B981")
    badge_fg = badge_ink(accent)
    is_vert = height > width
    if theme == "noir_terminal":
        bg = "radial-gradient(circle at 82% 20%, rgba(34,197,94,0.18), transparent 44%), linear-gradient(145deg, #09090B 0%, #111827 100%)"
        fg, sub_fg = "#F8FAFC", "#A1A1AA"
        card_border = f"2px solid {accent}"
        extra_css = "body::before{content:'';position:absolute;inset:0;background-image:linear-gradient(rgba(34,197,94,0.06) 1px,transparent 1px);background-size:100% 6px;pointer-events:none;}"
    elif theme == "neopop":
        bg = "radial-gradient(circle at 86% 18%, rgba(255,92,53,0.16), transparent 42%), #FBF9F4"
        fg, sub_fg = "#111111", "#27272A"
        card_border = "4px solid #111111"
        extra_css = ".badge{border:3px solid #111111;box-shadow:6px 6px 0 #111111;} img{box-shadow:10px 10px 0 #111111 !important;}"
    elif theme == "whiteboard":
        bg = "radial-gradient(#CBD5E1 1.5px, transparent 1.5px), #FFFFFF"
        fg, sub_fg = "#0F172A", "#334155"
        card_border = "2px solid #1D4ED8"
        extra_css = "body{background-size:28px 28px;}"
    elif theme == "dark":
        bg = (
            "radial-gradient(circle at 20% 20%, rgba(56,189,248,0.22), transparent 46%),"
            "radial-gradient(circle at 82% 80%, rgba(168,85,247,0.22), transparent 50%),"
            "linear-gradient(135deg, #090D16 0%, #0F172A 60%, #0B1324 100%)"
        )
        fg, sub_fg = "#F8FAFC", "#CBD5E1"
        card_border = "2px solid rgba(56,189,248,0.5)"
        extra_css = ""
    else:
        bg = (
            "radial-gradient(circle at 18% 18%, rgba(16,185,129,0.18), transparent 45%),"
            "radial-gradient(circle at 86% 82%, rgba(37,99,235,0.20), transparent 48%),"
            "linear-gradient(135deg, #F8FAFC 0%, #EFF6FF 55%, #ECFDF5 100%)"
        )
        fg, sub_fg = "#0F172A", "#334155"
        card_border = "2px solid rgba(255,255,255,0.6)"
        extra_css = ""

    images = "".join(f'<img alt="" src="{escape(u)}">' for u in asset_uris[:2])
    badge = cov.get("badge", "" if cov.get("pick") else "AI 实战")
    copy = f'<strong class="badge">{escape(badge)}</strong>' if badge else ""
    if cov.get("headline"):
        copy += f"<h1>{escape(cov['headline'])}</h1>"
    if cov.get("subline"):
        copy += f"<p>{escape(cov['subline'])}</p>"
    # Chrome's initial viewport can be shorter than its final screenshot. Size
    # the grid and type from the output raster, including the pre-capture fit.
    if is_vert:
        layout = (f"padding:{height*.06}px {width*.17}px {height*.21}px {width*.06}px;"
                  "grid-template-rows:38fr 62fr;")
    else:
        layout = f"padding:{height*.07}px {width*.05}px;grid-template-columns:44fr 56fr;"
    if not images or not copy:
        layout += "grid-template:1fr / 1fr;"
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';img-src data:;style-src 'unsafe-inline';script-src 'unsafe-inline'">
<style>
*{{box-sizing:border-box;margin:0;padding:0;min-width:0;min-height:0}}
html{{font-size:{min(width, height)/100}px}}
body{{position:relative;width:{width}px;height:{height}px;overflow:hidden;
font-family:"Noto Sans CJK SC","Noto Sans SC","PingFang SC",sans-serif;
background:{bg};color:{fg};display:grid;gap:3rem;{layout}}}
.copy,.media{{position:relative;display:flex;align-items:center;justify-content:center;gap:2rem}}
.copy{{flex-direction:column;align-items:flex-start;font-size:10rem;line-break:strict;
white-space:pre-line;overflow-wrap:anywhere;text-wrap:balance}}
.copy>*{{max-width:100%;flex:none}}
.badge{{padding:.28em .72em;border-radius:1em;background:{accent};color:{badge_fg};
font-weight:900;font-size:.44em;line-height:1.3;letter-spacing:1px}}
h1{{font-size:1em;line-height:1.16;font-weight:900;letter-spacing:-.02em}}
p{{font-size:.48em;line-height:1.4;color:{sub_fg};font-weight:600}}
img{{max-width:100%;max-height:100%;width:100%;object-fit:contain;border:{card_border};
box-shadow:0 1.4rem 3rem rgba(15,23,42,.18)}}
.media:empty,.copy:empty{{display:none}}
.media.stack{{flex-direction:column}}
{extra_css}
</style></head><body>
<div class="copy">{copy}</div>
<div class="media">{images}</div>
<script>
window.addEventListener('load', () => {{
  const copy = document.querySelector('.copy'), media = document.querySelector('.media');
  const fits = () => copy.scrollHeight <= copy.clientHeight && copy.scrollWidth <= copy.clientWidth;
  for (let size = 10; size > 5 && !fits(); size -= .25) copy.style.fontSize = (size-.25)+'rem';
  if (!fits()) return;
  const first = media.firstElementChild, pair = media.children.length === 2;
  const stack = pair && first.naturalWidth * media.clientHeight > first.naturalHeight * media.clientWidth;
  if (stack) media.classList.add('stack');
  for (const img of media.children) {{
    if (!img.naturalWidth) return;
    const w = media.clientWidth * (pair && !stack ? .48 : 1);
    const h = media.clientHeight * (stack ? .48 : 1);
    img.style.width = Math.min(w, h * img.naturalWidth / img.naturalHeight) + 'px';
  }}
  for (const el of document.querySelectorAll('.copy > *, img')) {{
    const r = el.getBoundingClientRect();
    if (r.left < 0 || r.top < 0 || r.right > {width * (.85 if is_vert else 1)} ||
        r.bottom > {height * (.8 if is_vert else 1)}) return;
  }}
  document.body.dataset.cover = 'ready';
}});
</script></body></html>"""


def _skip_cover(ep):
    cover = ep.get("cover") or {}
    return ep.get("design_mode") in ("blank", "adaptive") and isinstance(cover, dict) and not cover.get("theme")


def _cover_targets(proj, ep):
    if ep.get("cover") is not None and not isinstance(ep["cover"], dict):
        raise ValueError("Expected a cover object")
    cov = ep.get("cover") or {}
    horizontal = int(ep.get("width", 1920)) >= int(ep.get("height", 1080))
    formats = {"bilibili": (1920, 1080, "bili_16x9"),
               "xhs": (1920, 1080, "xhs_16x9") if horizontal else (1080, 1440, "xhs_3x4"),
               "douyin": (1080, 1920, "douyin_9x16")}
    if (not isinstance(ep.get("id"), str) or not ep["id"] or any(c in ep["id"] for c in "/\\") or
            not (proj / "out").resolve().is_relative_to(proj.resolve())):
        raise ValueError("Cover outputs must stay in the project")
    targets = {}
    platforms = cov.get("platforms") or (["bilibili", "xhs"] if horizontal else ["douyin"])
    if not isinstance(platforms, list):
        raise ValueError("Expected a list of cover platforms")
    for platform in platforms:
        if not isinstance(platform, str) or platform not in formats or platform in targets:
            raise ValueError(f"Unknown or duplicate cover platform: {platform}")
        w, h, suffix = formats[platform]
        targets[platform] = (w, h, proj / "out" / f"cover_{ep['id']}_{suffix}.jpg")
    return targets, horizontal


def _cover_source(proj, ep, clock, stages):
    from production_spec import local, read

    movie = ep.get("output_mp4", f"out/{ep['id']}.mp4")
    video, timeline = local(proj, movie), local(proj, clock["timeline"])
    if problem := production_issue(proj, ep):
        raise ValueError(f"Cannot sample the master: {problem}")
    source = dict(clock, movie=movie, binding="external",
                  size=[ep["width"], ep["height"]] if "width" in ep and "height" in ep else None)
    if "render" in stages:
        if timeline != (proj / "src/timeline.json").resolve():
            raise ValueError("Studio covers use the render input src/timeline.json")
        return dict(source, binding="studio", movie_sha256=stages["render"]["mp4_sha"])

    source["movie_sha256"] = sha256_file(video)
    receipt = video.with_name("recut.json")
    if video.name == "recut.mp4" and receipt.is_file():
        recut = read(proj, receipt.relative_to(proj).as_posix())
        outputs = recut.get("outputs") if isinstance(recut, dict) else None
        if (not isinstance(outputs, dict) or timeline != video.with_name("timeline.json")
                or outputs.get(video.name) != source["movie_sha256"]
                or outputs.get(timeline.name) != sha256_file(timeline)):
            raise ValueError("Cover master and timeline do not match the recut receipt")
        source["binding"] = "recut"
    previous = stages.get("cover", {}).get("source", {})
    if (source["binding"] == "external" and previous.get("movie") == movie
            and previous.get("binding") in {"studio", "recut"}):
        raise ValueError("Missing the previous master receipt")
    return source


def _cover_plan(proj, ep, *, plan_only=False):
    import cover_edits
    from production_spec import local

    targets, horizontal = _cover_targets(proj, ep)
    stages = load_state(proj).get("stages", {})
    previous = stages.get("cover", {}).get("selections", {})
    configs, selections, clock = cover_edits.choices(proj, ep, targets, previous)
    paths = [p for _, _, p in targets.values()] + [proj / "state.json"]
    if any(p.is_symlink() for p in paths):
        raise ValueError("Cover outputs cannot be symbolic links")
    outputs = {p.resolve() for p in paths}
    inputs = {local(proj, name) for cfg in configs.values() for name in cfg.get("assets", [])}
    if clock:
        inputs.add(local(proj, clock["timeline"]))
        inputs.add(local(proj, ep.get("output_mp4", f"out/{ep['id']}.mp4")))
    elif ep.get("output_mp4"):
        inputs.add((proj / ep["output_mp4"]).resolve())
    if outputs & inputs:
        raise ValueError("Cover output overlaps an input asset")
    if plan_only:
        return None, targets, dict(configs=configs, selections=selections, source=clock), horizontal
    source = _cover_source(proj, ep, clock, stages) if clock else {}
    renderer = [sha256_file(HERE / name) for name in ("studio.py", "cover_edits.py")]
    sampler = [sha256_file(HERE / name) for name in
               ("edit_map.py", "timeline_guard.py", "action_select_media.py")] if clock else []
    keys = {}
    for platform, (w, h, path) in targets.items():
        cfg = configs[platform]
        assets = [sha256_file(proj / name) for name in cfg.get("assets", [])]
        frame = (source, selections[platform], sampler) if platform in selections else None
        keys[platform] = sha256_json([renderer, path.name, w, h, cfg, assets, frame])
    plan = dict(configs=configs, keys=keys, selections=selections, source=source)
    return sha256_json([ep.get("cover"), horizontal, keys]), targets, plan, horizontal


def _cover_current(previous, key, targets):
    return (previous.get("status") == "done" and previous.get("cov_sha") == key
            and all(p.is_file() and previous.get("hashes", {}).get(k) == sha256_file(p)
                    for k, (_, _, p) in targets.items()))


def _cover_uris(proj, cfg, frame):
    from cover_edits import crop_bytes

    uris = []
    if frame:
        data = crop_bytes(frame, cfg["crop"]) if "crop" in cfg else frame.read_bytes()
        uris.append("data:image/png;base64," + base64.b64encode(data).decode("ascii"))
    for name in cfg.get("assets", [])[:2]:
        path = proj / name
        mime = "image/jpeg" if path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
        uris.append(f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii"))
    return uris


def cmd_cover(proj: pathlib.Path, force: bool = False, *, plan_only=False) -> dict[str, Any]:
    import cover_edits

    ep = load_episode(proj)
    if _skip_cover(ep):
        return {"stage": "cover", "status": "skipped", "reason": "no cover theme selected"}
    prev = load_state(proj).get("stages", {}).get("cover", {})
    key, targets, plan, horizontal = _cover_plan(proj, ep, plan_only=plan_only)
    outputs = {k: str(p) for k, (_, _, p) in targets.items()}
    selected, source = plan["selections"], plan["source"]
    if plan_only:
        return dict(stage="cover", status="planned", selections=selected, clock=source,
                    variants=plan["configs"], files=outputs)
    detail = dict(selections=selected, source=source) if selected else {}
    if not force and _cover_current(prev, key, targets):
        return {"stage": "cover", "status": "cached", "files": outputs, **detail}

    _require_render_host()
    reused = {}
    if not force:
        for name, (_, _, path) in targets.items():
            tracked = pathlib.PureWindowsPath(prev.get("files", {}).get(name, "")).name == path.name
            if path.exists() and (not tracked or name not in prev.get("hashes", {})):
                raise ValueError(f"Untracked cover at {path}. Move it or use --force to replace.")
            if (prev.get("status") == "done" and prev.get("keys", {}).get(name) == plan["keys"][name]
                    and path.is_file()
                    and prev.get("hashes", {}).get(name) == sha256_file(path)):
                reused[name] = prev["hashes"][name]
    pending = {k: v for k, v in targets.items() if k not in reused}
    state = proj / "state.json"
    with stage_outputs([p for _, _, p in pending.values()] + [state], replace=True) as staged:
        hashes = dict(reused)
        frames = [selected[k]["frame"] for k in pending if k in selected]
        samples = {}
        if frames:
            samples = cover_edits.extract(proj / source["movie"], source, frames, staged[state].parent / "frames")
        for platform, (w, h, path) in pending.items():
            cfg = plan["configs"][platform]
            frame = samples[selected[platform]["frame"]] if platform in selected else None
            html = _cover_html(cfg, w, h, _cover_uris(proj, cfg, frame))
            _render_html_jpg(html, w, h, staged[path])
            hashes[platform] = sha256_file(staged[path])
        rec = {"status": "done", "cov_sha": key, "video_aspect": "16:9" if horizontal else "9:16",
               "files": outputs, "hashes": hashes, "keys": plan["keys"], **detail}
        save_stage(proj, "cover", rec, destination=staged[state])
        current = load_episode(proj)
        if (_skip_cover(current) or key != _cover_plan(proj, current)[0]
                or any(sha256_file(targets[k][2]) != digest for k, digest in reused.items())):
            raise RuntimeError("Cover inputs changed during the run. Run cover again.")
    return {"stage": "cover", **rec, "reused": list(reused)}


# ---------------------------------------------------------------------------
# Status / Next
# ---------------------------------------------------------------------------

def cmd_story_check(proj: pathlib.Path) -> dict[str, Any]:
    """Gate 1 pre-flight check: structural narrative gate, style collision & multi-platform copy compliance."""
    import publish_waymark as PW

    ep = load_episode(proj)
    chunks = (ep.get("tts") or {}).get("chunks") or []
    nar_cfg = ep.get("narrative") or {}
    tpl_id = nar_cfg.get("template")
    nar_rep = NT.audit_narrative(
        chunks,
        template_id=tpl_id,
        line=ep.get("line", "A"),
        tts_cfg=ep.get("tts"),
        visual_beats=ep.get("visual_beats"),
        strict=nar_cfg.get("strict") is True,
    )
    metrics = nar_rep["metrics"]

    errors: list[str] = list(nar_rep["errors"])
    warnings: list[str] = list(nar_rep["warnings"])

    style = ep.get("style") or {}
    last_used = ((style.get("anti_collision") or {}).get("last_used_preset"))
    if style.get("mode") != "adaptive" and style.get("preset") and last_used and style.get("preset") == last_used:
        warnings.append(f"Style collision: preset '{style['preset']}' matches last_used_preset '{last_used}'.")

    design_audit = DG.audit_design_system(ep)
    if design_audit.get("enabled"):
        errors.extend(design_audit["errors"])
        warnings.extend(design_audit["warnings"])

    pub_checks: dict[str, Any] = {}
    for plat, pub in (ep.get("publish") or {}).items():
        title = (pub.get("title") or "").strip()
        body = (pub.get("body") or pub.get("desc") or "").strip()
        ce, cw = PW.check_copy_compliance(plat, title, body)
        pub_checks[plat] = {"errors": ce, "warnings": cw}
        errors.extend(f"[{plat}] {e}" for e in ce)
        warnings.extend(f"[{plat}] {w}" for w in cw)

    return {
        "ok": len(errors) == 0,
        "id": ep.get("id"),
        "chunks": metrics.get("chunks", 0),
        "total_chars": metrics.get("total_chars", 0),
        "est_duration_s": metrics.get("est_duration_s", 0.0),
        "style_preset": style.get("preset"),
        "design_mode": (ep.get("design_system") or {}).get("mode", ep.get("design_mode", "preset")),
        "design_audit": design_audit,
        "narrative_template": tpl_id,
        "narrative_metrics": metrics,
        "publish_compliance": pub_checks,
        "errors": errors,
        "warnings": warnings,
    }


def cmd_status(proj: pathlib.Path) -> dict[str, Any]:
    ep = load_episode(proj)
    st = load_state(proj).get("stages", {})
    tts_needed = bool((ep.get("tts") or {}).get("enabled", True) and (ep.get("tts") or {}).get("chunks"))
    out_mp4 = proj / ep.get("output_mp4", f"out/{ep['id']}.mp4")

    summary = {
        "id": ep["id"],
        "line": ep.get("line"),
        "title": ep.get("title"),
        "aspect": f"{ep.get('width')}x{ep.get('height')}",
        "stages": {k: v.get("status") for k, v in st.items()},
    }
    changed = _changed_speech(proj, ep, st) if tts_needed else []
    if changed:
        summary["stages"]["tts"] = "stale" if st.get("tts") else "pending"
        summary["next"] = {"stage": "tts", "cmd": f'studio.py "{proj}" tts', "missing_chunks": changed}
        return summary
    if _mix_stale(proj, ep, st.get("audio", {})):
        summary["stages"]["audio"] = "stale" if st.get("audio") else "pending"
        summary["next"] = {"stage": "audio", "cmd": f'studio.py "{proj}" audio'}
        return summary
    from production import picture_issue
    if problem := picture_issue(proj, ep):
        summary["stages"]["production"] = "pending"
        spec = ep["production"].get("spec", "production.json")
        summary["next"] = {"stage": "production", "note": problem,
                           "cmd": f'studio.py "{proj}" production --spec "{spec}" plan'}
        return summary
    stale = _render_stale(proj, ep, st)
    if stale:
        summary["stages"]["render"] = "stale" if st.get("render") else "pending"
    if stale or not out_mp4.is_file():
        if _cloud_workspace():
            summary["next"] = {"stage": "render", "host": "render-host", "note": "在 Windows 项目副本执行渲染"}
        else:
            summary["next"] = {"stage": "render", "cmd": f'studio.py "{proj}" render'}
        return summary
    last = st.get("audit", {})
    if not _audit_current(proj, ep, last):
        if last.get("status") == "pass":
            summary["stages"]["audit"] = "stale"
        summary["next"] = {"stage": "audit", "cmd": f'studio.py "{proj}" audit --strict'}
        return summary
    if _preview_path(proj, ep, out_mp4) is None:
        summary["next"] = {"stage": "preview", "note": "仅母版已审。请在 Windows 导出预览，再用 audit --preview <文件> --strict 复核两版。"}
        return summary
    if _skip_cover(ep):
        summary["next"] = {"stage": "review", "note": "未指定封面，成片待审"}
        return summary
    cover = st.get("cover", {})
    try:
        key, targets, _, _ = _cover_plan(proj, ep)
        current = _cover_current(cover, key, targets)
    except (OSError, ValueError):
        current = False
    if not current:
        if cover.get("status") == "done":
            summary["stages"]["cover"] = "stale"
        if _cloud_workspace():
            summary["next"] = {"stage": "cover", "host": "render-host", "note": "在 Windows 项目副本生成封面"}
        else:
            summary["next"] = {"stage": "cover", "cmd": f'studio.py "{proj}" cover'}
        return summary
    platform = next((key for key in targets if key in ("bilibili","xhs")), None)
    if platform:
        summary["next"] = {"stage": "publish_draft",
                           "cmd": f'publish_waymark.py "{proj}" --platform {platform} --dry-run'}
    else:
        summary["next"] = {"stage": "review", "note": "封面目标不在当前草稿工具支持范围，请线下审核"}
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description="Unified AI-Video Studio Orchestrator")
    ap.add_argument("project", help="Episode project directory")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("--line", choices=["A", "B"], required=True)
    p_init.add_argument("--id", required=True)
    p_init.add_argument("--title", required=True)
    p_init.add_argument("--style", choices=list(SP.STYLE_PACKS.keys()), default=None)
    p_init.add_argument("--narrative", choices=list(NT.NARRATIVE_TEMPLATES.keys()), default=None)
    p_init.add_argument("--design", choices=DESIGNS, default="blank", help="blank by default, adaptive adds a worksheet, preset enables legacy routing")

    p_des = sub.add_parser("design")
    p_des.add_argument("--brief", action="store_true")

    p_sty = sub.add_parser("style")
    p_sty.add_argument("--set", dest="set_preset", choices=list(SP.STYLE_PACKS.keys()), default=None)

    p_nar = sub.add_parser("narrative")
    p_nar.add_argument("--set", dest="set_template", choices=list(NT.NARRATIVE_TEMPLATES.keys()), default=None)

    p_prom = sub.add_parser("promote")
    p_prom.add_argument("--design", choices=DESIGNS, default="blank")
    p_prom.add_argument("vibe_run", help="Path to passed idea-to-vibe run directory")

    sub.add_parser("status")
    sub.add_parser("next")
    sub.add_parser("story-check")
    import production
    production.add_commands(sub.add_parser("production", help="Local shot queue and conform"))
    frame = sub.add_parser("frame-plan", help="Solve a camera path from protected regions")
    frame.add_argument("regions")
    frame.add_argument("--out")
    edit = sub.add_parser("edit-map", help="Inspect the display timeline without media or accounts")
    edit.add_argument("--timeline", default="src/timeline.json")
    edit.add_argument("--compare", help="earlier timeline, relative to project")
    edit.add_argument("--states", help="per-shot continuity annotations")
    edit.add_argument("--retention", help="anonymous playback buckets for this timeline")
    import recut
    recut.add_arguments(sub.add_parser("recut", help="List, reorder or extract lines and shots"))
    captions = sub.add_parser("captions", help="Write switchable WebVTT captions")
    captions.add_argument("--timeline", default="src/timeline.json")
    captions.add_argument("--sounds")
    captions.add_argument("--layout", choices=("portrait", "landscape"))
    captions.add_argument("--stamps", help="Character timestamps relative to the project")
    captions.add_argument("--out", default="out/captions.vtt")
    captions.add_argument("--replace", action="store_true")
    sub.add_parser("research-check", help="Read-only evidence and shot review")

    p_tts = sub.add_parser("tts")
    p_tts.add_argument("--force", action="store_true")

    p_aud = sub.add_parser("audio")
    p_aud.add_argument("--force", action="store_true")

    p_ren = sub.add_parser("render")
    p_ren.add_argument("--frames-only", action="store_true")
    p_ren.add_argument("--force", action="store_true")

    p_chk = sub.add_parser("audit")
    p_chk.add_argument("--preview", help="Final preview MP4 (relative to episode directory or absolute)")
    p_chk.add_argument("--strict", action="store_true")
    p_chk.add_argument("--with-asr", action="store_true")

    p_cov = sub.add_parser("cover", description="Use cover.pick and cover.variants in episode.json. "
                           "See docs/COVER_EDITS.md.")
    cov_mode = p_cov.add_mutually_exclusive_group()
    cov_mode.add_argument("--force", action="store_true")
    cov_mode.add_argument("--plan", action="store_true", help="Resolve cover picks without media or writes")

    import stage_cli
    stage_cli.register(sub)

    p_run = sub.add_parser("run")
    p_run.add_argument("--with-tts", action="store_true")
    p_run.add_argument("--strict", action="store_true")
    p_run.add_argument("--force", action="store_true")

    args = ap.parse_args()
    proj = pathlib.Path(args.project).resolve()

    if args.cmd == "init":
        try:
            res = cmd_init(proj, args.line, args.id, args.title, style=args.style, narrative=args.narrative, design=args.design)
        except ValueError as exc:
            ap.error(str(exc))
    elif args.cmd == "design":
        res = cmd_design(proj, brief=args.brief)
    elif args.cmd == "style":
        res = cmd_style(proj, set_preset=args.set_preset)
    elif args.cmd == "narrative":
        res = cmd_narrative(proj, set_template=args.set_template)
    elif args.cmd == "promote":
        try:
            res = cmd_promote(proj, pathlib.Path(args.vibe_run), design=args.design)
        except ValueError as exc:
            ap.error(str(exc))
    elif args.cmd in ("status", "next"):
        res = cmd_status(proj)
    elif args.cmd == "production":
        try:
            res = production.command(proj, args)
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError) as exc:
            ap.error(str(exc))
    elif args.cmd == "frame-plan":
        from framing import plan_framing
        try:
            res = plan_framing(read_json(proj / args.regions))
            if args.out and res["ok"]:
                dest = proj / args.out
                with stage_outputs([dest]) as files:
                    write_json(files[dest], res)
        except (ValueError, OSError, TypeError, KeyError) as exc:
            ap.error(str(exc))
    elif args.cmd == "edit-map":
        import edit_map
        try:
            res = edit_map.compile_edit(read_json(proj / args.timeline))
            res["qa_frames"] = edit_map.samples(res["frames"], res["shots"])
            if args.compare:
                old = edit_map.compile_edit(read_json(proj / args.compare))
                res["changes"] = edit_map.compare(old, res)
            if args.states:
                res["continuity"] = edit_map.continuity(res, read_json(proj / args.states))
            if args.retention:
                res["playback"] = edit_map.retention(res, read_json(proj / args.retention))
        except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
            ap.error(str(exc))
    elif args.cmd == "recut":
        try:
            res = recut.command(proj, args)
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError) as exc:
            ap.error(str(exc))
    elif args.cmd == "captions":
        from captions import export
        try:
            report = export(proj / args.timeline, proj / args.out, proj / args.sounds if args.sounds else None,
                            replace=args.replace, layout=args.layout,
                            stamps=proj / args.stamps if args.stamps else None)
            res = {"captions": str(proj / args.out)}
            if report:
                res["layout"] = report
        except (ValueError, OSError, TypeError, KeyError) as exc:
            ap.error(str(exc))
    elif args.cmd == "research-check":
        from research_gate import check
        res = check(proj)
    elif args.cmd == "story-check":
        res = cmd_story_check(proj)
    elif args.cmd == "tts":
        res = cmd_tts(proj, force=args.force)
    elif args.cmd == "audio":
        try:
            res = cmd_audio(proj, force=args.force)
        except (OSError, ValueError, RuntimeError) as exc:
            ap.error(str(exc))
    elif args.cmd == "render":
        try:
            res = cmd_render(proj, frames_only=args.frames_only, force=args.force)
        except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
            ap.error(str(exc))
    elif args.cmd == "audit":
        res = cmd_audit(proj, strict=args.strict, skip_asr=not args.with_asr, preview=args.preview)
    elif args.cmd == "cover":
        try:
            res = cmd_cover(proj, force=args.force, plan_only=args.plan)
        except (ImportError, OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
            ap.error(str(exc))
    elif args.cmd in ("direct", "stage", "pose-diff", "pose-read", "take-study"):
        try:
            res = stage_cli.command(proj, args)
        except (ImportError, KeyError, TypeError, AttributeError, OSError, RuntimeError, ValueError) as exc:
            report = getattr(exc, "report", {})
            detail = report.get("rejected", [])[-3:]
            ap.error(f"{exc} {detail}" if detail else str(exc))
    elif args.cmd == "run":
        _require_render_host()
        steps = []
        if args.with_tts:
            steps.append(cmd_tts(proj, force=args.force))
        steps.append(cmd_audio(proj, force=args.force))
        steps.append(cmd_render(proj, force=args.force))
        steps.append(cmd_audit(proj, strict=args.strict))
        steps.append(cmd_cover(proj, force=args.force))
        res = {"ok": True, "steps": steps}
    else:
        raise ValueError(args.cmd)

    # Escaped JSON also round-trips through narrow Windows and redirected consoles.
    ascii_only = (sys.stdout.encoding or "").lower().replace("-", "") != "utf8"
    print(json.dumps(res, ensure_ascii=ascii_only, indent=2))


if __name__ == "__main__":
    main()
