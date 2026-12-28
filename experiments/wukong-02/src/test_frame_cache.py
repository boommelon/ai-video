"""Offline checkpoint tests. No browser or image decoder required."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from frame_cache import FrameCache


class FrameCacheTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="断点 预演 ")))
        self.recipe = {
            "scripts": {"shot.js": "a", "exchange.js": "b"},
            "clock": {"contact": 108},
            "renderer": "render-v1",
            "width": 360,
            "height": 640,
            "browser": "1",
            "gpu": "local",
            "options": {"blocking": False, "followRetreat": False},
            "lossless": True,
        }
        self.state = {"f": 108, "tip": [0, 14, 0]}
        self.image = b"binary\nfixture\x00\xff"
        self.store = FrameCache(self.root, self.recipe)
        self.store.write(self.state, self.image)

    def test_resume_only_an_equivalent_recipe(self):
        reordered = dict(reversed(self.recipe.items()))
        cache = FrameCache(self.root, reordered)
        self.assertIsNone(cache.read(107))
        self.assertEqual(cache.read(108), (self.state, self.image))
        self.assertEqual(cache.hits, 1)
        for field, change in [
            ("scripts", {"shot.js": "a", "exchange.js": "different"}),
            ("clock", {"contact": 109}),
            ("renderer", "render-v2"),
            ("width", 540),
            ("height", 960),
            ("browser", "2"),
            ("gpu", "other"),
            ("options", {"blocking": True, "followRetreat": False}),
            ("options", {"blocking": False, "followRetreat": True}),
            ("lossless", False),
        ]:
            with self.subTest(field=field, change=change):
                updated = FrameCache(self.root, {**self.recipe, field: change})
                self.assertIsNone(updated.read(108))
        self.assertEqual(cache.hits, 1)

    def test_bad_packet_never_returns_an_image_without_its_motion(self):
        path = self.store.folder / "108.frame"
        packet = path.read_bytes()
        for damaged in (b"", packet[:66], packet[:-1], packet.replace(b"14", b"99"), packet + b"X"):
            path.write_bytes(damaged)
            self.assertIsNone(self.store.read(108))
        # Even a valid packet cannot be used for another time.
        (self.store.folder / "109.frame").write_bytes(packet)
        self.assertIsNone(self.store.read(109))
        self.store.write(self.state, b"")
        self.assertIsNone(self.store.read(108))
        self.assertEqual(self.store.hits, 0)

    def test_interruption_preserves_previous_pair(self):
        with (
            patch.object(Path, "replace", side_effect=OSError("interrupted")),
            self.assertRaises(OSError),
        ):
            self.store.write({"f": 108, "tip": [1, 14, 0]}, b"new")
        with self.assertRaises(ValueError):
            self.store.write({"f": 108, "tip": [float("nan"), 14, 0]}, b"bad")
        resumed = FrameCache(self.root, self.recipe)
        self.assertEqual(resumed.read(108), (self.state, self.image))
        self.store.write({"f": 108, "tip": [1, 14, 0]}, b"new")
        self.assertEqual(resumed.read(108), ({"f": 108, "tip": [1, 14, 0]}, b"new"))


if __name__ == "__main__":
    unittest.main()
