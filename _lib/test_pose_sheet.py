"""Offline regression cases for the stage pose report."""
import json
import unittest

from pose_sheet import review_html


def person(x):
    return {"pose_keypoints_2d": [x, 10, .9] * 18}


class SheetTest(unittest.TestCase):
    def setUp(self):
        self.bundle = dict(fps=24, width=200, height=100, actors={
            "red": {"color": "#e75b31"}, "blue": {"color": "#13bfc4"}},
            events=[dict(id="catch", kind="block")],
            poses=[dict(people=[person(20), person(40)]) for _ in range(9)])
        self.observed = dict(height=50, width=100, fps=24,
                             poses=[dict(people=[person(20+i), person(10)]) for i in range(9)])
        self.event = dict(id="catch", a=[1, 7], b=[0, 4], shared_lag=0,
                          original=dict(frame=2, observed_frame=2, reference_gap=.2,
                                        observed_gap=.32, confidence=.9),
                          window=[dict(frame=f, observed_frame=f, observed_gap=.28+.02*f)
                                  for f in range(5)])
        self.result = dict(timing={"lag": 0}, applied_lag=0, events=[self.event],
                           frames=[dict(frame=f, observed_frame=f, mapping=[1, 0],
                                        people=[{"joints": [4]}, {"joints": [7]}])
                                   for f in range(5)])
        self.diff = dict(actors=["red", "blue"], shots=[dict(start=4, end=9, result=self.result)])

    def page(self):
        return review_html(self.bundle, self.observed, self.diff)

    def event_data(self):
        return json.loads(self.page().split('id="data">')[1].split('</script>')[0])["events"][0]

    def test_local_time_reversed_order_and_different_resolution(self):
        e = self.event_data()
        self.assertEqual(e["start"] + e["center"], 6)
        self.assertEqual(e["labels"], ["blue · 左腕", "red · 右腕"])
        self.assertEqual([v["frame"] for v in e["raw"]], list(range(5)))
        v = e["raw"][2]
        self.assertEqual(v["indices"], [0, 1])
        self.assertEqual(v["obs"][0][7], [520, 200, .9])
        self.assertEqual(v["obs"][1][4][0], v["ref"][1][4][0])
        self.assertEqual((v["measured"], v["confidence"]), (.32, .9))
        self.assertFalse(e["aligned"])

    def test_unknown_never_becomes_zero_or_a_person_guess(self):
        for mapping in ([1], [None, 0], [0, 0], [5, 0], None):
            with self.subTest(mapping=mapping):
                self.result["frames"][2].update(mapping=mapping, reason="partial")
                v = self.event_data()["raw"][2]
                self.assertIn(None, v["indices"])
                self.assertIsNone(v["measured"])
                self.assertIsNone(v["confidence"])
        self.result["frames"][2].update(mapping=[0, 1], reason="ambiguous")
        self.assertEqual(self.event_data()["raw"][2]["obs"], [[], []])

    def test_missing_and_excluded_joints(self):
        self.result["frames"][1]["people"][0]["joints"] = []
        self.observed["poses"][6]["people"][0]["pose_keypoints_2d"][23] = 0
        self.event["window"][3]["unknown"] = "observed_b"
        self.observed["poses"][8]["people"] = []
        rows = self.event_data()["raw"]
        self.assertTrue(all(v["measured"] is None for v in rows[1:]))
        self.assertIsNone(rows[2]["obs"][0][7])
        self.assertIsNotNone(rows[2]["reference"])

    def test_alignment_requires_agreement_and_stays_inside_shot(self):
        for lag in (1, -1):
            self.result.update(timing={"lag": lag}, applied_lag=lag)
            self.event["shared_lag"] = lag
            for f, (row, sample) in enumerate(zip(self.result["frames"], self.event["window"])):
                row.update(observed_frame=f+lag, mapping=[0, 1] if f == 2 else [1, 0])
                sample.update(observed_frame=f+lag, observed_gap=.2)
            e = self.event_data()
            self.assertEqual(len(e["aligned"]), 4)
            self.assertEqual(e["raw"][2]["indices"], [0, 1])
            self.assertEqual(e["raw"][2]["measured"], .32)
            v = next(r for r in e["aligned"] if r["frame"] == 2)
            self.assertEqual((v["detected"], v["indices"], v["measured"]), (2+lag, [1, 0], .2))
            self.event["shared_lag"] = None
            self.assertFalse(self.event_data()["aligned"])
            self.event["shared_lag"] = lag
            self.result["timing"]["reason"] = "conflicting_motion"
            self.assertFalse(self.event_data()["aligned"])

    def test_private_data_and_active_markup_are_omitted(self):
        name = '</script><script>alert(1)</script>'
        self.bundle["events"][0]["id"] = self.event["id"] = name
        self.bundle["actors"]["red"]["color"] = "url(file:///private/path)"
        self.bundle["report"] = self.diff["detection"] = {"source": "/private/path"}
        self.observed["poses"][6]["people"][0]["filename"] = "/private/path"
        page = self.page()
        for forbidden in ("alert(1)", "/private/path", "http:", "https:", "innerHTML", "<video"):
            self.assertNotIn(forbidden, page)
        self.assertIn("default-src 'none'", page)
        self.assertEqual(page.count("</script>"), 2)
        self.assertEqual(self.event_data()["name"], "事件")


if __name__ == "__main__":
    unittest.main()
