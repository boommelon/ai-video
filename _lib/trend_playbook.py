"""Read-only bridge to the reviewed subject-playbook subject comparison.

Prepare once outside the project. Normal scans never execute downloaded code or
contact GitHub with account credentials. Keep the source and its data out of runs.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import json
from pathlib import Path
import subprocess
import sys
import tempfile

REVISION = "e8578cf3d3c5a6bf8a443edc26bbd7d5f1f627ff"
CACHE = Path.home() / ".cache/ai-video/trends" / f"subject-fit-{REVISION}.json"
CHECKED = {
    "core/__init__.py": "e0819fd2a34671487444f2c304185e575b8849bec185c65b8a3ad1a676d486fe",
    "core/config.py": "5845a0a94f6a0648d08e229a001c7baeee324ad7a03d7fef4a4f1e4bb33d2530",
    "core/style_pack.py": "0c5222c8e9bd1121a559dbbb3228519c0d7e8e6a18ad1bf4665ff9c5bf75eadb",
    "core/playbook.py": "6c40f4843096280009d82c2d91206f055842331a76f8d69f2ec584fc1c6dc14c",
    "playbook/benchmarks.json": "959f065a5d2ba1ee853d7c3a0a2a0aaa4391e705e8c6fdf6f6fe66350412a0b1",
    "playbook/rules/1_topic.json": "02c05e3d139efc0bd99b17694981ee0612f7fe5eab0f8123c4402719151f2ea4",
}
GOALS = {"reach": "吸引陌生观众停留", "share": "分享", "save": "收藏", "follow": "关注"}
SCOPE = "快手 KuaiRand 2022 年样本的题材比较，仅作参考，不能预测当前平台的单条表现。"

_EXPORT = """
import json, sys
from pathlib import Path
from statistics import median
sys.path.insert(0, str(Path.cwd()))
from core.playbook import subject_fit
rules = json.loads(Path("playbook/rules/1_topic.json").read_bytes())["rules"]
data = json.loads(Path("playbook/benchmarks.json").read_bytes())["subjects"]
rows = subject_fit(data["rows"])
out = {}
for r in rows:
    item = {key:r[key] for key in ("zh", "stops", "earns")}
    for key in ("share", "save", "follow"):
        mid = median(v[key] for v in rows)
        item[key] = "above" if r[key] > mid else "below" if r[key] < mid else "median"
    out[r["subject"]] = item
print(json.dumps({"subjects":out, "checks":[r["id"] for r in rules]}))
"""


def prepare(repo: Path | None, dest: Path = CACHE) -> dict:
    """Import only a fixed, reviewed set of files. No checkout, installation or repo edits."""
    with tempfile.TemporaryDirectory(prefix="ai-video-subjects-") as tmp:
        for name, expected in CHECKED.items():
            if repo is not None:
                cmd = ["git", "-C", str(repo), "show", f"{REVISION}:{name}"]
            else:
                project = os.environ.get("AI_VIDEO_PLAYBOOK_REPO")
                if not project:
                    raise ValueError("Configure AI_VIDEO_PLAYBOOK_REPO or use --repo")
                cmd = ["gh", "api", "-H", "Accept: application/vnd.github.raw+json",
                       f"repos/{project}/contents/{name}?ref={REVISION}"]
            raw = subprocess.check_output(cmd, timeout=30, stderr=subprocess.DEVNULL)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError(f"{name} 和已审版本不符，停止导入")
            path = Path(tmp) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        raw = subprocess.check_output([sys.executable, "-I", "-S", "-B", "-c", _EXPORT],
                                      cwd=tmp, timeout=10)
    data = dict(json.loads(raw), revision=REVISION)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=dest.parent, delete=False, encoding="utf-8") as tmp:
        json.dump(data, tmp, sort_keys=True)
    Path(tmp.name).replace(dest)
    return data


def catalog(path: Path = CACHE) -> dict | None:
    try:
        book = json.loads(path.read_bytes())
        if (book["revision"] != REVISION or not isinstance(book["subjects"], dict)
                or not book["subjects"] or not isinstance(book["checks"], list)):
            return None
        return book
    except (OSError, ValueError, TypeError, KeyError):
        return None


def advisory(subject: str, goal: str, book: dict | None) -> dict:
    """Subject is assigned by the editor. Never guess the genre from trending keywords."""
    if not book:
        return {"status": "unavailable"}
    row = book["subjects"].get(subject)
    if not row:
        return {"status": "unclassified"}
    return {
        "status": "reference", "revision": book["revision"], "subject": subject,
        "stops": row["stops"], "earns": row["earns"],
        "goal": goal, "vs_subject_median": row["stops" if goal == "reach" else goal],
        "scope": SCOPE,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--repo", type=Path, help="含已审提交的本地 subject-playbook 仓库")
    mode.add_argument("--fetch", action="store_true", help="用 gh 读取已审提交的六个文件")
    mode.add_argument("--list", action="store_true", help="查看已缓存的题材编号和名称")
    args = parser.parse_args()
    try:
        book = catalog() if args.list else prepare(args.repo)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.error(f"题材参考未更新，原缓存保留。请检查仓库访问权限及固定版本。{type(exc).__name__}")
    if not book:
        parser.error("未准备题材参考")
    print(REVISION, len(book["subjects"]), SCOPE)
    if args.list:
        for subject, row in book["subjects"].items():
            print(subject, row["zh"])
