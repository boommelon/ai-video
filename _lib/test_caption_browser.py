"""Opt-in real WebVTT playback. No network, saved screenshots or episode media."""
import base64
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from framing import plan_framing
from media_tools import find_ffmpeg, playwright_options
from test_caption_placement import run_cli


def calibration(profile):
    """A moving dial crosses the default cue. Later pages need opposite bands."""
    from PIL import Image
    from production_media import _project, _windows

    tall = profile == "portrait"
    w, h = (360, 640) if tall else (640, 360)
    count = 12 if tall else 16
    line = "标尺读数" * (count // 4)
    doc = dict(fps=5, durationSec=6)
    key, start, end = ("dialogue", "start_s", "end_s") if tall else ("cues", "t0", "t1")
    doc[key] = [{start: 0, end: 2, "speaker": "甲", "text": "24 mm"},
                {start: .4, end: 1.6, "speaker": "乙", "text": "对齐"},
                {start: 2, end: 6, "text": line*4}]
    # Landscape uses an actual close-up. Portrait crops the same source width.
    y = 246 if tall else 268
    frames = []
    for f in range(30):
        if f < 10:
            x = 320 + (f-5)*(16 if tall else 40)
            rect = [x-10, y-10, x+10, y+10]
        elif f < 20:
            rect = [230, 120, 410, 345] if tall else [80, 140, 560, 320]
        else:
            rect = [230, 5, 410, 205] if tall else [80, 40, 560, 200]
        frames.append([dict(id="gauge", box=rect, weight=0)])
    regions = dict(source=[640, 360], target=[w, h], frames=frames, zoom=1 if tall else 1.25,
                   max_pan=0, cuts=[10, 20])
    _, windows = _windows(plan_framing(regions), (w, h))
    raw = bytearray()
    for marks, window in zip(frames, windows, strict=True):
        base = Image.new("RGB", (640, 360), (128, 128, 128))
        base.paste((245, 12, 12), marks[0]["box"])
        raw.extend(_project(base, (w, h), window).tobytes())
    video = subprocess.check_output([
        find_ffmpeg(), "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{w}x{h}", "-framerate", "5", "-i", "pipe:0", "-an", "-c:v", "libvpx",
        "-threads", "1", "-g", "5", "-pix_fmt", "yuv420p", "-f", "webm", "pipe:1"], input=raw)
    return doc, regions, video


def load(page, video, vtt, large):
    style = "video::cue{font-size:20.7px}" if large else ""
    page.set_content(f'<style>body{{margin:0}}{style}</style>'
                     f'<video muted src="data:video/webm;base64,{base64.b64encode(video).decode()}">'
                     f'<track kind="subtitles" default src="data:text/vtt;base64,{base64.b64encode(vtt).decode()}">'
                     '</video>')
    page.wait_for_function("document.querySelector('track').readyState === 2 && "
                           "document.querySelector('video').readyState >= 2")


def seek(page, seconds):
    page.eval_on_selector("video", """(v, t) => new Promise(resolve => {
        v.onseeked = () => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true)));
        v.currentTime = t;
    })""", seconds)


def pixels(page):
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(BytesIO(page.screenshot())).convert("RGB"), dtype=int)


@unittest.skipUnless(os.getenv("TEST_CAPTION_BROWSER") == "1", "opt in to local Chromium")
class Playback(unittest.TestCase):
    def test_pixels(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(**playwright_options(p.chromium))
            try:
                for profile in ("portrait", "landscape"):
                    with self.subTest(profile=profile), TemporaryDirectory(prefix="字幕 ") as tmp:
                        self.check_playback(browser, Path(tmp), profile)
            finally:
                browser.close()

    def check_playback(self, browser, root, profile):
        import numpy as np
        doc, regions, video = calibration(profile)
        w, h = regions["target"]
        sounds = [dict(t0=.6, t1=1.4, text="轻响")]
        for name, data in (("timeline", doc), ("regions", regions), ("sounds", sounds)):
            (root/f"{name}.json").write_text(json.dumps(data))
        tracks = []
        for args in ([], ["--avoid", "regions.json"]):
            call = run_cli(root, "--timeline", "timeline.json", "--sounds", "sounds.json",
                           "--layout", profile, "--out", "test.vtt", "--replace", *args)
            self.assertEqual(call.returncode, 0, call.stderr)
            tracks.append((root/"test.vtt").read_bytes())
        placements = json.loads(call.stdout)["layout"]["placements"]
        page = browser.new_page(viewport=dict(width=w, height=h), offline=True)
        page.set_default_timeout(5000)
        load(page, video, tracks[0], False)
        seek(page, 1.05)
        baseline = pixels(page)
        for large in (False, True):
            load(page, video, tracks[1], large)
            for t, count in [(.1, 1), (1.05, 3), (1.85, 1), (2.45, 1), (4.45, 1)]:
                seek(page, t)
                active = page.eval_on_selector("track", "t => Array.from(t.track.activeCues, "
                                                "c => [c.line, c.position, c.size, c.snapToLines])")
                self.assertEqual(len(active), count)
                after = pixels(page)
                page.eval_on_selector("track", "t => t.track.mode = 'hidden'")
                before = pixels(page)
                page.eval_on_selector("track", "t => t.track.mode = 'showing'")
                red = (before[:, :, 0] > 200) & (before[:, :, 1] < 50)
                self.assertGreater(red.sum(), 200)
                self.assertTrue(np.array_equal(after[red], before[red]))
                if t == 1.05 and not large:
                    lost = np.any(baseline[red] != before[red], axis=1).sum()
                    print(profile, browser.version, "baseline lost", lost, "of", red.sum(), "placed lost 0")
                    self.assertGreater(lost, 100)
                diff = np.any(before != after, axis=2)
                shown = [p["box"] for p in placements if p["start_ms"] <= t*1000 < p["end_ms"]]
                for (x0, y0, x1, y1), (line, x, size, snap) in zip(shown, active, strict=True):
                    self.assertFalse(snap)
                    self.assertAlmostEqual(line, y0*100/h+1)
                    self.assertAlmostEqual(x, (x0+x1)*50/w)
                    self.assertAlmostEqual(size, (x1-x0)*100/w-2)
                    if profile == "portrait":
                        self.assertLessEqual(x1, w*.85)
                        self.assertLessEqual(y1, h*.80)
                    box = np.s_[int(y0):int(y1), int(x0):int(x1)]
                    ink = np.all(after[box] > 210, axis=2)
                    self.assertGreater(ink.sum(), 60)
                    if t > 2:
                        self.assertGreater(np.ptp(np.nonzero(ink)[0]), 30)
                    diff[box] = False
                self.assertFalse(diff.any(), (profile, t, large, "ink outside envelopes"))
        page.close()


if __name__ == "__main__":
    unittest.main()
