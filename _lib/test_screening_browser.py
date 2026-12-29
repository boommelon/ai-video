"""Local browser regression with abstract, synthetic markers. No participants."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from media_tools import find_ffmpeg, find_chrome
from vibe_preview import encoded


@unittest.skipUnless(os.getenv("TEST_SCREEN_BROWSER") == "1","requires Playwright and Chromium")
class ScreenBrowser(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="看片 校准 "))).resolve()
        self.brief = dict(versions={"control":"boxes.mp4", "closer":"dots.mp4"},
                          source="calibration", sound=True, question="最后到哪一边？",
                          options=["左边","右边"], answer=1, fps=24, change="图形大小")
        for i, name in enumerate(self.brief["versions"].values()):
            side = 16+i*8
            subprocess.run([find_ffmpeg(), "-v", "error", "-nostdin", "-f", "lavfi",
                            "-i", "color=0x153532:s=192x108:r=24:d=0.75",
                            "-f", "lavfi", "-i", "anoisesrc=seed=41:sample_rate=48000:d=0.75:a=0.01",
                            "-vf", f"drawbox=x=120:y=40:w={side}:h={side}:color=orange:t=fill",
                            "-threads", "1", "-c:v", "libx264", "-c:a","aac", self.root/name],check=True)
        (self.root/"plan.json").write_bytes(encoded(self.brief))
        self.cli("pack","plan.json","--slots","2","--out","out")

    def cli(self,*args):
        cmd = [sys.executable, Path(__file__).with_name("studio.py"), self.root, "screen", *args]
        return json.loads(subprocess.check_output(cmd))

    def test_remux_and_muted_audio_only_changes_are_not_new_stimuli(self):
        from screening import pack
        same = self.root/"same.mp4"
        subprocess.run([find_ffmpeg(),"-v","error","-nostdin","-i",self.root/"boxes.mp4",
                        "-c","copy","-metadata","title=variant",same],check=True)
        for sound in (False,True):
            brief = dict(self.brief, versions={"a":"boxes.mp4","b":same.name}, sound=sound)
            (self.root/"remux.json").write_bytes(encoded(brief))
            with self.assertRaisesRegex(ValueError,"identical screening"):
                pack(self.root,"remux.json",2,"unchanged")
            self.assertFalse((self.root/"unchanged").exists())

    def test_same_sound_at_two_different_onsets_is_a_valid_audible_change(self):
        from screening import pack
        audio = self.root/"hit.m4a"
        subprocess.run([find_ffmpeg(),"-v","error","-nostdin","-f","lavfi","-i",
                        "anoisesrc=seed=7:sample_rate=48000:d=0.25","-c:a","aac",audio],check=True)
        for delay in ("0.1","0.2"):
            subprocess.run([find_ffmpeg(),"-v","error","-nostdin","-i",self.root/"boxes.mp4",
                            "-itsoffset",delay,"-i",audio,"-map","0:v:0","-map","1:a:0",
                            "-c","copy",self.root/(delay+".mp4")],check=True)
        brief = dict(self.brief, versions={"a":"0.1.mp4","b":"0.2.mp4"})
        (self.root/"shift.json").write_bytes(encoded(brief))
        pack(self.root,"shift.json",2,"sound-on")
        (self.root/"shift.json").write_bytes(encoded(dict(brief, sound=False)))
        with self.assertRaisesRegex(ValueError,"identical screening"):
            pack(self.root,"shift.json",2,"muted")

    def test_play_answer_and_read_back_on_phone_and_desktop(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(find_chrome()))
            paths = []
            for i, (width, height) in enumerate(((360,740),(1440,900)),1):
                page = browser.new_page(viewport=dict(width=width,height=height), offline=True)
                page.set_default_timeout(6500)
                errors = []
                page.on("pageerror", lambda exc, errors=errors: errors.append(str(exc)))
                page.goto((self.root/f"out/viewers/{i:03}.html").as_uri())
                self.assertNotIn(self.brief["question"],page.locator("body").inner_text())
                self.assertTrue(page.locator("button").is_disabled())
                page.get_by_text("没有看过", exact=True).click()
                page.get_by_text("播放第一段",exact=True).click()
                page.locator("textarea").fill("方块在右边")
                self.assertNotIn(self.brief["question"],page.locator("body").inner_text())
                page.get_by_text("记下这次印象",exact=True).click()
                page.get_by_text("右边",exact=True).click()
                page.get_by_text("确认，播放第二段",exact=True).click()
                for key in ("picture","motion","preference"):
                    page.locator("#"+key).select_option("first")
                self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth"))
                page.get_by_text("完成记录",exact=True).click()
                with page.expect_download() as saved:
                    page.get_by_text("保存答卷",exact=True).click()
                paths.append(saved.value.suggested_filename)
                saved.value.save_as(self.root/paths[-1])
                self.assertEqual(errors,[])
                page.close()
            browser.close()
        result = self.cli("report","out",*paths)
        self.assertEqual(result["returned"],2)
        self.assertEqual(result["excluded"],[])
        self.assertTrue(all(stats["correct"]==1 for stats in result["first_choice"].values()))
        self.assertEqual(result["after_both"]["picture"]["votes"], {"control":1,"closer":1})


if __name__ == "__main__":
    unittest.main()
