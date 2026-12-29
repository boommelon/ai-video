"""Offline display clocks and queue reuse. Only the media decoder is stubbed."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from .generation_plan import compile_plan
    from .edit_map import compile_edit
    from . import production, recut
    from .stage_cli import _timeline
else:
    from generation_plan import compile_plan
    from edit_map import compile_edit
    import production
    import recut
    from stage_cli import _timeline


def stage(frame=30, size=(16, 9)):
    bundle = dict(width=size[0], height=size[1], fps=24, frames=range(48),
                  shots=[dict(start=a, end=a+24, camera="fixed", name="disk") for a in (0, 24)],
                  events=[dict(id="cross", start=frame)])
    return _timeline(bundle, None, "ruler")


class ShotEvents(unittest.TestCase):
    name = "production.json"

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(dir=".", prefix="clock "))).resolve()
        self.spec = dict(project_id="ruler", aspect_ratio="16:9",
                         backends=dict(local=dict(revision="1", fps=[24], aspects=["16:9", "9:16"], controls=[])),
                         shots={sid: dict(backend="local") for sid in ("S01", "S02")})

    def inspect(self, doc, field="board"):
        (self.root / self.name).write_text(json.dumps({**self.spec, field: "edit.json"}))
        (self.root / "edit.json").write_text(json.dumps(doc))
        with production.ledger(self.root) as db:
            return production.inspect(self.root, self.name, db)[1]["shots"]

    def accept(self, sid, start):
        job = production.claim(self.root, self.name, sid)["job"]
        # One disk position per sample, crossing ruler mark 100 at sample 50.
        path = self.root / (sid + ".bin")
        path.write_bytes(bytes(range(50, 242)))
        with patch.object(production, "count_frames", return_value=192):
            production.accept(self.root, self.name, job, path.name, start, "source crosses mark 100 at F50")
        return job

    def test_stage_retime_only_supersedes_the_affected_claim(self):
        first, before = self.inspect(stage())
        cli = [sys.executable, str(Path(__file__).with_name("studio.py")), str(self.root), "production"]
        job = json.loads(subprocess.check_output(cli + ["claim", "S02"]))
        self.assertEqual(job["request"]["shot"]["local_events"], [dict(name="cross", frame=6)])
        other, after = self.inspect(stage(34))
        self.assertEqual(first, other)
        self.assertEqual(after["status"], "superseded")
        self.assertEqual(after["request"]["shot"]["local_events"], [dict(name="cross", frame=10)])
        for key in ("key", "recipe_id"):
            self.assertNotEqual(before[key], after[key])
        self.assertEqual({k for k in before["repair"] if before["repair"][k] != after["repair"][k]},
                         {"timing", "content"})
        (self.root / "return.bin").write_bytes(b"disk")
        with patch.object(production, "count_frames", return_value=192), self.assertRaisesRegex(ValueError, "changed"):
            production.accept(self.root, self.name, job["job"], "return.bin", 44, "old target")
        production.fail(self.root, job["job"], "timing", "crossing too early")
        self.assertEqual(self.inspect(stage(34))[1]["status"], "ready")
        self.assertEqual(self.inspect(stage())[1]["status"], "revise")

    def test_recut_preserves_origins_and_accepted_windows(self):
        self.spec["aspect_ratio"] = "9:16"
        order = ["S02", "S01"]
        cut = recut.plan(stage(size=(9, 16)), shots=order)["timeline"]
        before = self.inspect(cut, "timeline")
        job = self.accept("S02", 44)
        self.accept("S01", 0)
        again = recut.plan(cut, shots=order)["timeline"]
        after = self.inspect(again, "timeline")
        for old, new in zip(before, after):
            self.assertEqual(new["status"], "reuse")
            self.assertEqual(new["key"], old["key"])
            self.assertNotEqual(new["request"]["shot"]["visual"]["origin"],
                                old["request"]["shot"]["visual"]["origin"])
        moved = recut.plan(again, shots=order[::-1])["timeline"]
        self.assertEqual([r["status"] for r in self.inspect(moved, "timeline")], ["reuse"] * 2)
        bound = production.conform(self.root, self.name)
        second = bound["shots"][1]
        positions = (self.root / second["src_clip"]).read_bytes()
        target = second["src_start_frame"] + second["local_events"][0]["frame"]
        self.assertEqual(positions[target-1:target+2], bytes([99, 100, 101]))
        self.assertEqual(production.plan(self.root)["attempts"], 2)
        moved["events"]["cross"] = 34/24
        self.assertEqual([r["status"] for r in self.inspect(moved, "timeline")], ["reuse", "ready"])
        with self.assertRaisesRegex(ValueError, "currently selected"):
            production.revise(self.root, self.name, job, "new target", start=40)
        moved["events"]["cross"] = 30/24
        for change in (dict(camera="top"), dict(reference_range=[1,25]), dict(label="square"),
                       dict(origin=dict(shot="different", start=0, end=24))):
            edited = deepcopy(moved)
            edited["shots"][1].update(change)
            self.assertEqual([r["status"] for r in self.inspect(edited, "timeline")], ["reuse", "ready"])
        (self.root / "S02.bin").write_bytes(b"changed")
        self.assertEqual(self.inspect(moved, "timeline")[1]["status"], "restore")

    def test_both_inputs_agree_on_boundaries_and_repeated_names(self):
        doc = stage(24)
        doc.pop("audio_plan")
        doc["events"].update(open=0, last=1.999, edge=23/24)
        doc.update(beats=[dict(kind="cross", t=1), dict(kind="cross", t=1.5)],
                   audioDrops=[dict(t0=1.75, t1=1.9, purpose="quiet")])
        doc["shots"][1].update(stampT=1.25, local_events=[dict(name="cross", frame=0, visible="disk")])
        edit = compile_edit(doc)
        for field in ("board", "timeline"):
            rows = self.inspect(doc, field)
            a, b = [r["request"]["shot"]["local_events"] for r in rows]
            self.assertEqual(a, [dict(name="open", frame=0), dict(name="edge", frame=23)])
            self.assertEqual([e["frame"] for e in b], [0, 0, 0, 6, 12, 18, 23])
            self.assertEqual([e.get("source") for e in b if e.get("source")],
                             ["beats", "stampT", "beats", "audioDrops"])
            self.assertEqual([dict(e, frame=e["frame"]+24) for e in b], edit["shots"][1]["events"])
            swapped = dict(doc, events=dict(reversed(doc["events"].items())), beats=doc["beats"][::-1])
            self.assertEqual(self.inspect(swapped, field), rows)

    def test_move_across_cut_and_translate_on_cumulative_clock(self):
        board = dict(project_id="ruler", fps=24, aspect_ratio="16:9", events=dict(step=4/24),
                     shots=[dict(shot_id=s, duration_s=.1, subject_action="slide") for s in "abc"])
        self.spec["shots"] = {s: dict(backend="local") for s in "abc"}
        for field in ("board", "timeline"):
            a, b, c = self.inspect(board, field)
            self.assertEqual(b["request"]["shot"]["local_events"], [dict(name="step", frame=2)])
            moved = dict(board, events=dict(step=5/24))
            rows = self.inspect(moved, field)
            self.assertEqual([r["key"] == old["key"] for r, old in zip(rows, [a,b,c])], [True,False,False])
            self.assertEqual(rows[2]["request"]["shot"]["local_events"], [dict(name="step", frame=0)])
            shifted = deepcopy(board)
            shifted["shots"][0]["duration_s"] += 1
            shifted["events"]["step"] += 1
            self.assertEqual([r["key"] for r in self.inspect(shifted, field)[1:]], [b["key"], c["key"]])

    def test_recut_preserves_full_local_requirements_and_repeated_names(self):
        self.spec["shots"].pop("S02")
        events = [dict(name="catch",frame=f,source="author",visible="left") for f in (14,18)]
        doc = dict(fps=24, durationFrames=24,shots=[dict(shot_id="S01",start_frame=0,end_frame=24,
                   subject_action="take",local_events=events)],cues=[dict(id="a",text="take",t0=.5,t1=1)])
        left = recut.plan(doc,cues=["a"])["timeline"]
        self.assertEqual(left["shots"][0]["local_events"],[dict(e,frame=e["frame"]-12) for e in events])
        self.assertEqual(left["events"],{})
        bare = deepcopy(doc)
        raw = bare["shots"][0]["local_events"] = [dict(frame=f,name="tap") for f in (3,7)]
        cut = recut.plan(bare,shots=["S01"])["timeline"]
        self.assertEqual(cut["shots"][0]["local_events"],raw)
        self.assertEqual(cut["events"],{})
        events[1]["visible"] = "right"
        right = recut.plan(doc,cues=["a"])["timeline"]
        self.assertNotEqual(self.inspect(left,"timeline")[0]["key"],self.inspect(right,"timeline")[0]["key"])

    def test_equal_length_different_trims_cannot_reuse_one_another(self):
        self.spec["shots"].pop("S02")
        doc = dict(fps=24,durationFrames=48,segments=[dict(id="S01",t=0,label="toggle")],
                   cues=[dict(id="a",text="on",t0=0,t1=1),dict(id="b",text="off",t0=1,t1=2)])
        left, right = (recut.plan(doc,cues=[key])["timeline"] for key in "ab")
        first = self.inspect(left,"timeline")[0]
        second = self.inspect(right,"timeline")[0]
        for cause in ("content","timing"):
            self.assertNotEqual(first["repair"][cause],second["repair"][cause])
        self.inspect(left,"timeline")
        self.accept("S01",0)
        self.assertEqual(self.inspect(right,"timeline")[0]["status"],"ready")
        again = recut.plan(right,shots=["S01"])["timeline"]
        self.assertEqual(again["shots"][0]["source_window"],dict(shot="S01",start=24,end=48))
        self.assertEqual(self.inspect(again,"timeline")[0]["key"],self.inspect(right,"timeline")[0]["key"])
        self.assertEqual(self.inspect(again,"timeline")[0]["status"],"ready")
        left["shots"][0].pop("source_window")
        right["shots"][0].pop("source_window")
        self.assertNotEqual(self.inspect(left,"timeline")[0]["key"],self.inspect(right,"timeline")[0]["key"])

    def test_spoken_beat_belongs_to_first_visible_frame(self):
        doc = dict(fps=30, durationSec=1.2, segments=[dict(id="a",t=0),dict(id="b",t=.803333)],
                   beats=[dict(kind="accent",t=.803333)])
        a,b = compile_edit(doc)["shots"]
        self.assertEqual(a["events"],[])
        self.assertEqual(b["events"][0]["frame"],25)

    def test_action_and_legacy_requests_are_not_rewritten_in_place(self):
        board = stage()
        board.pop("events")
        old = self.inspect(board)
        self.assertNotIn("local_events", old[0]["request"]["shot"])
        self.accept("S01", 0)
        self.accept("S02", 0)
        self.assertEqual([r["status"] for r in self.inspect(stage())], ["reuse", "ready"])
        board["shots"][1]["action"] = dict(attacker="disk", defender="block", camera="fixed",
            beats={name:dict(frame=i, visible=name) for i, name in
                   enumerate(("anticipation","contact","reaction","recovery"))})
        original = deepcopy(board)
        one, two = compile_plan(board, {}, self.root)["shots"]
        self.assertEqual(original, board)
        self.assertEqual(one["request"]["shot"], board["shots"][0])
        self.assertEqual(two["request"]["shot"]["local_events"][1],
                         dict(name="contact", frame=1, visible="contact", source="action.beats"))
        self.assertEqual(two["request"]["action"]["beats"][1]["output_frame"], 25)

    def test_invalid_points_do_not_wrap_or_disappear(self):
        doc = stage()
        doc.pop("audio_plan")
        for field in ("board", "timeline"):
            for bad in (dict(events=[]), dict(events={" ":0}), dict(events={"bad":True}),
                        dict(events={"bad":-.01}), dict(events={"bad":2}), dict(events={"bad":float("nan")}),
                        dict(total_frames=49), dict(durationSec=1), dict(fps=0), dict(audioDrops=[{}])):
                with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                    self.inspect(dict(doc, **bad), field)
            for bad in (None, [{}], [dict(name=" ", frame=0)], [dict(name="bad", frame=True)],
                        [dict(name="bad", frame=1.5)], [dict(name="bad", frame=24)]):
                broken = deepcopy(doc)
                broken["shots"][0]["local_events"] = bad
                with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                    self.inspect(broken, field)


if __name__ == "__main__":
    unittest.main()
