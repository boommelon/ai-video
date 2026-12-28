"""Exercise research-check using project-local data. It never grants approval."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import research_gate as gate


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.p = Path(self.enterContext(TemporaryDirectory()))
        self.ep = dict(line="B",width=1080,height=1920,title="audit fixture",
                       visual_beats=[dict(hero_subject="hand",visual_verb="push",info_gain="42%")])
        self.catalog = self.p/"cases.tsv"
        self.catalog.write_text("id\tline\taction\ttechnique\tframes\nx\tB\tpush\tcut\t1-2\n")
        (self.p/"episode.json").write_text(json.dumps(self.ep))
        self.doc = gate.check(self.p)["template"]
        self.doc.update({k:"fixture" for k,v in self.doc.items() if v is None})
        self.doc.update(estimated_minutes=0, reusable=False, tools=["local"])
        self.doc["shots"]["1"].update(case_id="x", before="a", after="b",
                                      sound_cue="tap", change_reason="fixture")
        self.claim = next(iter(self.doc["claims"].values()))
        self.claim.update(kind="illustration", source="fixture", scope="test", reviewer="test")

    def check(self):
        (self.p/"evidence_ledger.json").write_text(json.dumps(self.doc))
        return gate.check(self.p)

    def test_ledger_content_and_read_only_cli(self):
        self.assertTrue(self.check()["ok"])
        cmd = [sys.executable, Path(gate.__file__).with_name("studio.py"), self.p, "research-check"]
        answer = json.loads(subprocess.check_output(cmd))
        self.assertTrue(answer["ok"])
        self.assertFalse(answer["approval"])
        self.assertFalse((self.p/"state.json").exists())
        for obj, key, value in [(self.doc,"promise",False),(self.doc,"estimated_minutes",True),
                                (self.doc["shots"]["1"],"after"," a "),
                                (self.doc["shots"]["1"],"change_reason"," ")]:
            before = obj[key]
            obj[key] = value
            self.assertFalse(self.check()["ok"], key)
            obj[key] = before
        for key in ("source","scope","reviewer"):
            self.claim[key] = " "
            self.assertFalse(self.check()["ok"])
            self.claim[key] = "fixture"

    def test_duplicate_after_trimming_and_invalid_line(self):
        for row in (" x \tB\tpush\tcut\t3","y\tC\tcross\tcut\t3"):
            old = self.catalog.read_text()
            self.catalog.write_text(old+row+"\n")
            self.assertFalse(self.check()["ok"])
            self.catalog.write_text(old)


if __name__ == "__main__":
    unittest.main()
