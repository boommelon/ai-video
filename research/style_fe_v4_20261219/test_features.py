"""Lightweight, offline data contracts, no rendering or media reads."""
from pathlib import Path
from collections import Counter
import csv
import tempfile
import unittest
import numpy as np

import attacks
import build
import probe


class FeatureContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.v = build.records()
        cls.by_key = {r['key']:r for r in cls.rows}
        cls.stats = build.load(build.HERE/'summary.json')

    def test_joins(self):
        self.assertEqual((len(self.by_key),len(self.rows)),(176,176))
        self.assertEqual(Counter((r['v3'],bool(r['favorite'])) for r in self.rows),
                         {(True,False):170,(True,True):2,(False,True):4})
        pendulum = self.by_key['dy:7712047656524897506']
        self.assertEqual((pendulum['composition']['code'],pendulum['favorite']['hypothesis'][1]),('i','b'))

    def test_never_invent_observations(self):
        self.assertTrue(all(r['blind'] is None for r in self.rows))
        for r in self.rows:
            if not r['v3']:
                self.assertIsNone(r['dynamics']['opening'])
                self.assertIsNone(r['dynamics']['code'])
                self.assertIsNone(r['source_sha256'])
            elif r['dynamics']['legacy']['cuts_per_min']==0:
                self.assertIsNone(r['dynamics']['legacy']['cut_on_beat'])

    def test_disallow_ambiguous_ids_and_tags(self):
        r = {'id':'same','assets':{'video_path':'test'}}
        for fn in (probe.manifest, build.index):
            with self.assertRaises(ValueError):
                fn([r,r])
        with self.assertRaises(ValueError):
            build.checked(('red','b','p'))

    def test_surface_has_no_vote(self):
        before = build.coverage(self.rows)
        self.assertEqual(before, build.coverage([dict(r,surface={"material":r['key']},atlas=100) for r in self.rows]))
        self.assertEqual(sum(n for *_,n in before),163)
        self.assertEqual(sum(bool(n) for *_,n in before),89)
        self.assertIn(('t','b','p',0),before)

    def test_same_signature_distinct_arguments(self):
        a, b = [self.by_key['bili:'+i] for i in ['BV1C88izYE8d','BV1Krao6WEMR']]
        self.assertEqual(a['atlas'],b['atlas'])
        self.assertEqual(build.signature(a),build.signature(b))
        self.assertNotEqual(a['filmstrip'][1],b['filmstrip'][1])

    def test_digests_and_screening(self):
        self.assertFalse(build.content_groups(self.rows))
        a = self.rows[0]
        self.assertEqual(build.content_groups([a,dict(a,key="dy:alias")]),[[a['key'],"dy:alias"]])
        pairs = build.distances(self.v)
        self.assertEqual(len(pairs),172*171//2)
        self.assertEqual([n for n,_,_ in pairs if n<=64],[32,38,58])
        for n,x,y in pairs[:3]:
            for k in (x,y):
                self.assertIsNotNone(self.by_key['bili:'+k]['filmstrip'])

    def test_native_rate(self):
        self.assertIsNone(probe.sampling_rate(float('nan')))
        self.assertIsNone(probe.sampling_rate(0))
        self.assertEqual(probe.sampling_rate(29.97),6)
        self.assertEqual(self.v['BV1sMAxe5E4M']['frame_indices'],list(range(40)))
        self.assertEqual(self.stats['samples_by_hz'],{'6':171,'5':1})

    def test_source_verification(self):
        v = next(iter(self.v.values()))
        with self.assertRaisesRegex(ValueError,'mismatch'):
            build.measured(v,{'source_sha256':'other'})
        with self.assertRaisesRegex(ValueError,'sampling'):
            build.measured(dict(v,frame_indices=[0,0]),{'source_sha256':v['source_sha256']})

    def test_audio_detector(self):
        tone = np.zeros((9600,2))
        self.assertEqual(attacks.detect(tone)['attacks_ms'],[])
        tone[1920:3840] = 0.5
        self.assertEqual(attacks.detect(tone)['attacks_ms'],[40])
        self.assertIn('error',attacks.detect(tone[:900]))

    def test_peak_lags_never_count_silence(self):
        delta = [(1,0),(1,.5),(1,.5),(1,0)]
        audio = {'window_ms':8000,'attacks_ms':[260]}
        args = delta, [0,5,10,15,20],30
        self.assertEqual(build.peaks(*args,audio),[dict(mid_ms=250,lag_ms=10)])
        self.assertIsNone(build.peaks(*args,dict(audio,attacks_ms=[]))[0]['lag_ms'])
        self.assertEqual(self.stats["near"]["100"],self.stats["shifted_100ms"]["0"])

    def test_csv_lookup(self):
        with (build.HERE/'coverage.csv').open(encoding="utf8") as f:
            cube = list(csv.DictReader(f))
        self.assertEqual(len(cube),768)
        for cell in cube:
            keys = cell['keys'].split()
            self.assertEqual(len(keys),int(cell['count']))
            for k in keys:
                self.assertEqual(build.signature(self.by_key[k]),tuple(cell[n] for n in build.TAGS))

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td)
            build.build(dest)
            self.assertEqual(len(list(dest.iterdir())),6)
            for file in dest.iterdir():
                self.assertEqual(file.read_bytes(),(build.HERE/file.name).read_bytes(),file.name)

    def test_schema(self):
        try:
            from jsonschema import Draft202012Validator as Validator
        except ImportError:
            self.skipTest('optional jsonschema validator absent')
        spec = build.load(build.HERE/'schema.json')
        Validator.check_schema(spec)
        validator = Validator(spec)
        for row in self.rows:
            validator.validate(row)
        self.assertFalse(validator.is_valid(dict(self.rows[0],score=1)))
        self.assertFalse(validator.is_valid(dict(self.rows[0],v3=False)))


if __name__ == '__main__':
    unittest.main()
