"""Offline checks for the published VideoPhy-2 records and matched comparisons."""

import csv
import os
from pathlib import Path
import subprocess
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import motion_evidence as evidence
sys.path.pop(0)


class MotionEvidenceTests(unittest.TestCase):
    def test_excerpt(self):
        records = list(evidence.excerpt())
        self.assertEqual(len({s.record for _, case in records for s in case.values()}), 75)
        for action, expected in zip(evidence.EXCERPT, (
            (2, 3, 0, 1, 1), (0, 0, 0, 0, 0), (2, 2, 0, 1, 0),
            (1, 1, 0, 0, 0), (0, 0, 1, 0, 0),
        ), strict=True):
            cases = [case for label, case in records if label == action]
            self.assertEqual(len(cases), 3)
            self.assertEqual(tuple(sum(c[m].joint for c in cases) for m in evidence.MODELS),
                             expected, action)
        self.assertEqual(sorted(s.record for _, c in records for s in c.values()
                                if s.joint and s.flagged), [1967, 2758])

    def test_match_excludes_missing_and_conflicting_labels(self):
        # Synthetic inputs test grouping only.
        row = dict(model_name="a", caption="first", action="move", category=evidence.PA,
                   sa="4", pc="3", joint="0", physics_rules_unfollowed="[]")
        other = dict(row, model_name="b", sa="4", pc="4", joint="1")
        rows = [row, dict(row, caption="first "), other]
        for label in ("", "other"):
            caption = label + "x"
            rows.extend([dict(row, caption=caption), dict(other, caption=caption, action=label)])
        union, common, matched = evidence.match(rows, ["a", "b"])
        self.assertEqual((union, common, len(matched)), (4, 3, 1))
        self.assertEqual(matched[0][2]["b"], evidence.Score(3, 4, 4, False))
        for bad in ([row, row], [dict(row, joint="1")], [dict(row, sa="6")]):
            with self.assertRaises(ValueError):
                evidence.match(bad, ["a"])

    def test_reversal_requires_strict_order_and_counts_only_disagreements(self):
        models = ("cogvideo", "cosmos")
        cases = [case for _, case in evidence.excerpt()]
        halt = cases[-3:]
        self.assertEqual(list(evidence.reversals(cases, halt, models)),
                         [("cogvideo", "cosmos", 6, 1, 0, 1)])
        self.assertEqual(list(evidence.reversals(cases, cases[-6:], models)), [])

    def test_distinguish_missing_from_empty_rules(self):
        self.assertFalse(evidence.has_rule("[ ]"))
        for invalid in ("", "null", "0", "[1]", "['  ']"):
            with self.assertRaises(ValueError):
                evidence.has_rule(invalid)

    def test_cli(self):
        cmd = [sys.executable, "-B", str(TOOLS / "motion_evidence.py"), "--action"]
        out = subprocess.check_output([*cmd, "punching bag"], text=True)
        self.assertIn("2758/44* 2111/55 1664/33 1697/43 2320/45", out)
        self.assertNotIn("nunchucks", out)
        self.assertEqual(subprocess.run([*cmd, "punch"], capture_output=True).returncode, 2)

    @unittest.skipUnless(os.getenv("VIDEOPHY2_CSV"), "Optional local VideoPhy-2 table")
    def test_published_csv(self):
        with Path(os.environ["VIDEOPHY2_CSV"]).open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 3397)
        for models, sizes, counts in (
            (evidence.MODELS, (599, 573, 519, 145), (72, 66, 20, 24)),
            (("cogvideo", "cosmos"), (593, 581, 580, 157), (80, 74, 23, 24)),
        ):
            union, common, matched = evidence.match(rows, models)
            cases = [case for _, _, case in matched]
            oi = [case for label, _, case in matched if label == evidence.OI]
            self.assertEqual((union, common, len(cases), len(oi)), sizes)
            self.assertEqual(list(evidence.reversals(cases, oi, models)),
                             [("cogvideo", "cosmos", *counts)])
            if models == evidence.MODELS:
                self.assertEqual(evidence.joint_flags(matched, rows),
                                 dict(joint=576, listed=64, additional=179, both=28, either=215))
                self.assertEqual([sum(c[m].joint for c in cases) for m in models],
                                 [167, 133, 127, 93, 56])
                self.assertEqual([sum(c[m].joint for c in oi) for m in models],
                                 [52, 37, 41, 24, 19])
                self.assertEqual([sum(c[m].joint and c[m].flagged for c in cases) for m in models],
                                 [18, 13, 19, 7, 7])
                self.assertCountEqual([(a, c) for _, a, c in matched if a in evidence.EXCERPT],
                                      list(evidence.excerpt()))


if __name__ == "__main__":
    unittest.main()
