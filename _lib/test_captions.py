"""Offline caption checks on both lines. No video files or external parser required."""
from html import unescape
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from caption_layout import _width
from captions import export, webvtt

ROOT = Path(__file__).resolve().parents[1]
B006 = ROOT / "b-vibe/b006-on-the-way"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def seconds(stamp):
    h, m, s = stamp.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


class Captions(unittest.TestCase):
    def episodes(self):
        episodes = (
            "007-pinch-atom", "007-proto", "008-air-5s", "009-kuramoto-sync", "010-whiteboard-euler",
            "012-neopop-cards", "013-dual-machine-agent", "014-code-video-pipeline",
            "015-why-ai-videos-feel-weird", "016-why-ai-voice-sounds-robotic", "017-vox-v4",
        )
        files = [ROOT / episode / "src/timeline.json" for episode in episodes]
        files.extend([B006 / "timeline_plan.json", B006 / "timeline_plan_v2.json"])
        return files

    def test_real_speech_round_trip(self):
        for path in self.episodes():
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
            (Path(tmp) / plan.name).write_bytes(plan.read_bytes())
            subprocess.run([sys.executable, str(ROOT / "_lib/studio.py"), tmp, "captions",
                            "--timeline", plan.name, "--sounds", mapping.name, "--out", dest.name],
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


    def test_reflow_preserves_every_source_interval_and_text(self):
        for path in self.episodes():
            data = read(path)
            cues = data.get("cues") or data.get("subtitles") or data.get("dialogue")
            for layout, limit in (("portrait", 12), ("landscape", 16)):
                with self.subTest(path=path, layout=layout):
                    pages = iter(webvtt(data, layout=layout).strip().split("\n\n")[1:])
                    for cue in cues:
                        start = round(cue.get("t0", cue.get("start_s")) * 1000)
                        end = round(cue.get("t1", cue.get("end_s")) * 1000)
                        all_lines = []
                        while start < end:
                            times, *lines = next(pages).splitlines()
                            a, _, b, *settings = times.split()
                            self.assertIn("size:78%" if layout == "portrait" else "size:90%", settings)
                            self.assertEqual(round(seconds(a) * 1000), start)
                            self.assertGreater(round(seconds(b) * 1000), start)
                            start = round(seconds(b) * 1000)
                            self.assertLessEqual(len(lines), 2)
                            for line in lines:
                                text = unescape(line)
                                self.assertLessEqual(sum(map(_width, text)), limit * 2)
                                self.assertNotIn(text[0], "，。！？」】")
                                self.assertNotIn(text[-1], "「【（")
                                all_lines.append(text)
                        self.assertEqual(start, end)
                        label = f"【{cue['speaker']}】" if "speaker" in cue else ""
                        original = label + cue["text"]
                        self.assertEqual("".join("".join(all_lines).split()), "".join(original.split()))
                        for term in cue.get("keywords", []):
                            if term in original:
                                self.assertTrue(any(term in line for line in all_lines), term)
                        for unit in ("2.4公里", "28分钟"):
                            if unit in original:
                                self.assertTrue(any(unit in line for line in all_lines))
                    self.assertIsNone(next(pages, None))

    def test_repeated_speech_uses_current_interval_or_marks_estimate(self):
        text = "走" * 24
        data = dict(fps=30, total_frames=300, cues=[
            dict(t0=0, t1=5, speaker="甲", text=text),
            dict(t0=5, t1=10, speaker="乙", text=text),
        ])
        stamps = [dict(c=c, t0=t + i*step, t1=t + i*step + .07)
                  for t, step in ((.1, .1), (5.2, .18)) for i, c in enumerate(text)]
        with TemporaryDirectory() as tmp:
            file, clock, dest = (Path(tmp)/name for name in ("t.json", "字表.json", "竖屏.vtt"))
            file.write_text(json.dumps(data), encoding="utf-8")
            clock.write_text(json.dumps(stamps), encoding="utf-8")
            result = subprocess.run([sys.executable, str(ROOT / "_lib/studio.py"), tmp, "captions",
                                     "--layout", "portrait", "--stamps", clock.name,
                                     "--timeline", file.name, "--out", dest.name],
                                    check=True, capture_output=True)
            report = json.loads(result.stdout)["layout"]
            pages = dest.read_text(encoding="utf-8").strip().split("\n\n")[1:]
            self.assertEqual(report["pages"], 4)
            self.assertEqual(len(report["splits"]), 2)
            for i, record in enumerate(report["splits"]):
                self.assertEqual(record["timing"], "stamps")
                count = pages[2*i].count("走")
                cut = round(stamps[24*i + count]["t0"] * 1000)
                self.assertEqual(record["cuts_ms"], [cut])
                self.assertEqual(round(seconds(pages[2*i+1].split()[0]) * 1000), cut)
            self.assertTrue(report["fast"])
            stamps[-1]["c"] = "留"
            clock.write_text(json.dumps(stamps), encoding="utf-8")
            report = export(file, dest, replace=True, layout="portrait", stamps=clock)
            self.assertEqual([r["timing"] for r in report["splits"]], ["stamps", "estimated"])
            before = dest.read_bytes()
            clock.write_text(json.dumps(stamps[::-1]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "speech order"):
                export(file, dest, replace=True, layout="portrait", stamps=clock)
            self.assertEqual(before, dest.read_bytes())

    def test_short_line_keeps_its_pause(self):
        data = dict(durationSec=3, cues=[dict(t0=0, t1=3, text="好，走。")])
        self.assertIn("\n好，走。\n", webvtt(data, layout="portrait"))

    def test_sound_overlap_and_markup(self):
        data = dict(durationSec=4, cues=[dict(t0=0, t1=3, text="A < B &\nC > D"),
                                         dict(t0=1, t1=4, text="稍等")])
        sounds = [dict(t0=0, t1=2, text="敲门")]
        text = webvtt(data, sounds, layout="portrait")
        self.assertIn("A &lt; B &amp;\nC &gt; D", text)
        self.assertIn("［敲门］", text)
        self.assertEqual([line.split()[3] for line in text.splitlines() if " --> " in line],
                         ["line:65%", "line:8%", "line:38%"])
        with self.assertRaisesRegex(ValueError, "simultaneous"):
            webvtt(data, sounds*2, layout="portrait")

    def test_no_silent_overflow_or_empty_page(self):
        for cue in (dict(text="W"*28), dict(text="字"*13, keywords=["字"*13]),
                    dict(text="一" * 25, t1=.001), dict(text="甲", keywords=[1])):
            data = dict(durationSec=1, cues=[{"t0": 0, "t1": 1, **cue}])
            with self.subTest(cue=cue), self.assertRaises(ValueError):
                webvtt(data, layout="portrait")
        with self.assertRaisesRegex(ValueError, "shorten"):
            webvtt(dict(durationFrames=30, fps=30), [dict(t0=0, t1=1, text="雨"*24)], layout="portrait")
        with self.assertRaisesRegex(ValueError, "layout"):
            webvtt(dict(durationSec=1, cues=[dict(t0=0, t1=1, text="啊")]), stamps=[])


if __name__ == "__main__":
    unittest.main()
