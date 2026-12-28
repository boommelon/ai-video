"""Reconcile the published notes, control frames and derived tables, offline."""

from __future__ import annotations

import csv
from copy import deepcopy
import os
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from _lib.action_direction import direct
from _lib.stage_bundle import compile_stage
from tools import motion_evidence
from tools import staging_tables as study

sys.path.pop(0)


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = study.read_snapshot()

    def test_author_records_and_windows(self):
        films = self.data["films"]
        self.assertEqual({r[2] for r in self.data["records"] if r[5] == "短片"}, {f["id"] for f in films})
        self.assertEqual(len({r[0] for r in self.data["records"]}), 9)
        self.assertEqual(sum(len(r[-1].split("|")) for r in self.data["records"]), 123)
        self.assertEqual(sum(len(f["series"]) for f in films), 569)
        for film in films:
            self.assertIsNone(film["series"][0][-1])
            for i, row in enumerate(film["series"]):
                self.assertAlmostEqual(row[0], 0.2 + 0.5 * i)
                self.assertLess(row[0], film["duration"])
        stats = {f["id"]: f["stats"] for f in films}
        for _, key, window, _, mid, _, tail, _ in study.windows(self.data):
            self.assertEqual([mid, tail], stats[key][window - 2])
        self.assertEqual(stats["7719164491635658022"][2][0], 40.555)

    def test_detection_and_human_labels(self):
        cases = [case for action, case in motion_evidence.excerpt() if action == "punching bag"]
        table = self.data["takeTable"]
        self.assertEqual(len({r[0] for r in table}), 15)
        self.assertEqual([sum(r[i] for r in table) for i in (3, 4, 5, 6, 8)], [972, 823, 705, 551, 633])
        for num, model, group, n, loose, medium, strict, two, wrist, sa, pc, digest in table:
            self.assertTrue(0 <= strict <= medium <= loose <= n)
            self.assertTrue(0 <= two <= medium and 0 <= wrist <= medium)
            ref = cases[group][model]
            self.assertEqual((num, sa, pc), (ref.record, ref.sa, ref.pc))
            self.assertRegex(digest, r"^[a-f0-9]{64}$")

    def test_snapshot_matches_rehearsal(self):
        scene = json.loads((study.STUDY.parent / "parry.json").read_bytes())
        clip = compile_stage(scene, 640, 360)
        for i, (f, old, trace) in enumerate(
            zip(clip["frames"], clip["before"], self.data["track"], strict=True)
        ):
            for pose, gap in zip((old, f), trace[:2], strict=True):
                self.assertAlmostEqual(
                    math.dist(pose["ember.RWrist"], pose["jade.LWrist"]) * 1000 - 160, gap, delta=0.00051
                )
            p = clip["witness"]["frames"][i]["bottom"]
            self.assertEqual([round(v * 1000, 2) for v in p], self.data["tips"][i])

    def test_no_ordered_participant_columns(self):
        curves = json.loads((ROOT / "_lib/gesture_curves.json").read_bytes())
        self.assertEqual(curves["progress"], self.data["curves"])
        for s in self.data["sets"]:
            for row in s["errors"].values():
                self.assertNotIn("per_person_delta_mm", row)
                stats = row["delta_summary_mm"]
                self.assertEqual(len(stats), 5)
                self.assertEqual(sorted(stats), stats)
                self.assertLessEqual(row["better_than_smooth_people"] + row["worse_than_smooth_people"], 12)

    def test_all_prompt_examples_match_the_cli(self):
        book = (study.STUDY / "打斗导演实操手册.md").read_text(encoding="utf-8")
        for name in ("exchange", "feint", "handoff"):
            plan = direct(json.loads((study.STUDY.parent / f"{name}-brief.json").read_bytes()))
            self.assertIn(plan["open"], book)
            self.assertIn(plan["guided"].replace("\n", "\n\n"), book)
            for question in plan["review"]:
                self.assertIn(question, book)

    @unittest.skipUnless(os.getenv("VIDEOPHY2_CSV"), "Optional full VideoPhy-2 ratings")
    def test_dashboard_vs_original_ratings(self):
        path = Path(os.environ["VIDEOPHY2_CSV"])
        self.assertEqual(study.verify_ratings(self.data,path)["either"],215)
        altered = deepcopy(self.data)
        altered["scores"][2][0][0] += 1
        with self.assertRaisesRegex(ValueError,"dashboard"):
            study.verify_ratings(altered,path)

    def test_gesture_aggregates_reject_copied_errors(self):
        # Synthetic arithmetic fixture. Raw subject-level records stay outside the repo.
        row = dict(mean_abs_mm=dict(linear=1), per_person_delta_mm=list(range(-5,7)))
        report = dict(primary=dict(errors=dict(reach=row),window=15,threshold=.1), sensitivity=[])
        public = dict(mean_abs_mm=dict(linear=1),better_than_smooth_people=6,
                      worse_than_smooth_people=5,delta_summary_mm=[-5,-2.25,.5,3.25,6])
        data = dict(sets=[dict(errors=dict(reach=public),window=15,threshold=.1)])
        study.verify_gestures(data,report)
        public["mean_abs_mm"]["linear"] = 2
        with self.assertRaisesRegex(ValueError,"summary mismatch"):
            study.verify_gestures(data,report)

    def test_table_exports(self):
        subprocess.run([sys.executable, "-S", study.__file__], capture_output=True, check=True)
        for name, rows in study.tables(self.data).items():
            with (study.STUDY / name).open(encoding="utf-8-sig", newline="") as f:
                self.assertEqual(len(list(csv.reader(f))), len(rows))
        with ZipFile(study.STUDY / study.BOOK) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len([k for k in z.namelist() if k.startswith("xl/worksheets/sheet")]), 9)
            self.assertFalse(
                any(
                    k.startswith(("xl/externalLinks/", "xl/media/", "xl/embeddings/")) or k.endswith(".bin")
                    for k in z.namelist()
                )
            )


if __name__ == "__main__":
    unittest.main()
