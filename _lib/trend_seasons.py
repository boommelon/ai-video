"""Compare matched fortnight windows in past Douyin charts. No live rankings here."""
from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
from pathlib import Path
import re
import tempfile
from urllib.request import Request, urlopen


ARCHIVE = "https://raw.githubusercontent.com/SnailDev/douyin-hot-hub/main/archives/{}.md"
CACHE = Path.home() / ".cache/ai-video/trends/douyin-days"
WINDOW = 14


def parse_day(raw: str, day: date) -> list[str]:
    # The older archive has plain numbered lists, later years use Markdown links.
    intro, sep, body = raw.partition("## 抖音热榜")
    if not sep or day.isoformat() not in intro:
        raise ValueError("归档日或榜单不符")
    titles = []
    for line in body.splitlines():
        if line.startswith("## "):
            break
        match = re.fullmatch(r"\d+\.\s+(.+)", line.strip())
        if match:
            title = re.sub(r"^\[(.*)\]\(https?://.*\)$", r"\1", match[1]).strip()
            if 1 <= len(title) <= 160:
                titles.append(title)
    if not 20 <= len(titles) <= 100:
        raise ValueError("日榜不完整")
    return titles


def _day(day: date) -> list[str]:
    path = CACHE / f"{day}.json"
    try:
        if path.is_file():
            cached = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(cached, list) and 20 <= len(cached) <= 100 and all(isinstance(x, str) for x in cached):
                return cached
    except (OSError, ValueError):
        pass
    request = Request(ARCHIVE.format(day), headers={"User-Agent": "ai-video-trends/1.0"})
    with urlopen(request, timeout=7) as response:
        raw = response.read(256_001)
    if len(raw) > 256_000:
        raise ValueError("归档体积异常")
    rows = parse_day(raw.decode("utf-8-sig"), day)
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=CACHE, delete=False) as stream:
            json.dump(rows, stream, ensure_ascii=False)
        Path(stream.name).replace(path)
    except OSError:
        pass  # A read-only cache should not turn a valid observation into a missing day.
    return rows


def _terms(titles: list[str]) -> set[str]:
    # One vote per calendar day, independent of how many near-duplicate titles the chart contains.
    return {word[i:i+n] for title in titles for word in re.findall(r"[一-鿿]{2,}", title)
            for n in (2, 3, 4) for i in range(len(word) - n + 1)}


def compare(as_of: date, *, years: int = 5, get_day=_day) -> dict:
    """For each past anniversary compare days [-13,0] and [1,14]. Exclude missing pairs."""
    if not 1 <= years <= 5:
        raise ValueError("只查 1–5 个已结束的年度窗口")
    windows = {}
    for year in range(as_of.year - years, as_of.year):
        # Anchor 29 February to the last day of February in non-leap years.
        center = date(year, as_of.month, 1) + timedelta(days=as_of.day - 1)
        if center.month != as_of.month:
            center -= timedelta(days=1)
        windows[year] = [(center + timedelta(days=i-WINDOW), center + timedelta(days=i))
                         for i in range(1, WINDOW+1)]

    def collect(day):
        try:
            return _terms(get_day(day))
        except (ValueError, OSError):
            return None

    days = [d for pairs in windows.values() for pair in pairs for d in pair]
    with ThreadPoolExecutor(max_workers=3) as pool:
        table = dict(zip(days, pool.map(collect, days)))
    counts, coverage = {}, {}
    for year, pairs in windows.items():
        good = [(table[a], table[b]) for a, b in pairs if table[a] is not None and table[b] is not None]
        coverage[str(year)] = len(good)
        if len(good) >= 10:
            counts[str(year)] = [Counter(term for p in good for term in p[i]) for i in (0, 1)]

    candidates = []
    for term in set().union(*(b for a, b in counts.values())):
        samples = {year: [a[term], b[term]] for year, (a, b) in counts.items()}
        rises = sum(after > before for before, after in samples.values())
        before, after = map(sum, zip(*samples.values()))
        if rises >= 3 and rises * 2 > len(samples) and after - before >= 5:
            candidates.append(dict(term=term, rising_years=rises, before_days=before,
                                   after_days=after, by_year=samples))
    candidates.sort(key=lambda r: (-r["rising_years"], r["before_days"]-r["after_days"],
                                   -len(r["term"]), r["term"]))
    selected = []
    for row in candidates:
        if any(row["term"] in s["term"] or s["term"] in row["term"] for s in selected):
            continue
        selected.append(row)
        if len(selected) == 12:
            break
    return {
        "source": ARCHIVE, "as_of": as_of.isoformat(),
        "window": [str(as_of + timedelta(days=n)) for n in (1, WINDOW)],
        "matched_days_per_side": coverage, "eligible_years": list(counts),
        "missing_dates": [str(day) for day in days if table[day] is None],
        "status": "ok" if len(counts) >= 3 else "insufficient_history",
        "leads": selected,
        "scope": "历年同期前后各 14 天，按含该词的上榜天数比较。缺日成对剔除，每年最少 10 对。只供提前找题，不证明当前热度或成片表现。",
    }
