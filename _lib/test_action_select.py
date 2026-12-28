"""A real shotlist, labelled fixtures and a small FFmpeg round trip."""

import json
import shutil
import subprocess
import sys
import unittest
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

if __package__:
    from . import action_select as edit
else:
    import action_select as edit


HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "reference/MultiShot_VideoAgent/shotlist_example.json"


def annotate(rows):
    # Manually supplied fixture marks, not computer vision or audience scores.
    for row in rows:
        row.update(reviewer="test", note="校准片人工标注示例")
        if row["shot_id"] == "S02":
            row.update(
                readability=4,
                beats={"anticipation": 21, "contact": 53, "reaction": 56, "recovery": 105},
            )
            edge = row["exit"]
            edge["frame"] = 124
        else:
            row.update(
                readability=5, beats={"anticipation": 7, "contact": 32, "reaction": 32, "recovery": 109}
            )
            edge = row["entry"]
            edge["frame"] = 1
        edge["state"] = {"红巾站位": "左", "铃的朝向": "上", "蓝袖腕势": "内扣"}


class Selection(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="选片 ")))
        self.plan = edit.read(PLAN)
        takes = []
        for i, sid in enumerate(("S02", "S02", "S03", "S03")):
            path = self.root / str(i)
            path.write_text(str(i))
            takes.append((sid, path))
        self.reviews = edit.draft(self.plan, takes, self.root)
        self.rows = self.reviews["takes"]
        self.enterContext(patch.object(edit.media, "count_frames", return_value=150))

    def choose(self):
        return edit.select(self.plan, self.reviews, self.root)

    def test_best_sequence_not_best_individual_takes(self):
        annotate(self.rows)
        a, b, _c, d = self.rows
        a["exit"]["state"]["蓝袖腕势"] = d["entry"]["state"]["蓝袖腕势"] = "外翻"
        a["readability"], d["readability"] = 5, 2
        original = deepcopy(self.plan)
        report, bound = self.choose()
        self.assertTrue(report["complete"] and report["needs_visual_review"])
        self.assertEqual([s["file"] for s in report["selected"]], ["1", "2"])
        self.assertEqual(report["conflicts"][0]["mismatch"], {"蓝袖腕势": ["外翻", "内扣"]})
        self.assertEqual(report["review_frames"], [76, 108, 111, 160, 186, 211, 288])
        self.assertEqual(self.plan, original)
        opener, parry, counter = bound["shots"]
        self.assertEqual(opener, original["shots"][0])
        self.assertEqual(parry["take_review"], b)
        self.assertEqual((parry["src_t0"], parry["src_t1"]), (5 / 24, 125 / 24))
        self.assertEqual(counter["action"]["beats"]["reaction"]["frame"], 31)
        report = edit.validate_shotlist(bound)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["timeline_guard"]["segments"][1]["rate"], 1)
        # Equal readability: prefer a take closer to the intended rhythm.
        annotate(self.rows)
        b["beats"]["anticipation"] = 23
        self.assertEqual(self.choose()[0]["selected"][0]["file"], "1")
        with (
            patch.object(edit.media, "source_strip", side_effect=OSError("disk full")),
            self.assertRaisesRegex(RuntimeError, "disk full"),
        ):
            edit.select(self.plan, self.reviews, self.root, self.root / "sheets")

    def test_draft_no_positive_defaults_and_incompatible_cuts(self):
        self.assertIsNone(self.rows[0]["beats"]["contact"])
        self.assertEqual(self.choose()[0]["missing"], ["S02", "S03"])
        self.assertIn("红巾", self.choose()[0]["missing_prompts"]["S02"])
        annotate(self.rows)
        for row in self.rows[:2]:
            row["exit"]["state"]["铃的朝向"] = "下"
        report, bound = self.choose()
        self.assertIsNone(bound)
        self.assertFalse(report["complete"])
        self.assertEqual(report["conflicts"][0]["left"], ["0", 124])
        self.assertEqual(report["conflicts"][0]["right"], ["2", 1])
        self.assertIn("重拍", report["conflicts"][0]["repair"])

    def test_unusable_takes_need_precise_repair_instructions(self):
        annotate(self.rows)
        self.rows[:] = [self.rows[0], self.rows[2]]
        for key, value, cue in [
            ("reaction", 51, "蓝袖右脚"),
            ("reaction", None, "蓝袖右脚"),
            ("contact", 40, "片头缺 8 帧"),
            ("anticipation", True, "起势"),
            ("anticipation", 4, "截取"),
            ("recovery", 125, "截取"),
            ("recovery", 150, "越界"),
        ]:
            with self.subTest(key=key, value=value):
                annotate(self.rows)
                self.rows[0]["beats"][key] = value
                report, bound = self.choose()
                self.assertIsNone(bound)
                self.assertIn(cue, report["rejected"][0]["reason"])
        for field, value, cue in [
            ("reviewer", "", "复看人"),
            ("readability", True, "可读性"),
            ("readability", 0, "弃用"),
            ("exit", {}, "F124"),
        ]:
            annotate(self.rows)
            original = self.rows[0][field]
            self.rows[0][field] = value
            self.assertIn(cue, self.choose()[0]["rejected"][0]["reason"])
            self.rows[0][field] = original

    def test_no_stale_plan_or_media(self):
        annotate(self.rows)
        self.rows[:] = [self.rows[0], self.rows[2]]
        (self.root / "0").write_text("replacement")
        self.assertIn("版本改变", self.choose()[0]["rejected"][0]["reason"])
        self.plan["shots"][1]["subject_action"] = "改招"
        with self.assertRaisesRegex(ValueError, "分镜版本"):
            self.choose()
        self.plan["shots"][1]["action"]["match_next"] = ["手", "手"]
        with self.assertRaisesRegex(ValueError, "match_next"):
            self.choose()

    def test_two_action_runs_separated_by_an_unavailable_cutaway(self):
        self.plan["shots"].insert(2, {"shot_id": "cut", "duration_s": 1})
        self.reviews = edit.draft(
            self.plan, [("S02", self.root / "0"), ("S03", self.root / "2")], self.root
        )
        a, b = self.reviews["takes"]
        self.assertNotIn("exit", a)
        self.assertNotIn("entry", b)
        a.update(
            reviewer="test",
            note="fixture",
            readability=3,
            beats={"anticipation": 21, "contact": 53, "reaction": 56, "recovery": 105},
        )
        b.update(
            reviewer="test",
            note="fixture",
            readability=4,
            beats={"anticipation": 7, "contact": 32, "reaction": 32, "recovery": 109},
        )
        _, bound = self.choose()

        def render(group, root, target, fps, aspect):
            self.assertEqual(len(group), 1)
            target.write_bytes(b"fixture")
            (take,) = group
            return take["stop_exclusive"] - take["start"]

        with patch.object(edit.media, "encode_run", side_effect=render):
            report = edit.rehearse(bound, self.root, self.root / "runs")
            self.assertEqual([r["output_start"] for r in report["runs"]], [60, 204])
            self.assertEqual([r["frames"] for r in report["runs"]], [120, 144])
            (self.root / "2").write_bytes(b"stale")
            failed = self.root / "stale"
            with self.assertRaisesRegex(ValueError, "changed"):
                edit.rehearse(bound, self.root, failed)
            self.assertFalse(failed.exists())

    def test_bound_range_and_review_must_agree_before_encoding(self):
        annotate(self.rows)
        _, selected = self.choose()
        cases = [
            ({"src_t0": 6 / 24, "src_t1": 126 / 24}, "map to source"),
            ({"src_t1": 126 / 24}, "native speed"),
            ({"src_t0": 5.1 / 24}, "align"),
            ({"src_clip": "1", "src_clip_id": self.rows[1]["sha256"]}, "digest"),
            ({"take_review": self.rows[2]}, "belong"),
            ({"take_review": None}, "belong"),
            ({"action": "legacy string"}, "structured action"),
        ]
        for change, reason in cases:
            with self.subTest(change=change), patch.object(edit.media, "encode_run") as encode:
                bound = deepcopy(selected)
                bound["shots"][1].update(change)
                self.assertFalse(edit.validate_shotlist(bound)["ok"])
                with self.assertRaisesRegex(ValueError, reason):
                    edit.rehearse(bound, self.root, self.root / "fail")
                encode.assert_not_called()
        with self.assertRaisesRegex(ValueError, "select a reviewed take"):
            edit.rehearse(self.plan, self.root, self.root / "unbound")

    def test_strict_gate_selected_json_round_trip(self):
        annotate(self.rows)
        _, bound = self.choose()
        path = self.root / "selected.json"
        cmd = [sys.executable, "-S", "-X", "utf8", HERE / "shotlist_gate.py", "--validate", path, "--strict"]
        for shift in (0, 1):
            bound["shots"][1].update(src_t0=(5 + shift) / 24, src_t1=(125 + shift) / 24)
            path.write_text(json.dumps(bound), encoding="utf-8")
            p = subprocess.run(cmd, check=False, capture_output=True, encoding="utf-8")
            self.assertEqual(p.returncode, 2 if shift else 0, p.stderr or p.stdout)
            self.assertEqual(json.loads(p.stdout)["ok"], shift == 0)

    def test_reopen_checks_all_poses_and_continuity(self):
        annotate(self.rows)
        _, selected = self.choose()
        for phase in edit.PHASES:
            bound = deepcopy(selected)
            bound["shots"][1]["take_review"]["beats"][phase] += 1
            self.assertIn(phase, str(edit.validate_shotlist(bound)["errors"]))
        for key, value, text in [
            ("readability", 0, "弃用"),
            ("reviewer", " ", "复看人"),
            ("exit", {}, "F124"),
        ]:
            bound = deepcopy(selected)
            bound["shots"][1]["take_review"][key] = value
            self.assertIn(text, str(edit.validate_shotlist(bound)["errors"]))
        selected["shots"][2]["take_review"]["entry"]["state"]["铃的朝向"] = "下"
        self.assertIn("preceding exit", str(edit.validate_shotlist(selected)["errors"]))

    def test_approved_source_windows_do_not_authorize_a_different_story_or_clock(self):
        annotate(self.rows)
        _, selected = self.choose()
        for case in ("shift", "roles", "review", "legacy"):
            with self.subTest(case=case):
                bound = deepcopy(selected)
                opener, parry, _ = bound["shots"]
                if case == "shift":
                    opener["duration_s"] += 1 / 24
                elif case == "roles":
                    action = parry["action"]
                    action["attacker"], action["defender"] = action["defender"], action["attacker"]
                elif case == "review":
                    parry["take_review"]["readability"] = 1
                else:
                    del bound["action_selection_sha256"]
                with self.assertRaisesRegex(ValueError, "重新选片"):
                    edit.rehearse(bound, self.root, self.root / "fail")
                self.assertFalse((self.root / "fail").exists())

    def test_no_rounded_gap_between_shots(self):
        a, b, _ = self.plan["shots"]
        # The two timestamps are within 100 microseconds but straddle half a frame.
        a["duration_s"] = 60.4998 / 24
        b["t0"] = 60.5002 / 24
        b["t1"] = b["t0"] + 5
        self.assertIn("rounded output", str(edit.validate_shotlist(self.plan)["errors"]))

    def test_replaced_while_inspecting_or_encoding(self):
        annotate(self.rows)
        self.rows[:] = [self.rows[0], self.rows[2]]
        _, selected = self.choose()

        def change_during_decode(path, fps, aspect):
            if path.name == "2":
                (self.root / "0").write_bytes(b"changed")
            return 150

        with (
            patch.object(edit.media, "count_frames", side_effect=change_during_decode),
            self.assertRaisesRegex(ValueError, "changed during selection"),
        ):
            self.choose()
        (self.root / "0").write_text("0")

        def change_during_encode(group, root, target, fps, aspect):
            (root / "0").write_bytes(b"changed")
            target.write_bytes(b"fixture")
            return 264

        out = self.root / "stale"
        with (
            patch.object(edit.media, "encode_run", side_effect=change_during_encode),
            self.assertRaisesRegex(ValueError, "changed during rehearsal"),
        ):
            edit.rehearse(selected, self.root, out)
        self.assertFalse(list(out.iterdir()))

    def test_missing_and_duplicate_sources(self):
        annotate(self.rows)
        self.rows[:] = self.rows[:2]
        self.assertEqual(self.choose()[0]["missing"], ["S03"])
        self.rows.append(self.rows[0])
        with self.assertRaisesRegex(ValueError, "重复文件"):
            self.choose()


@unittest.skipUnless(shutil.which(edit.media.find_ffmpeg()), "FFmpeg required")
class MediaSelection(unittest.TestCase):
    def test_cli_decodes_actual_sources_and_rejects_clock_mismatch(self):
        root = Path(self.enterContext(TemporaryDirectory(prefix="点铃 选片 ")))

        def cli(*args, status=0):
            p = subprocess.run(
                [sys.executable, "-X", "utf8", edit.__file__, PLAN, *args],
                check=False,
                cwd=root,
                capture_output=True,
                encoding="utf-8",
            )
            self.assertEqual(p.returncode, status, p.stderr or p.stdout)
            return p.stdout

        args = []
        for i, (sid, fps, frame) in enumerate([("S02", 24, 53), ("S03", 24, 32), ("S02", 30, 53)]):
            path = root / f"{sid} 校准 {i}.mp4"
            subprocess.run(
                [
                    edit.media.find_ffmpeg(),
                    "-nostdin",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=black:s=90x160:r={fps},geq=lum='16+mod(N*31,160)':cb=128:cr=128,drawbox=0:0:iw:ih:white:fill:enable='eq(n,{frame})'",
                    "-frames:v",
                    "150",
                    "-threads",
                    "1",
                    path,
                ],
                check=True,
            )
            args.extend(["--take", sid, path])
        reviews = root / "review.json"
        out = root / "bound.json"
        cli("--draft", reviews, *args)
        cli("--reviews", reviews, "--out", out, status=2)
        self.assertFalse(out.exists())
        data = edit.read(reviews)
        annotate(data["takes"])
        reviews.write_text(json.dumps(data))
        sheets = ["--sheets", root / "proof"] if find_spec("PIL") and find_spec("numpy") else []
        rehearsal = root / "rehearsal"
        report = json.loads(cli("--reviews", reviews, "--out", out, *sheets, "--rehearsal", rehearsal))
        manifest = edit.read(rehearsal / "rehearsal.json")
        self.assertEqual(manifest["non_action_shots_omitted"], 1)
        (run,) = manifest["runs"]
        self.assertEqual((run["output_start"], run["frames"]), (60, 264))
        self.assertEqual(run["local_beats"]["S03"]["contact"], 151)

        def luma(path):
            return subprocess.check_output(
                [
                    edit.media.find_ffmpeg(),
                    "-v",
                    "error",
                    "-threads",
                    "1",
                    "-i",
                    path,
                    "-vf",
                    "extractplanes=y,crop=1:1:0:0",
                    "-threads",
                    "1",
                    "-f",
                    "rawvideo",
                    "-",
                ]
            )

        a, b, _ = data["takes"]
        expected = luma(root / a["file"])[5:125] + luma(root / b["file"])[1:145]
        actual = luma(rehearsal / run["file"])
        self.assertEqual([i for i, x in enumerate(actual) if x > 230], [48, 151])
        diffs = [(abs(x - y), i, x, y) for i, (x, y) in enumerate(zip(expected, actual, strict=True))]
        self.assertLessEqual(max(diffs)[0], 4, sorted(diffs, reverse=True)[:10])
        cli("--reviews", reviews, "--rehearsal", rehearsal, status=2)
        self.assertEqual(edit.read(rehearsal / "rehearsal.json"), manifest)
        self.assertTrue(report["complete"], report)
        self.assertIn("时间戳", report["rejected"][0]["reason"])
        self.assertEqual(edit.read(out)["shots"][2]["src_clip_duration_s"], 150 / 24)
        if sheets:
            from PIL import Image

            for i, expected in enumerate(
                ([False, False, True, False, False, False], [False, False, True, True, False, False]), 1
            ):
                with Image.open(root / "proof" / f"take_{i:03d}.jpg") as sheet:
                    self.assertEqual(
                        [
                            sheet.getpixel((135 + 270 * (k % 3), 240 + 504 * (k // 3)))[0] > 235
                            for k in range(6)
                        ],
                        expected,
                    )


if __name__ == "__main__":
    unittest.main()
