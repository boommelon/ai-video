import subprocess,sys
from pack import files,here,lab
from playwright.sync_api import sync_playwright
server=subprocess.Popen(['node',here/'test-host.mjs',*files],cwd=lab.parents[1],stdout=subprocess.PIPE,text=True)
try:
    port=int(server.stdout.readline())
    with sync_playwright() as p:
        shell=sorted((here.home()/'.cache/ms-playwright').glob('chromium_headless_shell-*/*/chrome-headless-shell'))[-1]
        browser=p.chromium.launch(executable_path=str(shell),args=['--disable-gpu'])
        page=browser.new_page(viewport=dict(width=390,height=880))
        page.set_default_timeout(4800)
        page.on('pageerror',lambda e:print('error',e))
        page.on('response',lambda r:print('bad',r.url) if r.status>=400 else None)
        for i in range(6):
            page.goto(f'http://127.0.0.1:{port}/?{i}')
            page.wait_for_selector('iframe.fp-html')
            f=page.frames[-1]
            f.wait_for_selector('#reader-view')
            assert f.locator('#live-view').is_hidden()
            for w in [320,900,390]:
                page.set_viewport_size(dict(width=w,height=880))
                assert f.evaluate('document.documentElement.scrollWidth<=innerWidth'),(i,w)
            page.screenshot(path='/tmp/vibe-reader-'+str(i)+'.jpg')
            def choose(group,j):
                f.locator('#'+group+str(j)).click()
                assert f.locator('.'+group+str(j)).is_visible()
            def play():
                el=f.locator('#reader-view :is(video,audio):visible')
                assert el.count()==1
                el.scroll_into_view_if_needed()
                el.click(position={'x':24,'y':el.bounding_box()['height']-(48 if i<3 else 26)})
                page.wait_for_timeout(250)
                f.wait_for_function('Array.from(document.querySelectorAll("#reader-view video,#reader-view audio")).some(v=>!v.paused&&v.currentTime>.05)')
                el.evaluate('v=>v.pause()')
            if i<=3:
                for g,(key,n) in enumerate([[('tone',2)],[('keys',3),('bricks',4)],[('wall',5),('gold',3)],[('song',3)]][i]):
                    if i in (1,2):choose('scene',g)
                    for j in range(n):
                        choose(key,j)
                        play()
            if i==4:
                choose('decay',3)
                assert f.locator('.big:visible').inner_text()=='6 / 14'
            if i in (2,4,5):
                f.locator('#reader-view summary').first.click()
                if i!=5:f.locator('#reader-view summary').nth(1).click()
                assert f.locator('.item').first.is_visible()
                assert f.locator('.item').count()=={2:45,4:41,5:37}[i]
                if i!=5:f.wait_for_function("document.querySelector('.item img').naturalWidth>0")
            print('preview passed',i,flush=True)
finally:
    server.terminate()
    server.wait()
