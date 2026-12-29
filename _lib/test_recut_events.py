"""A sound just before the cut must stay on the same clip as its caption."""
import unittest

from captions import webvtt
from recut import plan


class Subframe(unittest.TestCase):
    def test_reorder_keeps_subframe_labels_locked_to_foley(self):
        for fps in (24, 25, 30, 60):
            for ms in range(1, 41):
                t = 1 - ms/1000
                doc = dict(fps=fps, durationFrames=3*fps,
                           segments=[dict(id=x, t=i) for i, x in enumerate("ABC")],
                           foleyEvents=[dict(targetPeakSec=t)], events={"lock":t, "edge":1})
                edit = plan(doc, shots=list("ACB"))["timeline"]
                self.assertEqual(edit["events"]["edge"], 2)
                self.assertEqual(edit["sound_events"]["lock"], edit["foleyEvents"][0]["targetPeakSec"])
                self.assertIn(f"00:00:00.{1000-ms:03}", webvtt(
                    edit, [dict(event="lock", duration_s=.1, text="咔哒")], layout="portrait"))
                again = plan(edit, shots=list("CAB"))["timeline"]
                self.assertAlmostEqual(again["sound_events"]["lock"], t+1)

    def test_inaudible_margins_are_not_resurrected_as_named_sounds(self):
        doc = dict(fps=10, durationSec=1, cues=[dict(id="a", t0=.14, t1=.86, text="open")],
                   events={"lead":.13, "start":.14, "click":.85, "end":.86},
                   beats=[dict(kind="click", t=.6), dict(kind="click", t=.7)])
        cut = plan(doc, cues=["a"])["timeline"]
        self.assertEqual(set(cut["sound_events"]), {"start","click"})
        self.assertTrue({"click@6","click@7"} <= set(cut["events"]))
        self.assertAlmostEqual(cut["sound_events"]["start"], .04)
        self.assertAlmostEqual(cut["sound_events"]["click"], .75)

    def test_picture_and_sound_can_legitimately_belong_to_different_shots(self):
        doc = dict(fps=24, durationFrames=72, segments=[dict(id=x,t=i) for i,x in enumerate("ABC")],
                   events={"contact":.99}, foleyEvents=[dict(targetPeakSec=.99)])
        labels = [dict(event="contact",duration_s=.005,text="咔哒")]
        first = plan(doc,shots=["A"])["timeline"]
        self.assertNotIn("contact",first["events"])
        self.assertIn("00:00:00.990",webvtt(first,labels))
        second = plan(doc,shots=["B"])["timeline"]
        self.assertEqual(second["events"],{"contact":0})
        self.assertEqual(second["sound_events"],{})
        with self.assertRaisesRegex(ValueError,"Missing sound event"):
            webvtt(second,labels)
        moved = plan(doc,shots=list("ACB"))["timeline"]
        self.assertEqual(moved["events"]["contact"],2)
        self.assertEqual(moved["sound_events"]["contact"],.99)
        again = plan(moved,shots=list("CAB"))["timeline"]
        self.assertEqual(again["events"]["contact"],2)
        self.assertEqual(again["sound_events"]["contact"],1.99)
        self.assertIn("00:00:01.990",webvtt(again,labels))
        patch = dict(file="alt.mp4", event="contact", source_frame=6, before=1, after=1)
        view = plan(again,inserts={"inserts":[patch]})
        self.assertEqual(view["picture"][1]["start"],47)


if __name__ == "__main__":
    unittest.main()
