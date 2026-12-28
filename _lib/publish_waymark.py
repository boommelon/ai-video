#!/usr/bin/env python3
"""Robust Human-Like Waymark Draft Publisher (_lib/publish_waymark.py).

Reads `episode.json` + `state.json` from an episode directory, verifies:
  1. Video MP4 and platform cover exist and aspect ratios match (blocks 3:4 cover on 16:9 XHS video);
  2. Xiaohongshu anti-ban copy guard (blocks hard off-platform redirect keywords in body);
  3. Dynamic Tab & Accessibility-Ref lookup on render-host Waymark (no hardcoded page/ref IDs).

SAFETY RULE:
  This tool ONLY syncs assets, fills draft forms, and captures verification screenshots.
  It NEVER clicks the final "Publish / Submit" button automatically.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import time
from typing import Any

from PIL import Image
from studio import sha256_file, sha256_json, write_json, utc_now

HERE = pathlib.Path(__file__).resolve().parent
SSH_NOISE = ("quantum", "store now", "openssh.com/pq")
BANNED_REDIRECT_TERMS = ("微信号", "加微信", "加v", "加V", "vx:", "VX:", "WeChat", "闲鱼号", "私聊加我", "扫码加", "加群领")
XHS_BANNED_TERMS = BANNED_REDIRECT_TERMS  # backward-compat alias
AD_LAW_SUPERLATIVES = ("最狠", "全网第一", "全网最强", "绝对治愈", "顶级神器")
CROSS_PLATFORM_MAP = {
    "zhihu": ("B站", "B 站", "小红书", "抖音", "快手"),
    "kuaishou": ("B站", "B 站", "小红书", "抖音", "知乎"),
    "xhs": ("B站", "B 站", "抖音", "快手", "闲鱼"),
}
AI_DISCLOSURE_HINTS = {
    "zhihu": "含 AI 生成内容",
    "kuaishou": "内容为AI生成",
    "bilibili": "由AI生成/辅助创作（如适用）",
    "xhs": "包含AI合成内容（如适用）",
    "youtube": "No (non-photorealistic code motion)",
}

PLATFORM_CONFIG = {
    "bilibili": {
        "url_hint": "member.bilibili.com",
        "title_patterns": [r'textbox.*标题.*\[ref=(e\d+)\]', r'input.*标题.*\[ref=(e\d+)\]'],
        "desc_patterns": [r'textbox.*简介.*\[ref=(e\d+)\]', r'textbox.*描述.*\[ref=(e\d+)\]'],
        "tag_patterns": [r'textbox.*标签.*\[ref=(e\d+)\]', r'input.*回车.*标签.*\[ref=(e\d+)\]'],
    },
    "xhs": {
        "url_hint": "creator.xiaohongshu.com",
        "title_patterns": [r'textbox.*标题.*\[ref=(e\d+)\]', r'input.*标题.*\[ref=(e\d+)\]'],
        "desc_patterns": [r'textbox.*正文.*\[ref=(e\d+)\]', r'textbox.*描述.*\[ref=(e\d+)\]'],
        "tag_patterns": [],
    },
    "zhihu": {
        "url_hint": "zhihu.com/upload-video",
        "title_patterns": [r'textarea.*\[ref=(e\d+)\]'],
        "desc_patterns": [r'textbox.*\[ref=(e\d+)\]'],
        "tag_patterns": [],
    },
    "kuaishou": {
        "url_hint": "cp.kuaishou.com/article/publish/video",
        "title_patterns": [],
        "desc_patterns": [r'div ""\s*$', r'textbox.*\[ref=(e\d+)\]'],
        "tag_patterns": [],
    },
    "youtube": {
        "url_hint": "studio.youtube.com",
        "title_patterns": [r'textbox.*Add a title.*\[ref=(e\d+)\]'],
        "desc_patterns": [r'textbox.*Tell viewers.*\[ref=(e\d+)\]'],
        "tag_patterns": [],
    },
}


def check_copy_compliance(platform: str, title: str, body: str) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for anti-ban, cross-platform, and ad-law compliance."""
    errors: list[str] = []
    warnings: list[str] = []
    text = f"{title}\n{body}"

    hit_redirect = [t for t in BANNED_REDIRECT_TERMS if t in text]
    if hit_redirect:
        if platform in ("xhs", "kuaishou", "zhihu"):
            prefix = "XHS anti-ban guard" if platform == "xhs" else f"{platform} anti-ban guard"
            errors.append(f"{prefix} triggered on terms: {hit_redirect}. Move guidance to pinned_comment.")
        else:
            warnings.append(f"Off-platform redirect terms found: {hit_redirect}.")

    cross_terms = CROSS_PLATFORM_MAP.get(platform, ())
    hit_cross = [t for t in cross_terms if t in text]
    if hit_cross and platform in ("zhihu", "kuaishou"):
        errors.append(f"{platform} cross-platform mention risk: {hit_cross}. Replace with '多平台'.")
    elif hit_cross:
        warnings.append(f"Cross-platform mentions in {platform} copy: {hit_cross}.")

    hit_super = [t for t in AD_LAW_SUPERLATIVES if t in text]
    if hit_super:
        warnings.append(f"Ad-law superlative terms detected: {hit_super}. Consider softening.")

    if platform == "xhs" and len(title) > 20:
        warnings.append(f"XHS title length is {len(title)} chars (limit 20).")

    return errors, warnings


def derive_platform_copy(ep: dict[str, Any], platform: str) -> dict[str, Any]:
    """Return publish.<platform> if present, else auto-derive a compliant copy from bilibili/xhs."""
    pubs = ep.get("publish") or {}
    if platform in pubs:
        return dict(pubs[platform])
    base = pubs.get("bilibili") or pubs.get("xhs")
    if not base:
        raise ValueError(f"episode.json missing publish.{platform} and no base publish copy to derive from.")
    title = (base.get("title") or ep.get("title") or "").strip()
    body = (base.get("body") or base.get("desc") or "").strip()
    for term in ("B站和小红书", "B 站和小红书", "小红书和B站", "B站", "B 站", "小红书", "抖音"):
        body = body.replace(term, "多平台")
    for s in ("最狠的是", "最狠"):
        body = body.replace(s, "更省心的是")
    tags = list(base.get("tags") or [])[:6]
    return {
        "title": title,
        "body": body,
        "tags": tags,
        "pinned_comment": base.get("pinned_comment") or "",
        "derived_from": "bilibili" if "bilibili" in pubs else "xhs",
    }


def read_json(p: pathlib.Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8-sig"))


def ssh_win(host: str, cmd: str, timeout: int = 120) -> str:
    cp = subprocess.run(
        ["ssh", host, cmd],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    err = "\n".join(l for l in cp.stderr.splitlines() if not any(n in l for n in SSH_NOISE))
    if cp.returncode != 0:
        raise RuntimeError(f"SSH failed ({cp.returncode}): {cp.stdout}\n{err}")
    return cp.stdout


def sftp_upload(host, files):
    commands = []
    for src, dst in files:
        if any(c in src+dst for c in ('"', '\r', '\n')):
            raise ValueError("invalid transfer path")
        commands.append(f'put "{src}" "{dst}"')
    subprocess.run(["sftp", "-R", "2", "-B", "16384", "-b", "-", host],
                   input="\n".join(commands)+"\n", text=True, check=True)


def wm_act(host: str, payload: dict[str, Any]) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump(payload, tmp, ensure_ascii=False)
        tmp_path = tmp.name
    try:
        sftp_upload(host, [(tmp_path, "/E:/tools/waymark/_studio_act.json")])
    finally:
        os.unlink(tmp_path)
    return ssh_win(
        host,
        r"set WAYMARK_HOME=E:\tools\waymark& E:\tools\waymark\venv\Scripts\python.exe -X utf8 "
        r"E:\tools\waymark\wmcall.py act E:\tools\waymark\_studio_act.json & del E:\tools\waymark\_studio_act.json",
    )


def review_path(proj, platform):
    return proj / 'proof' / ('release_' + platform + '.json')


def record_review(proj, platform, expected, maker, reviewer, note):
    """Record a declared independent review of a previously seen snapshot, locally only."""
    maker, reviewer, note = maker.strip(), reviewer.strip(), note.strip()
    if not maker or not reviewer or maker.casefold() == reviewer.casefold() or not note:
        raise ValueError('need distinct maker and reviewer labels, plus a review note')
    check = preflight_check(proj, platform)
    if expected != check['snapshot'] or check['blocking_checks']:
        raise ValueError('review snapshot changed or preflight failed')
    dest = review_path(proj, platform)
    log = read_json(dest)['log'] if dest.exists() else []
    log.append(dict(snapshot=expected, maker=maker, reviewer=reviewer, note=note, at=utc_now()))
    write_json(dest, dict(log=log))


def preflight_check(proj: pathlib.Path, platform: str) -> dict[str, Any]:
    import studio

    ep = read_json(proj / "episode.json")
    st = read_json(proj / "state.json") if (proj / "state.json").is_file() else {}
    pub = derive_platform_copy(ep, platform)
    stages = st.get("stages", {})
    audit = stages.get("audit")
    cover = stages.get("cover") or {}
    managed = "production" in ep
    warnings: list[str] = []
    errors: list[str] = []
    if managed:
        try:
            issue = studio.production_issue(proj, ep)
        except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
            issue = str(exc) or "invalid production inputs"
        if issue:
            errors.append(f"Production needs rebuilding. {issue}")

    mp4 = proj / ep.get("output_mp4", f"out/{ep['id']}.mp4")
    if not mp4.is_file():
        raise FileNotFoundError(f"Missing video file: {mp4}")

    # Resolve generated covers from the current local plan, never a stale host path
    # or an arbitrary JPEG left over from another platform.
    tracked_cover = managed or "hashes" in cover
    target = None
    if tracked_cover:
        cov_key = "bilibili" if platform in ("zhihu", "kuaishou", "youtube") else platform
        try:
            key, targets, _, _ = studio._cover_plan(proj, ep)
            target = targets.get(cov_key)
            if studio._skip_cover(ep) or not studio._cover_current(cover, key, targets):
                errors.append("Missing or stale cover receipt. Run studio.py cover again.")
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            errors.append(f"Invalid cover inputs. {exc}")
        cov_path = target[2] if target and target[2].is_file() else None
        if not cov_path:
            errors.append(f"Missing planned {cov_key} cover for {platform}.")
    else:
        cov_files = cover.get("files", {})
        named_cover = cov_files.get(platform) or cov_files.get("bilibili")
        cov_path = pathlib.Path(named_cover) if named_cover else None
        if not cov_path or not cov_path.is_file():
            candidates = sorted((proj / "out").glob(f"cover*{platform[:4]}*.jpg")) or sorted((proj / "out").glob("cover*bili*.jpg")) or sorted((proj / "out").glob("cover*.jpg"))
            cov_path = candidates[0] if candidates else None
        if not cov_path or not cov_path.is_file():
            raise FileNotFoundError(f"Missing {platform} cover image. Run `studio.py {proj} cover` first.")

    # Verify cover aspect vs video aspect
    vw, vh = int(ep.get("width", 1920)), int(ep.get("height", 1080))
    cw = ch = 0
    if cov_path:
        try:
            with Image.open(cov_path) as im:
                cw, ch = im.size
                if target and im.size != target[:2]:
                    errors.append(f"Cover size {cw}x{ch} differs from the {platform} cover plan.")
        except OSError as exc:
            errors.append(f"Unreadable cover. {exc}")
    if platform == "xhs" and vw > vh and ch > cw:
        errors.append(
            f"Cover aspect mismatch: video is horizontal ({vw}x{vh}) but XHS cover is vertical ({cw}x{ch}), "
            "which Xiaohongshu will center-crop and clip headlines. Re-run `studio.py cover`."
        )
    if platform in ("bilibili", "zhihu", "youtube") and cw < ch:
        errors.append(f"{platform} cover must be landscape 16:9, got {cw}x{ch}.")

    # Multi-platform anti-ban & compliance check
    title = (pub.get("title") or "").strip()
    body = (pub.get("body") or pub.get("desc") or "").strip()
    if not title:
        errors.append(f"publish.{platform}.title is empty.")
    c_errs, c_warns = check_copy_compliance(platform, title, body)
    errors.extend(c_errs)
    warnings.extend(c_warns)

    # Bind the exact platform copy, cover and audited files; no dependence on mtimes.
    assets = dict(video=sha256_file(mp4), cover=sha256_file(cov_path) if cov_path else None)
    if tracked_cover and not errors and assets["cover"] != cover["hashes"][cov_key]:
        errors.append("Cover changed during preflight.")
    sibling = mp4.with_name(mp4.stem + "_preview.mp4")
    named = ep.get("preview_mp4") or (audit or {}).get("preview_mp4")
    preview = proj / named if named else sibling
    if preview.is_file():
        assets["preview"] = sha256_file(preview)
    elif named:
        errors.append("Missing declared preview")
    if managed or audit is not None:
        record = audit or {}
        tracked = managed or "sources" in record or "report_sha" in record
        if (record.get("status") != "pass" or record.get("mp4_sha") != assets["video"]
                or record.get("preview_sha") != assets.get("preview")
                or tracked and not studio._audit_current(proj, ep, record)):
            errors.append("Audit missing, failed or stale. Recheck the report, video and preview.")
        elif managed and (record.get("scope") != "delivery" or not assets.get("preview")):
            errors.append("Production requires a current master and preview audit.")
    else:
        warnings.append("No studio audit on record")
    snapshot = sha256_json(dict(platform=platform, episode=ep["id"], assets=assets, copy=pub))
    record = review_path(proj, platform)
    blocking = list(errors)
    review = "unrecorded"
    if record.is_file():
        log = read_json(record)["log"]
        last = log[-1] if log else {}
        valid = (last.get("snapshot") == snapshot and last.get("maker", "").strip()
                 and last.get("reviewer", "").strip() and last.get("note", "").strip()
                 and last["maker"].strip().casefold() != last["reviewer"].strip().casefold())
        review = "current" if valid else "stale"
        if not valid:
            errors.append("Review stale. Recheck video, preview, cover and copy.")
    elif ep.get("require_release_review"):
        errors.append("Missing release review")
    else:
        warnings.append("No release review on record")

    return {
        "ok": len(errors) == 0,
        "platform": platform,
        "episode_id": ep["id"],
        "snapshot": snapshot,
        "review": review,
        "blocking_checks": blocking,
        "video": str(mp4),
        "video_size_mb": round(mp4.stat().st_size / (1024 * 1024), 2),
        "cover": str(cov_path) if cov_path else None,
        "cover_size": f"{cw}x{ch}",
        "title": title,
        "body_chars": len(body),
        "tags": pub.get("tags") or [],
        "pinned_comment": pub.get("pinned_comment") or "",
        "ai_disclosure_hint": AI_DISCLOSURE_HINTS.get(platform, ""),
        "derived_from": pub.get("derived_from"),
        "warnings": warnings,
        "errors": errors,
        "remote_dir": rf"E:\video\{ep['id']}",
        "remote_ascii_dir": r"E:\tools\waymark\_pub",
        "remote_host": (ep.get("tts") or {}).get("remote_host", "render-host"),
    }


def find_tab_id(host: str, url_hint: str) -> int:
    out = ssh_win(host, r"E:\tools\waymark\wm.cmd tabs")
    for line in out.splitlines():
        if url_hint in line:
            m = re.search(r"\b(\d+)\b", line)
            if m:
                return int(m.group(1))
    raise RuntimeError(f"No open Waymark tab matching `{url_hint}`. Open creator page in Waymark first.")


def match_ref(snapshot_text: str, patterns: list[str], label: str) -> str:
    for pat in patterns:
        m = re.search(pat, snapshot_text, flags=re.IGNORECASE)
        if m:
            return m.group(1)
    raise RuntimeError(f"Could not dynamically locate `{label}` ref in Waymark snapshot.")


def sync_assets_to_windows(check: dict[str, Any], stage_ascii: bool = False) -> None:
    host = check["remote_host"]
    if not check["ok"]:
        raise ValueError("Blocked by preflight")
    rdir = check["remote_dir"]
    ssh_win(host, f'if not exist "{rdir}" mkdir "{rdir}"')
    targets = [(check[k], rdir, pathlib.Path(check[k]).name) for k in ("video", "cover")]
    if stage_ascii:
        adir = check["remote_ascii_dir"]
        ssh_win(host, f'if not exist "{adir}" mkdir "{adir}"')
        ep_id = re.sub(r"[^a-zA-Z0-9_-]", "_", check["episode_id"])
        targets += [(check["video"], adir, ep_id+".mp4"), (check["cover"], adir, ep_id+"_cover.jpg")]
    sftp_upload(host, [(src, "/" + pathlib.PureWindowsPath(folder, name).as_posix())
                       for src, folder, name in targets])


def fill_draft(proj: pathlib.Path, check: dict[str, Any]) -> dict[str, Any]:
    host = check["remote_host"]
    plat = check["platform"]
    cfg = PLATFORM_CONFIG[plat]
    ep = read_json(proj / "episode.json")
    pub = derive_platform_copy(ep, plat)
    latest = preflight_check(proj, plat)
    if not latest["ok"] or latest["snapshot"] != check["snapshot"]:
        raise ValueError("Draft changed since preflight")

    sync_assets_to_windows(check)
    tab_id = find_tab_id(host, cfg["url_hint"])
    snap = ssh_win(host, rf"E:\tools\waymark\wm.cmd snapshot {tab_id}")

    title_ref = match_ref(snap, cfg["title_patterns"], "title")
    desc_ref = match_ref(snap, cfg["desc_patterns"], "description/body")
    body_text = pub.get("body") or pub.get("desc") or ""
    if plat == "xhs" and pub.get("tags"):
        tag_str = " ".join(f"#{t.lstrip('#')}" for t in pub["tags"])
        if tag_str not in body_text:
            body_text = body_text.rstrip() + "\n\n" + tag_str

    wm_act(host, {"page": tab_id, "kind": "fill", "ref": title_ref, "value": pub["title"]})
    time.sleep(random.uniform(1.3, 2.2))
    wm_act(host, {"page": tab_id, "kind": "paste", "ref": desc_ref, "value": body_text})
    time.sleep(random.uniform(1.4, 2.4))

    tags_filled = []
    if plat == "bilibili" and pub.get("tags"):
        tag_ref = match_ref(snap, cfg["tag_patterns"], "tags")
        for tag in pub["tags"][:10]:
            wm_act(host, {"page": tab_id, "kind": "fill", "ref": tag_ref, "value": tag})
            time.sleep(random.uniform(0.4, 0.8))
            wm_act(host, {"page": tab_id, "kind": "press", "key": "Enter"})
            time.sleep(random.uniform(0.5, 0.9))
            tags_filled.append(tag)

    return {
        "ok": True,
        "platform": plat,
        "tab_id": tab_id,
        "filled_refs": {"title": title_ref, "desc": desc_ref},
        "tags_filled": tags_filled,
        "submitted": False,
        "note": "Draft filled safely without clicking Submit. Please review in Waymark and confirm publish.",
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Safe Multi-Platform Waymark Draft Publisher")
    ap.add_argument("project", help="Episode directory containing episode.json")
    ap.add_argument("--platform", choices=["bilibili", "xhs", "zhihu", "kuaishou", "youtube"], required=True)
    ap.add_argument("--dry-run", action="store_true", help="Run preflight checks only without touching Waymark")
    ap.add_argument("--sync-only", action="store_true", help="Run preflight and sync MP4 + cover to render-host only")
    ap.add_argument("--stage-ascii", action="store_true", help="Also stage MP4 + cover under E:\\tools\\waymark\\_pub\\ ASCII path")
    ap.add_argument("--record-review", nargs=4, metavar=("SNAPSHOT","MAKER","REVIEWER","NOTE"),
                    help="Record an actual review locally. Never sync or fill a draft.")
    args = ap.parse_args()

    proj = pathlib.Path(args.project).resolve()
    if args.record_review:
        if args.dry_run or args.sync_only or args.stage_ascii:
            ap.error("review recording is a separate local action")
        record_review(proj, args.platform, *args.record_review)
        print("Review recorded locally")
        return
    check = preflight_check(proj, args.platform)
    if not check["ok"]:
        print(json.dumps(check, ensure_ascii=False, indent=2))
        sys.exit(2)

    if args.dry_run:
        print(json.dumps({**check, "mode": "dry_run"}, ensure_ascii=False, indent=2))
        return

    if args.sync_only:
        sync_assets_to_windows(check, stage_ascii=args.stage_ascii)
        print(json.dumps({**check, "mode": "sync_only", "synced": True, "stage_ascii": args.stage_ascii}, ensure_ascii=False, indent=2))
        return

    res = fill_draft(proj, check)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
