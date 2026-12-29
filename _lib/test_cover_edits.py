"""Local cover decisions. TEST_REAL_COVER=1 also exercises FFmpeg and installed Chrome."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cover_edits
from edit_map import compile_edit
import studio


def timeline(start=4):
    return dict(fps=10, durationFrames=28, events={"cross": (start+5)/10}, shots=[
        dict(id="lead", start_frame=0, end_frame=start),
        dict(id="track", start_frame=start, end_frame=start+10),
        dict(id="end", start_frame=start+10, end_frame=28)])


def episode(vertical=False):
    return dict(id="track", width=180 if vertical else 320, height=320 if vertical else 180, fps=10,
                cover=dict(theme="dark", badge="轨道实验", headline="过线后\n亮起了绿灯", accent="#E0ECFF",
                           platforms=["xhs" if vertical else "bilibili", "douyin"],
                           **({"crop": [0, .30, 1, .70]} if vertical else {}),
                           pick=dict(shot="track", event="cross", window=[1, 3]),
                           variants={"douyin": dict(theme="neopop", headline="差一步\n会变色吗？",
                                                   accent="#D9FF72", pick=dict(window=[-3, -1]),
                                                   crop=[0, .24, 1, .76] if vertical else [.2, 0, .8, 1])}))


class Project(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve() / "轨道 校准"
        self.ep = self.root / "episode.json"
        self.timeline = self.root / "src/timeline.json"
        self.master = self.root / "out/track.mp4"
        self.state = self.root / "state.json"
        studio.write_json(self.ep, episode())
        studio.write_json(self.timeline, timeline())

    def cli(self, *args):
        cmd = [sys.executable, "-B", *(["-S"] if "--plan" in args else []),
               studio.__file__, self.root, "cover", *args]
        return json.loads(subprocess.check_output(cmd, env=dict(os.environ, PYTHONUTF8="1")))


class Choices(Project):
    def test_cli_moves_windows_without_media_or_writes(self):
        for start in (4, 14, 1):
            studio.write_json(self.timeline, timeline(start))
            plan = self.cli("--plan")
            self.assertEqual([plan["selections"][p]["frame"] for p in ("douyin", "bilibili")],
                             [start+3, start+7])
            self.assertEqual(plan["variants"]["douyin"]["pick"]["shot"], "track")
        self.assertFalse(self.master.parent.exists())
        self.assertFalse(self.state.exists())

    def test_windows_clamp_to_named_shot(self):
        edit = compile_edit(timeline())
        self.assertEqual(cover_edits.select(edit, dict(shot="track"))["frame"], 8)
        for window, expected in [([-10, -4], 4), ([2, 100], 12), ([0, 0], 9)]:
            self.assertEqual(cover_edits.select(edit, dict(event="cross", window=window))["frame"], expected)
        for pick in [dict(event="missing"), dict(shot="other"), dict(shot="lead", event="cross"),
                     *(dict(event="cross", window=w) for w in ([-7, -6], [5, 6], [2, 1], [False, 1], [1.0]))]:
            with self.subTest(pick=pick), self.assertRaises(ValueError):
                cover_edits.select(edit, pick)
        previous = cover_edits.select(edit, dict(event="cross"))
        with self.assertRaisesRegex(ValueError, "changed shots"):
            cover_edits.select(compile_edit(dict(timeline(), events={"cross": 0})), dict(event="cross"), previous)

    def test_reject_ambiguous_and_unstable_anchors(self):
        doc = timeline()
        doc["shots"][0]["action"] = dict(beats={"cross": dict(frame=2)})
        edit = compile_edit(doc)
        self.assertEqual(cover_edits.select(edit, dict(event="cross", shot="lead"))["frame"], 2)
        with self.assertRaisesRegex(ValueError, "found 2"):
            cover_edits.select(edit, dict(event="cross"))
        doc["shots"][1].pop("id")
        studio.write_json(self.timeline, doc)
        ep = episode()
        ep["cover"]["pick"] = dict(shot="segment-2")
        studio.write_json(self.ep, ep)
        with self.assertRaisesRegex(ValueError, "stable id"):
            studio.cmd_cover(self.root, plan_only=True)
        self.timeline.write_text('{"events":{"cue":0,"cue":1}}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            studio.cmd_cover(self.root, plan_only=True)

    def test_real_edit_moves_a_peak_out_of_the_old_shot(self):
        root = Path(studio.__file__).resolve().parents[1] / "b-vibe/b006-on-the-way"
        ep = episode()
        ep["fps"] = 30
        ep["cover"]["pick"] = dict(event="headlight_peak", shot="S12a_headlight_shock")
        studio.write_json(self.ep, ep)
        for name, expected in [("timeline_plan.json", 1668), ("timeline_plan_v2.json", 1596)]:
            doc = studio.read_json(root/name)
            studio.write_json(self.timeline, doc)
            self.assertEqual(studio.cmd_cover(self.root, plan_only=True)["selections"]["bilibili"]["frame"], expected)
        old = next(s for s in compile_edit(doc)["shots"] if s["start"] <= 1668 < s["end"])
        self.assertEqual(old["id"], "S12b_taillights_recede")

    def test_a_line_repeated_stamp_needs_a_shot(self):
        source = Path(studio.__file__).resolve().parents[1] / "017-vox-v4/src/timeline.json"
        studio.write_json(self.timeline, studio.read_json(source))
        ep = episode()
        ep["fps"] = 30
        pick = ep["cover"]["pick"] = dict(event="stamp")
        studio.write_json(self.ep, ep)
        with self.assertRaisesRegex(ValueError, "found 2"):
            studio.cmd_cover(self.root, plan_only=True)
        pick["shot"] = "s13_closing_stamp"
        studio.write_json(self.ep, ep)
        self.assertEqual(self.cli("--plan")["selections"]["bilibili"]["frame"], 1538)

    def test_copy_and_styles(self):
        markup = '<script>bad()</script>&"'
        html = studio._cover_html(dict(headline=markup, badge=markup, subline=markup), 1920, 1080, [])
        self.assertNotIn(markup, html)
        self.assertEqual(html.count("&lt;script&gt;bad()&lt;/script&gt;&amp;&quot;"), 3)
        self.assertEqual(cover_edits.badge_ink("#fff"), "#000")
        self.assertEqual(cover_edits.badge_ink("#001122"), "#fff")
        for patch_ in [dict(accent="</style>"), dict(theme="nior"), dict(crop=[0, 0, 2, 1]),
                       dict(assets=["1", "2"]), dict(variants={"douyin": {"caption": "typo"}})]:
            with self.subTest(patch=patch_), self.assertRaises(ValueError):
                list(cover_edits.variants(episode()["cover"] | patch_, {"bilibili": 1, "douyin": 1}))

    def test_master_and_recut_receipts(self):
        self.master.parent.mkdir()
        self.master.write_bytes(b"first")
        sheet = self.root / "check/final_sheet_track.jpg"
        sheet.parent.mkdir()
        sheet.write_bytes(b"sheet")
        studio.save_stage(self.root, "init", dict(status="done"))
        with self.assertRaisesRegex(ValueError, "stale Studio"):
            studio.cmd_cover(self.root)
        studio.save_stage(self.root, "render", dict(status="done", src_sha=studio._src_tree_sha(self.root),
                          mp4_sha=studio.sha256_file(self.master), sheet_sha=studio.sha256_file(sheet)))
        self.assertEqual(studio._cover_plan(self.root, episode())[2]["source"]["binding"], "studio")
        self.master.write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "stale Studio"):
            studio.cmd_cover(self.root)
        self.master.write_bytes(b"first")
        studio.write_json(self.timeline, timeline(14))
        with self.assertRaisesRegex(ValueError, "stale Studio"):
            studio.cmd_cover(self.root)
        recut = self.root/"cut"
        recut.mkdir()
        movie = recut/"recut.mp4"
        movie.write_bytes(b"paired")
        edit = recut/"timeline.json"
        studio.write_json(edit, timeline())
        studio.write_json(recut/"recut.json", dict(outputs={p.name: studio.sha256_file(p) for p in (movie, edit)}))
        ep = dict(episode(), output_mp4=movie.name)
        ep["cover"]["timeline"] = edit.name
        self.assertEqual(studio._cover_plan(recut, ep)[2]["source"]["binding"], "recut")
        studio.write_json(edit, timeline(14))
        with self.assertRaisesRegex(ValueError, "recut receipt"):
            studio._cover_plan(recut, ep)

    def test_output_overlap_and_untracked_drawing(self):
        self.master.parent.mkdir()
        self.master.write_bytes(b"master")
        path = self.master.parent / "cover_track_bili_16x9.jpg"
        path.write_bytes(b"drawing")
        with self.assertRaisesRegex(ValueError, "Untracked"):
            studio.cmd_cover(self.root)
        ep = episode()
        ep["cover"]["variants"]["douyin"] = dict(pick=None, assets=[path.relative_to(self.root).as_posix()])
        studio.write_json(self.ep, ep)
        with self.assertRaisesRegex(ValueError, "overlaps"):
            studio.cmd_cover(self.root, force=True)
        self.assertEqual(path.read_bytes(), b"drawing")
        self.assertFalse(self.state.exists())

    def test_asset_variant_survives_recut_and_failed_sibling(self):
        ep = episode()
        ep["cover"]["variants"] = {"douyin": dict(pick=None, assets=["panel.png"])}
        studio.write_json(self.ep, ep)
        self.master.parent.mkdir()
        self.master.write_bytes(b"first")
        panel = self.root/"panel.png"
        panel.write_bytes(b"panel")

        def render(html, w, h, dest):
            dest.write_bytes(html.encode())

        with patch.object(studio, "_require_render_host"), patch.object(studio, "_render_html_jpg", side_effect=render), \
             patch.object(cover_edits, "extract", return_value={11: panel, 21: panel}) as extract:
            studio.cmd_cover(self.root)
            self.assertEqual(studio.cmd_cover(self.root)["status"], "cached")
            extract.assert_called_once()
            studio.write_json(self.timeline, timeline(14))
            self.master.write_bytes(b"second")
            rec = studio.cmd_cover(self.root)
            self.assertEqual(rec["reused"], ["douyin"])
            self.assertEqual(rec["selections"]["bilibili"]["frame"], 21)
            files = [self.state, *map(Path, rec["files"].values())]
            before = [f.read_bytes() for f in files]
            def edit_while_rendering(*args):
                render(*args)
                self.master.write_bytes(b"changed")

            with patch.object(studio, "_render_html_jpg", side_effect=edit_while_rendering):
                with self.assertRaisesRegex(RuntimeError, "inputs changed"):
                    studio.cmd_cover(self.root, force=True)
            self.assertEqual([f.read_bytes() for f in files], before)


def calibration(movie, start, vertical):
    """One amber disc crosses a line and turns green. No outside media or audio."""
    from PIL import Image, ImageDraw
    from media_tools import find_ffmpeg

    ep = episode(vertical)
    w, h = ep["width"], ep["height"]
    frames = []
    for n in range(28):
        image = Image.new("RGB", (w, h), "#171F39")
        if start <= n < start+10:
            draw = ImageDraw.Draw(image)
            y = h//2
            draw.line((w//2, y-70, w//2, y+70), "#C6CCEE", 3)
            draw.line((0, y, w, y), "#596488", 2)
            for x in range(0, w, 10):
                draw.line((x, y+38, x, y+43), "#8B98BE")
            delta = n-start-5
            x = w//2 + delta*15
            draw.ellipse((x-19, y-19, x+19, y+19), "#FFAC2A" if delta < 0 else "#20EFCC")
        frames.append(image.tobytes())
    movie.parent.mkdir(exist_ok=True)
    subprocess.run([find_ffmpeg(), "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo",
                    "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "10", "-i", "pipe:0", "-an",
                    "-c:v", "libx264", "-threads", "1", "-g", "1", "-qp", "0", str(movie)],
                   input=b"".join(frames), check=True)


@unittest.skipUnless(os.getenv("TEST_REAL_COVER") == "1", "set TEST_REAL_COVER=1 for Chrome and FFmpeg")
class Browser(Project):
    def marks(self, path, expected):
        from PIL import Image

        with Image.open(path) as image:
            self.assertEqual(image.size, expected)
            thumb = image.resize((expected[0]//6, expected[1]//6))
        amber, green = [], []
        pixels = thumb.load()
        for y in range(thumb.height):
            for x in range(thumb.width):
                r, g, b = pixels[x, y]
                if r > 220 and 115 < g < 210 and b < 90:
                    amber.append(x)
                if r < 85 and g > 190 and b > 145:
                    green.append(x)
        print(Path(path).name, thumb.size, len(amber), len(green))
        return amber, green

    def test_matching_marks_after_a_same_length_recut(self):
        for vertical in (False, True):
            ep = episode(vertical)
            studio.write_json(self.ep, ep)
            for start in (4, 14):
                studio.write_json(self.timeline, timeline(start))
                calibration(self.master, start, vertical)
                result = self.cli()
                self.assertEqual(result["status"], "done")
                self.assertEqual(self.cli()["status"], "cached")
                for name, path in result["files"].items():
                    before = name == "douyin"
                    expected = (1080, 1920) if before else ((1080, 1440) if vertical else (1920, 1080))
                    self.assertEqual(result["selections"][name]["frame"], start + (3 if before else 7))
                    amber, green = self.marks(path, expected)
                    mark = amber if before else green
                    self.assertGreater(len(mark), 50)
                    self.assertFalse(green if before else amber)
                    # Independently project the intended disc through the crop and card.
                    expected_x = (57 if vertical else 58) if before else (103 if vertical else 240)
                    self.assertAlmostEqual(sum(mark)/len(mark), expected_x, delta=2)

        # Remove the portrait crop while keeping Douyin's explicit override.
        ep["cover"].pop("crop")
        studio.write_json(self.ep, ep)
        uncropped = self.cli()
        self.assertEqual(uncropped["reused"], ["douyin"])
        _, smaller = self.marks(uncropped["files"]["xhs"], (1080, 1440))
        self.assertLess(len(smaller), 200)
        saved = [self.state, *map(Path, uncropped["files"].values())]
        before = [p.read_bytes() for p in saved]
        ep["cover"]["headline"] = "过线后" * 100
        studio.write_json(self.ep, ep)
        with self.assertRaisesRegex(ValueError, "layout failed"):
            studio.cmd_cover(self.root)
        self.assertEqual([p.read_bytes() for p in saved], before)

    def test_wrong_display_clock_or_raster(self):
        calibration(self.master, 4, False)
        for params in [dict(fps=12), dict(frames=27), dict(size=[180, 320])]:
            source = dict(fps=10, frames=28, size=[320, 180]) | params
            with self.assertRaises(ValueError):
                cover_edits.extract(self.master, source, [7], self.root/"samples")


if __name__ == "__main__":
    unittest.main()
