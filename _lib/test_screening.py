"""Calibration answers only. No participants or historical videos."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import screening
from vibe_preview import encoded


def answer(study, i, **changes):
    seat = study["seats"][i]
    return dict(dict(run=study["run"], seat=seat["seat"], recall="白点越过线", seen=False,
                     disrupted=False, choice=seat["options"].index(1),
                     picture="tie", motion="unknown", preference="second"), **changes)


class ScreenTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="初看 记录 "))).resolve()
        self.brief = dict(versions={"secret-red":"red.mp4", "secret-teal":"teal.mp4"}, fps=24,
                          source="calibration", sound=False, question="哪一样先动？",
                          options=["小方块","白点</script>"], answer=1, change="never reveal this text")
        (self.root/"plan.json").write_bytes(encoded(self.brief))
        for name in self.brief["versions"].values():
            (self.root/name).write_bytes(name.encode())
        self.out = self.root/"out"
        self.info = self.out/"study.json"
        self.enterContext(patch.object(screening,"_stimulus",side_effect=lambda path,*args:path.stem))
        self.media = self.enterContext(patch.object(screening,"inspect_video",return_value=(24,(64,36))))

    def pack(self):
        screening.pack(self.root,"plan.json",6,"out")
        return json.loads(self.info.read_bytes())

    def test_blind_balanced_seats_and_no_hidden_answers_in_player(self):
        study = self.pack()
        seats = study["seats"]
        for a,b in zip(seats[::2], seats[1::2]):
            self.assertEqual(a["order"],b["order"][::-1])
            self.assertEqual(sorted(a["options"]), [0,1])
        for seat in seats:
            text = (self.out/"viewers"/(seat["seat"]+".html")).read_text(encoding="utf-8")
            self.assertNotIn("secret-", text)
            self.assertNotIn("never reveal", text)
            self.assertNotIn("red.mp4", text)
            self.assertNotIn('"answer":', text)
            self.assertEqual(text.count("</script>"), 1)
        with self.assertRaisesRegex(ValueError,"already exists"):
            self.pack()

    def test_first_choice_is_separate_from_preferences_and_missing_answers(self):
        study = self.pack()
        names = study["seats"][0]["order"]
        responses = [answer(study, 0), answer(study, 1, choice=None),
                     answer(study, 2, seen=True), answer(study, 3, disrupted=True)]
        paths = []
        for row in responses:
            path = row["seat"]+".screen.json"
            paths.append(path)
            (self.root/path).write_bytes(encoded(row))
        result = screening.report(self.root,"out",paths,False)
        self.assertEqual(result["source"], "calibration")
        self.assertEqual(result["missing"], ["005","006"])
        self.assertEqual(len(result["excluded"]), 2)
        self.assertNotIn("recalls",result)
        self.assertEqual(result["first_choice"][names[0]]["correct"], 1)
        self.assertEqual(result["first_choice"][names[1]]["unclear"], 1)
        self.assertEqual(result["after_both"]["preference"]["votes"],dict.fromkeys(names, 1))
        self.assertEqual(result["after_both"]["picture"]["tie"],2)
        self.assertEqual(result["after_both"]["motion"]["unknown"],2)
        command = [sys.executable, Path(screening.__file__).with_name("studio.py"), self.root,
                   "screen", "report", "out", *paths, "--notes"]
        self.assertEqual(len(json.loads(subprocess.check_output(command))["recalls"]),2)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            screening.report(self.root,"out",paths+paths,False)
        for change in (dict(seat="000"),dict(run="other"),dict(choice=True),dict(picture="unsure"),
                       dict(disrupted=0),dict(recall=""),dict(seen=None)):
            with self.assertRaises(ValueError):
                screening.summarize(study,[answer(study, 0, **change)])

    def test_key_files_and_player_are_bound(self):
        study = self.pack()
        first = self.out/"viewers/001.html"
        page = first.read_bytes()
        first.write_bytes(b"edited")
        with self.assertRaisesRegex(ValueError, "page changed"):
            screening.report(self.root,"out",[],False)
        first.write_bytes(page)
        self.info.write_bytes(encoded(dict(study, answer=0)))
        with self.assertRaisesRegex(ValueError, "study changed"):
            screening.report(self.root,"out",[],False)
        self.info.write_bytes(encoded(study))
        next((self.out/"viewers").glob("*.mp4")).write_bytes(b"edited")
        with self.assertRaisesRegex(ValueError, "media"):
            screening.report(self.root,"out",[],False)

    def test_wrong_inputs_never_leave_a_partial_run(self):
        for change in (dict(answer=True),dict(sound=None),dict(options=["a","a"]),
                       dict(versions={"A":"red.mp4","B":"../red.mp4"}),
                       dict(versions={"A":"red.mp4","B":"red.mp4"})):
            (self.root/"plan.json").write_bytes(encoded(dict(self.brief, **change)))
            with self.assertRaises(ValueError):
                self.pack()
            self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
