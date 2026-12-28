"""Lightweight CC0 Stock B-roll fetcher & Provenance Ledger (V4).

Inspired by OpenMontage's StockSource protocol and append-only index.jsonl corpus:
- Deliberately minimal 3-method StockSource interface (`is_available`, `search`, `download`).
- Provenance-by-construction: every candidate carries `clip_id`, `source`, `source_url`,
  `creator`, `license`, and `query`.
- Append-only `index.jsonl` ledger in the pool directory (human-readable, deduplicated by `clip_id`).
- Helper `sync_attribution_to_episode()` to write used B-roll credits back into `episode.json`.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import os
import pathlib
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_POOL_DIR = pathlib.Path(__file__).resolve().parent.parent / "_stock_pool"
USER_AGENT = "AntigravityVideoStudio/4.0 (+https://local.studio)"


@dataclasses.dataclass
class StockCandidate:
    clip_id: str
    source: str
    source_id: str
    title: str
    download_url: str
    source_url: str
    creator: str
    license: str
    media_type: str = "video"
    width: int = 0
    height: int = 0
    duration_s: float = 0.0
    query: str = ""
    tags: list[str] = dataclasses.field(default_factory=list)

    def to_ledger_record(self, local_path: str) -> dict[str, Any]:
        return {
            "clip_id": self.clip_id,
            "source": self.source,
            "source_id": self.source_id,
            "title": self.title,
            "media_type": self.media_type,
            "source_url": self.source_url,
            "download_url": self.download_url,
            "creator": self.creator,
            "license": self.license,
            "width": self.width,
            "height": self.height,
            "duration_s": self.duration_s,
            "query": self.query,
            "tags": self.tags,
            "local_path": local_path,
            "downloaded_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }


def stable_clip_id(source: str, source_id_or_url: str) -> str:
    clean = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in str(source_id_or_url))
    if len(clean) <= 24 and clean:
        return f"{source}_{clean}"
    digest = hashlib.sha256(str(source_id_or_url).encode("utf-8")).hexdigest()[:16]
    return f"{source}_{digest}"


def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 20) -> Any:
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_download(url: str, out_path: pathlib.Path, headers: dict[str, str] | None = None, timeout: int = 60) -> pathlib.Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    tmp = out_path.with_suffix(out_path.suffix + ".part")
    with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as fh:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            fh.write(chunk)
    os.replace(tmp, out_path)
    return out_path


class StockSource:
    name: str = "base"

    def is_available(self) -> bool:
        return True

    def search(self, query: str, limit: int = 5, orientation: str = "landscape") -> list[StockCandidate]:
        raise NotImplementedError

    def download(self, candidate: StockCandidate, out_path: pathlib.Path) -> pathlib.Path:
        return _http_download(candidate.download_url, out_path)


class PexelsVideoSource(StockSource):
    name = "pexels"

    def is_available(self) -> bool:
        return bool(os.environ.get("PEXELS_API_KEY"))

    def search(self, query: str, limit: int = 5, orientation: str = "landscape") -> list[StockCandidate]:
        key = os.environ.get("PEXELS_API_KEY", "")
        if not key:
            return []
        params = urllib.parse.urlencode({"query": query, "per_page": limit, "orientation": orientation})
        data = _http_get_json(f"https://api.pexels.com/videos/search?{params}", headers={"Authorization": key})
        out: list[StockCandidate] = []
        for v in data.get("videos") or []:
            files = sorted(
                [f for f in (v.get("video_files") or []) if f.get("file_type") == "video/mp4" and f.get("link")],
                key=lambda f: abs(int(f.get("width") or 0) - 1920),
            )
            if not files:
                continue
            best = files[0]
            sid = str(v.get("id"))
            out.append(
                StockCandidate(
                    clip_id=stable_clip_id(self.name, sid),
                    source=self.name,
                    source_id=sid,
                    title=f"Pexels Video {sid}",
                    download_url=best["link"],
                    source_url=v.get("url") or f"https://www.pexels.com/video/{sid}/",
                    creator=(v.get("user") or {}).get("name") or "Pexels Creator",
                    license="Pexels License (Free Commercial / CC0-like)",
                    media_type="video",
                    width=int(best.get("width") or 0),
                    height=int(best.get("height") or 0),
                    duration_s=float(v.get("duration") or 0.0),
                    query=query,
                )
            )
        return out


class PixabayVideoSource(StockSource):
    name = "pixabay"

    def is_available(self) -> bool:
        return bool(os.environ.get("PIXABAY_API_KEY"))

    def search(self, query: str, limit: int = 5, orientation: str = "landscape") -> list[StockCandidate]:
        key = os.environ.get("PIXABAY_API_KEY", "")
        if not key:
            return []
        params = urllib.parse.urlencode({"key": key, "q": query, "per_page": max(3, limit), "safesearch": "true"})
        data = _http_get_json(f"https://pixabay.com/api/videos/?{params}")
        out: list[StockCandidate] = []
        for hit in (data.get("hits") or [])[:limit]:
            vids = hit.get("videos") or {}
            best = vids.get("large") or vids.get("medium") or vids.get("small")
            if not best or not best.get("url"):
                continue
            sid = str(hit.get("id"))
            out.append(
                StockCandidate(
                    clip_id=stable_clip_id(self.name, sid),
                    source=self.name,
                    source_id=sid,
                    title=str(hit.get("tags") or f"Pixabay {sid}"),
                    download_url=best["url"],
                    source_url=hit.get("pageURL") or f"https://pixabay.com/videos/id-{sid}/",
                    creator=hit.get("user") or "Pixabay Creator",
                    license="Pixabay Content License (Free Commercial)",
                    media_type="video",
                    width=int(best.get("width") or 0),
                    height=int(best.get("height") or 0),
                    duration_s=float(hit.get("duration") or 0.0),
                    query=query,
                    tags=[t.strip() for t in str(hit.get("tags") or "").split(",") if t.strip()],
                )
            )
        return out


class ArchiveOrgVideoSource(StockSource):
    """Keyless public-domain / CC0 video search via Internet Archive."""

    name = "archive_org"

    def is_available(self) -> bool:
        return True

    def search(self, query: str, limit: int = 5, orientation: str = "landscape") -> list[StockCandidate]:
        q = f"({query}) AND mediatype:(movies) AND licenseurl:(*publicdomain* OR *zero* OR *cc0*)"
        params = urllib.parse.urlencode({
            "q": q,
            "fl[]": ["identifier", "title", "creator", "licenseurl"],
            "rows": limit,
            "output": "json",
        }, doseq=True)
        data = _http_get_json(f"https://archive.org/advancedsearch.php?{params}")
        docs = ((data.get("response") or {}).get("docs")) or []
        out: list[StockCandidate] = []
        for doc in docs:
            ident = doc.get("identifier")
            if not ident:
                continue
            meta = _http_get_json(f"https://archive.org/metadata/{ident}")
            mp4s = [
                f for f in (meta.get("files") or [])
                if str(f.get("name", "")).lower().endswith(".mp4") and int(f.get("size") or 0) > 0
            ]
            if not mp4s:
                continue
            mp4s.sort(key=lambda f: int(f.get("size") or 0))
            chosen = mp4s[0]
            fname = urllib.parse.quote(chosen["name"])
            creator = doc.get("creator") or "Internet Archive"
            if isinstance(creator, list):
                creator = ", ".join(str(x) for x in creator)
            out.append(
                StockCandidate(
                    clip_id=stable_clip_id(self.name, ident),
                    source=self.name,
                    source_id=str(ident),
                    title=str(doc.get("title") or ident),
                    download_url=f"https://archive.org/download/{ident}/{fname}",
                    source_url=f"https://archive.org/details/{ident}",
                    creator=str(creator),
                    license=str(doc.get("licenseurl") or "Public Domain / CC0"),
                    media_type="video",
                    duration_s=float(chosen.get("length") or 0.0),
                    query=query,
                )
            )
        return out


class WikimediaImageSource(StockSource):
    """Keyless CC0 / Public Domain still-image fallback for documentary desk props."""

    name = "wikimedia"

    def is_available(self) -> bool:
        return True

    def search(self, query: str, limit: int = 5, orientation: str = "landscape") -> list[StockCandidate]:
        params = urllib.parse.urlencode({
            "action": "query",
            "generator": "search",
            "gsrnamespace": "6",
            "gsrsearch": f"{query} filetype:bitmap",
            "gsrlimit": limit,
            "prop": "imageinfo",
            "iiprop": "url|size|extmetadata",
            "format": "json",
        })
        data = _http_get_json(f"https://commons.wikimedia.org/w/api.php?{params}")
        pages = ((data.get("query") or {}).get("pages")) or {}
        out: list[StockCandidate] = []
        for pid, page in pages.items():
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            url = info.get("url")
            if not url:
                continue
            ext = info.get("extmetadata") or {}
            lic = ((ext.get("LicenseShortName") or {}).get("value")) or "Wikimedia Commons"
            artist = ((ext.get("Artist") or {}).get("value")) or "Wikimedia Contributor"
            out.append(
                StockCandidate(
                    clip_id=stable_clip_id(self.name, pid),
                    source=self.name,
                    source_id=str(pid),
                    title=str(page.get("title") or pid),
                    download_url=url,
                    source_url=info.get("descriptionurl") or url,
                    creator=str(artist),
                    license=str(lic),
                    media_type="image",
                    width=int(info.get("width") or 0),
                    height=int(info.get("height") or 0),
                    query=query,
                )
            )
        return out


class StockPool:
    """Local CC0 stock B-roll pool backed by an append-only `index.jsonl` provenance ledger."""

    def __init__(self, pool_dir: pathlib.Path | str = DEFAULT_POOL_DIR, sources: list[StockSource] | None = None):
        self.pool_dir = pathlib.Path(pool_dir)
        self.clips_dir = self.pool_dir / "clips"
        self.ledger_path = self.pool_dir / "index.jsonl"
        self.sources: list[StockSource] = sources if sources is not None else [
            PexelsVideoSource(),
            PixabayVideoSource(),
            ArchiveOrgVideoSource(),
            WikimediaImageSource(),
        ]

    def available_sources(self) -> list[StockSource]:
        return [s for s in self.sources if s.is_available()]

    def read_ledger(self) -> list[dict[str, Any]]:
        if not self.ledger_path.is_file():
            return []
        rows: list[dict[str, Any]] = []
        for line in self.ledger_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                rows.append(json.loads(line))
        return rows

    def find_by_clip_id(self, clip_id: str) -> dict[str, Any] | None:
        for row in reversed(self.read_ledger()):
            if row.get("clip_id") == clip_id:
                return row
        return None

    def append_ledger(self, record: dict[str, Any]) -> None:
        self.pool_dir.mkdir(parents=True, exist_ok=True)
        with self.ledger_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    def search(self, query: str, limit: int = 5, source_names: list[str] | None = None, orientation: str = "landscape") -> list[StockCandidate]:
        results: list[StockCandidate] = []
        for src in self.available_sources():
            if source_names and src.name not in source_names:
                continue
            try:
                hits = src.search(query, limit=limit, orientation=orientation)
                results.extend(hits)
            except Exception:
                continue
            if len(results) >= limit:
                break
        return results[:limit]

    def fetch(self, candidate: StockCandidate, source: StockSource | None = None) -> dict[str, Any]:
        existing = self.find_by_clip_id(candidate.clip_id)
        if existing and pathlib.Path(existing["local_path"]).is_file():
            return existing
        ext = ".mp4" if candidate.media_type == "video" else (pathlib.Path(urllib.parse.urlparse(candidate.download_url).path).suffix or ".jpg")
        out_path = self.clips_dir / f"{candidate.clip_id}{ext}"
        downloader = source or next((s for s in self.sources if s.name == candidate.source), StockSource())
        downloader.download(candidate, out_path)
        rec = candidate.to_ledger_record(str(out_path))
        self.append_ledger(rec)
        return rec

    def sync_attribution_to_episode(self, episode_json: pathlib.Path | str, clip_ids: list[str]) -> list[dict[str, Any]]:
        """Write provenance credits for selected `clip_ids` into `episode.json` -> `attribution`."""
        ep_path = pathlib.Path(episode_json)
        ep = json.loads(ep_path.read_text(encoding="utf-8"))
        credits: list[dict[str, Any]] = []
        for cid in clip_ids:
            rec = self.find_by_clip_id(cid)
            if not rec:
                raise KeyError(f"clip_id '{cid}' not found in provenance ledger {self.ledger_path}")
            credits.append({
                "clip_id": rec["clip_id"],
                "source": rec["source"],
                "source_url": rec["source_url"],
                "creator": rec["creator"],
                "license": rec["license"],
                "local_path": rec["local_path"],
            })
        ep["attribution"] = credits
        ep_path.write_text(json.dumps(ep, ensure_ascii=False, indent=2), encoding="utf-8")
        return credits


def main() -> None:
    ap = argparse.ArgumentParser(description="CC0 Stock B-roll fetcher with append-only provenance ledger")
    ap.add_argument("--pool", default=str(DEFAULT_POOL_DIR))
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("sources", help="List available stock sources")

    p_search = sub.add_parser("search", help="Search CC0 B-roll candidates")
    p_search.add_argument("query")
    p_search.add_argument("--limit", type=int, default=5)
    p_search.add_argument("--source", action="append", default=None)
    p_search.add_argument("--download", action="store_true")

    sub.add_parser("ledger", help="Print local provenance ledger summary")

    args = ap.parse_args()
    pool = StockPool(args.pool)
    if args.cmd == "sources":
        for s in pool.sources:
            print(f"{s.name:12s} available={s.is_available()}")
    elif args.cmd == "search":
        hits = pool.search(args.query, limit=args.limit, source_names=args.source)
        for h in hits:
            print(f"{h.clip_id} | {h.source} | {h.media_type} | {h.license} | {h.source_url}")
            if args.download:
                rec = pool.fetch(h)
                print(f"  -> saved {rec['local_path']}")
    elif args.cmd == "ledger":
        rows = pool.read_ledger()
        print(f"Ledger {pool.ledger_path}: {len(rows)} clips")
        for r in rows[-20:]:
            print(f"  {r['clip_id']} | {r['source']} | {r['creator']} | {r['license']}")


if __name__ == "__main__":
    main()
