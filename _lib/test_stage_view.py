"""Small offline WebGL regression using the repository's Three.js build."""
import base64
import io
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

import stage_render

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


ROOT = Path(__file__).resolve().parents[1]


def figure(name, x, z):
    points = dict(Hip=(0, .85, 0), Neck=(0, 1.37, 0), Head=(0, 1.525, .02), Nose=(0, 1.515, .145))
    for side, sign in (("R", -1), ("L", 1)):
        for joint, dx, y, dz in [
            ("Shoulder", .183, 1.313, 0), ("Elbow", .38, 1.065, 0), ("Wrist", .56, 1.3, .06),
            ("Hip", .102, .85, 0), ("Knee", .20, .46, .2), ("Ankle", .28, .075, 0), ("Toe", .28, .04, .144),
        ]:
            points[side + joint] = sign * dx, y, dz
    return {name+"."+k: [x+a, b, z+c] for k, (a, b, c) in points.items()}


def fixture():
    separate = figure("red", -.7, 0) | figure("blue", .7, 0)
    overlap = figure("red", 0, -.6) | figure("blue", 0, .6)
    front = dict(eye=[0, 1, 4], look=[0, 1, 0], fov=32)
    reverse = dict(front, eye=[0, 1, -4])
    return dict(
        actors=dict(red=dict(color="#ff7030", size=1), blue=dict(color="#12b3dc", size=1)),
        fps=24, width=320, height=180, exposure=[0, 0, 2, 2, 4],
        frames=[separate, overlap, overlap, separate, overlap | {"prop.sun": [0, 1, -1]}],
        before=[overlap, separate, separate, overlap, overlap],
        shots=[dict(start=0, end=3, camera=front), dict(start=3, end=5, camera=reverse)],
        events=[dict(kind="handoff", id="sun", width=.23)],
    )


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class StageViewTest(unittest.TestCase):
    def test_sorted_bundle_mask_order(self):
        from test_stage_bundle import compile_stage, rehearsal
        bundle = json.loads(json.dumps(compile_stage(rehearsal(), 320, 240), sort_keys=True))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stage.html"
            stage_render.viewer(bundle, path)
            with sync_playwright() as pw:
                if not stage_render.browser_options(pw.chromium):
                    self.skipTest("Set CHROME_PATH or install local Chromium")
            with stage_render.browser(path) as page:
                masks = page.locator('#layer option[value^="mask:"]').evaluate_all(
                    "opts => opts.map(opt => opt.value)")
                self.assertEqual(masks, ["mask:zinc", "mask:ash"])
                for mask in masks:
                    page.select_option("#layer", mask)
                    actual = page.locator("#view").evaluate("c => c.toDataURL()")
                    expected = stage_render.snapshot(page, 0, mask)
                    self.assertIsNotNone(expected.getbbox())
                    with Image.open(io.BytesIO(base64.b64decode(actual.split(",")[1]))) as image:
                        self.assertEqual(image.convert("RGB").tobytes(), expected.tobytes())

                page.evaluate("""() => {
                    const gl = document.getElementById('view').getContext('webgl2');
                    gl.getExtension('WEBGL_lose_context').loseContext();
                }""")
                with self.assertRaisesRegex(RuntimeError, "WebGL context lost at F5"):
                    stage_render.snapshot(page, 5, "beauty")

    def test_offline_render(self):
        lib = ROOT / "_lib" / "stage_view.js"
        three = ROOT / "experiments" / "wukong-02" / "src" / "three.min.js"
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            path = Path(tmp) / "stage.html"
            path.write_text('<canvas width="320" height="180"></canvas>'
                            f'<script src="{three.as_uri()}"></script><script src="{lib.as_uri()}"></script>',
                            encoding="utf-8")
            opts = stage_render.browser_options(pw.chromium)
            if not opts:
                self.skipTest("Local Chromium is not installed")
            browser = pw.chromium.launch(**opts, args=stage_render.browser_args())
            page = browser.new_page(offline=True)
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(path.as_uri())
            page.evaluate("""b => {
                window.c = document.querySelector('canvas');
                window.stage = makeStage(c, b);
            }""", fixture())
            self.assertTrue(page.evaluate("c.getContext('webgl2').getContextAttributes().preserveDrawingBuffer"))

            def draw(frame, mode="beauty"):
                url = page.evaluate("([f,m]) => {stage.draw(f,m); return c.toDataURL()}", [frame, mode])
                return Image.open(io.BytesIO(base64.b64decode(url.split(",")[1]))).convert("RGB")

            beauty = draw(0)
            self.assertEqual(beauty.size, (320, 180))
            self.assertEqual(beauty.tobytes(), draw(1).tobytes())
            before = draw(1, "before")
            self.assertNotEqual(beauty.tobytes(), before.tobytes())
            self.assertEqual(before.tobytes(), draw(2).tobytes())
            self.assertGreater(min(beauty.getpixel((5, 5))), 0)
            self.assertIsNone(beauty.getcolors(500))
            red, blue = draw(2, "mask:red"), draw(2, "mask:blue")
            for mask in (red, blue):
                self.assertEqual({color for _, color in mask.getcolors(2)}, {(0, 0, 0), (255, 255, 255)})
            self.assertIsNone(ImageChops.multiply(red, blue).getbbox())
            self.assertEqual(blue.getpixel((160, 90))[0], 255)
            self.assertEqual(draw(3, "mask:red").getpixel((160, 90))[0], 255)
            self.assertEqual(draw(4, "mask:red").getpixel((160, 90))[0], 0)
            self.assertGreater(draw(4, "depth").getpixel((160, 90))[0], draw(3, "depth").getpixel((160, 90))[0])
            depth = draw(2, "depth")
            self.assertEqual(len({channel.tobytes() for channel in depth.split()}), 1)
            self.assertGreater(depth.getpixel((160, 90))[0], 128)
            self.assertEqual(depth.getpixel((0, 0))[0], 0)
            page.evaluate("c.width=108; c.height=192")
            portrait = draw(3)
            self.assertEqual(portrait.size, (108, 192))
            self.assertGreater(min(portrait.getpixel((54, 187))), 0)
            self.assertFalse(errors, errors)
            page.evaluate("stage.dispose()")
            browser.close()


if __name__ == "__main__":
    unittest.main()
