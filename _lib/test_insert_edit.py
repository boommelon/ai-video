"""Picture edits on repository clocks and an independent short-window oracle."""
import argparse
from itertools import groupby, product
import json
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from captions import webvtt
from edit_map import compile_edit
from recut import add_arguments, command, plan

ROOT = Path(__file__).resolve().parents[1]
DOC = dict(fps=24, durationFrames=72, events=dict(contact=32/24),
           shots=[dict(id=str(i), start_frame=i*24, end_frame=(i+1)*24) for i in range(3)],
           dialogue=[dict(id="line", speaker="A", text="Switch on", start_s=.5, end_s=2.5)],
           foleyEvents=[dict(shotId="1", targetPeakSec=32/24, gainDb=-2),
                        dict(shotId="2", targetPeakSec=1.511)],
           audioDrops=[dict(t0=.913, t1=1.58, purpose="quiet")])
TAKE = dict(file="开关 B.mp4", event="contact", source_frame=13)
CUT = dict(TAKE, before=10, after=5)
REVEAL = dict(TAKE, window=[22, 44], bad=[[22, 27], [36, 38]], min_insert=8, min_gap=6, visible=4)


def inserts(result):
    return [(r["start"], r["end"], r["source_start"], r["source_end"])
            for r in result["picture"] if "anchor" in r]


class InsertEdit(unittest.TestCase):
    def test_untouched_clocks_and_caption_crossing(self):
        with self.assertRaisesRegex(ValueError, "speech"):
            plan(DOC, shots=["1"])
        self.assertEqual(plan(DOC, cues=["line"])["timeline"]["durationFrames"], 48)
        cut = plan(DOC, inserts=dict(inserts=[dict(CUT, source_frame="00:00:00:13", frame="00:00:01:08")]))
        self.assertEqual(inserts(cut), [(22, 38, 3, 19)])
        self.assertEqual(cut["timeline"], DOC)
        self.assertEqual(cut["spans"], [dict(start=0, end=72, output=0, audio_in=0, audio_out=3)])
        self.assertEqual(cut["picture"][1]["anchor"]["timecode"], "00:00:01:08")
        self.assertEqual(cut["picture"][2]["source_start"], 38)

    def test_cli_without_media_dependencies_across_formats(self):
        root = Path(self.enterContext(TemporaryDirectory(prefix="insert ")))
        for name, path, target in [
            ("explain", "010-whiteboard-euler/src/timeline.json", dict(frame=302)),
            ("dialogue", "b-vibe/b006-on-the-way/timeline_plan_v2.json", dict(event="umbrella_open")),
            ("words", "003-hallucination/src/timeline.json", dict(frame=404)),
        ]:
            doc = json.loads((ROOT/path).read_bytes())
            edit = compile_edit(doc)
            (root/"clock.json").write_text(json.dumps(doc))
            row = dict(file="B.mp4", source_frame=9, before=2, after=1, **target)
            (root/"spec.json").write_text(json.dumps(dict(inserts=[row])))
            cmd = [sys.executable, "-S", ROOT/"_lib/studio.py", root, "recut", "--timeline", "clock.json",
                   "--inserts", "spec.json", "--expect", edit["timeline_sha256"], "--out", name]
            result = json.loads(subprocess.check_output(cmd))
            output = json.loads((root/name/"timeline.json").read_bytes())
            self.assertEqual(compile_edit(output), edit)
            self.assertEqual(inserts(result)[0][2:], (7, 11))
            self.assertTrue((root/name/"captions.vtt").is_file())
        self.assertNotEqual(subprocess.run([*cmd, "--shots", "x"], capture_output=True).returncode, 0)

    def test_distinct_marks_and_one_frame_at_each_end(self):
        doc = dict(DOC, beats=[dict(t=0, kind="cue"), dict(t=71/24, kind="cue")])
        row = dict(file="B.mp4", event="cue", before=0, after=0, source_frame=0)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            plan(doc, inserts=dict(inserts=[row]))
        first, last = dict(row, shot="0"), dict(row, shot="2", source_frame=1)
        self.assertEqual(inserts(plan(doc, inserts=dict(inserts=[last, first]))),
                         [(0, 1, 0, 1), (71, 72, 1, 2)])
        for update in [dict(frame=31), dict(event="missing"), dict(before=True), dict(after=-1),
                       dict(source_frame=9), dict(source_frames=18), dict(source_frame="00:00:00:24"),
                       dict(file="../other"), dict(file="/other"), dict(after=40), dict(extra=0)]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                plan(DOC, inserts=dict(inserts=[dict(CUT, **update)]))
        for bad in [dict(inserts=[]), dict(inserts=[CUT], fps=30), dict(inserts=[CUT, CUT]),
                    dict(inserts=[CUT], timeline_sha256="old"), dict(reveal=REVEAL, inserts=[CUT])]:
            with self.assertRaises(ValueError):
                plan(DOC, inserts=bad)

    def test_decimal_end_and_mid_export_change(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        doc = dict(fps=24, durationSec=1.01, cues=[dict(t0=.23, t1=1.01, text="Hold")])
        (root/"clock.json").write_text(json.dumps(doc))
        row = dict(file="B.mp4", frame=23, source_frame=0, before=0, after=0)
        source = root/"spec.json"
        source.write_text(json.dumps(dict(inserts=[row])))
        parser = argparse.ArgumentParser()
        add_arguments(parser)
        args = parser.parse_args(["--timeline", "clock.json", "--inserts", "spec.json", "--out", "edit"])

        def changed(captions):
            source.write_text(json.dumps(dict(inserts=[dict(row, frame=22)])))
            return webvtt(captions)

        with patch("recut.webvtt", changed), self.assertRaisesRegex(ValueError, "changed"):
            command(root, args)
        self.assertFalse(list((root/"edit").iterdir()))
        command(root, args)
        self.assertEqual((root/"edit/captions.vtt").read_text(), webvtt(doc))

    def test_reveal_infeasible_and_limited_handles(self):
        sync, delay = [dict(REVEAL, mode=m) for m in ("sync", "delay")]
        self.assertEqual(inserts(plan(DOC, inserts=dict(reveal=sync))), [(22,30,3,11), (36,44,17,25)])
        with self.assertRaisesRegex(ValueError, "F36"):
            plan(DOC, inserts=dict(reveal=dict(sync, visible=6)))
        late = plan(DOC, inserts=dict(reveal=dict(delay, visible=6)))
        self.assertEqual(inserts(late), [(22,38,3,19)])
        self.assertEqual(late["reveal"]["first_visible"], 38)
        for case in [dict(sync, min_gap=7), dict(sync, source_frames=24), dict(delay, source_frame=9),
                     dict(delay, min_delay=9), dict(sync, bad=[[21,27]]), dict(sync, min_insert=0)]:
            with self.assertRaises(ValueError):
                plan(DOC, inserts=dict(reveal=case))

    def test_against_exhaustive_switching(self):
        # Every on/off sequence for each short, reproducible editing problem.
        rng = random.Random(31)
        masks = list(product((0, 1), repeat=8))
        for _ in range(200):
            left, at, delay = rng.randrange(2), rng.randrange(7), rng.randrange(3)
            total = left + 8 + rng.randrange(2)
            bad = [i for i in range(8) if rng.random() < .22]
            length, gap, hold = (rng.randint(1, 4) for _ in range(3))
            lo, hi = rng.randint(0, at), rng.randint(at+1, 8)
            case = dict(file="take", frame=left+at, source_frame=at-lo, source_frames=hi-lo,
                        mode="delay" if delay else "sync", min_delay=delay, min_insert=length,
                        min_gap=gap, visible=hold, window=[left,left+8], bad=[[i+left,i+left+1] for i in bad])
            valid = {}
            for bits in masks:
                if any(bits[:lo]+bits[hi:]) or not all(bits[i] for i in bad):
                    continue
                first = next((i for i in range(at,8) if not bits[i]), 8)
                if (first < at+delay or (not delay and first != at) or first+hold > 8
                        or any(bits[first:first+hold])):
                    continue
                runs = [(bit,len(list(g))) for bit,g in groupby(bits)]
                if any(n < length for b,n in runs if b) or any(n < gap for b,n in runs[1:-1] if not b):
                    continue
                cuts = len(runs)-1 + left*bits[0] + (total-left-8)*bits[-1]
                valid[bits] = sum(bits), cuts, first+left
            with self.subTest(case=case):
                try:
                    result = plan(dict(fps=24, durationFrames=total), inserts=dict(reveal=case))
                except ValueError:
                    if valid:
                        raise
                    continue
                mask = tuple(int(any(a <= f < b for a,b,_,_ in inserts(result))) for f in range(left,left+8))
                self.assertEqual(valid[mask], min(valid.values()))
                self.assertEqual(result["reveal"]["first_visible"], valid[mask][2])


if __name__ == "__main__":
    unittest.main()
