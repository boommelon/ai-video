"""No media dependencies. Check every sampled frame, not just the duration."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

from cuts import Cut, Span, changes, plan, variant


class EditTest(unittest.TestCase):
    def test_legacy_sampling(self):
        for short in (False, True):

            def segment(name, start, n, rate):
                return [(name, start + round(i * rate)) for i in range(n)]

            expected = segment("raw_s1", 8, 50, 1.25)
            if short:
                expected += [("raw_s2", 32 + round(i * 1.25) if i < 32 else i + 40) for i in range(46)]
            else:
                expected += segment("raw_s2", 26, 44, 1.2)
            expected += [("raw_s3", 0)] * 3 + segment("raw_s3", 1, 66, 1.46)
            expected += segment("raw_s4", 3, 54, 1.75) if short else segment("raw_s4", 0, 49, 1)
            expected += [("black", 0)] * (3 if short else 4)
            cut = plan(short)
            self.assertEqual([(s.source, k) for s, _, k in cut.samples()], expected)
            self.assertEqual(cut.trace().assert_valid()["frame_count"], len(expected))
            self.assertEqual(cut.anchors, [96 if short else 94])
            self.assertEqual(cut.cues["resolve"], 165 if short else 163)
        self.assertEqual(plan(study=True).locate("hood_study", 48), [211])

    def test_preserve_pose(self):
        # Short S4 at 1.75x jumps from frame 3 to 5, omitting a hypothetical pose on 4.
        self.assertEqual(plan(True).locate("raw_s4", 5), [166])
        with self.assertRaisesRegex(ValueError, "raw_s4 F4 is missing"):
            plan(True).locate("raw_s4", 4)
        cut = plan(hit_source=5)
        self.assertEqual(cut.locate("raw_s3", 5), [94, 95, 96])
        self.assertEqual(cut.locate("raw_s3", 6), [97])
        self.assertEqual(cut.summary()["minimum_frames"]["raw_s3"], 102)

    def test_readable_and_rescue_keep_clock_and_contact(self):
        for short in (True, False):
            base = plan(short, hit_source=5)
            cut, _ = variant(base, readable=True)
            self.assertEqual(base.summary(), cut.summary())
            self.assertEqual(cut.locate("raw_s3", 5), base.locate("raw_s3", 5))
            self.assertEqual(len(changes(base, cut)), 48)
            for j in range(1, 7):
                self.assertEqual(cut.locate("raw_s3", 5 + j), [cut.cues["recoil"] + j - 1])
            self.assertEqual(cut.locate("raw_s3", 101), [cut.cues["resolve"] - 1])
            forced, _ = variant(base, readable=True, rescue=[("raw_s3", 12)])
            self.assertEqual(forced.locate("raw_s3", 12), [cut.cues["recoil"] + 6])
            self.assertEqual(forced.locate("raw_s3", 11), [cut.cues["recoil"] + 5])
            self.assertEqual(forced.summary(), base.summary())

    def test_rescue_reports_other_poses_displaced(self):
        cmd = [sys.executable, "-S", str(Path(__file__).with_name("short.py")), "--plan"]
        rescue = ["--rescue", "raw_s4", "4"]
        doc = json.loads(subprocess.check_output(cmd + rescue))
        self.assertEqual(doc["prefix"], "short_rescue_")
        self.assertEqual(doc["gained"], [["raw_s4", 4], ["raw_s4", 6]])
        self.assertEqual(doc["lost"], [["raw_s4", 5], ["raw_s4", 7]])
        self.assertEqual([x["frame"] for x in doc["changes"]], [166, 167])
        self.assertEqual(doc["poses"]["raw_s4 F4"], [166])
        # --keep is a strict assertion. To influence selection use --rescue for both.
        proc = subprocess.run(cmd + rescue + ["--keep", "raw_s4", "5"], check=False, capture_output=True)
        self.assertEqual(proc.returncode, 2)
        self.assertIn(b"raw_s4 F5 is missing", proc.stderr)
        doc = json.loads(subprocess.check_output(cmd + rescue + ["--rescue", "raw_s4", "5"]))
        self.assertEqual(doc["poses"]["raw_s4 F5"], [167])
        self.assertEqual(doc["poses"]["raw_s4 F4"], [166])

    def test_invalid_edits(self):
        for spans in (
            (),
            (Span("a", "x", 0, 3), Span("a", "x", 3, 3)),
            (Span("a", "x", 0, 10, freeze=True),),
        ):
            with self.assertRaises(ValueError):
                Cut(24, spans)
        for rate in (0, -1, float("nan"), 0.91):
            with self.assertRaises(ValueError):
                Span("a", "x", 0, 3, rate)

    def test_standalone_plans(self):
        for name, n in [("finish.py", 216), ("short.py", 222)]:
            cmd = [sys.executable, "-S", str(Path(__file__).with_name(name)), "--plan"]
            result = json.loads(subprocess.check_output(cmd + ["--keep", "raw_s3", "0"]))
            self.assertEqual(result["frames"], n)
            self.assertEqual(result["poses"]["raw_s3 F0"][0], result["anchors"][0])
            for extra in (
                ["--contact", "nan", "0"],
                ["--hit-source", "-1"],
                ["--keep", "raw_s3", "999"],
            ):
                self.assertNotEqual(
                    subprocess.run(cmd + extra, check=False, capture_output=True).returncode, 0
                )


if __name__ == "__main__":
    unittest.main()
