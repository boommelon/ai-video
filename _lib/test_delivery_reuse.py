"""Regression cases for shared export, review and draft checks. No remote calls."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image
import canvas_delivery as cd
import publish_waymark as pw
from canvas_render import Batch


class Delivery(unittest.TestCase):
    def test_swap_has_right_peaks_but_wrong_audio(self):
        ref = np.zeros((48000, 2))
        for k, start in enumerate((12000, 36000)):
            ref[start:start+240, k] = .5
        times = [.25, .75]
        wrong = np.roll(ref, 24000, axis=0)
        self.assertEqual(cd.event_peaks(ref,times), cd.event_peaks(wrong,times))
        self.assertEqual(len(cd.compare_events(ref*.35,ref,times)),2)
        with self.assertRaisesRegex(ValueError,'differs at 0.25'):
            cd.compare_events(wrong,ref,times)
        with self.assertRaises(ValueError):
            cd.compare_events(ref,ref[:24000],times)
        with self.assertRaises(ValueError):
            cd.compare_events(ref,np.zeros_like(ref),times)

    def test_protect_inputs_and_outputs(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'old.mp4'
            p.write_bytes(b'unchanged')
            for master,preview,replace in [(p,'new',False),(p,p,True),('video','out',True)]:
                with self.assertRaises(ValueError):
                    cd.export_pair('video','mix',master,preview,24,24,replace=replace)
            self.assertEqual(p.read_bytes(),b'unchanged')

    def test_batch_multiletter_and_legacy(self):
        for ids, args in [(['mine'],['mine']),(['A','B'],['AB']),(['A','B'],['A','B'])]:
            batch=Batch(ids,ids,[24]*len(ids),lambda i:[],[0]*len(ids),None,None,None)
            with patch('sys.argv',['render.py','finish',*args]), patch.object(batch,'finish') as call:
                batch.main()
            self.assertEqual([x.args[0] for x in call.call_args_list],ids)

    def test_saved_offline_master_cannot_claim_reference(self):
        with TemporaryDirectory() as d:
            m,p = Path(d)/'missing.mp4',Path(d)/'preview.mp4'
            with patch.object(cd,'decode',return_value=np.ones((48000,2))):
                with self.assertRaisesRegex(ValueError,'both files'):
                    cd.verify_pair(m,p,30,30,[.5],reference=__file__,saved_rows={m:{}})

    def test_export_failure_preserves_previous_cut(self):
        with TemporaryDirectory() as d:
            m,p = Path(d)/'master.mp4', Path(d)/'preview.mp4'
            for f in (m,p):
                f.write_bytes(b'old')
            def fake(*args):
                Path(args[-1]).write_bytes(b'new')
            with patch.object(cd,'run',side_effect=fake), patch.object(cd,'verify_pair',side_effect=ValueError('bad')):
                with self.assertRaisesRegex(ValueError,'bad'):
                    cd.export_pair('v','a',m,p,30,30,copy_audio=True,replace=True)
            self.assertEqual([f.read_bytes() for f in (m,p)],[b'old',b'old'])


class Review(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        out=self.root/'out'
        out.mkdir()
        self.m=out/'film.mp4'
        self.p=out/'film_preview.mp4'
        self.m.write_bytes(b'video')
        self.p.write_bytes(b'preview')
        self.c=out/'cover_bili.jpg'
        Image.new('RGB',(160,90)).save(self.c)
        self.ep=dict(id='film',publish={'bilibili':dict(title='测试',body='正文')})
        self.save()

    def save(self):
        pw.write_json(self.root/'episode.json',self.ep)

    def check(self):
        return pw.preflight_check(self.root,'bilibili')

    def test_snapshot_and_review(self):
        first=self.check()
        self.assertTrue(first['ok'])
        self.ep['require_release_review']=True
        self.save()
        self.assertFalse(self.check()['ok'])
        def sign(snapshot, reviewer='reviewer'):
            pw.record_review(self.root,'bilibili',snapshot,'maker',reviewer,'fixture')
        with self.assertRaises(ValueError):
            sign(first['snapshot'],' Maker ')
        sign(first['snapshot'])
        self.assertEqual(self.check()['review'],'current')
        for path in (self.m,self.p,self.c):
            original=path.read_bytes()
            path.write_bytes(original+b'x')
            self.assertFalse(self.check()['ok'])
            with self.assertRaises(ValueError):
                sign(first['snapshot'])
            path.write_bytes(original)
        self.ep['publish']['bilibili']['body']='新正文'
        self.save()
        self.assertEqual(self.check()['review'],'stale')
        sign(self.check()['snapshot'])
        self.assertTrue(self.check()['ok'])
        self.assertEqual(len(json.loads(pw.review_path(self.root,'bilibili').read_text())['log']),2)

    def test_stale_audit(self):
        audit=dict(status='pass',mp4_sha=pw.sha256_file(self.m),preview_sha=pw.sha256_file(self.p))
        pw.write_json(self.root/'state.json',dict(stages=dict(audit=audit)))
        self.assertTrue(self.check()['ok'])
        self.p.write_bytes(b'new')
        self.assertFalse(self.check()['ok'])
        with self.assertRaises(ValueError):
            pw.record_review(self.root,'bilibili',self.check()['snapshot'],'a','b','fixture')

    def test_transfer_uses_limited_sftp(self):
        with patch.object(pw,'ssh_win'), patch.object(pw.subprocess,'run') as run:
            pw.sync_assets_to_windows(self.check(),True)
        self.assertEqual(run.call_args.args[0][:5],['sftp','-R','2','-B','16384'])
        self.assertEqual(run.call_args.kwargs['input'].count('put "'),4)


class HistoricalFilms(unittest.TestCase):
    """Optional real files. Decode audio only, never write inside a production."""
    def test_encoded_event_swap(self):
        root = Path(__file__).resolve().parents[1]/'b-vibe/b009-minority-glass'
        source = root/'out/minority.mp4'
        if not source.is_file():
            self.skipTest('B009 preview offline')
        events = json.loads((root/'proof/events.json').read_text())
        times = [t/30 for t in events['anchors']]
        ref = cd.decode(source)
        test = ref.copy()
        a, b = [round(t*cd.SR/30) for t in (events['count'][0]['f'],events['hits'][0])]
        w = round(.12*cd.SR)
        test[a-w:a+w], test[b-w:b+w] = ref[b-w:b+w], ref[a-w:a+w]
        self.assertEqual(cd.event_peaks(ref,times,15),cd.event_peaks(test,times,15))
        self.assertEqual(len(cd.compare_events(ref,ref,times)),26)
        for i in (a,b):
            with self.assertRaisesRegex(ValueError,'event audio differs'):
                cd.compare_events(test,ref,[i/cd.SR])


if __name__ == '__main__':
    unittest.main()
