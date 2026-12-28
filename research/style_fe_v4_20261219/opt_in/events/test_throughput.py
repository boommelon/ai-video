import unittest
from throughput import run


class QueueTests(unittest.TestCase):
    def test_bottleneck(self):
        a,b = [run(12,g,1,15,30) for g in (1,3)]
        self.assertEqual(a["events"], b["events"])
        self.assertEqual([i["timeline"][3]["waiting"] for i in (a,b)], [0,8])
        self.assertEqual(b["events"][3]["frame"],59)

    def test_parallel_and_incomplete_last_batch(self):
        r = run(11,3,3,15,30)
        self.assertEqual([e["frame"] for e in r["events"]], [14]*3+[29]*3+[44]*3+[59]*2)
        self.assertEqual([e["source"] for e in r["events"]],[f"box-{i}" for i in range(1,12)])

    def test_mass_balance(self):
        for g in (1,2,5):
            for s in (1,2,5):
                r = run(13,g,s,4,25)
                for row in r["timeline"]:
                    self.assertEqual(sum(row[k] for k in ("waiting","before_gate","completed")),13)
                self.assertEqual(r["timeline"][-1]["completed"],13)

    def test_bad_units(self):
        for x in (0,1.5,False,-1,101):
            with self.assertRaises(ValueError):
                run(x,1,1,15,30)
