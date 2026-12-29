"""Reflow timed Chinese captions. All clocks here use integer milliseconds."""
from bisect import bisect_left
from dataclasses import dataclass
from itertools import accumulate
import math
import re
import unicodedata as ud


@dataclass(frozen=True)
class Cue:
    start: int
    end: int
    text: str
    source: str
    speaker: str = ""
    keywords: tuple = ()
    sound: bool = False


# Width in full-width characters, WebVTT horizontal settings, vertical lanes.
# Use top offsets. Some players ignore the line alignment suffix ",end".
PROFILES = {
    "landscape": (16, "position:50% size:90%", (75, 8, 42)),
    "portrait": (12, "position:45% size:78%", (65, 8, 38)),
}
_OPEN = "（【《「『〈〔［“‘([{"
_CLOSE = "，。、！？：；…—）】》」』〉〕］”’.,!?:;%％)]}"
_PAUSE = "，。！？：；…,.!?:;"
_WORD = re.compile(
    r"[+−-]?\d+(?:[.,:]\d+)*(?:[ \t]*(?:公里|千米|厘米|毫米|分钟|小时|千克|毫秒|元|吨|秒|次|年|月|日|度|%|％|℃|[A-Za-z]+))?"
    r"|[A-Za-z0-9_]+(?:[./'’_-][A-Za-z0-9_]+)*"
)


def _width(char):
    if ud.category(char) in ("Mn", "Me", "Cf") or char == "\n":
        return 0
    return 2 if ud.east_asian_width(char) in ("W", "F", "A") else 1


def _boundaries(text, cue):
    # Offsets inside a term are forbidden, including when the term recurs.
    blocked = set(range(1, len(cue.speaker) + 1))
    for match in _WORD.finditer(text):
        blocked.update(range(match.start() + 1, match.end()))
    for term in cue.keywords:
        if not isinstance(term, str) or not term.strip():
            raise ValueError(f"{cue.source}: expected nonempty keyword")
        offset = text.find(term)
        while offset != -1:
            blocked.update(range(offset + 1, offset + len(term)))
            offset = text.find(term, offset + 1)
    for i in range(1, len(text)):
        a, b = text[i-1], text[i]
        if (i in blocked or a in _OPEN or b in _CLOSE or not _width(b)
                or a == "\u200d" or b.isspace() or 0x1F3FB <= ord(b) <= 0x1F3FF):
            continue
        yield i
    yield len(text)


def _pages(cue, limit, width=_width):
    """Find the least fragmented one/two-line pagination over legal breaks."""
    text = cue.speaker + cue.text
    boundaries = [0, *_boundaries(text, cue)]
    lines = {}
    for index, start in enumerate(boundaries[:-1]):
        lines[start] = []
        for j in range(index + 1, len(boundaries)):
            stop = boundaries[j]
            raw = text[start:stop]
            value = raw.rstrip()
            size = sum(map(width, value))
            if "\n" in value or size > limit * 2:
                break
            # Prefer a breath over an arbitrary mid-phrase wrap.
            if value[-1] in _PAUSE or raw.endswith("\n"):
                cost = 0
            elif raw[-1].isspace():
                cost = 1
            else:
                cost = 3
            lines[start].append((stop, value, size, cost))
            if raw.endswith("\n"):
                break

    # Minimize page count first, then discourage short tails and mid-phrase
    # page changes. A single line wins when the page fits without wrapping.
    best = {len(text): (0, 0, None, "")}
    for start in reversed(boundaries[:-1]):
        candidates = []
        single_line = {stop for stop, *_ in lines[start]}
        for stop, first, w1, penalty in lines[start]:
            if stop in best:
                count, cost, *_ = best[stop]
                shortfall = ((2 * limit - w1) / limit) ** 2 * 2
                boundary = 0 if stop == len(text) else penalty * 3
                candidates.append((count + 1, cost + shortfall + boundary, stop, first))
            for end, second, w2, last in lines.get(stop, []):
                if end in best and end not in single_line:
                    count, cost, *_ = best[end]
                    balance = ((w1 - w2) / limit) ** 2 + (w1 > w2) * .2
                    boundary = 0 if end == len(text) else last * 3
                    candidates.append((count + 1, cost + 3 + balance + penalty + boundary,
                                       end, first + "\n" + second))
        if candidates:
            best[start] = min(candidates)
    if 0 not in best:
        raise ValueError(f"{cue.source}: no legal wrap at {limit} cells. Check keywords, speaker and line breaks.")
    pages = []
    start = 0
    while start < len(text):
        _, _, start, page = best[start]
        pages.append(page)
    return pages


def _clock(stamps):
    if not isinstance(stamps, list) or not stamps:
        raise ValueError("Expected a nonempty char_stamps array")
    times, chars = [], []
    last = 0
    for row in stamps:
        if (not isinstance(row, dict) or not isinstance(row.get("c"), str) or len(row["c"]) != 1
                or not all(type(row.get(k)) in (int, float) and math.isfinite(row[k])
                           for k in ("t0", "t1")) or not 0 <= row["t0"] <= row["t1"]):
            raise ValueError("Invalid character stamp, expected c, t0, t1")
        t = round(row["t0"] * 1000)
        if t < last:
            raise ValueError("Character stamps must follow speech order")
        last = t
        if row["c"].isalnum():
            times.append(t)
            chars.append(row["c"])
    if not chars:
        raise ValueError("Expected character stamps with letters or digits")
    return times, "".join(chars)


def _cuts(cue, pages, clock):
    # A display rewrite (digits vs spoken numerals, abridged copy, etc.) is
    # not a forced alignment. Never borrow an identical phrase from another cue.
    parts = [pages[0][len(cue.speaker):], *pages[1:]]
    if clock:
        times, chars = clock
        lo, hi = bisect_left(times, cue.start), bisect_left(times, cue.end)
        spoken = ["".join(filter(str.isalnum, part)) for part in parts]
        if all(spoken) and "".join(spoken) == chars[lo:hi]:
            cuts = []
            for part in spoken[:-1]:
                lo += len(part)
                cuts.append(times[lo])
            if all(a < b for a, b in zip([cue.start, *cuts], cuts)):
                return cuts, "stamps"
    weights = [max(1, sum(map(_width, part))) for part in parts]
    total = sum(weights)
    cuts = [cue.start + round((cue.end - cue.start) * offset / total)
            for offset in accumulate(weights[:-1])]
    return cuts, "estimated"


def timed_pages(rows, profile, stamps=None, *, width=_width):
    """Keep source identity and preferred lane until all pages have their clocks."""
    if not isinstance(profile, str) or profile not in PROFILES:
        raise ValueError("Expected portrait or landscape layout")
    limit, _, lanes = PROFILES[profile]
    clock = _clock(stamps) if stamps is not None else None
    report = dict(profile=profile, cues=len(rows), splits=[], fast=[])
    busy = [0] * len(lanes)
    out = []
    for cue in rows:
        order = (1, 0, 2) if cue.sound else (0, 1, 2)
        slot = next((s for s in order if busy[s] <= cue.start), None)
        if slot is None:
            raise ValueError(f"{cue.source}: more than three simultaneous captions")
        busy[slot] = cue.end
        pages = _pages(cue, limit, width)
        cuts = []
        if len(pages) > 1:
            if cue.sound:
                raise ValueError(f"{cue.source}: shorten the sound label to fit two lines")
            cuts, timing = _cuts(cue, pages, clock)
            report["splits"].append(dict(source=cue.source, timing=timing, cuts_ms=cuts))
        for start, end, page in zip([cue.start, *cuts], [*cuts, cue.end], pages, strict=True):
            if start >= end:
                raise ValueError(f"{cue.source}: too little time for {len(pages)} pages")
            cps = sum(map(_width, page)) * 500 / (end - start)
            if cps > 9:
                report["fast"].append(dict(source=cue.source, start_ms=start, end_ms=end,
                                           cells_per_second=round(cps, 2)))
            out.append((start, end, page, cue.source, slot))
    report["pages"] = len(out)
    return sorted(out, key=lambda row: row[0]), report


def paginate(rows, profile, stamps=None):
    out, report = timed_pages(rows, profile, stamps)
    _, settings, lanes = PROFILES[profile]
    return [(a, b, text, f" line:{lanes[slot]}% {settings} align:center")
            for a, b, text, _, slot in out], report
