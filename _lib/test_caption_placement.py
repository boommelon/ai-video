"""Offline placement regressions. All media and account access is unnecessary."""
from html import unescape
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import captions
from edit_map import compile_edit
from framing import plan_framing
from screen_layout import Page, place_pages, project_regions
import test_captions as legacy


def run_cli(root, *args):
    return subprocess.run([sys.executable, "-S", str(legacy.ROOT / "_lib/studio.py"),
                           str(root), "captions", *args], capture_output=True, encoding="utf-8")


def regions(size, count, box):
    return dict(source=size, target=size, frame_count=count, tracks=[
        dict(id="dial", keys=[dict(frame=f, box=box) for f in (0, count-1)])])


class Placement(unittest.TestCase):
    def test_same_views_opposite_decisions_and_midframe_crossing(self):
        safe = (54, 96, 918, 1536)
        bottom, middle = (366, 1204, 606, 1292), (366, 686, 606, 774)
        label = Page("plate", 0, 5, (bottom, middle))
        views = []
        for y, choice in [(702, 1), (410, 0)]:
            spec = dict(source=[1920, 1080], target=[1080, 1920], frame_count=5,
                        tracks=[dict(id="dial", padding=3, weight=0, keys=[
                            dict(frame=f, box=[x-18, y-18, x+18, y+18]) for f, x in [(0, 830), (4, 1090)]])])
            views.append(plan_framing(spec)["views"])
            obstacles = project_regions(spec)
            self.assertEqual(obstacles[2]["dial"][0::2], (505, 575))
            self.assertEqual(place_pages([label], obstacles, safe), [choice])
            self.assertEqual(place_pages([label], [obstacles[0], {}, {}, {}, obstacles[4]], safe), [0])
        self.assertEqual(*views)

    def test_temporal_search_preserves_later_only_option_and_avoids_jump(self):
        left, right = (0, 0, 3, 4), (5, 0, 9, 4)
        safe = (0, 0, 10, 10)
        a = Page("a", 0, 3, (left, right), "speech")
        b = Page("b", 1, 2, (left,))
        c = Page("c", 3, 4, (left, right), "speech")
        self.assertEqual(place_pages([a, b, c], [{}]*4, safe), [1, 0, 1])
        self.assertEqual(place_pages([a, c], [{}, {}, {}, {"pin": left}], safe), [1, 1])
        with self.assertRaisesRegex(ValueError, "no safe placement"):
            place_pages([a, b, Page("x", 1, 3, (right,))], [{}]*4, safe)

    def test_fractional_exposure_and_cut(self):
        safe = (0, 0, 100, 100)
        left, right = (0, 0, 20, 20), (80, 0, 100, 20)
        spec = dict(source=[100, 100], target=[100, 100], cuts=[1],
                    frames=[[dict(id="dot", box=left)], []])
        obstacles = project_regions(spec)
        pages = [Page("a", 0, 49, (left, right)), Page("b", 49, 50, (left, right)),
                 Page("c", 50, 100, (left, right))]
        self.assertEqual(place_pages(pages, obstacles, safe, fps=20), [1, 1, 0])
        with self.assertRaisesRegex(ValueError, "crosses cut"):
            project_regions(dict(regions([100, 100], 2, left), cuts=[1]))

    def test_stamped_pages_can_use_different_slots_when_no_single_slot_works(self):
        text = "读数校准" * 12
        doc = dict(fps=10, durationSec=6, cues=[dict(t0=0, t1=6, text=text, keywords=["读数校准"])])
        stamps = [dict(c=c, t0=i/10, t1=(i+1)/10) for i, c in enumerate(text)]
        frames = [[] for _ in range(60)]
        for f, box in [(23, [0, 230, 360, 640]), (24, [0, 0, 360, 370])]:
            frames[f].append(dict(id="band", box=box))
        spec = dict(source=[360, 640], target=[360, 640], frames=frames)
        blocks = captions.webvtt(doc, layout="portrait", stamps=stamps, avoid=spec).strip().split("\n\n")
        self.assertEqual(len(blocks), 3)
        self.assertIn(" --> 00:00:02.400 line:8%", blocks[1])
        self.assertIn("00:00:02.400 --> 00:00:06.000 line:65%", blocks[2])
        self.assertEqual([b.splitlines()[1:] for b in blocks[1:]], [["读数校准"*3]*2]*2)

    def test_original_timelines_both_aspects(self):
        for path in [*legacy.Captions().episodes(), legacy.ROOT / "003-hallucination/src/timeline.json"]:
            doc = legacy.read(path)
            count = compile_edit(doc)["frames"]
            original = captions.webvtt(doc).strip().split("\n\n")[1:]
            for profile, size in [("portrait", [360, 640]), ("landscape", [640, 360])]:
                with self.subTest(path=path, profile=profile):
                    w, h = size
                    spec = regions(size, count, [w*.35, h*.65, w*.65, h*.88])
                    vtt = captions.webvtt(doc, layout=profile, avoid=spec)
                    pages = iter(vtt.strip().split("\n\n")[1:])
                    for block in original:
                        times, expected = block.split("\n", 1)
                        start, end = times.split(" --> ")
                        lines = []
                        while start != end:
                            timing, *payload = next(pages).splitlines()
                            a, _, b, y, x, width, _ = timing.split()
                            self.assertEqual(a, start)
                            self.assertLess(a, b)
                            self.assertLessEqual(len(payload), 2)
                            top, center, span = (int(v.split(":")[1][:-1]) for v in (y, x, width))
                            bottom = top + len(payload)*9*min(w, h)/h
                            self.assertTrue(bottom <= 65 or center+span/2 <= 35 or center-span/2 >= 65)
                            lines.extend(payload)
                            start = b
                        self.assertEqual("".join(unescape("".join(lines)).split()), "".join(unescape(expected).split()))
                    self.assertIsNone(next(pages, None))


class Export(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="校准 "))).resolve()
        self.project = self.root / "project"
        self.project.mkdir()
        self.doc = dict(durationSec=1, fps=10, cues=[dict(t0=0, t1=1, text="读数")])
        self.spec = regions([360, 640], 10, [50, 400, 300, 500])
        self.timeline = self.project/"timeline.json"
        self.timeline.write_text(json.dumps(self.doc))
        self.avoid = self.project/"保护 框.json"
        self.avoid.write_text(json.dumps(self.spec))
        self.dest = self.project/"result.vtt"
        self.dest.write_text("previous")
        self.args = ["--timeline", self.timeline.name, "--out", self.dest.name, "--replace",
                     "--layout", "portrait", "--avoid", self.avoid.name]

    def test_studio_concurrent_dialogue_and_sound(self):
        self.doc["cues"].append(dict(t0=.2, t1=.9, text="对齐"))
        self.timeline.write_text(json.dumps(self.doc))
        (self.project/"sounds.json").write_text(json.dumps([dict(t0=.3, t1=.8, text="轻响")]))
        result = run_cli(self.project, *self.args, "--sounds", "sounds.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        placements = json.loads(result.stdout)["layout"]["placements"]
        self.assertEqual([p["source"] for p in placements], ["cues[0]", "cues[1]", "sounds[0]"])
        self.assertEqual(self.dest.read_text(encoding="utf-8").count("align:center"), 3)
        used = [[50, 400, 300, 500]]
        for item in placements:
            x, y, r, b = item["box"]
            for x0, y0, r0, b0 in used:
                self.assertTrue(x >= r0 or r <= x0 or y >= b0 or b <= y0)
            used.append(item["box"])

    def test_no_output_on_full_screen_or_input_change(self):
        self.avoid.write_text(json.dumps(regions([360, 640], 10, [0, 0, 360, 640])))
        result = run_cli(self.project, *self.args)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cues[0] F0..9: no safe placement", result.stderr)
        self.assertIn("dial", result.stderr)
        self.assertEqual(self.dest.read_text(), "previous")
        self.avoid.write_text(json.dumps(self.spec))
        render = captions._render

        def change(*args):
            self.avoid.write_text("{}")
            return render(*args)

        with patch.object(captions, "_render", change), self.assertRaisesRegex(ValueError, "source changed"):
            captions.export(self.timeline, self.dest, replace=True, layout="portrait", avoid=self.avoid)
        self.assertEqual(self.dest.read_text(), "previous")

    def test_project_boundary_and_missing_layout(self):
        external = self.root / "other.json"
        external.write_bytes(self.avoid.read_bytes())
        (self.project/"link").symlink_to(self.root, target_is_directory=True)
        for extra in (["--avoid", "../other.json"], ["--avoid", "link/other.json"],
                      ["--timeline", str(self.timeline)], ["--out", "link/other.vtt"]):
            result = run_cli(self.project, *self.args, *extra)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("project", result.stderr)
        self.assertFalse((self.root/"other.vtt").exists())
        self.assertEqual(self.dest.read_text(), "previous")
        with self.assertRaisesRegex(ValueError, "layout"):
            captions.webvtt(self.doc, avoid=self.spec)

    def test_source_edit_and_clock(self):
        doc = dict(self.doc, shots=[dict(shot_id="a", start_frame=0, end_frame=10, src_start_frame=2)])
        shot = dict(shot_id="a", duration_frames=10, src_start_frame=2, src_clip_id="clip")
        tracked = dict(self.spec, source_edit=dict(fps=10, shots=[shot]))
        self.assertNotIn("line:65%", captions.webvtt(doc, layout="portrait", avoid=tracked))
        for field in ("cuts","segments","beats"):
            other = dict(self.doc)
            other[field] = [dict(doc["shots"][0],src_clip_id="new")]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,"media differs"):
                captions.webvtt(other,layout="portrait",avoid=tracked)
        for bad in (dict(tracked, fps=20), dict(tracked, frame_count=9),
                    dict(tracked, source_edit=dict(fps=10, shots=[dict(shot, src_start_frame=3)])),
                    dict(tracked, source_edit=dict(fps=10, shots=[dict(shot, shot_id="b")]))):
            with self.assertRaises(ValueError):
                captions.webvtt(doc, layout="portrait", avoid=bad)
        with self.assertRaisesRegex(ValueError, "target"):
            captions.webvtt(doc, layout="landscape", avoid=tracked)


if __name__ == "__main__":
    unittest.main()
