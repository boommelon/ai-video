#!/usr/bin/env python3
"""Pull post-publish metrics into b-vibe/analytics/ledger.jsonl.

Usage:
  ~/.venvs/tools/bin/python _lib/pull_metrics.py --summary
  ~/.venvs/tools/bin/python _lib/pull_metrics.py --bili EPISODE:VARIANT:VIDEO_ID
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import urllib.request
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
LEDGER = ROOT / "b-vibe" / "analytics" / "ledger.jsonl"
CST = dt.timezone(dt.timedelta(hours=8))


def fetch_bili(bvid: str) -> dict:
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if payload.get("code") != 0:
        raise RuntimeError(f"Bilibili API error for {bvid}: {payload}")
    d = payload["data"]
    st = d["stat"]
    pub = dt.datetime.fromtimestamp(d["pubdate"], tz=CST)
    now = dt.datetime.now(tz=CST)
    return {
        "title": d["title"],
        "platform": "bilibili",
        "url": f"https://www.bilibili.com/video/{bvid}/",
        "published_at": pub.isoformat(timespec="seconds"),
        "fetched_at": now.isoformat(timespec="seconds"),
        "age_hours": round((now - pub).total_seconds() / 3600.0, 1),
        "duration_s": float(d["duration"]),
        "views": st["view"],
        "likes": st["like"],
        "comments": st["reply"],
        "danmaku": st["danmaku"],
        "collects": st["favorite"],
        "coins": st["coin"],
        "shares": st["share"],
        "ai_label": (d.get("argue_info") or {}).get("argue_msg", ""),
        "missing_fields": ["ctr_stars(creator_backend)", "drop_3s_pct(creator_backend)"],
    }


def append_records(records: list[dict]) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def print_summary() -> None:
    if not LEDGER.is_file():
        print("No ledger found:", LEDGER)
        return
    latest: dict[tuple[str, str, str], dict] = {}
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        key = (rec["episode_id"], rec.get("variant", "main"), rec["platform"])
        latest[key] = rec
    print(f"{'Episode':<8} {'Variant':<12} {'Platform':<9} {'Views':>6} {'Comp%':>6} {'Like':>5} {'L/V%':>6} {'Cmt':>4} {'Col':>4} {'TitleSc':>7}")
    print("-" * 78)
    for (ep, var, plat), r in sorted(latest.items()):
        v = r.get("views")
        l = r.get("likes")
        comp = r.get("complete_pct")
        lv = f"{(l / v * 100):.2f}%" if isinstance(v, int) and v > 0 and isinstance(l, int) else "-"
        print(
            f"{ep:<8} {var:<12} {plat:<9} "
            f"{str(v) if v is not None else '-':>6} "
            f"{f'{comp:.1f}%' if comp is not None else '-':>6} "
            f"{str(l) if l is not None else '-':>5} "
            f"{lv:>6} "
            f"{str(r.get('comments', '-')):>4} "
            f"{str(r.get('collects', '-')):>4} "
            f"{str(r.get('title_score', '-')):>7}"
        )


def main() -> int:
    ap = argparse.ArgumentParser(description="B-line post-publish metrics collector and summary")
    ap.add_argument("--bili", nargs="*", help="Specs of EPISODE:VARIANT:BVID to fetch via public API")
    ap.add_argument("--summary", action="store_true", help="Print latest cross-episode table")
    args = ap.parse_args()
    if args.bili:
        recs = []
        for spec in args.bili:
            ep, var, bvid = spec.split(":", 2)
            row = {"episode_id": ep, "variant": var}
            row.update(fetch_bili(bvid))
            recs.append(row)
        append_records(recs)
        print(f"Appended {len(recs)} Bilibili records to {LEDGER}")
    if args.summary or not args.bili:
        print_summary()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
