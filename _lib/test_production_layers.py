"""Static synthetic pixels only. No browser or external assets."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

if __package__:
    from .production_layers import compose, prepare
else:
    from production_layers import compose, prepare


class Layers(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.base = Image.new("RGB", (8, 6), "black")
        self.item = self.create("标记.png", (255, 0, 0, 128))

    def create(self, name, color, mode="RGBA", size=(2, 2)):
        path = self.root / name
        Image.new(mode, size, color).save(path)
        return dict(file=name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    frame=2, end_frame_exclusive=4, x=.5, y=.5)

    def test_interval_geometry_and_cache(self):
        with patch.object(Image, "open", wraps=Image.open) as load:
            for f in [1, 2, 3, 4, 2]:
                frame = compose(self.base, [self.item], f, self.root)
                self.assertEqual(frame.getpixel((3,2)), (128,0,0) if f in (2,3) else (0,0,0))
                self.assertEqual(frame.getpixel((2,2)), (0,0,0))
                self.assertIsNot(frame, self.base)
            self.assertEqual(load.call_count, 1)
        self.assertIsNone(self.base.getbbox())

    def test_order_transparency_and_exact_edges(self):
        blue = self.create("blue.png", (0,0,255,255))
        base = Image.new("RGBA", self.base.size)
        self.assertEqual(compose(base, [self.item], 2, self.root).getpixel((3,2)), (255,0,0,128))
        self.assertEqual(compose(base, [blue,self.item], 2, self.root).getpixel((3,2)), (128,0,127,255))
        self.assertEqual(compose(base, [self.item,blue], 2, self.root).getpixel((3,2)), (0,0,255,255))
        right = dict(blue, x=7/8, y=5/6)
        self.assertEqual(compose(base, [right], 2, self.root).getbbox(), (6,4,8,6))
        self.assertIsNone(base.getbbox())

    def test_replacement_fails_digest_but_prepared_pass_is_stable(self):
        layers = prepare([self.item], self.root, self.base.size, frames=4)
        self.create(self.item["file"], (0,255,0,128))
        with self.assertRaisesRegex(ValueError, "sha256"):
            compose(self.base, [self.item], 2, self.root)
        with patch.object(Image, "open", side_effect=AssertionError):
            self.assertEqual(compose(self.base, layers, 2, self.root).getpixel((3,2)), (128,0,0))
        with self.assertRaises(ValueError):
            compose(self.base, layers, 4, self.root)
        with self.assertRaises(ValueError):
            compose(Image.new("RGB",(10,10)), layers, 2, self.root)

    def test_validation_also_applies_to_offscreen_times(self):
        for change in (dict(x=0),dict(x=1),dict(y=.01),dict(x=float("nan")),dict(y=True),
                       dict(file="../other.png"),dict(file=str(self.root/"标记.png")),
                       dict(file="missing.png"),dict(sha256="A"*64),dict(frame=False),
                       dict(frame=2.),dict(end_frame_exclusive=2),dict(extra=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                compose(self.base, [dict(self.item, **change)], 0, self.root)
        for item in (self.create("rgb.png","red","RGB"),self.create("oversize.png","red",size=(9,2))):
            with self.assertRaises(ValueError):
                compose(self.base,[item],2,self.root)
        with self.assertRaises(ValueError):
            prepare([self.item], self.root, self.base.size, frames=3)


if __name__ == "__main__":
    unittest.main()
