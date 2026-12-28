from playwright.sync_api import sync_playwright
from pathlib import Path
import os
os.chdir(Path(__file__).parent)
exec(Path('review.py').read_text(encoding='utf8').replace('Path(__file__).parent.parent','Path.cwd()').replace("proof/hd.json","hd.json").replace("out/preview.mp4","preview.mp4").replace('out/逐帧看撞掌.html','review.html'))
with sync_playwright() as p:
 b=p.chromium.launch(channel="chrome")
 page=b.new_page(viewport={"width":390,"height":844})
 page.goto(Path('review.html').resolve().as_uri())
 page.get_by_text('108 撞掌',exact=True).click(timeout=3000)
 page.wait_for_function('v.readyState>=2&& !v.seeking',timeout=5000)
 print(page.evaluate('[v.duration,v.currentTime,v.videoWidth,document.body.scrollWidth]'))
 page.keyboard.press('ArrowRight')
 assert abs(page.evaluate('v.currentTime')-109.25/24)<.001
 print('frame forward and cue seek OK')
 b.close()
