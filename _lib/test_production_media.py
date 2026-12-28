"""Tiny disposable frame markers verify native trims and shot-local overlays."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

if __package__:
    from . import production_media as media
    from .framing import plan_framing
else:
    import production_media as media
    from framing import plan_framing


class MarkerFixture:
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix='合片 ')))
        self.source = self.root / '原 标记.mp4'
        self.dest = self.root / 'assembled.mp4'
        self.size = (64, 36)
        colors = [16, 65, 110, 153, 194, 240]
        data = b''.join(bytes([v])*(64*36*3) for v in colors)
        subprocess.run([media.find_ffmpeg(), '-nostdin', '-v', 'error', '-filter_threads', '1',
                        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '64x36', '-framerate', '24',
                        '-i', 'pipe:0', '-threads', '1', '-c:v', 'libx264', '-crf', '10',
                        '-pix_fmt', 'yuv420p', str(self.source)], check=True, input=data)
        self.shot = dict(shot_id='a',src_clip=self.source.name,src_clip_id=media.digest(self.source),
                         src_start_frame=3,duration_frames=3)
        self.board = dict(fps=24,aspect_ratio='16:9',shots=[self.shot])


class Picture(MarkerFixture, unittest.TestCase):
    def render(self, **options):
        return media.render_picture(self.board,self.root,self.dest,self.size,**options)

    def test_framing_tracks_new_aspect_then_places_fixed_layer_on_matte(self):
        marked = self.root / 'edges.mp4'
        subprocess.run([media.find_ffmpeg(), '-nostdin', '-v', 'error', '-filter_threads', '1',
                        '-i', str(self.source), '-vf', 'drawbox=0:0:16:36:red:fill,drawbox=48:0:16:36:blue:fill',
                        '-threads', '1', '-c:v', 'libx264', '-crf', '10', str(marked)], check=True)
        self.shot.update(src_clip=marked.name, src_clip_id=media.digest(marked))
        image = self.root / 'caption.png'
        Image.new('RGBA', (12, 8), 'lime').save(image)
        layer = dict(file=image.name, sha256=media.digest(image), frame=1, end_frame_exclusive=2, x=.5, y=.125)
        self.board['shots'].append(dict(self.shot, shot_id='b', src_start_frame=1, post_layers=[layer]))
        self.size = (36, 64)
        with self.assertRaisesRegex(ValueError, 'aspect_ratio'):
            self.render()  # No implicit reframing.
        frames = [[dict(id='actor', box=[0,0,16,36])], [], [dict(id='actor', box=[48,0,64,36])]]
        frames += [[dict(id='both', box=[0,0,64,36])]] * 3
        plan = plan_framing(dict(source=[64,36], target=self.size, frames=frames, max_pan=32, cuts=[3]))
        self.assertEqual(self.render(framing=plan), 6)
        with media.frames_at_rate(self.dest, self.size, 24, native_start=0) as read:
            # First shot pans from the red edge to blue. Native source frame 4 is gray 194.
            self.assertGreater(read().getpixel((18,32))[0], 220)
            self.assertAlmostEqual(read().getpixel((18,32))[1], 194, delta=8)
            self.assertGreater(read().getpixel((18,32))[2], 220)
            # The camera does not restart on the cut. Both edges fit; the layer clock restarts.
            for f, value in enumerate((65,110,153)):
                frame = read()
                self.assertAlmostEqual(frame.getpixel((18,32))[1], value, delta=8)
                self.assertGreater(frame.getpixel((4,32))[0], 215)
                self.assertGreater(frame.getpixel((32,32))[2], 215)
                self.assertAlmostEqual(frame.getpixel((18,8))[1], 255 if f==1 else 0, delta=8)
                self.assertLess(max(frame.getpixel((18,56))), 8)
            self.assertIsNone(read())

    def test_framing_rejects_unusable_plans_and_wrong_native_geometry(self):
        self.size = (36, 64)
        plan = plan_framing(dict(source=[64,36], target=self.size, frames=[[],[],[]]))
        views = plan['views']
        for invalid in (dict(ok=False), dict(target=[72,128]), dict(source=[36,64]), dict(views=views[1:]),
                        dict(views=views + views), dict(views=[dict(views[0], z=0)] + views[1:]),
                        dict(views=views[:2] + [dict(views[2], cy=float('nan'))])):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, 'framing'):
                self.render(framing=dict(plan, **invalid))
            self.assertFalse(self.dest.exists())
        wrong = plan_framing(dict(source=[128,72], target=self.size, frames=[[],[],[]]))
        with self.assertRaisesRegex(ValueError, 'F0 size 64x36'):
            self.render(framing=wrong)
        self.board['fps'] = 30
        with self.assertRaisesRegex(ValueError, '时间戳'):
            self.render(framing=plan)
        self.assertFalse(self.dest.exists())

    def test_trim_before_scale_and_local_one_frame_overlay(self):
        image = self.root/'marker.png'
        Image.new('RGBA',(16,12),'red').save(image)
        layer = dict(file=image.name,sha256=media.digest(image),frame=1,end_frame_exclusive=2,x=.5,y=.5)
        self.board['shots'].append(dict(self.shot,shot_id='b',src_start_frame=1,post_layers=[layer]))
        self.size=(128,72)
        self.assertEqual(self.render(),6)
        # Even an unrelated delivery rate must not alter native source order.
        with media.frames_at_rate(self.dest,self.size,60,native_start=0) as read:
            for f,exp in enumerate([153,194,240,65,110,153]):
                frame = read()
                self.assertAlmostEqual(frame.getpixel((8,8))[0],exp,delta=6)
                rgb = frame.getpixel((64,36))
                if f==4:
                    self.assertGreater(rgb[0],220)
                    self.assertLess(rgb[1],30)
                else:
                    self.assertAlmostEqual(rgb[1],exp,delta=6)
            self.assertIsNone(read())

    def test_native_start_is_opt_in(self):
        with media.frames_at_rate(self.source,self.size,48,count=4) as read:
            for value in [16,16,65,65]:
                self.assertAlmostEqual(read().getpixel((4,4))[0],value,delta=6)
        with self.assertRaises(ValueError), media.frames_at_rate(self.source,self.size,48,native_start=-1):
            self.fail('invalid start reached decoder')

    def test_no_layers_and_preserve_existing_file(self):
        self.assertEqual(self.render(),3)
        original = media.digest(self.dest)
        with self.assertRaises(ValueError):
            self.render()
        self.assertEqual(media.digest(self.dest),original)

    def test_wrong_clock_or_invalid_range_refused_before_encode(self):
        for invalid in (dict(src_start_frame=4),dict(src_start_frame=False),dict(duration_frames=0),
                        dict(src_clip_id='0'*64),dict(src_clip=str(self.source)),dict(post_layers=None)):
            self.board['shots']=[dict(self.shot,**invalid)]
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                self.render()
            self.assertFalse(self.dest.exists())
        self.board.update(fps=30,shots=[self.shot])
        with self.assertRaisesRegex(ValueError,'时间戳'):
            self.render()
        self.assertFalse(self.dest.exists())

    def test_changed_source_during_assembly_cannot_pass(self):
        with patch.object(media,'digest',side_effect=[self.shot['src_clip_id'],'0'*64]):
            with self.assertRaisesRegex(ValueError,'source changed'):
                self.render()


if __name__=='__main__':
    unittest.main()
