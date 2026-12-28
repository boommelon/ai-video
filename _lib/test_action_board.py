"""Offline action shotlist checks. Run from any directory, no media required."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

if __package__:
    from . import shotlist_gate as gate
else:
    import shotlist_gate as gate


HERE = Path(__file__).resolve().parent
CLI = HERE / "shotlist_gate.py"
DRY_RUN = HERE.parent / "reference/MultiShot_VideoAgent/assemble_multishot_template.py"


class ActionBoardTests(unittest.TestCase):
    def setUp(self):
        self.plan = gate.build_shotlist_template("铃铛")
        self.shot = self.plan["shots"][1]
        self.action = self.shot["action"]
        self.beats = self.action["beats"]

    def validate(self):
        before = deepcopy(self.plan)
        report = gate.validate_shotlist(self.plan)
        self.assertEqual(self.plan, before)
        return report

    def test_existing_shots_need_no_action_or_fps(self):
        del self.plan["fps"]
        self.shot["action"] = "旧分镜文字"
        del self.plan["shots"][2]["action"]
        result = self.validate()
        self.assertTrue(result["ok"], result)
        self.assertNotIn("action_board", result)

    def test_mixed_times_and_initial_offset(self):
        # Nonzero first shot, then duration_s, then fixed output endpoints.
        first, _, third = self.plan["shots"]
        first.update(t0=1, t1=3.5)
        self.shot["duration_frames"] = 120
        third.update(out_t0=8.5, out_t1=14.5)
        result = self.validate()["action_board"]
        self.assertEqual(result["review_frames"], [102, 132, 134, 188, 210, 235, 236, 312])
        self.assertEqual(result["shots"][0]["beats"][1]["local_frame"], 48)
        self.assertEqual(result["shots"][0]["beats"][1]["output_frame"], 132)

    def test_cumulative_rounding_and_shared_contact_frame(self):
        # At 24 fps, two 0.1 s cutaways end at F5, not F2 + F2.
        self.plan["shots"] = [{"duration_s": 0.1}, {"duration_s": 0.1}, self.shot]
        self.beats["reaction"]["frame"] = 48
        board = self.validate()["action_board"]
        self.assertEqual(board["review_frames"], [23, 53, 109])
        self.assertEqual(len(board["shots"][0]["beats"]), 4)
        self.plan["shots"][1]["duration_frames"] = 2
        self.assertIn("duration_frames", str(self.validate()["errors"]))

    def test_rejects_incomplete_or_ambiguous_actions(self):
        for target, field, bad, error in [
            (self.plan, "fps", None, "requires fps"),
            (self.action, "attacker", " 蓝袖 ", "distinct"),
            (self.action, "defender", " ", "defender"),
            (self.action, "camera", "", "camera"),
            (self.action, "references", ["A"], "references"),
            (self.action, "references", {"运镜": "  "}, "reference"),
            (self.action, "beats", {"impact": {}}, "beats"),
            (self.beats["recovery"], "visible", " ", "recovery.visible"),
            (self.beats["anticipation"], "frame", -1, "anticipation.frame"),
            (self.beats["contact"], "frame", True, "contact.frame"),
            (self.beats["contact"], "frame", 48.5, "contact.frame"),
            (self.beats["contact"], "frame", 18, "out of order"),
            (self.beats["reaction"], "frame", 47, "out of order"),
            (self.beats["recovery"], "frame", 120, "recovery.frame"),
        ]:
            with self.subTest(field=field, bad=bad):
                saved, target[field] = target[field], bad
                try:
                    report = self.validate()
                    self.assertFalse(report["ok"])
                    self.assertIn(error, str(report["errors"]))
                    self.assertNotIn("action_board", report)
                finally:
                    target[field] = saved

    def test_existing_timeline_checks_cannot_be_bypassed(self):
        self.shot["src_clip_duration_s"] = 1
        report = self.validate()
        self.assertIn("SLOW-MO", str(report["errors"]))
        self.assertNotIn("action_board", report)

    def test_cli_example_brief_and_dry_run(self):
        with TemporaryDirectory() as folder:

            def run(script, *args, status=0):
                result = subprocess.run(
                    [sys.executable, "-X", "utf8", script, *args],
                    cwd=folder,
                    encoding="utf-8",
                    capture_output=True,
                )
                self.assertEqual(result.returncode, status, result.stderr)
                return result

            path = Path(folder) / "点铃 预演.json"
            run(CLI, "--init", path, "--example", "--project-id", "铃铛")
            original = path.read_bytes()
            brief = json.loads(run(CLI, "--action-brief", path).stdout)
            self.assertEqual(brief["kind"], "plan")
            self.assertFalse(brief["measured"])
            self.assertEqual(brief["review_frames"], [78, 108, 110, 164, 186, 211, 212, 288])
            prompt = brief["shots"][0]["prompt"]
            for text in ["红巾", "蓝袖", "台下平视", "重心与步法", "接触", "受力", "上方"]:
                self.assertIn(text, prompt)
            dry = json.loads(run(DRY_RUN, path, "--dry-run").stdout)
            self.assertTrue(dry["timeline_guard_ok"])
            self.assertEqual(dry["frame_count"], 324)
            self.assertEqual(dry["action_board"]["shots"], brief["shots"])
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(folder).iterdir()), [path])
            self.beats["contact"]["frame"] = 120
            path.write_text(json.dumps(self.plan), encoding="utf-8-sig")
            for script, args in [(CLI, ["--action-brief", path]), (DRY_RUN, [path, "--dry-run"])]:
                failed = run(script, *args, status=2)
                self.assertIn("S02.action", failed.stderr)
                self.assertEqual(failed.stdout, "")


if __name__ == "__main__":
    unittest.main()
