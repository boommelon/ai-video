"""Offline paired review of repeated generations. No model or media access."""

from collections import Counter, defaultdict
from hashlib import sha256
from math import isfinite

PATHS = ("open", "guided")
STATES = ("unreviewed", "unclear", "failure", "success")
SCOPE = ("model", "version", "seconds", "settings")
CONTROLS = ("source", *SCOPE)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def make_trial(direction, *, trial_id="", creator="", scene="", condition="",
               criterion="", source="", model="", version="", seconds=None, settings=""):
    """Plan one paired batch. Copy the empty template before adding attempts."""
    trial = dict(id=trial_id, creator=creator, scene=scene, condition=condition,
                 criterion=criterion)
    for path in PATHS:
        prompt = direction.get(path)
        if not _text(prompt):
            raise ValueError(f"missing {path} prompt")
        trial[path] = dict(prompt_sha256=sha256(prompt.encode("utf-8")).hexdigest(),
                           source=source, model=model, version=version, seconds=seconds,
                           settings=settings, complete=False, takes=[])
    return trial


def _number(value):
    return type(value) is int or (type(value) is float and isfinite(value))


def _check_pair(trial):
    issues = []
    for name in ("creator", "scene", "condition", "criterion"):
        if not _text(trial.get(name)):
            issues.append(f"missing:{name}")
    left, right = (trial[path] for path in PATHS)
    for key in CONTROLS:
        a, b = left.get(key), right.get(key)
        if key == "seconds":
            valid = all(_number(x) and x > 0 for x in (a, b))
        else:
            valid = _text(a) and _text(b)
        if not valid:
            issues.append(f"missing:{key}")
        elif a != b:
            issues.append(f"mismatch:{key}")
    for path in PATHS:
        arm = trial[path]
        digest = arm.get("prompt_sha256")
        if not _text(digest) or len(digest) != 64 or set(digest) - set("0123456789abcdef"):
            issues.append(f"missing:{path}.prompt_sha256")
        if arm.get("complete") is not True or not arm["takes"]:
            issues.append(f"incomplete:{path}")
    if left.get("prompt_sha256") == right.get("prompt_sha256"):
        issues.append("same_prompt")
    return issues


def _count(arm, seen):
    counts = dict.fromkeys(STATES, 0)
    successes, failures, pending = [], [], []
    costs = Counter()
    unknown = 0
    for take in arm["takes"]:
        if not isinstance(take, dict):
            raise ValueError("expected take object")
        key = take.get("id")
        if not _text(key) or key in seen:
            raise ValueError(f"missing or duplicate take id: {key}")
        seen.add(key)
        state = take.get("state", "unreviewed")
        if state not in STATES:
            raise ValueError(f"{key}: invalid state")
        evidence = take.get("evidence")
        if state != "unreviewed" and not _text(evidence):
            raise ValueError(f"{key}: missing evidence")
        counts[state] += 1
        if state == "success":
            successes.append(dict(id=key, evidence=evidence))
        elif state == "failure":
            failures.append(dict(id=key, evidence=evidence))
        else:
            pending.append(dict(id=key, state=state, evidence=evidence))
        cost = take.get("cost")
        if cost is None:
            unknown += 1
        else:
            if (not isinstance(cost, dict) or not _text(cost.get("unit"))
                    or not _text(cost.get("receipt")) or not _number(cost.get("amount"))
                    or cost["amount"] < 0):
                raise ValueError(f"{key}: expected recorded cost, unit and receipt")
            costs[cost["unit"]] += cost["amount"]
    return dict(n=len(arm["takes"]), counts=counts, successes=successes,
                failures=failures, pending=pending,
                recorded_cost=dict(costs), unknown_cost=unknown,
                prompt_sha256=arm.get("prompt_sha256"))


def _components(rows):
    """Collapse shared origins transitively, even across different scene ids."""
    parent, first = {}, {}

    def root(key):
        while key != parent[key]:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    for row in rows:
        key = row["id"]
        parent[key] = key
        origins = [(field, row[field]) for field in ("creator", "scene")]
        origins.extend(("source", row[path]["controls"]["source"]) for path in PATHS)
        for field, value in origins:
            if _text(value):
                other = first.setdefault((field, value.strip()), key)
                parent[root(other)] = root(key)
    groups = defaultdict(list)
    for row in rows:
        groups[root(row["id"])].append(row)
    return list(groups.values())


def _compare(row):
    a, b = (row[path] for path in PATHS)
    if a["pending"] or b["pending"]:
        return "pending"
    delta = a["counts"]["success"] * b["n"] - b["counts"]["success"] * a["n"]
    return "open" if delta > 0 else "guided" if delta < 0 else "tie"


def _note(scope, rows, components):
    groups = []
    ids = {row["id"] for row in rows}
    for group in components:
        # Exclusions cannot vote, but removing their provenance can spuriously
        # turn repeated work by the same team into independent support.
        group = [row for row in group if row["id"] in ids]
        if not group:
            continue
        outcomes = {row["outcome"] for row in group}
        vote = group[0]["outcome"] if len(outcomes) == 1 else "mixed"
        if "pending" in outcomes:
            vote = "pending"
        groups.append(dict(trials=[row["id"] for row in group], vote=vote))
    votes = Counter(group["vote"] for group in groups)
    candidate = next((p for p in PATHS if votes[p] >= 2 and votes[p] * 2 > len(groups)), None)
    if votes["pending"]:
        candidate = None
        step = "Review outstanding takes and recheck obscured events."
    elif not candidate:
        step = "Inspect disagreements and seek unrelated matched examples."
    else:
        step = "Inspect counterexamples and verify the condition on fresh material."
    return dict(scope=scope, pairs=len(rows), groups=groups, votes=dict(votes),
                candidate=candidate, next_step=step,
                opposing_trials=[r["id"] for r in rows
                                 if candidate and r["outcome"] in PATHS
                                 and r["outcome"] != candidate],
                failures={p: [f["id"] for r in rows for f in r[p]["failures"]] for p in PATHS})


def summarize(study):
    """Audit all attempts. Only compare complete matched arms within one scope."""
    trials = study.get("trials") if isinstance(study, dict) else study
    synthetic = study.get("synthetic", False) if isinstance(study, dict) else False
    if not isinstance(trials, list) or type(synthetic) is not bool:
        raise ValueError("expected trials list and optional synthetic flag")
    rows, excluded = [], []
    seen_trials, seen_takes = set(), set()
    scopes = defaultdict(list)
    fields = ("condition", "criterion", *SCOPE)
    for trial in trials:
        if not isinstance(trial, dict):
            raise ValueError("expected trial object")
        key = trial.get("id")
        if not _text(key) or key in seen_trials:
            raise ValueError(f"missing or duplicate trial id: {key}")
        seen_trials.add(key)
        for path in PATHS:
            arm = trial.get(path)
            if not isinstance(arm, dict) or not isinstance(arm.get("takes"), list):
                raise ValueError(f"{key}: expected {path} arm with takes list")
        row = {k: trial.get(k) for k in ("id", "creator", "scene", "condition", "criterion")}
        for path in PATHS:
            row[path] = _count(trial[path], seen_takes)
            row[path]["controls"] = {k: trial[path].get(k) for k in CONTROLS}
        rows.append(row)
        row["issues"] = _check_pair(trial)
        if row["issues"]:
            excluded.append(key)
            row["outcome"] = "excluded"
            continue
        row.update(row["open"]["controls"])
        row["outcome"] = _compare(row)
        scopes[tuple(row[k] for k in fields)].append(row)
    # Link provenance before exclusions and scope splitting. No take from a
    # different setting contributes an outcome to the current comparison.
    components = _components(rows)
    notes = [_note(dict(zip(fields, scope)), group, components)
             for scope, group in scopes.items()]
    return dict(synthetic=synthetic, review_required=True, trials=rows, excluded=excluded,
                notes=notes, next_step="Check exclusions and verify the complete take log.")
