"""Public trend observations for the B-line workflow. No login or model calls."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
import hashlib
import json
from urllib.request import Request, urlopen

import trend_playbook as pb
import trend_seasons

CN = timezone(timedelta(hours=8))
URL = {
    "douyin": "https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/",
    "bili": "https://s.search.bilibili.com/main/hotword?limit=30",
    "baidu": "https://top.baidu.com/api/board?platform=wise&tab=realtime",
}


def fetch(source):
    req = Request(URL[source], headers={"User-Agent": "Mozilla/5.0 (compatible; ai-video/1.0)"})
    with urlopen(req, timeout=8) as response:
        raw = response.read(1_000_001)
        stamp = response.headers.get("Date")
    if len(raw) > 1_000_000:
        raise ValueError("榜单响应过大")
    return json.loads(raw), parsedate_to_datetime(stamp) if stamp else None


def parse(source, doc, received, http_date=None):
    stamp, clock = http_date or received, "http_date" if http_date else "retrieval"
    if source == "douyin" and doc["status_code"] == 0:
        stamp = datetime.strptime(doc["active_time"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=CN)
        clock = "active_time"
        items = enumerate((r["word"] for r in doc["word_list"]), 1)
    elif source == "bili" and doc["code"] == 0:
        stamp, clock = datetime.fromtimestamp(doc["timestamp"], CN), "timestamp"
        items = ((r["pos"], r["keyword"]) for r in doc["list"])
    elif source == "baidu" and doc["success"] is True:
        groups = doc["data"]["cards"][0]["content"]
        items = ((r["index"], r["word"]) for r in groups[0]["content"] if not r.get("isTop"))
    else:
        raise ValueError("榜单状态异常")
    if not -300 <= (received - stamp).total_seconds() <= 3600:
        raise ValueError("榜单过期或时间异常")
    rows, seen = [], set()
    for rank, title in items:
        if type(rank) != int or rank <= 0 or rank in seen or not isinstance(title, str):
            raise ValueError("榜位异常")
        seen.add(rank)
        title = " ".join(title.split())
        if not 1 <= len(title) <= 160:
            raise ValueError("标题异常")
        key = hashlib.sha256((source + '\n' + title).encode()).hexdigest()[:16]
        rows.append(dict(id=source+'-'+key, title=title, rank=rank, source=source,
                         url=URL[source], observed_at=stamp.astimezone(CN).isoformat(), clock=clock))
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("空榜或重复标题")
    return rows


def scan(previous=None, seasons=False, loader=fetch):
    def one(source):
        try:
            doc, stamp = loader(source)
            return parse(source, doc, datetime.now(CN), stamp), None
        except (ValueError, KeyError, TypeError, IndexError, OSError, HTTPException, OverflowError, AttributeError) as exc:
            return [], type(exc).__name__ if not isinstance(exc, ValueError) else str(exc)[:80]

    old = {r["id"]: r for r in (previous or {}).get("rows", [])}
    rows, failures = [], {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for name, (result, error) in zip(URL, pool.map(one, URL)):
            if error:
                failures[name] = error
            for row in result:
                prior = old.get(row["id"])
                if prior:
                    gap = datetime.fromisoformat(row["observed_at"]) - datetime.fromisoformat(prior["observed_at"])
                    if timedelta(0) < gap <= timedelta(hours=24):
                        row.update(rank_gain=prior["rank"]-row["rank"], prior_at=prior["observed_at"])
            rows.extend(result)
    if not rows:
        raise ValueError(f"无可用公开榜，保留原记录 {failures}")
    now = datetime.now(CN)
    report = dict(scanned_at=now.isoformat(), failures=failures, rows=rows)
    if seasons:
        report["seasonal"] = trend_seasons.compare(now.date())
    return report


def attach(card, report, book):
    """Bind a proposal to the exact observation the writer used, never to rank alone."""
    hint = card["trend"]
    row = next((r for r in report["rows"] if r["id"] == hint["id"]), None)
    if not row or hint.get("observed_at") != row["observed_at"]:
        raise ValueError("找不到对应榜单记录，请按当前快照复核")
    if any(k in hint and hint[k] != v for k, v in row.items()):
        raise ValueError("热点记录与快照冲突")
    if any(c["url"] in URL.values() for c in card["claims"]):
        raise ValueError("榜单不能作为事实出处")
    if not isinstance(card.get("subject"), str) or not card["subject"].strip():
        raise ValueError("须指定题材编号，未分类用 unknown")
    if (card.get("goal") not in pb.GOALS or not isinstance(card.get("own_stake"), str)
            or not card["own_stake"].strip()):
        raise ValueError("注明传播目标和观众切身关联")
    card["trend"] = dict(row, why_today=hint.get("why_today"))
    card["subject_reference"] = pb.advisory(card.get("subject"), card["goal"], book)
