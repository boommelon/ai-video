"""Audio coverage and failure isolation across the three shared export entry points."""
import json
import unittest
import wave
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import canvas_delivery as cd
from media_tools import publish_files


class DeliveryCommit(unittest.TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory(prefix='交付 回滚 '))))
        Path('out').mkdir()

    def wav(self, samples):
        with wave.open('film.wav', 'wb') as f:
            f.setparams((2, 2, cd.SR, samples, 'NONE', 'NONE'))
            f.writeframes(bytes(samples*4))

    def test_short_mix_rejected_at_every_entry_before_encoding(self):
        with patch.object(cd, 'run') as run:
            for samples in (48000, 95999):
                self.wav(samples)
                for call in (lambda: cd.normalize('film', 60, 30),
                             lambda: cd.export_pair('v', 'film.wav', 'm.mp4', 'p.mp4', 60, 30),
                             lambda: cd.deliver('film', 60, 30, [0], 0, [.25]),
                             lambda: cd.export_cut('v', 'film.wav', 60, 30)):
                    with self.assertRaisesRegex(ValueError, f'short mix: {samples}'):
                        call()
            self.wav(96000)
            src = Path('film.wav')
            src.write_bytes(src.read_bytes()[:-1])
            with self.assertRaisesRegex(ValueError, 'truncated WAV'):
                cd.normalize('film', 60, 30)
            run.assert_not_called()

    def test_long_mix_is_trimmed_and_exact_mix_is_untouched(self):
        for samples, expected in ((96000, 'loudnorm='), (96100, 'atrim=end_sample=96000,loudnorm=')):
            self.wav(samples)
            with patch.object(cd, 'run', side_effect=RuntimeError('measuring')) as run:
                with self.assertRaisesRegex(RuntimeError, 'measuring'):
                    cd.normalize('film', 60, 30)
                args = run.call_args.args
                self.assertTrue(args[args.index('-af')+1].startswith(expected))

    def test_aac_clock_needs_full_coverage_even_with_decoder_padding(self):
        log = """#tb 0: 1/30
#media_type 0: video
#dimensions 0: 960x540
#tb 1: 1/48000
#media_type 1: audio
#sample_rate 1: 48000
#channel_layout_name 1: stereo
0, 0, 0, 1
1, 0, 0, 1024
1, 1024, 1024, """
        with self.assertRaisesRegex(ValueError, 'audio duration'):
            cd.packet_clock(log+'575', 1, 30)
        for tail in ('576', '1024'):
            cd.packet_clock(log+tail, 1, 30)

    @staticmethod
    def encode(*args):
        Path(args[-1]).write_bytes(b'new')

    @staticmethod
    def verified(big, small, *args, **kwargs):
        return {k: {'lufs': -14, 'tp': -2, 'bytes': 3, 'sha256': 'test', 'peaks': []} for k in (big, small)}

    def test_canvas_validates_sheet_before_commit_and_keeps_custom_cover(self):
        paths = [Path(x) for x in ('out/film.mp4', 'out/film_master.mp4', 'film.m4a',
                                   'out/film.mp3', 'out/film_sheet.jpg', 'out/film.jpg',
                                   'out/film_audit.json')]
        for p in paths:
            p.write_bytes(b'old')

        def stills(base, n, fps, marks, cover):
            Path(base+'_sheet.jpg').write_bytes(b'new')
            if cover >= 0:
                Path(base+'.jpg').write_bytes(b'new')
                raise ValueError('repeated frames over 0.4s')
            return 1

        with (patch.object(cd, 'run', self.encode), patch.object(cd, 'verify_pair', self.verified),
              patch.object(cd, 'stills', stills)):
            with self.assertRaisesRegex(ValueError, 'repeated frames'):
                cd.deliver('film', 24, 24, [0], 0, [.25], audio='approved.mp4')
            self.assertTrue(all(p.read_bytes() == b'old' for p in paths))
            rows = cd.deliver('film', 24, 24, [0], -1, [.25], audio='approved.mp4')
            self.assertEqual(json.loads(paths[-1].read_text()), rows)
            self.assertEqual(rows['out/film.mp4']['longest_repeat_frames'], 1)
            self.assertEqual(paths[-2].read_bytes(), b'old')
            self.assertTrue(all(p.read_bytes() == b'new' for p in paths[:-2]))

    def test_cut_listen_failure_does_not_replace_media(self):
        paths = [Path(x) for x in ('out/master.mp4', 'out/preview.mp4',
                                   'proof/final.mp3', 'proof/levels.json')]
        Path('proof').mkdir()
        for p in paths:
            p.write_bytes(b'old')

        def encode(*args):
            self.encode(*args)
            if Path(args[-1]).suffix == '.mp3':
                raise RuntimeError('listen encode failed')

        with (patch.object(cd, 'run', encode), patch.object(cd, 'verify_pair', self.verified),
              self.assertRaisesRegex(RuntimeError, 'listen encode')):
            cd.export_cut('v', 'a', 24, 24, copy_audio=True, replace=True)
        self.assertTrue(all(p.read_bytes() == b'old' for p in paths))

    def test_late_move_failure_restores_existing_and_removes_only_new_files(self):
        work = Path('out/tmp')
        work.mkdir()
        staged = {Path('out')/name: work/name for name in ('master', 'sheet', 'preview')}
        for dest, src in staged.items():
            if dest.name != 'sheet':
                dest.write_bytes(b'old')
            src.write_bytes(b'new')
        original = Path.replace

        def fail_once(src, dst):
            if src == work/'preview':
                raise PermissionError('locked')
            return original(src, dst)

        with patch.object(Path, 'replace', fail_once), self.assertRaises(PermissionError):
            publish_files(staged, replace=True)
        self.assertFalse(Path('out/sheet').exists())
        self.assertEqual(Path('out/master').read_bytes(), b'old')
        self.assertEqual(Path('out/preview').read_bytes(), b'old')


if __name__ == '__main__':
    unittest.main()
