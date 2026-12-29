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
                self.assertEqual(edit["events"]["lock"], edit["foleyEvents"][0]["targetPeakSec"])
                self.assertIn(f"00:00:00.{1000-ms:03}", webvtt(
                    edit, [dict(event="lock", duration_s=.1, text="咔哒")], layout="portrait"))
                again = plan(edit, shots=list("CAB"))["timeline"]
                self.assertAlmostEqual(again["events"]["lock"], t+1)

    def test_inaudible_margins_are_not_resurrected_as_named_sounds(self):
        doc = dict(fps=10, durationSec=1, cues=[dict(id="a", t0=.14, t1=.86, text="open")],
                   events={"lead":.13, "start":.14, "click":.85, "end":.86},
                   beats=[dict(kind="click", t=.6), dict(kind="click", t=.7)])
        cut = plan(doc, cues=["a"])["timeline"]
        self.assertEqual(set(cut["events"]), {"start","click","click@6","click@7"})
        self.assertAlmostEqual(cut["events"]["start"], .04)
        self.assertAlmostEqual(cut["events"]["click"], .75)


if __name__ == "__main__":
    unittest.main()
