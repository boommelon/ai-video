"""Slice human VideoPhy-2 ratings by matched prompt. Never opens media or URLs."""

import argparse
import ast
import csv
from itertools import combinations
from pathlib import Path
from typing import NamedTuple


MODELS = ("wan", "cogvideo", "cosmos", "hunyuan", "videocrafter")
PA = "Sports and Physical Activities"
OI = "Object Interactions"

# videophysics/videophy2_test @ 90b81ff, CSV data record (1-based) / SA PC.
# Each line is one caption in MODELS order. * marks nonempty physics_rules_unfollowed.
EXCERPT = {
    "punching bag": (
        "2241/55 48/45 2555/33 1149/44 1587/52",
        "1554/34 1527/55 2280/41* 333/43 3396/14*",
        "2758/44* 2111/55 1664/33 1697/43 2320/45",
    ),
    "nunchucks": (
        "925/24 128/25 2860/23* 919/43 273/13",
        "2614/42 3122/11* 577/32 2998/12* 3296/13",
        "2435/12* 1379/22* 2861/24* 1280/13 1062/25",
    ),
    "breaking boards": (
        "461/24* 1967/44* 894/43 916/24 57/34",
        "60/44 722/43 2802/24 2976/23 654/23",
        "1949/55 434/45 892/35 1723/44 2759/43",
    ),
    "something colliding with something and both are being deflected": (
        "962/45 27/14 2792/23 163/43 349/34",
        "2048/53 2452/44 330/53 2206/52 2769/43*",
        "1192/52* 3185/33* 1559/23 2315/13* 2951/32*",
    ),
    "something colliding with something and both come to a halt": (
        "89/23 63/24 503/43* 3198/43 584/23*",
        "911/23 2410/34 917/33* 563/22 562/22*",
        "1462/14* 1768/14* 2324/45 2011/32* 2517/21*",
    ),
}


class Score(NamedTuple):
    record: int
    sa: int
    pc: int
    flagged: bool

    @property
    def joint(self):
        return self.sa >= 4 and self.pc >= 4


def excerpt():
    for action, lines in EXCERPT.items():
        for line in lines:
            scores = {}
            for model, cell in zip(MODELS, line.split(), strict=True):
                number, marks = cell.split("/")
                sa, pc = marks.removesuffix("*")
                scores[model] = Score(int(number), int(sa), int(pc), marks.endswith("*"))
            yield action, scores


def has_rule(text):
    """The published CSV encodes each field as a Python list of strings."""
    try:
        rules = ast.literal_eval(text.strip())
    except (AttributeError, SyntaxError, ValueError) as error:
        raise ValueError("invalid rule list") from error
    if not isinstance(rules, list) or not all(isinstance(r, str) and r.strip() for r in rules):
        raise ValueError("invalid rule entries")
    return bool(rules)


def joint_flags(matched, rows):
    """Count clips once, including the overlap with free-text annotations."""
    joint = [s for _, _, case in matched for s in case.values() if s.joint]
    extra = [has_rule(rows[s.record - 1]["human_violated_rules"]) for s in joint]
    both = sum(s.flagged and flag for s, flag in zip(joint, extra, strict=True))
    listed = sum(s.flagged for s in joint)
    return dict(joint=len(joint), listed=listed, additional=sum(extra), both=both,
                either=listed + sum(extra) - both)


def match(rows, models):
    """Keep only identical original captions with complete, agreed labels."""
    groups = {}
    for i, row in enumerate(rows, 1):
        model = row["model_name"]
        if model not in models:
            continue
        group = groups.setdefault(row["caption"], {})
        if not row["caption"].strip() or model in group:
            raise ValueError(f"Missing or duplicate caption for {model} at record {i}")
        rules = row["physics_rules_unfollowed"].strip()
        score = Score(i, int(row["sa"]), int(row["pc"]), has_rule(rules))
        if not rules or not (1 <= score.sa <= 5 and 1 <= score.pc <= 5):
            raise ValueError(f"Missing rule list or invalid score at record {i}")
        if row["joint"] != str(int(score.joint)):
            raise ValueError(f"Inconsistent rating at record {i}")
        group[model] = (row["category"], row["action"], score)

    matched = []
    common = 0
    for group in groups.values():
        if len(group) != len(models):
            continue
        common += 1
        labels = {(category, action) for category, action, _ in group.values()}
        if len(labels) == 1:
            category, action = labels.pop()
            if category in (PA, OI) and action.strip():
                matched.append((category, action, {m: group[m][2] for m in models}))
    return len(groups), common, matched


def reversals(cases, subset, models):
    def wins(sample, a, b):
        return sum(c[a].joint and not c[b].joint for c in sample)

    for a, b in combinations(models, 2):
        x, y = wins(cases, a, b), wins(cases, b, a)
        u, v = wins(subset, a, b), wins(subset, b, a)
        if (x - y) * (u - v) < 0:
            yield a, b, x, y, u, v


def report(title, cases, models, *, detail=False):
    print(f"\n{title} (n={len(cases)} per model)")
    print("model          joint    rate   SA-only PC-only neither joint+flag")
    for m in models:
        scores = [case[m] for case in cases]
        joint = sum(s.joint for s in scores)
        sa = sum(s.sa >= 4 for s in scores) - joint
        pc = sum(s.pc >= 4 for s in scores) - joint
        flagged = sum(s.flagged and s.joint for s in scores)
        print(f"{m:14} {joint:5} {joint/len(cases):7.2%} {sa:8} {pc:7} "
              f"{len(cases)-joint-sa-pc:7} {flagged:10}")
    if detail:
        for case in cases:
            print(" ".join(f"{s.record}/{s.sa}{s.pc}{'*' if s.flagged else ''}"
                           for s in (case[m] for m in models)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="Local videophy2_test.csv instead of the excerpt")
    parser.add_argument("--action", help="Exact action label, with record numbers and scores")
    parser.add_argument("--models", nargs="+", choices=MODELS, default=MODELS)
    args = parser.parse_args()
    models = args.models
    if len(set(models)) != len(models):
        parser.error("Repeated model")
    if args.csv:
        try:
            with args.csv.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream, strict=True))
                union, common, matched = match(rows, models)
                flags = joint_flags(matched, rows) if rows and "human_violated_rules" in rows[0] else None
        except (OSError, csv.Error, KeyError, ValueError, TypeError, AttributeError) as exc:
            parser.error(f"Cannot read VideoPhy-2 CSV ({exc})")
        print(f"CSV captions: union={union} common={common} matched={len(matched)}")
        if not matched:
            parser.error("No matched captions")
        if not args.action:
            all_cases = [scores for _, _, scores in matched]
            report("Matched", all_cases, models)
            if flags is not None:
                print("Joint annotations:", " ".join(f"{k}={v}" for k,v in flags.items()))
            for category in (PA, OI):
                subset = [scores for label, _, scores in matched if label == category]
                if not subset:
                    continue
                report(category, subset, models)
                for a, b, x, y, u, v in reversals(all_cases, subset, models):
                    print(f"Reversal {a}-only vs {b}-only: matched {x}-{y}, subset {u}-{v}")
            return
        records = [(action, scores) for _, action, scores in matched]
    else:
        print("VideoPhy-2 excerpt, five selected actions only")
        records = list(excerpt())
    for action in ([args.action] if args.action else EXCERPT):
        cases = [scores for label, scores in records if label == action]
        if not cases:
            parser.error("No exact match for action in this sample")
        report(action, cases, models, detail=bool(args.action))


if __name__ == "__main__":
    main()
