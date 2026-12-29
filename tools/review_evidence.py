"""Recompute the review trade-offs from annotation files only. No network or video access."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import random
import statistics

PAIR_FIELDS = ("VQ", "MQ", "TA", "Overall")
LABELS = {"A", "B", "same"}


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _clean(rows):
    # Drop both members of any duplicate. Never pick the annotation we like.
    def key(row):
        return row["prompt"], tuple(sorted((row["path_A"], row["path_B"])))

    counts = Counter(map(key, rows))
    repeated = [i for i, row in enumerate(rows, 1) if counts[key(row)] > 1]
    invalid = [i for i, row in enumerate(rows, 1) if not row["prompt"].strip()
               or row["path_A"] == row["path_B"] or any(row[k] not in LABELS for k in PAIR_FIELDS)]
    excluded = set(repeated+invalid)
    return [r for i, r in enumerate(rows, 1) if i not in excluded], repeated, invalid


def _ratio(flags):
    return sum(flags)/len(flags) if flags else None


def _macro(grouped):
    fractions = [sum(values)/len(values) for _,values in sorted(grouped.items())]
    if not fractions:
        return {"n":0}
    # Prompts are resampled as intact groups. This is descriptive stability,
    # not a population interval for new model releases or independent viewers.
    rng = random.Random(20261229)
    n = len(fractions)
    boot = sorted(sum(rng.choices(fractions,k=n))/n for _ in range(2000))
    return dict(n=n, mean=statistics.mean(fractions), range95=[boot[49], boot[1949]])


def conflicts(rows, a, b):
    decisive, split = 0, 0
    prompts = defaultdict(list)
    full = defaultdict(list)
    missing = Counter()
    folds = defaultdict(list)
    by_model = defaultdict(list)
    for r in rows:
        if "same" in (r[a],r[b]):
            full[r["prompt"]].append(False)
            missing["both_tied" if r[a] == r[b] else "one_tied"] += 1
            continue
        disagree = r[a] != r[b]
        decisive += 1
        split += disagree
        prompts[r["prompt"]].append(disagree)
        full[r["prompt"]].append(disagree)
        fold = hashlib.sha256(r["prompt"].encode()).digest()[0] // 128
        folds[fold].append(disagree)
        for model in {r["A_model"],r["B_model"]}:
            by_model[model].append(disagree)
    sensitivity = [(split-sum(flags))/(decisive-len(flags)) for flags in by_model.values()
                   if len(flags)<decisive]
    return dict(decisive=decisive, split=split, proportion=split/decisive if decisive else None,
                tied=dict(missing), prompt_equal=_macro(prompts), all_prompt_equal=_macro(full),
                prompt_halves=[_ratio(folds[i]) for i in range(2)],
                omit_one_model=[min(sensitivity),max(sensitivity)] if sensitivity else None)


def review_pairs(rows):
    clean, repeated, invalid = _clean(rows)
    prompts = {r["prompt"] for r in clean}
    choices = defaultdict(Counter)
    for r in clean:
        if r["VQ"] == r["MQ"] or "same" in (r["VQ"],r["MQ"]):
            continue
        sides = {"same": "tie", r["VQ"]: "visual", r["MQ"]: "motion"}
        choices[sides[r["TA"]]][sides[r["Overall"]]] += 1
    media = {}
    conflicts_by_path = set()
    for row in clean:
        for side in "AB":
            if "fps_"+side in row:
                info = (float(row["fps_"+side]), int(float(row["num_frames_"+side])))
                path = row["path_"+side]
                if media.setdefault(path,info) != info:
                    conflicts_by_path.add(path)
    clocks = Counter(fps for path,(fps,n) in media.items() if path not in conflicts_by_path and n>0)
    return dict(records=len(rows), repeated=repeated, invalid=invalid, included=len(clean),
                fps_counts={str(k):v for k,v in sorted(clocks.items())},
                inconsistent_media=len(conflicts_by_path),
                prompts=len(prompts), paths=len({r[k] for r in clean for k in ("path_A","path_B")}),
                models=len({r[k] for r in clean for k in ("A_model","B_model")}),
                comparisons={a+"-"+b:conflicts(clean, a, b) for a,b in
                             [("VQ","MQ"),("VQ","TA"),("MQ","TA"),("VQ","Overall")]},
                visual_motion_split=dict(choices))


def review_scores(rows):
    dimensions = ("visual quality","temporal consistency","dynamic degree",
                  "text-to-video alignment","factual consistency")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate feedback row IDs")
    if any(type(r[k]) is not int or not 1 <= r[k] <= 4 for r in rows for k in dimensions):
        raise ValueError("expected five 1–4 scores per video")
    table = []
    for threshold in (2,3,4):
        selected = [r for r in rows if r["visual quality"] >= threshold]
        table.append(dict(visual_at_least=threshold, n=len(selected),
                          below_3={k:sum(r[k] < 3 for r in selected)
                                   for k in (dimensions[1],dimensions[3],dimensions[4])}))
    return dict(n=len(rows),prompts=len({r["text prompt"] for r in rows}),thresholds=table)


def study(pairs, scores):
    with pairs.open(encoding="utf-8-sig",newline="") as f:
        rows = list(csv.DictReader(f))
    videos = json.loads(scores.read_bytes())
    return dict(pair_sha256=_sha(pairs), score_sha256=_sha(scores),
                pairs=review_pairs(rows), scores=review_scores(videos),
                exact_prompt_overlap=len({r["prompt"] for r in rows} & {r["text prompt"] for r in videos}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path, help="VideoGen-RewardBench CSV")
    parser.add_argument("scores", type=Path, help="VideoFeedback test/data_annotated.json")
    parser.add_argument("--check", type=Path, help="Compare against the offline research page")
    args = parser.parse_args()
    result = study(args.pairs, args.scores)
    if args.check:
        content = args.check.read_text(encoding="utf-8")
        marker = '<script id="counts" type="application/json">'
        cached = json.loads(content.split(marker,1)[1].split("</script>",1)[0])
        if result != cached:
            parser.error("annotation revision or analysis differs from the page")
    print(json.dumps(result, ensure_ascii=False, indent=2))
