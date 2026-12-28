"""Check the loopback reader fixture and the standalone screening room."""
from pathlib import Path
import subprocess
from playwright.sync_api import sync_playwright
from build import root
host=root.parents[1]/'research/style_lab_1220/reader/test-host.mjs'
server=subprocess.Popen(['node',host,root/'index.html'],cwd=root,stdout=subprocess.PIPE,text=True)
try:
    port=int(server.stdout.readline())
    with sync_playwright() as p:
        chrome=sorted((Path.home()/'.cache/ms-playwright').glob('chromium_headless_shell-*/*/chrome-headless-shell'))[-1]
        browser=p.chromium.launch(executable_path=str(chrome),args=['--disable-gpu','--renderer-process-limit=2'])
        tab=browser.new_page(viewport={'width':390,'height':880})
        tab.set_default_timeout(5000)
        errors=[]
        tab.on('pageerror',lambda e:errors.append(str(e)))
        tab.on('response',lambda r:errors.append(str(r.status)+r.url) if r.status>=400 else None)
        for live in [False,True]:
            if live:
                tab.goto((root/'00-START.html').as_uri())
                page=tab
            else:
                tab.goto(f'http://127.0.0.1:{port}/?0')
                tab.wait_for_selector('iframe.fp-html')
                page=tab.frames[-1]
            page.wait_for_selector('#stage0')
            for width in [320,390,900]:
                tab.set_viewport_size(dict(width=width,height=840))
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            for j in range(3):
                page.locator('label').nth(j).click()
                sel='#stage'+str(j)
                assert page.locator('section:visible').count()==1
                stage=page.locator(sel);assert stage.is_visible()
                assert stage.locator('.run').is_visible()==live
                vids=stage.locator('video')
                for ix in range(2):
                    v=vids.nth(ix)
                    v.scroll_into_view_if_needed()
                    tab.wait_for_timeout(150)
                    v.click(position={'x':22,'y':v.bounding_box()['height']-48})
                    tab.wait_for_timeout(280);print(live,j,ix,errors,v.evaluate('v=>[v.dataset.id, v.error?.message,v.paused,v.currentTime]'),flush=True)
                    page.wait_for_function('s=>{let v=document.querySelector(s);return v.currentTime>0&&!v.paused}',arg=sel+' video[data-id="'+v.get_attribute('data-id')+'"]')
                    v.evaluate('v=>v.pause()')
                if live:
                    stage.locator('input[type=range]').fill("1.57")
                    assert vids.evaluate_all('vs=>vs.every(v=>Math.abs(v.currentTime-1.57)<.034)')
                    stage.get_by_text('看关键帧').click()
                    page.wait_for_function('s=>Array.from(document.querySelectorAll(s)).every(v=>!v.seeking&&v.currentTime>1)',arg=sel+' video')
                    stage.get_by_text('一起放').click()
                    page.wait_for_timeout(440)
                    assert vids.evaluate_all('([a,b])=>!a.paused&&!b.paused&&b.muted&&!a.muted&&Math.abs(a.currentTime-b.currentTime)<.1')
                    stage.get_by_text('暂停').click()
                    assert vids.evaluate_all('([a,b])=>a.paused&&b.paused&&Math.abs(a.currentTime-b.currentTime)<.034')
                print('offline' if live else 'reader',sel,'passed',flush=True)
        assert not errors,errors
        browser.close()
finally:
    server.terminate();server.wait()
