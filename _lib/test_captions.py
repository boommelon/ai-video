"""Offline caption checks on both lines. No video files or external parser required."""
from html import unescape
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from captions import export, webvtt

ROOT = Path(__file__).resolve().parents[1]
B006 = ROOT / "b-vibe/b006-on-the-way"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def seconds(stamp):
    h, m, s = stamp.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


class Captions(unittest.TestCase):
    def test_real_speech_round_trip(self):
        episodes = (
            "007-pinch-atom", "007-proto", "008-air-5s", "009-kuramoto-sync", "010-whiteboard-euler",
            "012-neopop-cards", "013-dual-machine-agent", "014-code-video-pipeline",
            "015-why-ai-videos-feel-weird", "016-why-ai-voice-sounds-robotic", "017-vox-v4",
        )
        files = [ROOT / episode / "src/timeline.json" for episode in episodes]
        files.extend([B006 / "timeline_plan.json", B006 / "timeline_plan_v2.json"])
        for path in files:
            timeline = read(path)
            cues = timeline.get("cues") or timeline.get("subtitles") or timeline.get("dialogue")
            self.assertTrue(cues, path)
            with self.subTest(path=path):
                text = webvtt(timeline).rstrip().split("\n\n")
                self.assertEqual(text[0], "WEBVTT")
                for block, cue in zip(text[1:], cues, strict=True):
                    times, label = block.split("\n", 1)
                    a, b = map(seconds, times.split(" --> "))
                    self.assertAlmostEqual(a, cue.get("t0", cue.get("start_s")), delta=0.000501)
                    self.assertAlmostEqual(b, cue.get("t1", cue.get("end_s")), delta=0.000501)
                    prefix = f"【{cue['speaker']}】" if cue.get("speaker") else ""
                    self.assertEqual(unescape(label), prefix + cue["text"].strip())

    def test_cli_and_retimed_sounds(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "剧情 声音.vtt"
            plan, mapping = B006 / "timeline_plan_v2.json", Path(tmp) / "sounds.json"
            mapping.write_text(json.dumps([dict(event="uturn_blinker", duration_s=1.65, text="转向灯滴答三声"),
                                           dict(event="quiet_exhale", duration_s=1.45, text="轻轻呼出一口气")]))
            subprocess.run([sys.executable, str(ROOT / "_lib/studio.py"), str(B006), "captions",
                            "--timeline", plan.name, "--sounds", str(mapping), "--out", str(dest)],
                           check=True, capture_output=True)
            text = dest.read_text(encoding="utf-8")
            self.assertEqual(text.count(" --> "), 18)
            self.assertIn("00:00:50.227 --> 00:00:51.877\n［转向灯滴答三声］", text)
            self.assertIn("【导航】", text)
            self.assertIn("00:00:57.777 --> 00:00:59.227\n［轻轻呼出一口气］", text)
            data = read(plan)
            data["events"]["uturn_blinker"] += 0.5
            self.assertIn("00:00:50.727 --> 00:00:52.377", webvtt(data, read(mapping)))
            with self.assertRaises(ValueError):
                export(plan, dest)
            with self.assertRaisesRegex(ValueError, "quiet_exhale"):
                export(B006 / "timeline_plan.json", dest, mapping, replace=True)
            self.assertEqual(dest.read_text(encoding="utf-8"), text)
            export(plan, dest, replace=True)
            self.assertEqual(dest.read_text(encoding="utf-8").count(" --> "), 16)

    def test_sounds_only_and_overlaps(self):
        data = {"durationSec": 3601}
        sounds = [dict(t0=3600, t1=3601, text="敲门"), dict(t0=3599, t1=3600.5, text="风声")]
        text = webvtt(data, sounds)
        self.assertIn("00:59:59.000 --> 01:00:00.500\n［风声］", text)
        self.assertLess(text.index("风声"), text.index("敲门"))
        data["cues"] = [dict(t0=0, t1=1, text="x < y & a --> b\n\n<c>")]
        self.assertIn("x &lt; y &amp; a --&gt; b\n&lt;c&gt;", webvtt(data))

    def test_no_bad_intervals_or_ambiguous_input(self):
        for a, b in ((0, 0), (0, .0004), (1, 0), (-.1, 1), (0, 1.1),
                     (float("nan"), 1), (0, float("inf")), (False, 1), (0, "1")):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                webvtt(dict(durationSec=1, cues=[dict(t0=a, t1=b, text="x")]))
        first = dict(t0=.2, t1=.7, text="x")
        for data in ({}, {"cues": [first, dict(first, t0=.1)]},
                     {"cues": [first], "subtitles": [first]}, {"dialogue": [first]},
                     {"cues": [dict(first, text=" ")]}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                webvtt(dict(durationSec=1, **data))


if __name__ == "__main__":
    unittest.main()
