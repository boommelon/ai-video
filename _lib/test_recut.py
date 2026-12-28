"""Read-only paper edits on A-line explanations and B-line dialogue."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from tempfile import TemporaryDirectory

from edit_map import compile_edit
from recut import plan

ROOT = Path(__file__).resolve().parents[1]


class Recut(unittest.TestCase):
    def test_keep_every_shot_preserves_clock_and_spoken_lines(self):
        from captions import webvtt

        paths = sorted(ROOT.glob("0*/src/timeline*.json"))
        paths += sorted(ROOT.glob("b-vibe/b006-on-the-way/timeline_plan*.json"))
        paths += sorted(ROOT.glob("b-vibe/b00*/shotlist.json"))
        self.assertGreaterEqual(len(paths), 20)
        for path in paths:
            with self.subTest(path=path):
                doc = json.loads(path.read_bytes())
                source = plan(doc)
                cut = plan(doc, shots=[s["id"] for s in source["shots"]])["timeline"]
                self.assertEqual(cut["durationFrames"], source["frames"])
                self.assertEqual(cut["cues"], source["cues"])
                for track in ("foleyEvents", "audioDrops"):
                    self.assertEqual(cut.get(track), doc.get(track))
                if source["cues"]:
                    lines = plan(doc, cues=[row["id"] for row in source["cues"]])
                    self.assertTrue(webvtt(lines["timeline"]))

    def test_keep_authored_foley_peaks_and_layers(self):
        doc = json.loads((ROOT/"017-vox-v4/src/timeline.json").read_bytes())
        cut = plan(doc, shots=["s0_quota_desk"])["timeline"]
        self.assertEqual([m["targetPeakSec"] for m in cut["foleyEvents"]],
                         [.45, 1.55, 2.75, 3.85, 5.294])
        self.assertEqual(cut["foleyEvents"], doc["foleyEvents"][:5])
        doc = json.loads((ROOT/"017-vox-v4/src/timeline_v43.json").read_bytes())
        lead = plan(doc, shots=["s0_quota_desk"])["timeline"]["foleyEvents"]
        self.assertEqual([m["originShotId"] for m in lead if "originShotId" in m],
                         ["s1_backup_dispatch"])

    def test_audio_marks_follow_sound_not_frame_padding(self):
        doc = dict(fps=10, durationSec=2,
                   cues=[dict(id="a", text="A", t0=.04, t1=.45),
                         dict(id="b", text="B", t0=1.06, t1=1.6)],
                   foleyEvents=[dict(targetPeakSec=t, gainDb=-i, shotId="full")
                                for i,t in enumerate([.03, .04, .45, 1.06, 1.06, 1.6])],
                   audioDrops=[dict(t0=.2, t1=1.12, purpose="pause")])
        cut = plan(doc, cues=["b","a"])["timeline"]
        marks = cut["foleyEvents"]
        self.assertEqual([m["gainDb"] for m in marks], [-3, -4, -1])
        self.assertEqual([m["shotId"] for m in marks], ["full", "full", "full@0"])
        self.assertAlmostEqual(marks[0]["targetPeakSec"], .06)
        self.assertAlmostEqual(marks[2]["targetPeakSec"], .64)
        self.assertEqual(len(cut["audioDrops"]), 2)
        for row, (a,b) in zip(cut["audioDrops"], [(.06,.12),(.8,1.05)]):
            self.assertAlmostEqual(row["t0"], a)
            self.assertAlmostEqual(row["t1"], b)
        self.assertFalse(cut["events"])
        self.assertEqual([e["name"] for s in compile_edit(cut)["shots"] for e in s["events"]],
                         ["pause", "pause"])

    def test_word_timed_narration_is_shared_with_studio_and_subtitles(self):
        from captions import webvtt
        from production_spec import from_edit

        for path in (ROOT/"003-hallucination/src").glob("timeline*.json"):
            doc = json.loads(path.read_bytes())
            listing = plan(doc)
            self.assertEqual((listing["frames"], len(listing["cues"])), (3589, 25))
            board = from_edit(doc, "16:9", "test")
            self.assertEqual(len(board["shots"]), 10)
            self.assertEqual(board["shots"][0]["duration_frames"], 404)
            self.assertEqual(board["shots"][1]["visual"]["scene"], "title")
            self.assertEqual(webvtt(doc).count("-->"), 25)
            cut = plan(doc, cues=["line-1", "line-0"])
            self.assertEqual(cut["timeline"]["cues"][0]["text"], doc["segments"][1]["text"])

    def test_line_crosses_scene_and_returns_to_same_shot(self):
        doc = json.loads((ROOT / "010-whiteboard-euler/src/timeline.json").read_bytes())
        result = plan(doc, cues=["c3", "c1", "c2"])
        self.assertEqual([(x["start"], x["end"]) for x in result["spans"]], [(300,344),(0,300)])
        self.assertEqual([c["id"] for c in result["timeline"]["cues"]], ["c3", "c1", "c2"])
        edit = compile_edit(result["timeline"])
        self.assertEqual([(s["id"], s["start"]) for s in edit["shots"]],
                         [("hook_eq",0), ("rot_90",2), ("hook_eq@0",44)])
        self.assertEqual(edit["frames"], 344)

    def test_dialogue_reorders_and_preserves_pause_and_event(self):
        doc = json.loads((ROOT / "b-vibe/b006-on-the-way/timeline_plan_v2.json").read_bytes())
        cut = plan(doc, cues=["L02_lin", "L03_chen", "L01_chen"])
        a,b,c = cut["timeline"]["cues"]
        self.assertEqual((a["speaker"], c["speaker"]), ("小林", "陈哥"))
        self.assertAlmostEqual(b["t0"] - a["t1"], .14)
        self.assertEqual(len(cut["spans"]), 2)
        self.assertFalse(cut["timeline"]["events"])
        cut = plan(doc, shots=["S02a_lin_decline", "S01_entrance_chen"])
        self.assertEqual(round(cut["timeline"]["events"]["umbrella_open"] * 30), 82)

    def test_selection_rejects_ambiguous_or_incomplete_speech(self):
        doc = dict(durationSec=2, fps=24, segments=[dict(t=0,id="a"),dict(t=1,id="b")],
                   subtitles=[dict(cueId="x", t0=.5,t1=1.5,text="跨镜"),
                              dict(cueId="y", t0=1,t1=1.2,text="重叠")])
        for choice in (dict(shots=["a"]), dict(cues=["x"]), dict(cues=["y"]),
                       dict(cues=["x","x"]), dict(shots=["b","a"]), dict(cues=["bad"])):
            with self.subTest(selection=choice), self.assertRaises(ValueError):
                plan(doc, **choice)
        result = plan(doc, cues=["x","y"])
        self.assertEqual(result["timeline"]["durationFrames"], 24)
        self.assertEqual(len(result["timeline"]["cues"]), 2)

    def test_vibe_action_text_survives_export(self):
        doc = dict(fps=30, beats=[dict(shot_id="a",start_s=0,end_s=.25,action="turn"),
                                  dict(shot_id="b",start_s=.25,end_s=.5,action="stop")])
        result = plan(doc, shots=["b"])
        self.assertEqual(result["timeline"]["shots"][0]["label"], "stop")
        self.assertEqual(result["timeline"]["durationFrames"], 8)

    def test_cli_preview_and_frozen_inputs(self):
        path = ROOT/"017-vox-v4/src/timeline.json"
        root = Path(self.enterContext(TemporaryDirectory(prefix="重剪 ")))
        (root/"input.json").write_bytes(path.read_bytes())
        cmd = [sys.executable, ROOT/"_lib/studio.py", root, "recut", "--timeline", "input.json"]
        catalog = json.loads(subprocess.check_output(cmd))
        self.assertEqual(list(root.iterdir()), [root/"input.json"])
        cmd += ["--cues", "seg0_hook_1", "seg0_hook_0", "--expect", catalog["timeline_sha256"]]
        preview = json.loads(subprocess.check_output(cmd))
        self.assertEqual(len(preview["spans"]), 2)
        target = root/"out/short"
        cmd += ["--out", "out/short"]
        result = json.loads(subprocess.check_output(cmd))
        self.assertEqual(result, json.loads((target/"recut.json").read_bytes()))
        text = (target/"captions.vtt").read_text(encoding="utf-8")
        self.assertLess(text.index("活干到一半"), text.index("你有没有遇到过"))
        self.assertIn(b"already exists", subprocess.run(cmd, capture_output=True).stderr)
        # Retain the same cue IDs so the snapshot, not the lookup, catches the edit.
        doc = json.loads(path.read_bytes())
        doc["subtitles"][0]["text"] = "new"
        (root/"input.json").write_text(json.dumps(doc))
        self.assertIn(b"source timeline changed", subprocess.run(cmd, capture_output=True).stderr)


if __name__ == "__main__":
    unittest.main()
