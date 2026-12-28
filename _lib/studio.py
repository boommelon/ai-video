#!/usr/bin/env python3
"""Unified AI-Video Studio Orchestrator (_lib/studio.py).

Single-source-of-truth (`episode.json`) + file-level state machine (`state.json`)
+ content-hashed incremental caching for both A-line (16:9 commercial) and
B-line (9:16 vibe) episodes.

Subcommands:
  init      Create a standard episode skeleton with episode.json
  promote   Promote a passed B-line idea-to-vibe run into a full production project
  status    Show current pipeline state, cache validity, and next recommended action
  tts       Incremental per-chunk CosyVoice3 synthesis on render-host RTX 3060
  audio     Align Chinese characters, synthesize/mix -14 LUFS master, lock timeline.json
  render    Render Remotion master MP4 (or stills) + generate 8-frame QA contact sheet
  audit     Run profile-aware audit_v3.py safety gate (with first-frame blank check)
  cover     Generate aspect-matched Bilibili / Xiaohongshu covers via headless Chromium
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
    instruct, speed, _ = NT.resolve_chunk_prosody(tts_cfg, chunk)
    return sha256_json(
        {
            "id": chunk["id"],
            "text": chunk["text"],
            "prompt_wav": tts_cfg.get("prompt_wav", "ref_yunxi.wav"),
            "instruct": instruct,
            "speed": speed,
        }
    )


def _sftp_batch(host: str, operation: str, files: list[tuple[str, str]]) -> None:
    def quote(path: str) -> str:
        if any(c in path for c in '\r\n"'):
            raise ValueError(f"Unsupported SFTP path: {path!r}")
        return f'"{path}"'

    batch = "".join(f"{operation} {quote(src)} {quote(dst)}\n" for src, dst in files)
    subprocess.run(["sftp", "-R", "2", "-B", "16384", "-b", "-", host],
                   input=batch.encode("utf-8"), check=True)


def cmd_tts(proj: pathlib.Path, force: bool = False) -> dict[str, Any]:
    ep = load_episode(proj)
    tts_cfg = ep.get("tts") or {}
    chunks = tts_cfg.get("chunks") or []
    if not tts_cfg.get("enabled", True) or not chunks:
        save_stage(proj, "tts", {"status": "skipped", "reason": "tts disabled or empty chunks"})
        return {"stage": "tts", "status": "skipped"}

    chunks_dir = proj / "audio" / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    st = load_state(proj)
    cached_chunks = st.get("stages", {}).get("tts", {}).get("chunks", {})

    to_synth: list[dict[str, Any]] = []
    kept: list[str] = []
    sigs: dict[str, str] = {}
    for ch in chunks:
        cid = ch["id"]
        sig = _chunk_sig(tts_cfg, ch)
        sigs[cid] = sig
        wav_path = chunks_dir / f"{cid}.wav"
        prev = cached_chunks.get(cid, {})
        if not force and wav_path.is_file() and prev.get("sig") == sig and prev.get("wav_sha") == sha256_file(wav_path):
            kept.append(cid)
        else:
            to_synth.append(ch)

    if to_synth:
        host = tts_cfg.get("remote_host", "render-host")
        cosy_dir = tts_cfg.get("remote_cosy_dir", r"E:\tools\tts\CosyVoice")
        rem_py = tts_cfg.get("remote_python", r"E:\tools\tts\CosyVoice\.venv\Scripts\python.exe")
        out_sub = f"out_studio_{ep['id']}"
        job_spec = {
            "out_dir": out_sub,
            "prompt_wav": tts_cfg.get("prompt_wav", "ref_yunxi.wav"),
            "instruct": tts_cfg.get("instruct", ""),
            "speed": float(tts_cfg.get("speed", 1.05)),
            "chunks": [
                {
                    "id": c["id"],
                    "text": c["text"],
                    "instruct": NT.resolve_chunk_prosody(tts_cfg, c)[0],
                    "speed": NT.resolve_chunk_prosody(tts_cfg, c)[1],
                }
                for c in to_synth
            ],
        }
        remote_script = (
            "import json, os, sys, time\n"
            "sys.path.append('third_party/Matcha-TTS')\n"
            "import torch, torchaudio\n"
            "from cosyvoice.cli.cosyvoice import AutoModel\n"
            "spec = json.load(open(sys.argv[1], encoding='utf-8'))\n"
            "os.makedirs(spec['out_dir'], exist_ok=True)\n"
            "model = AutoModel(model_dir='pretrained_models/Fun-CosyVoice3-0.5B', fp16=True)\n"
            "meta = []\n"
            "for ch in spec['chunks']:\n"
            "    torch.cuda.empty_cache()\n"
            "    t0 = time.time()\n"
            "    parts = [o['tts_speech'] for o in model.inference_instruct2(ch['text'], ch['instruct'], spec['prompt_wav'], stream=False, speed=ch['speed'], text_frontend=False)]\n"
            "    wav = torch.cat(parts, dim=1)\n"
            "    outp = os.path.join(spec['out_dir'], ch['id'] + '.wav')\n"
            "    torchaudio.save(outp, wav, model.sample_rate)\n"
            "    meta.append({'id': ch['id'], 'audio_s': round(wav.shape[1]/model.sample_rate, 3), 'synth_s': round(time.time()-t0, 2)})\n"
            "    print(json.dumps(meta[-1], ensure_ascii=False), flush=True)\n"
            "json.dump(meta, open(os.path.join(spec['out_dir'], 'chunks_meta.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)\n"
        )
        with tempfile.TemporaryDirectory() as td:
            tdp = pathlib.Path(td)
            spec_p = tdp / "tts_job.json"
            py_p = tdp / "run_cosy_job.py"
            write_json(spec_p, job_spec)
            py_p.write_text(remote_script, encoding="utf-8")
            rem_base = "/" + cosy_dir.replace("\\", "/").strip("/")
            _sftp_batch(host, "put", [
                (spec_p.as_posix(), f"{rem_base}/_studio_tts_job.json"),
                (py_p.as_posix(), f"{rem_base}/_studio_tts_run.py"),
            ])
            cmd = f'cd /d "{cosy_dir}" && "{rem_py}" -X utf8 _studio_tts_run.py _studio_tts_job.json'
            subprocess.run(["ssh", host, cmd], check=True)
            _sftp_batch(host, "get", [
                (f"{rem_base}/{out_sub}/{c['id']}.wav", (chunks_dir / f"{c['id']}.wav").as_posix())
                for c in to_synth
            ])

    chunk_records = {}
    for ch in chunks:
        cid = ch["id"]
        wp = chunks_dir / f"{cid}.wav"
        if not wp.is_file():
            raise FileNotFoundError(f"Expected synthesized chunk missing: {wp}")
        chunk_records[cid] = {"sig": sigs[cid], "wav_sha": sha256_file(wp)}

    rec = {"status": "done", "synthesized": [c["id"] for c in to_synth], "cached": kept, "chunks": chunk_records}
    save_stage(proj, "tts", rec)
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


def cmd_audio(proj: pathlib.Path, force: bool = False) -> dict[str, Any]:
    ep = load_episode(proj)
    audio_cfg = ep.get("audio") or {}
    tts_chunks = (ep.get("tts") or {}).get("chunks") or []
    blank = ep.get("design_mode") in ("blank", "adaptive")
    bgm_style = audio_cfg.get("bgm_style") or ("none" if blank else "apple_tech")
    external = audio_cfg.get("external_bgm_wav")
    if blank and not tts_chunks and not external and bgm_style == "none" and not audio_cfg.get("sfx"):
        return {"stage": "audio", "status": "skipped", "reason": "no audio selected"}
    if blank and not tts_chunks and not float(audio_cfg.get("target_dur_s") or 0) > 0:
        raise ValueError("Set audio.target_dur_s to the picture duration before mixing without narration.")
    import build_proto_audio as BPA

    master_wav = proj / audio_cfg.get("master_wav", f"audio/mix_{ep['id']}.wav")
    public_wav = proj / audio_cfg.get("public_wav", f"public/mix_{ep['id']}.wav")
    timeline_path = proj / "src" / "timeline.json"

    chunk_hashes = {}
    for ch in tts_chunks:
        wp = proj / "audio" / "chunks" / f"{ch['id']}.wav"
        if not wp.is_file():
            raise FileNotFoundError(f"Missing chunk audio {wp}; run `studio.py <dir> tts` first.")
        chunk_hashes[ch["id"]] = sha256_file(wp)

    stems = proj / "audio" / "stems"
    input_sha = sha256_json({"audio": audio_cfg, "engine": sha256_file(pathlib.Path(BPA.__file__)),
                             "studio": sha256_file(pathlib.Path(__file__)), "tts": ep.get("tts"),
                             "external_sha": sha256_file(pathlib.Path(external)) if external else None, "chunks": tts_chunks, "chunk_hashes": chunk_hashes})
    prev = load_state(proj).get("stages", {}).get("audio", {})
    if (
        not force
        and prev.get("input_sha") == input_sha
        and master_wav.is_file()
        and public_wav.is_file()
        and timeline_path.is_file()
        and all((stems / name).is_file() for name in ("music.wav", "voice.wav", "sfx.wav"))
        and sha256_file(master_wav) == prev.get("master_sha") == sha256_file(public_wav)
        and sha256_file(timeline_path) == prev.get("timeline_sha")
    ):
        return {"stage": "audio", "status": "cached", "timeline": str(timeline_path), "master_wav": str(master_wav)}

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
        bgm_path = proj / "audio" / f"bgm_{ep['id']}.wav"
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
        str(master_wav),
        audio_cfg={
            "bgm_style": mix_style,
            "bpm": float(audio_cfg.get("bpm", 104.0)),
            "bgm_gain_db": float(audio_cfg.get("bgm_gain_db", -25.0)),
            "duck_depth": float(audio_cfg.get("duck_depth", 0.72)),
            "sfx_paradigm": audio_cfg.get("sfx_paradigm", "none" if blank else "ui_pop"),
        },
        sfx_events=sfx_events,
        bgm_wav=ext_bgm,
        stem_dir=stems,
    )
    public_wav.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master_wav, public_wav)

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
    write_json(timeline_path, timeline)
    rec = {
        "status": "done",
        "input_sha": input_sha,
        "duration_s": round(dur_total, 3),
        "lufs": lufs,
        "master_sha": sha256_file(master_wav),
        "timeline_sha": sha256_file(timeline_path),
    }
    save_stage(proj, "audio", rec)
    return {"stage": "audio", **rec}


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

def _src_tree_sha(proj: pathlib.Path) -> str:
    """Track project inputs, not timestamps, output files or publication copy."""
    episode = load_episode(proj)
    keys = ("composition", "entry", "fps", "width", "height", "line", "camera", "camera_sheet", "camera_shots")
    config = {k: episode.get(k) for k in keys}
    config["camera_enabled"] = camera_enabled(episode)
    inputs = [proj / name for name in ("package.json", "tsconfig.json", "package-lock.json")]
    inputs.extend(proj.glob("remotion.config.*"))
    for tree in ("src", "public"):
        inputs.extend((proj / tree).rglob("*"))
    for path in (episode.get("entry"), episode.get("audio", {}).get("public_wav")):
        if path:
            inputs.append(proj / path)
    if camera_enabled(episode):
        inputs.extend([HERE / "camera_plan.py", HERE / "camera_engine.py", proj / "audio/char_stamps.json"])
        inputs.extend(proj / episode[k] for k in ("camera_sheet", "camera_shots") if episode.get(k))
    # Episodes import shared components (including DirectorDsl) directly.
    # Conservatively invalidate on shared changes without evaluating TS imports.
    shared = [HERE / "package-lock.json", HERE / "package.json", *(HERE / "src").rglob("*")]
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
    return all(path.is_file() and record.get(key) == sha256_file(path) for path, key in outputs)


def _make_contact_sheet(proj: pathlib.Path, ep: dict[str, Any], out_sheet: pathlib.Path) -> list[int]:
    from PIL import Image, ImageDraw

    tl_path = proj / "src" / "timeline.json"
    fps = int(ep.get("fps", 30))
    if tl_path.is_file():
        tl = read_json(tl_path)
        dur = float(tl.get("durationSec", 15.0))
        segs = tl.get("segments") or []
    else:
        dur, segs = 15.0, []
    video = proj / ep.get("output_mp4", f"out/{ep['id']}.mp4")
    decoded = ep.get("_decoded", False)
    if decoded:
        from media_tools import find_ffmpeg
        ff = find_ffmpeg()
        # One packet per frame in the studio's CFR MP4. Stream-copy so this
        # also works with imageio-ffmpeg alone, without a full decode.
        packets = subprocess.check_output([
            ff, "-nostdin", "-v", "error", "-i", str(video), "-map", "0:v:0",
            "-c:v", "copy", "-f", "framecrc", "-",
        ])
        total_f = sum(bool(line) and not line.startswith(b"#") for line in packets.splitlines())
        if not total_f:
            raise ValueError(f"No video frames available for QA in {video}")
        dur = total_f / fps
    else:
        total_f = max(1, int(round(dur * fps)))

    sample_ts = [0.05]  # Always include near-frame-0 to inspect default cover!
    if segs:
        for i, s in enumerate(segs):
            t0 = float(s["t"])
            t1 = float(segs[i + 1]["t"]) if i + 1 < len(segs) else dur
            sample_ts.append(t0 + (t1 - t0) * 0.45)
    while len(sample_ts) < 8:
        sample_ts.append(dur * (len(sample_ts) + 0.5) / 9.0)
    frames = [max(0, min(total_f - 1, int(round(t * fps)))) for t in sample_ts[:8]]

    check_dir = out_sheet.parent
    check_dir.mkdir(parents=True, exist_ok=True)
    is_vert = int(ep.get("height", 1080)) > int(ep.get("width", 1920))
    cols, rows = (4, 2) if is_vert else (2, 4)
    tw, th = (360, 640) if is_vert else (640, 360)
    sheet = Image.new("RGB", (cols * tw, rows * th), (244, 247, 251))
    dr = ImageDraw.Draw(sheet)

    for idx, fr in enumerate(frames):
        still_p = check_dir / f"qa_{idx:02d}_f{fr}.png"
        if decoded:
            png = subprocess.check_output([
                ff, "-nostdin", "-v", "error", "-ss", str(fr / fps), "-i", str(video),
                "-frames:v", "1", "-c:v", "png", "-f", "image2pipe", "-",
            ])
            if not png:
                raise ValueError(f"Missing QA frame {fr} in {video}")
            # Do not read a previous run's PNG if extraction yielded nothing.
            still_p.write_bytes(png)
        else:
            subprocess.run(
                [
                    str(remotion_cli(proj)),
                    "still",
                    ep.get("entry", "src/index.ts"),
                    ep["composition"],
                    str(still_p),
                    f"--frame={fr}",
                    "--gl=swangle",
                    *browser_options(),
                    "--log=error",
                ],
                cwd=str(proj),
                check=True,
            )
        im = Image.open(still_p).resize((tw, th), Image.Resampling.LANCZOS)
        x, y = (idx % cols) * tw, (idx // cols) * th
        sheet.paste(im, (x, y))
        dr.rectangle([x + 8, y + 8, x + 210, y + 36], fill=(15, 23, 42))
        dr.text((x + 14, y + 14), f"#{idx+1} f={fr} ({fr/fps:.1f}s)", fill=(16, 185, 129))
    sheet.save(out_sheet, quality=90)
    return frames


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
            render(source, movie, proj / "src/timeline.json", proj / "audio/char_stamps.json",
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
    src_sha = _src_tree_sha(proj)
    out_mp4 = proj / ep.get("output_mp4", f"out/{ep['id']}.mp4")
    sheet_name = "frames_sheet" if frames_only else "final_sheet"
    out_sheet = proj / "check" / f"{sheet_name}_{ep['id']}.jpg"
    dynamic = not frames_only and camera_enabled(ep) and (proj / "src/timeline.json").is_file()
    prev = load_state(proj).get("stages", {}).get("render", {})
    if not frames_only and not force and _current_render(prev, src_sha, out_mp4, out_sheet, dynamic):
        return {"stage": "render", "status": "cached", "mp4": str(out_mp4), "sheet": str(out_sheet)}

    _require_render_host()
    cli = remotion_cli(proj)
    state = proj / "state.json"
    source = out_mp4.with_suffix(".source.mp4") if dynamic else out_mp4
    edits = out_mp4.with_suffix(".edl.json")
    targets = [] if frames_only else [out_mp4]
    if dynamic:
        targets.extend([source, edits])

    with stage_outputs([*targets, out_sheet, state], replace=True) as staged:
        qa_episode = dict(ep, _decoded=not frames_only)
        if not frames_only:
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
            qa_episode["output_mp4"] = str(staged[out_mp4].resolve())

        frames = _make_contact_sheet(proj, qa_episode, staged[out_sheet])
        receipt = staged.pop(state)  # Publish the state only after the individual QA frames.
        for still in staged[out_sheet].parent.glob("qa_*.png"):
            staged[out_sheet.parent / still.name] = still
        rec = {
            "status": "done",
            "frames_only": frames_only,
            "src_sha": src_sha,
            "mp4": str(out_mp4) if not frames_only else None,
            "mp4_sha": sha256_file(staged[out_mp4]) if not frames_only else None,
            "sheet": str(out_sheet),
            "sheet_sha": sha256_file(staged[out_sheet]),
            "qa_frames": frames,
        }
        if dynamic:
            rec.update(source_sha=sha256_file(staged[source]), edl_sha=sha256_file(staged[edits]))
        if src_sha != _src_tree_sha(proj):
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


def cmd_audit(proj: pathlib.Path, strict: bool = False, skip_asr: bool = True,
              preview: str | None = None) -> dict[str, Any]:
    ep = load_episode(proj)
    out_mp4 = proj / ep.get("output_mp4", f"out/{ep['id']}.mp4")
    if not out_mp4.is_file():
        raise FileNotFoundError(f"Missing rendered video: {out_mp4}")

    out_json = proj / "out" / "audit_v3.json"
    small = _preview_path(proj, ep, out_mp4, preview)
    profile = ep.get("audit_profile", "a_line_16x9")
    cmd = [
        sys.executable,
        str(HERE / "audit_v3.py"),
        str(out_mp4),
        "--profile",
        profile,
    ]
    if small is not None:
        cmd += ["--preview", str(small)]
    vibe_paradigm = (ep.get("design_system") or {}).get("vibe_paradigm")
    if vibe_paradigm in ("one_shot_sim", "beat_cut_vibe"):
        cmd += ["--vibe-paradigm", vibe_paradigm]
    if skip_asr:
        cmd.append("--skip-asr")
    if strict:
        cmd.append("--strict")
    if (proj / "audio" / "voice_metrics.json").is_file():
        cmd += ["--voice", str(proj / "audio" / "voice_metrics.json")]
    if (proj / "src" / "timeline.json").is_file():
        cmd += ["--timeline", str(proj / "src" / "timeline.json")]

    # A decoder failure may leave no report. Never reuse the previous run's JSON.
    out_json.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out_json.parent) as temp:
        fresh = pathlib.Path(temp) / out_json.name
        cp = subprocess.run(cmd + ["--out", str(fresh)], capture_output=True, text=True)
        rep = read_json(fresh) if fresh.is_file() else {}
        if not rep:
            rep = {"error": cp.stderr or "audit returned no report"}
        write_json(out_json, rep)
        for report in fresh.parent.glob("*.surgery.*"):
            report.replace(out_json.parent / report.name)
    summary = rep.get("summary", {})
    passed = cp.returncode == 0 and summary.get("safety_passed", 0) == summary.get("safety_total", -1)
    relative = str(small.relative_to(proj) if small.is_relative_to(proj) else small) if small else None
    rec = {
        "status": "pass" if passed and (small is None or rep.get("preview")) else "fail",
        "mp4_sha": sha256_file(out_mp4),
        "scope": "delivery" if small is not None else "master_only",
        "preview_mp4": relative,
        "preview_sha": sha256_file(small) if small and small.is_file() else None,
        "preview_summary": rep.get("preview", {}).get("summary"),
        "profile": profile,
        "summary": summary,
        "failed_checks": rep.get("failed_checks", []),
        "report": str(out_json),
    }
    save_stage(proj, "audit", rec)
    if cp.returncode != 0 or not summary or (strict and rec["status"] != "pass"):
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
        subprocess.run(
            [
                str(chrome),
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                f"--window-size={width},{height}",
                "--force-device-scale-factor=1",
                "--hide-scrollbars",
                f"--screenshot={png_p}",
                html_p.resolve().as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        Image.open(png_p).convert("RGB").save(out_jpg, quality=94, subsampling=0)


def _cover_html(cov: dict[str, Any], width: int, height: int, asset_uris: list[str]) -> str:
    theme = cov.get("theme", "daylight")
    accent = cov.get("accent", "#10B981")
    is_vert = height > width
    if theme == "noir_terminal":
        bg = "radial-gradient(circle at 82% 20%, rgba(34,197,94,0.18), transparent 44%), linear-gradient(145deg, #09090B 0%, #111827 100%)"
        fg, sub_fg, badge_bg, badge_fg = "#F8FAFC", "#A1A1AA", accent, "#052E16"
        card_border = f"2px solid {accent}"
        extra_css = "body::before{content:'';position:absolute;inset:0;background-image:linear-gradient(rgba(34,197,94,0.06) 1px,transparent 1px);background-size:100% 6px;pointer-events:none;}"
    elif theme == "neopop":
        bg = "radial-gradient(circle at 86% 18%, rgba(255,92,53,0.16), transparent 42%), #FBF9F4"
        fg, sub_fg, badge_bg, badge_fg = "#111111", "#27272A", accent, "#111111"
        card_border = "4px solid #111111"
        extra_css = ".badge{border:3px solid #111111;box-shadow:6px 6px 0 #111111;} img{box-shadow:10px 10px 0 #111111 !important;}"
    elif theme == "whiteboard":
        bg = "radial-gradient(#CBD5E1 1.5px, transparent 1.5px), #FFFFFF"
        fg, sub_fg, badge_bg, badge_fg = "#0F172A", "#334155", accent, "#FFFFFF"
        card_border = "2px solid #1D4ED8"
        extra_css = "body{background-size:28px 28px;}"
    elif theme == "dark":
        bg = (
            "radial-gradient(circle at 20% 20%, rgba(56,189,248,0.22), transparent 46%),"
            "radial-gradient(circle at 82% 80%, rgba(168,85,247,0.22), transparent 50%),"
            "linear-gradient(135deg, #090D16 0%, #0F172A 60%, #0B1324 100%)"
        )
        fg, sub_fg, badge_bg, badge_fg = "#F8FAFC", "#CBD5E1", accent, "#090D16"
        card_border = "2px solid rgba(56,189,248,0.5)"
        extra_css = ""
    else:
        bg = (
            "radial-gradient(circle at 18% 18%, rgba(16,185,129,0.18), transparent 45%),"
            "radial-gradient(circle at 86% 82%, rgba(37,99,235,0.20), transparent 48%),"
            "linear-gradient(135deg, #F8FAFC 0%, #EFF6FF 55%, #ECFDF5 100%)"
        )
        fg, sub_fg, badge_bg, badge_fg = "#0F172A", "#334155", accent, "#FFFFFF"
        card_border = "2px solid rgba(255,255,255,0.6)"
        extra_css = ""

    imgs_html = "".join(
        f'<img src="{u}" style="max-width:{44 if not is_vert else 78}%; max-height:{72 if not is_vert else 42}%; '
        f'border-radius:18px; box-shadow:0 24px 60px rgba(15,23,42,0.22); border:{card_border};" />'
        for u in asset_uris[:2]
    )
    layout = "flex-direction:column; justify-content:space-between; padding:88px 72px;" if is_vert else "flex-direction:row; align-items:center; justify-content:space-between; padding:76px 92px; gap:52px;"
    title_sz = 78 if is_vert else 84
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0;}}
body{{position:relative;width:{width}px;height:{height}px;overflow:hidden;font-family:"Noto Sans CJK SC","Noto Sans SC","PingFang SC",sans-serif;background:{bg};color:{fg};display:flex;{layout}}}
.copy{{flex:1;display:flex;flex-direction:column;gap:28px;z-index:2;}}
.badge{{align-self:flex-start;padding:12px 26px;border-radius:999px;background:{badge_bg};color:{badge_fg};font-weight:900;font-size:30px;letter-spacing:1px;}}
h1{{font-size:{title_sz}px;line-height:1.15;font-weight:900;letter-spacing:-1px;}}
p{{font-size:36px;line-height:1.45;color:{sub_fg};font-weight:600;}}
.media{{display:flex;gap:24px;align-items:center;justify-content:center;flex:{0.95 if not is_vert else 1};z-index:2;}}
{extra_css}
</style></head><body>
<div class="copy"><div class="badge">{cov.get("badge","AI 实战")}</div><h1>{cov.get("headline","")}</h1><p>{cov.get("subline","")}</p></div>
<div class="media">{imgs_html}</div>
</body></html>"""


def cmd_cover(proj: pathlib.Path, force: bool = False) -> dict[str, Any]:
    ep = load_episode(proj)
    cov = ep.get("cover") or {}
    if ep.get("design_mode") in ("blank", "adaptive") and not cov.get("theme"):
        return {"stage": "cover", "status": "skipped", "reason": "no cover theme selected"}
    is_horiz_video = int(ep.get("width", 1920)) >= int(ep.get("height", 1080))
    # Rule learned from 013: horizontal 16:9 videos on Xiaohongshu get center-cropped
    # to 16:9 if you upload a 3:4 cover, clipping top headlines. Match video aspect!
    targets = []
    platforms = cov.get("platforms") or (["bilibili", "xhs"] if is_horiz_video else ["douyin"])
    for plat in platforms:
        if plat == "bilibili":
            targets.append(("bilibili", 1920, 1080, proj / "out" / f"cover_{ep['id']}_bili_16x9.jpg"))
        elif plat == "xhs":
            if is_horiz_video:
                targets.append(("xhs", 1920, 1080, proj / "out" / f"cover_{ep['id']}_xhs_16x9.jpg"))
            else:
                targets.append(("xhs", 1080, 1440, proj / "out" / f"cover_{ep['id']}_xhs_3x4.jpg"))
        elif plat == "douyin":
            targets.append(("douyin", 1080, 1920, proj / "out" / f"cover_{ep['id']}_douyin_9x16.jpg"))

    asset_uris = []
    for rel in cov.get("assets") or []:
        ap = proj / rel
        if ap.is_file():
            mime = "image/jpeg" if ap.suffix.lower() in (".jpg", ".jpeg") else "image/png"
            asset_uris.append(f"data:{mime};base64," + base64.b64encode(ap.read_bytes()).decode("ascii"))

    cov_sha = sha256_json({"cover": cov, "is_horiz": is_horiz_video, "assets": cov.get("assets", [])})
    prev = load_state(proj).get("stages", {}).get("cover", {})
    if not force and prev.get("cov_sha") == cov_sha and all(p.is_file() for _, _, _, p in targets):
        return {"stage": "cover", "status": "cached", "files": {k: str(p) for k, _, _, p in targets}}

    _require_render_host()
    out_files = {}
    for plat, w, h, out_p in targets:
        _render_html_jpg(_cover_html(cov, w, h, asset_uris), w, h, out_p)
        out_files[plat] = str(out_p)

    rec = {"status": "done", "cov_sha": cov_sha, "video_aspect": "16:9" if is_horiz_video else "9:16", "files": out_files}
    save_stage(proj, "cover", rec)
    return {"stage": "cover", **rec}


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
    if tts_needed and st.get("tts", {}).get("status") != "done":
        missing = [c["id"] for c in ep["tts"]["chunks"] if not (proj / "audio/chunks" / f"{c['id']}.wav").is_file()]
        if missing:
            summary["next"] = {"stage": "tts", "cmd": f'studio.py "{proj}" tts', "missing_chunks": missing}
            return summary
    if tts_needed and not (proj / "src/timeline.json").is_file():
        summary["next"] = {"stage": "audio", "cmd": f'studio.py "{proj}" audio'}
        return summary
    render = st.get("render", {})
    sheet = proj / "check" / f"final_sheet_{ep['id']}.jpg"
    dynamic = camera_enabled(ep) and (proj / "src/timeline.json").is_file()
    stale = bool(render.get("src_sha") and not _current_render(
        render, _src_tree_sha(proj), out_mp4, sheet, dynamic))
    if stale:
        summary["stages"]["render"] = "stale"
    if stale or not out_mp4.is_file():
        if _cloud_workspace():
            summary["next"] = {"stage": "render", "host": "render-host", "note": "在 Windows 项目副本执行渲染"}
        else:
            summary["next"] = {"stage": "render", "cmd": f'studio.py "{proj}" render'}
        return summary
    last = st.get("audit", {})
    small = _preview_path(proj, ep, out_mp4)
    if (last.get("status") != "pass" or last.get("mp4_sha") != sha256_file(out_mp4)
            or (small and (not small.is_file() or last.get("preview_sha") != sha256_file(small)))):
        if last.get("status") == "pass":
            summary["stages"]["audit"] = "stale"
        summary["next"] = {"stage": "audit", "cmd": f'studio.py "{proj}" audit --strict'}
        return summary
    if small is None:
        summary["next"] = {"stage": "preview", "note": "仅母版已审。请在 Windows 导出预览，再用 audit --preview <文件> --strict 复核两版。"}
        return summary
    if ep.get("design_mode") in ("blank", "adaptive") and not (ep.get("cover") or {}).get("theme"):
        summary["next"] = {"stage": "review", "note": "未指定封面，成片待审"}
        return summary
    if st.get("cover", {}).get("status") != "done":
        if _cloud_workspace():
            summary["next"] = {"stage": "cover", "host": "render-host", "note": "在 Windows 项目副本生成封面"}
        else:
            summary["next"] = {"stage": "cover", "cmd": f'studio.py "{proj}" cover'}
        return summary
    summary["next"] = {"stage": "publish_draft", "cmd": f'publish_waymark.py "{proj}" --platform bilibili --dry-run'}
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

    p_cov = sub.add_parser("cover")
    p_cov.add_argument("--force", action="store_true")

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
    elif args.cmd == "research-check":
        from research_gate import check
        res = check(proj)
    elif args.cmd == "story-check":
        res = cmd_story_check(proj)
    elif args.cmd == "tts":
        res = cmd_tts(proj, force=args.force)
    elif args.cmd == "audio":
        res = cmd_audio(proj, force=args.force)
    elif args.cmd == "render":
        try:
            res = cmd_render(proj, frames_only=args.frames_only, force=args.force)
        except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
            ap.error(str(exc))
    elif args.cmd == "audit":
        res = cmd_audit(proj, strict=args.strict, skip_asr=not args.with_asr, preview=args.preview)
    elif args.cmd == "cover":
        res = cmd_cover(proj, force=args.force)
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

    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
