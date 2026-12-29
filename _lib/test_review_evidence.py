"""Check exclusions, prompt units and the public aggregate snapshot with no dataset download."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.review_evidence import review_pairs, review_scores

sys.path.pop(0)


def row(i,prompt="test",vq="A",mq="B",text="same",overall="B"):
    return dict(path_A=f"a{i}", path_B=f"b{i}", prompt=prompt, A_model="one",B_model="two",
                VQ=vq,MQ=mq,TA=text,Overall=overall)


class Evidence(unittest.TestCase):
    def test_excludes_both_orders_and_missing_labels(self):
        rows = [row(1),row(2),row(3,overall=""),row(4,mq="same")]
        rows.append(dict(rows[0], path_A="b1",path_B="a1"))
        data = review_pairs(rows)
        self.assertEqual(data["included"],2)
        self.assertEqual(data["repeated"],[1,5])
        self.assertEqual(data["invalid"],[3])
        self.assertEqual(data["visual_motion_split"],{"tie":{"motion":1}})
        self.assertIsNone(data["comparisons"]["MQ-TA"]["proportion"])

    def test_repeated_prompt_is_one_group(self):
        rows = [row(1),row(2),row(3),row(4,prompt="other",mq="A")]
        scores = review_pairs(rows)["comparisons"]["VQ-MQ"]
        self.assertEqual(scores["proportion"],.75)
        self.assertEqual(scores["prompt_equal"]["mean"],.5)
        self.assertEqual(scores["prompt_equal"]["n"],2)

    def test_score_dimensions_have_distinct_meanings(self):
        rows = [{"id":"1","text prompt":"test","visual quality":3,"temporal consistency":4,
                 "dynamic degree":1,"text-to-video alignment":2,"factual consistency":4}]
        data = review_scores(rows)
        self.assertEqual(data["thresholds"][1]["below_3"],
                         {"temporal consistency":0,"text-to-video alignment":1,"factual consistency":0})
        invalid = deepcopy(rows)
        invalid[0]["temporal consistency"] = True
        with self.assertRaisesRegex(ValueError,"scores"):
            review_scores(invalid)

    def test_snapshot_closes_all_denominators(self):
        html = (ROOT/"docs/review-study.html").read_text(encoding="utf-8")
        data = json.loads(html.split('<script id="counts" type="application/json">',1)[1].split("</script>",1)[0])
        pairs = data["pairs"]
        self.assertEqual(pairs["records"] - len(set(pairs["repeated"] + pairs["invalid"])), pairs["included"])
        for values in pairs["comparisons"].values():
            self.assertEqual(values["decisive"] + sum(values["tied"].values()),pairs["included"])
            self.assertAlmostEqual(values["proportion"],values["split"]/values["decisive"])
        conflicts = pairs["comparisons"]["VQ-MQ"]["split"]
        self.assertEqual(sum(sum(v.values()) for v in pairs["visual_motion_split"].values()), conflicts)


if __name__ == "__main__":
    unittest.main()
