"""Synthetic fixtures only. No generation, accounts or media."""
import json
import unittest
from copy import deepcopy
from hashlib import sha256

from take_study import make_trial, summarize


def trial(key, left="sfff", right="ssf"):
    t = make_trial({"open": "Move " + key, "guided": "Move\nPause " + key},
                   trial_id=key, creator="c" + key, scene="s" + key,
                   condition="visible handoff", criterion="receiver holds alone",
                   source="r" + key, model="dummy", version="v1", seconds=3,
                   settings="fixed")
    for path, states in (("open", left), ("guided", right)):
        t[path]["complete"] = True
        for i, code in enumerate(states):
            state, evidence = {"s": ("success", "receiver alone"),
                               "f": ("failure", "object dropped"),
                               "?": ("unclear", "hands hidden")}[code]
            t[path]["takes"].append(dict(id=f"{key}-{path}-{i}", state=state,
                                         evidence=evidence))
    return t


class StudyTests(unittest.TestCase):
    def test_template(self):
        t = make_trial({"open": "A ", "guided": "B\n"})
        self.assertEqual(t["open"]["prompt_sha256"], sha256(b"A ").hexdigest())
        self.assertEqual(t["guided"]["prompt_sha256"], sha256(b"B\n").hexdigest())
        self.assertFalse(t["open"]["complete"])
        self.assertIsNot(t["open"]["takes"], t["guided"]["takes"])
        t["id"] = "blank"
        self.assertEqual(summarize([t])["excluded"], ["blank"])

    def test_reversal(self):
        # Best-of: open 3/3 vs guided 2/3. Pooled: 6/12 vs 4/9.
        study = dict(synthetic=True, trials=[trial("A"), trial("B"), trial("C", "ssss", "fff")])
        original = deepcopy(study)
        report = json.loads(json.dumps(summarize(study), allow_nan=False))
        self.assertEqual(study, original)
        self.assertTrue(report["synthetic"] and report["review_required"])
        note, = report["notes"]
        self.assertEqual(note["candidate"], "guided")
        self.assertEqual(note["votes"], {"guided": 2, "open": 1})
        self.assertEqual(note["opposing_trials"], ["C"])
        self.assertIn("A-guided-2", note["failures"]["guided"])
        self.assertEqual(report["trials"][0]["open"]["counts"]["failure"], 3)

    def test_shared_origins_and_conflict(self):
        a, b, c, d = trial("A"), trial("B"), trial("C"), trial("D", "s", "f")
        b["creator"] = a["creator"]
        for path in ("open", "guided"):
            c[path]["source"] = b[path]["source"]
        note, = summarize([a, b, c])["notes"]
        self.assertEqual(note["votes"], {"guided": 1})
        self.assertIsNone(note["candidate"])
        d["scene"] = c["scene"]
        note, = summarize([a, b, c, d])["notes"]
        self.assertEqual(note["votes"], {"mixed": 1})
        self.assertIsNone(note["candidate"])

    def test_excluded_middle_trial_cannot_create_independence(self):
        a,b,c = trial("A"), trial("B"), trial("C")
        b["creator"] = a["creator"]
        for path in ("open","guided"):
            c[path]["source"] = b[path]["source"]
        b["open"]["complete"] = False
        result = summarize([a,b,c])
        self.assertEqual(result["excluded"], ["B"])
        note, = result["notes"]
        self.assertEqual(note["pairs"], 2)
        self.assertEqual(note["votes"], {"guided":1})
        self.assertIsNone(note["candidate"])

    def test_mismatched_pair_still_links_known_origins(self):
        a, b, c = trial("A"), trial("B"), trial("C")
        b["creator"] = a["creator"]
        b["guided"]["source"] = c["open"]["source"]
        b["guided"]["settings"] = "changed"
        result = summarize([a,b,c])
        self.assertEqual(result["excluded"], ["B"])
        note, = result["notes"]
        self.assertEqual(note["groups"], [dict(trials=["A","C"], vote="guided")])
        self.assertIsNone(note["candidate"])

    def test_unknown_origins_are_not_shared_ids(self):
        a, b, c, d = [trial(k) for k in "ABCD"]
        b["scene"], d["scene"] = a["scene"], c["scene"]
        b["creator"], d["creator"] = None, None
        note, = summarize([a,b,c,d])["notes"]
        self.assertEqual(note["votes"], {"guided":2})

    def test_pending_blocks_candidate(self):
        t = trial("C", "?", "s")
        t["guided"]["takes"].append({"id": "waiting"})
        report = summarize([trial("A"), trial("B"), t])
        row = report["trials"][-1]
        self.assertEqual(row["outcome"], "pending")
        self.assertEqual(row["open"]["counts"]["unclear"], 1)
        self.assertEqual(row["guided"]["counts"]["unreviewed"], 1)
        self.assertIsNone(report["notes"][0]["candidate"])

    def test_exclusions_and_scope(self):
        for field, value in dict(source="other", model="alt", version="v2",
                                 seconds=4, settings="other", complete=False,
                                 prompt_sha256="").items():
            with self.subTest(field=field):
                t = trial("A")
                t["guided"][field] = value
                report = summarize([t])
                self.assertEqual(report["excluded"], ["A"])
                self.assertEqual(report["notes"], [])
                self.assertEqual(report["trials"][0]["guided"]["n"], 3)
        b = trial("B")
        for path in ("open", "guided"):
            b[path]["version"] = "v2"
        notes = summarize([trial("A"), b])["notes"]
        self.assertEqual([n["candidate"] for n in notes], [None, None])

    def test_cost_and_invalid_records(self):
        t = trial("A", "sf", "fs")
        first = t["open"]["takes"][0]
        first.update(cost=dict(unit="test", amount=2, receipt="synthetic"), likes=999)
        row, = summarize([t])["trials"]
        self.assertEqual(row["outcome"], "tie")
        self.assertEqual(row["open"]["recorded_cost"], {"test": 2})
        self.assertEqual(row["open"]["unknown_cost"], 1)
        for change in [dict(cost={"amount": 1}), dict(state="popular"),
                       dict(evidence=""), dict(id=first["id"])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                copy = deepcopy(t)
                copy["open"]["takes"][-1].update(change)
                summarize([copy])


if __name__ == "__main__":
    unittest.main()
