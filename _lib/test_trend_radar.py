"""Offline regression tests, including workflow integration. No remote requests."""
import json
import sys
from datetime import datetime, timedelta, date
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import trend_radar as t
import trend_seasons as seasons
import trend_playbook as pb
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"b-vibe/story-workflow/idea-to-vibe"))
import workflow as w


class RadarTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(t.CN).replace(microsecond=0)
        self.doc = {"status_code":0, "active_time":self.now.strftime("%Y-%m-%d %H:%M:%S"),
                    "word_list":[{"word":"甲"},{"word":"乙"}]}

    def load(self, source):
        if source != "douyin":
            raise TimeoutError()
        return self.doc, None

    def test_partial(self):
        data = t.scan(loader=self.load)
        self.assertEqual(set(data["failures"]), {"bili","baidu"})
        self.assertNotIn("rank_gain", data["rows"][0])
        self.doc["word_list"].reverse()
        self.assertNotIn("rank_gain", t.scan(data,loader=self.load)["rows"][0])
        for row in data["rows"]:
            row["observed_at"] = (self.now-timedelta(minutes=10)).isoformat()
        self.assertEqual(t.scan(data,loader=self.load)["rows"][0]["rank_gain"], 1)

    def test_stale_no_fallback(self):
        self.doc["active_time"] = "2020-01-01 10:00:00"
        with self.assertRaises(ValueError):
            t.scan(loader=self.load)

    def test_ranks(self):
        content = [{"isTop":True,"word":"置顶"},{"index":3,"word":"普通"}]
        doc = {"success":True,"data":{"cards":[{"content":[{"content":content}]}]}}
        self.assertEqual([r["rank"] for r in t.parse("baidu",doc,self.now)], [3])
        doc = {"code":0, "timestamp":int(self.now.timestamp()),"list":[{"pos":8,"keyword":"测试"}]}
        self.assertEqual(t.parse("bili",doc,self.now)[0]["rank"],8)
        doc["list"] *= 2
        with self.assertRaises(ValueError):
            t.parse("bili",doc,self.now)

    def test_missing_days(self):
        def get(day):
            if day.day == 1:
                raise OSError()
            return ["烟花","烟花"] if day.day > 14 else []
        data = seasons.compare(date(2026,6,14),years=3,get_day=get)
        self.assertEqual(data["leads"][0]["after_days"],39)
        self.assertEqual(data["leads"][0]["before_days"],0)
        self.assertEqual(len(data["missing_dates"]),3)
        self.assertEqual(seasons.compare(date(2024,2,29),years=2,get_day=get)["status"],"insufficient_history")

    def test_archives(self):
        day = date(2023,1,1)
        raw = f"{day}\n## 抖音热榜\n" + "".join(f"{i}. [标题{i}](https://example.org/)\n" for i in range(1,21))
        self.assertEqual(seasons.parse_day(raw,day)[0],"标题1")
        with self.assertRaises(ValueError):
            seasons.parse_day(raw,date(2024,1,1))

    def test_bridge(self):
        self.assertEqual(pb.advisory("science","reach",None)["status"],"unavailable")
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"test.json"
            dest.write_text("{}")
            with patch.object(pb.subprocess,"check_output",return_value=b"wrong"),self.assertRaises(ValueError):
                pb.prepare(Path(d),dest)
            self.assertEqual(dest.read_text(),"{}")
            self.assertIsNone(pb.catalog(dest))

    def test_workflow(self):
        with tempfile.TemporaryDirectory() as d:
            run=Path(d)
            w.brief_init(run,"工程验证","trend")
            data=t.scan(loader=self.load)
            with patch.object(t,"scan",return_value=data):
                w.radar(run)
            deck=w.read(w.BASE/"fixtures/choices.json")
            deck["cards"]=deck["cards"][:2]
            for card,row in zip(deck["cards"],data["rows"]):
                card.update(kind="factual",subject="science",goal="reach",own_stake="测试",
                            claims=[dict(url="https://example.org",claim="测试",support="仅用于测试")],
                            trend=dict(id=row["id"],observed_at=row["observed_at"],why_today="工程测试"))
            first=deck["cards"][0]
            first["trend"]["rank"]=42
            with self.assertRaises(ValueError):
                w.propose(run,deck)
            del first["trend"]["rank"]
            first["claims"][0]["url"]=t.URL["douyin"]
            with self.assertRaises(ValueError):
                w.propose(run,deck)
            first["claims"][0]["url"]="https://example.org"
            with patch.object(pb,"catalog",return_value=None):
                self.assertEqual(w.propose(run,deck)["stage"],"OWNER_PICK")
            self.assertEqual(first["subject_reference"]["status"],"unavailable")
            self.assertFalse((run/"selected.json").exists())
            with self.assertRaises(ValueError):
                w.radar(run)


if __name__=="__main__":
    unittest.main()
