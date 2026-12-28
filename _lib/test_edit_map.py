"""No renderer, external libraries or media files."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from edit_map import compare, compile_edit, continuity, retention, samples

ROOT = Path(__file__).resolve().parents[1]
B006 = ROOT / "b-vibe/b006-on-the-way"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


class Edits(unittest.TestCase):
    def test_real_edits_cover_opening_and_last_frame(self):
        paths = [p for p in ROOT.glob("0*/src/timeline*.json") if not p.parents[1].name.startswith("003-")]
        paths += list(B006.glob("timeline_plan*.json")) + list(ROOT.glob("b-vibe/b00*/shotlist.json"))
        self.assertGreaterEqual(len(paths), 18)
        for path in paths:
            with self.subTest(path=path):
                edit = compile_edit(read(path))
                frames = samples(edit["frames"], edit["shots"])
                self.assertEqual(len(set(frames)), 8)
                self.assertEqual((frames[0], frames[-1]), (0, edit["frames"]-1))
                self.assertEqual(sum(s["end"]-s["start"] for s in edit["shots"]), edit["frames"])
        self.assertEqual(samples(1), [0])
        self.assertEqual(samples(3), [0, 1, 2])

    def test_shot_events_and_text_obey_different_clocks(self):
        doc = dict(fps=30, durationSec=1.75, segments=[dict(t=0), dict(t=.51)],
                   cues=[dict(t0=.43, t1=.59, text="跨镜")], events={"tap": .51})
        edit = compile_edit(doc)
        a, b = edit["shots"]
        self.assertEqual((a["end"], b["start"], b["end"]), (16, 16, 53))
        self.assertEqual(a["cues"][0]["text"], b["cues"][0]["text"])
        self.assertEqual(a["events"][0]["frame"], 15)
        self.assertFalse(b["events"])

    def test_vibe_assembly_rounds_each_shot(self):
        edit = compile_edit(dict(beats=[dict(shot_id="a", start_s=0, end_s=.24),
                                        dict(shot_id="b", start_s=.24, end_s=.48),
                                        dict(shot_id="c", start_s=.48, end_s=.72)]))
        self.assertEqual(edit["frames"], 21)
        self.assertEqual(edit["shots"][2]["start"], 14)

    def test_duration_boards_and_late_beats(self):
        edit = compile_edit(read(ROOT/"reference/MultiShot_VideoAgent/shotlist_example.json"))
        self.assertEqual(edit["shots"][1]["events"][1]["frame"], 108)
        self.assertEqual(len(compile_edit(read(ROOT/"_lib/showcase/directions/shotlist.json"))["shots"]), 8)
        doc = dict(durationSec=1, segments=[dict(t=.12)], beats=[dict(t=.99)])
        self.assertEqual(compile_edit(doc)["shots"][0]["events"][0]["frame"], 29)
        self.assertNotEqual(compile_edit(doc, fps=24)["timeline_sha256"], compile_edit(doc)["timeline_sha256"])

    def test_in_shot_retiming(self):
        doc = read(B006/"timeline_plan_v2.json")
        before = compile_edit(doc)
        doc["dialogue"][0]["start_s"] += 1
        hit, = compare(before, compile_edit(doc))
        self.assertTrue(hit["cue_timing_changed"])
        self.assertFalse(hit["text_changed"])
        doc = read(ROOT/"017-vox-v4/src/timeline.json")
        before = compile_edit(doc)
        doc["shots"][0]["stampT"] += 1
        self.assertTrue(compare(before, compile_edit(doc))[0]["local_events_changed"])

    def test_wrong_clock_duplicates_bad_ranges_and_gap(self):
        for bad in (dict(durationSec=2, durationFrames=65), dict(fps=0), dict(durationSec=-1),
                    dict(segments=[dict(t=0), dict(t=.25, id="segment-1")]),
                    dict(shots=[dict(t0=0, t1=.3), dict(t0=.5, t1=1)]),
                    dict(shots=[dict(start_frame=0, end_frame=30, duration_frames=22)]),
                    dict(events={"late": 1}), dict(events={"early": -.01})):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                compile_edit({"durationSec": 1, **bad})

    def test_b006_studio_cli_and_version_alignment(self):
        data = subprocess.check_output([sys.executable, ROOT / "_lib/studio.py", B006, "edit-map",
                                        "--timeline", "timeline_plan_v2.json", "--compare", "timeline_plan.json"])
        report = json.loads(data)
        self.assertEqual((report["fps"], report["frames"]), (30, 1789))
        turn = next(x for x in report["changes"] if x["id"] == "S11_uturn_180")
        self.assertEqual((turn["shift"], turn["duration_delta"], turn["local_events_changed"]), (-73, -2, True))
        self.assertEqual(compare(report, report), [])

    def test_shift_only_is_not_a_new_event(self):
        doc = dict(fps=24, durationSec=2, segments=[dict(t=0), dict(t=1)], events={"click": 1.25})
        later = dict(doc, durationSec=3, segments=[dict(t=0), dict(t=2)], events={"click": 2.25})
        row = compare(compile_edit(doc), compile_edit(later))[1]
        self.assertEqual((row["shift"], row["duration_delta"], row["local_events_changed"]), (24, 0, False))

    def test_continuity_after_cutaway_and_explained_change(self):
        edit = compile_edit(read(B006 / "timeline_plan_v2.json"))
        states = {"S04_chen_seatbelt_freeze": {"belt": {"in": "off", "out": "on"}},
                  "S09b_chen_farewell": {"belt": {"in": "off"}}}
        hit, = continuity(edit, states)
        self.assertTrue(hit["needs_review"])
        self.assertEqual(hit["frames"], [489, 1387])
        states["S09b_chen_farewell"]["belt"]["reason"] = "Scripted change before returning to the car"
        self.assertFalse(continuity(edit, states)[0]["needs_review"])
        with self.assertRaises(ValueError):
            continuity(edit, {"unknown": {}})

    def test_replays_gaps_straddling_cut_and_changed_edit(self):
        edit = compile_edit(read(B006 / "timeline_plan_v2.json"))
        doc = dict(timeline_sha256=edit["timeline_sha256"], buckets=[
            dict(start=80, end=100, ratio=.91), dict(start=100, end=120, ratio=1.11),
            dict(start=160, end=180, ratio=.75)])
        _, cross, after_gap = retention(edit, doc)
        self.assertAlmostEqual(cross["delta"], .2)
        self.assertEqual(len(cross["shots"]), 2)
        self.assertIsNone(after_gap["delta"])
        with self.assertRaises(ValueError):
            retention(compile_edit(read(B006 / "timeline_plan.json")), doc)
        for change in (dict(start=119), dict(ratio=-.2), dict(ratio=float("nan")), dict(end=1790)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                retention(edit, {**doc, "buckets": doc["buckets"][:2]+[{**doc["buckets"][2], **change}]})


if __name__ == "__main__":
    unittest.main()
