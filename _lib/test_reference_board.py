import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from reference_board import build_board, build_scale


class ReferenceBoardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "参考 图"
        self.root.mkdir()
        self.out = self.root.parent / "sheet.png"
        self.items = []
        specs = [
            ("character", "橘色人偶", 60, 120, 1.8, "#de602c"),
            ("character", "青色人偶", 48, 100, 1.5, "#177c7c"),
            ("prop", "蓝色圆盘", 80, 80, .6, "#3955a0"),
            ("place", "斜坡", 210, 100, 2.1, "#9aab8e"),
            ("style", "暖黄色块", 140, 90, 1, "#f7bb42"),
            ("prop", "红色短杆", 20, 90, .9, "#b43149"),
        ]
        for key, (role, desc, w, h, meters, color) in zip("ABCDEF", specs):
            im = Image.new("RGBA", (w, h))
            draw = ImageDraw.Draw(im)
            if role == "character":
                draw.ellipse((w // 4, 0, 3 * w // 4, w // 2), fill=color)
                draw.rounded_rectangle((3, w // 2 + 3, w - 4, h - 1), 8, fill=color)
            elif key == "C":
                draw.ellipse((0, 0, w - 1, h - 1), fill=color)
            elif key == "D":
                draw.polygon([(0, h - 1), (w - 1, 0), (w - 1, h - 1)], fill=color)
            else:
                draw.rectangle((0, 0, w - 1, h - 1), fill=color)
            file = f"{key} {desc}.png"
            im.save(self.root / file)
            self.items.append(dict(id=key, role=role, description=desc, file=file, height_m=meters))

    def test_one_through_six(self):
        for count in range(1, 7):
            for build in (build_board, build_scale):
                with self.subTest(count=count, build=build.__name__):
                    dest = self.out.with_name(f"{build.__name__}{count}.png")
                    items = self.items[:count]
                    result = build(items, self.root, dest, size=(640, 360))
                    self.assertEqual(json.loads(json.dumps(result)), result)
                    self.assertEqual(len(result["regions"]), count)
                    with Image.open(dest) as sheet:
                        self.assertEqual(sheet.size, (640, 360))
                        self.assertEqual(sheet.mode, "RGB")
                        boxes = []
                        for item, region in zip(items, result["regions"]):
                            for key in ("role", "description", "id", "file"):
                                self.assertEqual(region[key], item[key])
                            for key in ("id", "position", "description"):
                                self.assertIn(region[key], result["prompt_prefix"])
                            data = (self.root / item["file"]).read_bytes()
                            self.assertEqual(region["sha256"], hashlib.sha256(data).hexdigest())
                            x, y, r, b = region["box"]
                            self.assertTrue(0 < x < r < sheet.width and 0 < y < b < sheet.height)
                            for l, t, a, d in boxes:
                                self.assertTrue(x >= a or y >= d or r <= l or b <= t)
                            boxes.append(region["box"])
                            w, h = region["source_size"]
                            self.assertLessEqual(abs((r - x) * h - (b - y) * w), (h + w) / 2)
                            if build is build_scale:
                                self.assertEqual(b, result["baseline_y"])
                                expected = item["height_m"] * result["pixels_per_meter"]
                                self.assertAlmostEqual(b - y, expected, delta=.50001)
                                self.assertNotEqual(sheet.getpixel(((x + r) // 2, b - 1)),
                                                    sheet.getpixel((0, 0)))
                            else:
                                self.assertNotIn("height_m", region)

    def test_wide_subject_reduces_every_height(self):
        Image.new("RGB", (450, 50), "red").save(self.root / "wide.png")
        items = [dict(self.items[0], file="wide.png", height_m=3), dict(self.items[1], height_m=1)]
        result = build_scale(items, self.root, self.out)
        with Image.open(self.out) as sheet:
            self.assertEqual(sheet.size, (1600, 900))
            (x, y, r, b), (_, top, _, base) = [i["box"] for i in result["regions"]]
            self.assertEqual(b, base)
            self.assertAlmostEqual(b - y, 3 * (base - top), delta=1)
            self.assertEqual(r - x, 9 * (b - y))
            self.assertGreater(r - x, 1300)
            self.assertEqual(sheet.getpixel((x, b - 1)), (255, 0, 0))
            self.assertEqual(sheet.getpixel((r - 1, y)), (255, 0, 0))
            self.assertEqual(sheet.getpixel((x, b)), sheet.getpixel((r, b)))

    def test_orientation_alpha_and_no_overwrite(self):
        im = Image.new("RGBA", (60, 30), (255, 0, 0, 0))
        ImageDraw.Draw(im).rectangle((0, 0, 29, 29), "blue")
        exif = Image.Exif()
        exif[274] = 6
        path = self.root / "turn.png"
        im.save(path, exif=exif)
        original = path.read_bytes()
        items = [dict(id="Z", role="style", file=path.name, description="冷色")]
        report = build_board(items, self.root, self.out, size=(320, 480))
        self.assertIn("仅参考画风", report["prompt_prefix"])
        self.assertEqual(report["regions"][0]["source_size"], [30, 60])
        x, y, r, b = report["regions"][0]["box"]
        with Image.open(self.out) as sheet:
            self.assertEqual(sheet.getpixel(((x + r) // 2, y + 5)), (0, 0, 255))
            self.assertEqual(sheet.getpixel((x, b - 5)), sheet.getpixel((x - 1, b - 5)))
            self.assertFalse(sheet.getexif())
        for dest in (path, self.out):
            before = dest.read_bytes()
            with self.assertRaises(FileExistsError):
                build_board(items, self.root, dest)
            self.assertEqual(before, dest.read_bytes())
        self.assertEqual(path.read_bytes(), original)

    def test_invalid_inputs_leave_no_output(self):
        item = self.items[0]
        source = self.root / item["file"]
        for items in ([], self.items + [item], [item, item], [dict(item, id="AA")],
                      [dict(item, role="bad")], [dict(item, description="  ")],
                      [dict(item, file=str(source))], [dict(item, file=f"../{self.root.name}/{source.name}")]):
            with self.assertRaises(ValueError):
                build_board(items, self.root, self.out)
            self.assertFalse(self.out.exists())
        with self.assertRaises(ValueError):
            build_board([item], self.root, self.out.with_suffix(".jpg"))

    def test_missing_empty_or_truncated_sources(self):
        item = self.items[0]
        data = (self.root / item["file"]).read_bytes()
        (self.root / "broken.png").write_bytes(data[:-5])
        jpeg = self.root / "broken.jpg"
        Image.new("RGB", (60, 80), "red").save(jpeg)
        jpeg.write_bytes(jpeg.read_bytes()[:-8])
        Image.new("RGBA", (8, 8)).save(self.root / "blank.png")
        for build in (build_board, build_scale):
            for file in ("broken.png", "broken.jpg", "blank.png", "missing.png"):
                with self.subTest(file=file, build=build.__name__), self.assertRaises(ValueError):
                    build([item, dict(self.items[1], file=file)], self.root, self.out)
                self.assertFalse(self.out.exists())

    def test_symlinks_cannot_escape_root_or_create_a_target(self):
        outer = self.root.parent / "outer.png"
        Image.new("RGB", (20, 30), "blue").save(outer)
        try:
            (self.root / "link.png").symlink_to(outer)
            self.out.symlink_to(self.root / "new.png")
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            build_board([dict(self.items[0], file="link.png")], self.root, self.root / "bad.png")
        with self.assertRaises(FileExistsError):
            build_scale(self.items[:1], self.root, self.out)
        self.assertFalse(self.out.exists())

    def test_scale_requires_measured_full_images(self):
        for height in (None, 0, -1, True, "2", float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                build_scale([dict(self.items[0], height_m=height)], self.root, self.out)
        for bg in ("white", (0, 0, 0, 0)):
            image = Image.new("RGBA", (80, 120), bg)
            ImageDraw.Draw(image).rectangle((20, 10, 60, 110), "orange")
            image.save(self.root / "padded.png")
            with self.assertRaisesRegex(ValueError, "padding"):
                build_scale([dict(self.items[0], file="padded.png")], self.root, self.out)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
