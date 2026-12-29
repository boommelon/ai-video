"""Calibration clips for the actual A-line edit path, no project media."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image
import numpy as np
import camera_engine as ce


def fixture(root, name, frames, size=(320, 180), fps=30):
    """Single-frame event, late reaction, and two edge markers on the same clock."""
    w, h = size
    path = root / name
    pattern = ('color=0x183044:s=%dx%d:r=%d,' % (w, h, fps)
               + "drawbox=x=0:w=iw/10:h=ih:c=red:t=fill,"
               + "drawbox=x=iw*0.9:w=iw/10:h=ih:c=blue:t=fill,"
               + "drawbox=x=iw/3:y=ih/3:w=iw/3:h=ih/3:c=white:t=fill:enable='eq(n,7)+eq(n,126)'")
    subprocess.run([ce.FF, '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', pattern,
                    '-frames:v', str(frames), '-threads', '1', '-c:v', 'libx264', '-crf', '12',
                    str(path)], check=True)
    return path


def decode(path):
    raw = subprocess.check_output([ce.FF, '-nostdin', '-v', 'error', '-threads', '1',
                                   '-i', str(path), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
    return np.frombuffer(raw, np.uint8).reshape(-1, 180, 320, 3)


class FootageTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.base = self.root / 'base.mp4'
        self.out = self.root / 'result.mp4'
        self.tl = self.root / 'timeline.json'
        subprocess.run([ce.FF, '-nostdin', '-v', 'error', '-f', 'lavfi', '-i',
                        'color=gray:s=320x180:r=30', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=mono',
                        '-t', '5', '-threads', '1', '-c:v', 'libx264', '-c:a', 'aac',
                        str(self.base)], check=True)
        self.tl.write_text(json.dumps(dict(width=320, height=180, fps=30, durationSec=5, cues=[])))

    def compose(self, *edits):
        sheet = self.root / 'sheet.json'
        sheet.write_text(json.dumps(dict(duration=5, edits=[
            dict(foley='click', action='wide') | edit for edit in edits])))
        ce.render(self.base, self.out, self.tl, sheet=sheet)
        return decode(self.out)

    def test_late_and_one_frame_events_survive_on_local_clock(self):
        clip = fixture(self.root, '原 片.mp4', 135)
        frames = self.compose(dict(t=.2, end=4.7, clip=clip.name))
        self.assertEqual(len(frames), 150)
        self.assertEqual(np.where(frames[:, 90, 160, 1] > 220)[0].tolist(), [13, 132])

    def test_both_edges_in_both_panels_and_portrait_proportions(self):
        wide = fixture(self.root, 'landscape.mp4', 30)
        tall = fixture(self.root, 'portrait.mp4', 30, (90, 180))
        frames = self.compose(dict(t=0, end=1, action='vs', left_clip=wide.name, right_clip=tall.name),
                              dict(t=1, end=2, clip=tall.name))
        for x in (6, 200):
            self.assertGreater(frames[5, 90, x, 0], 200)
        for x in (151, 281):
            self.assertGreater(frames[5, 90, x, 2], 200)
        self.assertLess(frames[5, 15, 80, 1], 45)  # padded above the landscape panel
        self.assertGreater(frames[35, 90, 119, 0], 200)
        self.assertGreater(frames[35, 90, 200, 2], 200)
        self.assertLess(frames[35, 90, 109, 0], 45)

    def test_restart_same_source_and_match_non_integer_start(self):
        clip = fixture(self.root, 'repeat.mp4', 30)
        frames = self.compose(*(dict(t=t, end=t + .3, clip=clip.name) for t in (.01, .31)))
        self.assertEqual(np.where(frames[:, 90, 160, 1] > 220)[0].tolist(), [8, 17])

    def test_native_in_points_with_the_same_footage_in_both_panels(self):
        clip = fixture(self.root, 'twice.mp4', 140)
        frames = self.compose(dict(t=0, end=.5, left_clip=clip.name, right_clip=clip.name,
                                   left_start_frame=3, right_start_frame=119),
                              dict(t=.5, end=.8, clip=clip.name, src_start_frame=125))
        self.assertEqual(np.where(frames[:15, 90, 80, 1] > 220)[0].tolist(), [4])
        self.assertEqual(np.where(frames[:15, 90, 240, 1] > 220)[0].tolist(), [7])
        self.assertEqual(np.where(frames[15:, 90, 160, 1] > 220)[0].tolist(), [1])
        existing = self.out.read_bytes()
        with self.assertRaisesRegex(ValueError, "only 140"):
            self.compose(dict(t=0, end=.4, clip=clip.name, src_start_frame=129))
        for bad in (True, -1, .5):
            with self.assertRaisesRegex(ValueError, "src_start_frame"):
                self.compose(dict(t=0, end=.4, clip=clip.name, src_start_frame=bad))
        different = fixture(self.root, 'at24.mp4', 24, fps=24)
        with self.assertRaisesRegex(ValueError, "fps"):
            self.compose(dict(t=0, end=.4, clip=different.name, src_start_frame=1))
        self.assertEqual(existing, self.out.read_bytes())

    def test_titles_do_not_replace_authored_footage(self):
        wide = fixture(self.root, 'wide.mp4', 30)
        tall = fixture(self.root, 'tall.mp4', 30, (90, 180))
        frames = self.compose(dict(t=0, end=1, action='vs', title='对比',
                                   left_clip=wide.name, right_clip=tall.name),
                              dict(t=1, end=2, action='terminal', title='原片', clip=tall.name),
                              dict(t=2, end=3, action='zoom', title='细节', focus=[.4, .3]))
        self.assertEqual(len(frames), 150)
        for x in (80, 240):
            self.assertEqual(np.flatnonzero(frames[:, 90, x, 1] > 220).tolist(), [7])
        self.assertGreater(frames[5, 90, 6, 0], 200)
        self.assertLess(frames[5, 90, 168, 0], 45)
        self.assertGreater(frames[37, 90, 160, 1], 220)
        self.assertGreater(frames[60, 0, 0, 0], 220)
        # The source includes a silent audio stream. The existing mix adds a click at the cut.
        raw = subprocess.check_output([ce.FF, '-nostdin', '-v', 'error', '-i', str(self.out),
                                       '-map', '0:a:0', '-ac', '1', '-ar', '48000', '-f', 's16le', '-'])
        self.assertGreater(np.abs(np.frombuffer(raw, '<i2')[48000:49000]).max(), 100)

    def test_only_explicit_storyboard_uses_legacy_assets(self):
        def read(name, size):
            requested.append(name)
            return Image.new('RGB', size)

        base = Image.new('RGB', (ce.W, ce.H))
        requested = []
        edit = dict(t=0, end=1, action='vs', title='对比')
        ce.scene(edit, 0, base, self.root, read)
        self.assertEqual(requested, [])
        ce.scene(edit, 0, base, self.root, read, legacy=True)
        self.assertEqual(requested, ['EvidenceVS.mp4'])
        requested.clear()
        ce.scene(dict(edit, clip='authored.mp4'), 0, base, self.root, read, legacy=True)
        ce.scene(dict(edit, left_clip='a.mp4', right_clip='b.mp4'), 0, base, self.root, read, legacy=True)
        self.assertEqual(requested, ['authored.mp4', 'a.mp4', 'b.mp4'])

    def test_no_source_audio_stays_silent(self):
        silent = fixture(self.root, 'silent.mp4', 150)
        meta = json.loads(self.tl.read_text())
        self.tl.write_text(json.dumps(dict(meta, hasAudio=False)))
        ce.render(silent, self.out, self.tl)
        self.assertEqual(len(decode(self.out)), 150)
        probe = subprocess.run([ce.FF, '-nostdin', '-v', 'error', '-i', str(self.out),
                                '-map', '0:a:0', '-c', 'copy', '-f', 'null', '-'], capture_output=True)
        self.assertNotEqual(probe.returncode, 0)
        self.assertIn(b'matches no streams', probe.stderr)
        self.tl.write_text(json.dumps(dict(meta, hasAudio=True)))
        with self.assertRaisesRegex(ValueError, 'hasAudio'):
            ce.render(silent, self.out, self.tl)

    def test_non_rgb_or_wrong_size_aborts_before_publishing(self):
        for invalid in (Image.new('RGB', (160, 90)), Image.new('RGBA', (320, 180))):
            with patch.object(ce, 'scene', side_effect=[Image.new('RGB', (320, 180)), invalid]):
                with self.assertRaisesRegex(ValueError, 'F1.*RGB.*320x180'):
                    self.compose(dict(t=0, end=1))
            self.assertFalse(self.out.exists())
            self.assertFalse(self.out.with_suffix('.edl.json').exists())

    def test_preview_uses_actual_source_and_leaves_delivery_untouched(self):
        ce.render(self.base, self.out, self.tl, preview=True)
        with Image.open(self.root / 'gate.jpg') as image:
            for x in (300, 900):
                for y in (169, 507):
                    self.assertGreater(image.getpixel((x, y))[1], 60)
        self.assertFalse(self.out.exists())
        self.assertFalse(self.out.with_suffix('.edl.json').exists())

    def test_partial_comparison_is_not_a_valid_split(self):
        with self.assertRaisesRegex(ValueError, 'right_clip'):
            self.compose(dict(t=0, end=1, action='vs', left_clip='only-one-side.mp4'))
        self.assertFalse(self.out.exists())

    def test_short_source_fails_and_preserves_old_output_and_edit_list(self):
        short = fixture(self.root, 'short.mp4', 29)
        edl = self.out.with_suffix('.edl.json')
        for path in (edl, self.out):
            path.write_bytes(b'old')
        with self.assertRaisesRegex(ValueError, 'short.mp4.*29'):
            self.compose(dict(t=1, end=2, clip=short.name))
        for path in (edl, self.out):
            self.assertEqual(path.read_bytes(), b'old')


if __name__ == '__main__':
    unittest.main()
