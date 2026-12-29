"""Resolve scene, sound and caption anchors on the assembled speech clock."""
import math
import sys

from vibe_preview import digest


def offline_stamps(marks, spans, rate, folder):
    """Translate take-local times once, after placing lead-in and pauses."""
    if not isinstance(marks, dict) or marks.keys() != spans.keys():
        raise ValueError("speech_marks must match the speech chunk IDs")
    stamps = []
    for cid, (first, last) in spans.items():
        take = marks[cid]
        if not isinstance(take, dict) or take.get("wav_sha256") != digest(folder / f"{cid}.wav"):
            raise ValueError(f"{cid}: speech_marks do not match the current WAV")
        rows = take.get("stamps")
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"{cid}: expected nonempty stamps")
        for row in rows:
            if not isinstance(row, dict) or not all(
                    type(row.get(k)) in (float, int) and math.isfinite(row[k]) for k in ("t0", "t1")):
                raise ValueError(f"{cid}: expected numeric t0 and t1")
            a, b = row["t0"], row["t1"]
            if not 0 <= a < b <= (last - first) / rate:
                raise ValueError(f"{cid}: stamp outside recording")
            end = min(last / rate, (first + b * rate) / rate)
            stamps.append((row.get("c"), (first + a * rate) / rate, end))
    return stamps


class SpeechMarks:
    """Callable like the legacy find_t. Only structured selectors require exact alignment."""

    def __init__(self, chunks, spans, rate, stamps, keep):
        self.stamps = stamps
        self.keep = keep
        self.spans = spans
        self.rate = rate
        self.chunks = chunks
        self.index = None
        self.cues = {}
        if any(not isinstance(c, str) or len(c) != 1 for c, _, _ in stamps):
            raise ValueError("Expected one character per stamp")
        self.text = "".join(c for c, _, _ in stamps)

    def _normalize(self, text):
        if not isinstance(text, str):
            raise ValueError("Expected a phrase")
        return "".join(c for c in text if self.keep(c))

    def validate(self):
        if self.index is not None:
            return
        index = {}
        cursor = 0
        for cid, text, _ in self.chunks:
            word = self._normalize(text)
            stop = cursor + len(word)
            if not word or self.text[cursor:stop] != word:
                raise ValueError(f"{cid}: stamps do not match speech text")
            first, last = self.spans[cid]
            previous = first / self.rate
            for _, a, b in self.stamps[cursor:stop]:
                if not previous - 1e-10 <= a < b <= last / self.rate + 1e-10:
                    raise ValueError(f"{cid}: overlapping, reversed or misplaced stamps")
                previous = b
            index[cid] = (cursor, stop)
            cursor = stop
        if cursor != len(self.stamps):
            raise ValueError("Extra character stamps after speech")
        self.index = index

    def _select(self, ref):
        self.validate()
        if not isinstance(ref, dict) or ref.keys() - {"chunk", "match", "occurrence"}:
            raise ValueError(f"Invalid speech selector: {ref}")
        cid = ref.get("chunk")
        if "chunk" in ref and (not isinstance(cid, str) or cid not in self.index):
            raise ValueError(f"Unknown speech chunk: {cid}")
        if "match" not in ref:
            if not cid or "occurrence" in ref:
                raise ValueError("Expected chunk or nonempty match")
            return self.index[cid]
        phrase = self._normalize(ref["match"])
        n = ref.get("occurrence", 1)
        if not phrase or type(n) is not int or n < 1:
            raise ValueError("Expected nonempty match and positive integer occurrence")
        hits = []
        # Count overlapping starts, but never join words across a breath between takes.
        for lo, hi in ([self.index[cid]] if cid else self.index.values()):
            hits.extend(i for i in range(lo, hi) if self.text.startswith(phrase, i, hi))
        if n > len(hits) or (len(hits) > 1 and "occurrence" not in ref):
            raise ValueError(f"{ref}: {len(hits)} matches, specify a valid occurrence")
        start = hits[n - 1]
        return start, start + len(phrase)

    def __call__(self, phrase, fallback):
        if isinstance(phrase, dict):
            ref = phrase.copy()
            edge = ref.pop("edge", "start")
            if ref.keys() == {"cue"}:
                self.validate()
                key = ref["cue"]
                if not isinstance(key, str) or key not in self.cues:
                    raise ValueError(f"Unknown speech cue: {key}")
                first, stop = self.cues[key]
            else:
                first, stop = self._select(ref)
            if edge not in ("start", "end"):
                raise ValueError("Speech edge must be start or end")
            return self.stamps[first][1] if edge == "start" else self.stamps[stop - 1][2]
        p = self._normalize(phrase)
        idx = self.text.find(p) if p else -1
        if idx < 0:
            print(f"WARNING: phrase not found: {phrase}", file=sys.stderr)
            return fallback
        return round(self.stamps[idx][1], 3)

    def captions(self, specs, duration, fps=None):
        cues, cursor = [], 0
        for i, spec in enumerate(specs, 1):
            if not isinstance(spec, dict):
                phrase, display, keywords = spec
                spec = dict(match=phrase, display=display, highlights=keywords)
            phrase = spec["match"]
            key = spec.get("id", f"c{i}")
            if not isinstance(key, str) or not key.strip() or key in self.cues:
                raise ValueError(f"Invalid or duplicate speech cue ID: {key}")
            if isinstance(phrase, dict):
                start, stop = self._select(phrase)
            else:
                p = self._normalize(phrase)
                start = self.text.find(p, cursor) if p else -1
                stop = start + len(p)
            if start < cursor:
                raise RuntimeError(f"Cue phrase missing or out of order at c{i}: {phrase}")
            a, b = self.stamps[start][1], self.stamps[stop - 1][2]
            # Display handles may consume silence, never a neighbouring syllable.
            left = max(self.stamps[start - 1][2], round(a - .04, 3)) if start else 0.
            right = min(self.stamps[stop][1], round(b + .14, 3)) if stop < len(self.stamps) else duration
            if cues and start == cursor and left - cues[-1]["t1"] < .65:
                # A shared sub-frame boundary prevents recutting the two lines separately.
                # Move only display time, and only inside a known speech gap.
                if fps and (isinstance(phrase, dict) or "speechT1" in cues[-1]):
                    split = min(math.ceil(left * fps - 1e-9), math.floor(a * fps + 1e-9)) / fps
                    if self.stamps[start - 1][2] <= split <= a:
                        left = split
                cues[-1]["t1"] = left
            if not 0 <= left < right <= duration or left > a or right < b:
                raise RuntimeError(f"Invalid aligned caption interval: c{i}")
            self.cues[key] = (start, stop)
            cue = dict(id=key, t0=left, t1=right, text=spec["display"], keywords=spec.get("highlights", []))
            if "id" in spec or isinstance(phrase, dict):
                cue.update(speechT0=a, speechT1=b)
            cues.append(cue)
            cursor = stop
        return cues
