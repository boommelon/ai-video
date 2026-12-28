"""Regression cases for shared export, review and draft checks. No remote calls."""
import io
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image
import canvas_delivery as cd
import publish_waymark as pw
from canvas_render import Batch


class Delivery(unittest.TestCase):
    @unittest.skipUnless(shutil.which(cd.audit.FF), 'FFmpeg or imageio-ffmpeg required')
    def test_qa_sheet_uses_actual_frames_even_without_timeline(self):
        import studio
        with TemporaryDirectory() as directory:
            root = Path(directory)
            video = root/'film.mp4'
            cd.run('-f', 'lavfi', '-i', 'color=yellow:s=160x90:r=24',
                   '-frames:v', '12', '-c:v', 'libx264', '-threads', '1', video)
            ep = dict(id='qa', output_mp4='film.mp4', fps=24, _decoded=True)
            sheet = root/'qa.jpg'
            frames = studio._make_contact_sheet(root, ep, sheet)
            self.assertEqual(len(set(frames)), 8)
            self.assertTrue(all(0 <= fr < 12 for fr in frames))
            original = sheet.read_bytes()
            with self.assertRaisesRegex(ValueError, 'fps'):
                studio._make_contact_sheet(root, dict(ep, fps=30), sheet)
            with patch('studio_proof.extract_samples', side_effect=ValueError("missing planned frames")):
                with self.assertRaisesRegex(ValueError, 'missing planned frames'):
                    studio._make_contact_sheet(root, ep, sheet)
            self.assertEqual(sheet.read_bytes(), original)

    @unittest.skipUnless(shutil.which(cd.audit.FF), 'FFmpeg or imageio-ffmpeg required')
    def test_real_pair_rejects_one_frame_late_flash_with_identical_aac(self):
        # All media is synthesized locally. Frame numbers start at zero.
        with TemporaryDirectory(prefix='闪帧 test ') as d:
            root = Path(d)
            source = root/'source.mp4'
            master, preview = str(root/'master.mp4'), str(root/'preview.mp4')
            cd.run('-f', 'lavfi', '-i', "color=s=1080x1920:r=24:d=1,"
                   "drawbox=0:0:iw:ih:white:fill:enable='eq(n,12)'",
                   '-f', 'lavfi', '-i', "aevalsrc='sin(2*PI*1000*t)*(.28+.25*between(t,.5,.505))':s=48000:d=1",
                   '-ac', 2, '-c:a', 'aac', '-b:a', '192k', '-c:v', 'libx264',
                   '-preset', 'ultrafast', '-threads', 2, source)
            rows = cd.export_cut(source, source, 24, 24, folder=root, proof=root,
                                 copy_audio=True, times=[.5])
            levels = json.loads((root/'levels.json').read_text())
            for version in ('master', 'preview'):
                peak, = levels[version]['peaks']
                self.assertEqual(peak['time'], .5)
                self.assertLess(abs(peak['offset_ms']), 10)
                self.assertEqual(levels[version]['matches'][0]['similarity'], 1.)
            self.assertEqual(levels['preview']['picture']['frames'], 24)
            self.assertEqual(rows[preview]['picture']['size'], [90, 160])
            offline = root/'archived.mp4'
            saved = {offline: rows[master], preview: rows[preview]}
            check = cd.verify_pair(offline, preview, 24, 24, saved_rows=saved)
            self.assertEqual(check[preview]['picture']['frames'], 0)

            late = root/'late.mp4'
            cd.run('-i', preview, '-vf', "drawbox=0:0:iw:ih:black:fill:enable='eq(n,12)',"
                   "drawbox=0:0:iw:ih:white:fill:enable='eq(n,13)'",
                   '-c:v', 'libx264', '-threads', 2, '-c:a', 'copy', '-movflags', '+faststart', late)
            # Same count, timestamps, loudness, size limits and AAC pass in isolation.
            cd.check_pair(rows[master], cd.inspect_file(late, 24, 24, [.5]), late, 24, 24, (540, 960))
            with self.assertRaisesRegex(ValueError, 'picture differs at frame 12 '):
                cd.verify_pair(master, late, 24, 24, [.5])

    def test_event_json_must_belong_to_this_clock_before_encoding_or_checking(self):
        with TemporaryDirectory() as d:
            path = Path(d)/'events.json'
            for mode, entry in [('export', 'export_pair'), ('check', 'verify_pair')]:
                args = ['canvas_delivery.py', mode, 'master', 'preview',
                        '--fps', '24', '--frames', '216', '--events', str(path)]
                if mode == 'export':
                    args.extend(['--video', 'v', '--mix', 'a'])
                with (patch('sys.argv', args), patch.object(cd, entry, return_value={}) as call,
                      patch('sys.stdout', new_callable=io.StringIO)):
                    for meta in ({}, {'fps': 24}, {'frames': 216}, {'fps': 24, 'frames': 216}):
                        path.write_text(json.dumps(dict(anchors=[94], **meta)), encoding='utf-8-sig')
                        cd.main()
                        self.assertEqual(call.call_args.kwargs['times'], [94/24])
                    self.assertEqual(call.call_count, 4)
                    call.reset_mock()
                    for bad, field in [({'fps': 30}, 'fps'), ({'frames': 222}, 'frames'),
                                       ({'anchors': [216]}, 'anchor'), ({'anchors': [True]}, 'anchor')]:
                        path.write_text(json.dumps({'anchors': [94], **bad}))
                        with patch('sys.stderr', new_callable=io.StringIO) as err, self.assertRaises(SystemExit):
                            cd.main()
                        self.assertIn(field, err.getvalue().split('error:')[-1])
                    call.assert_not_called()

    @unittest.skipUnless(shutil.which(cd.audit.FF), 'FFmpeg or imageio-ffmpeg required')
    def test_normalized_mix_keeps_partial_last_block_on_sample_clock(self):
        from scipy.io import wavfile
        # 9.25s ends between loudnorm's blocks. Decoded sample count alone
        # missed a +55ms PTS error on the 222-frame short edit.
        samples = 444000
        with TemporaryDirectory() as d:
            src, dest = Path(d)/"mix.wav", Path(d)/"audio.m4a"
            pcm = np.random.default_rng(0).normal(0, .05, (samples, 2)).astype("float32")
            pcm[192000:192480] *= 3
            wavfile.write(src, cd.SR, pcm)
            cd.normalize_mix(src, dest, 222, 24)
            log = cd.run("-v", "error", "-copyts", "-i", dest, "-c", "copy",
                         "-f", "framecrc", "-").stdout.decode().splitlines()
            last = next(line for line in reversed(log) if line and not line.startswith("#"))
            pts, duration = map(int, last.split(",")[2:4])
            self.assertLess(abs(pts + duration - samples), 1024)
            self.assertTrue(samples <= len(cd.decode(dest)) < samples + 1024)

    def test_picture_checks_chroma_and_each_frame(self):
        from subprocess import CompletedProcess

        def compare(log):
            with patch.object(cd, 'run', return_value=CompletedProcess([], 0, stdout=log)):
                return cd.compare_picture('big', 'small', 2, 24, (960, 540))

        first = b'n:1 mse_y:0.00 mse_u:0.00 mse_v:0.00\n'
        with self.assertRaisesRegex(ValueError, 'compared 1 decoded frames'):
            compare(first)
        with self.assertRaisesRegex(ValueError, 'picture differs at frame 1 '):
            compare(first+b'n:2 mse_y:0.00 mse_u:0.00 mse_v:400.00\n')
        result = compare(first+b'n:2 mse_y:0.25 mse_u:1.00 mse_v:4.00\n')
        self.assertEqual((result['size'], result['worst_frame'], result['max_rmse']), ([160, 90], 1, 2))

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
