from playwright.sync_api import sync_playwright
from pathlib import Path
import json
with sync_playwright() as p:
    shells=sorted((Path.home()/'.cache/ms-playwright').glob('chromium_headless_shell-*/*/chrome-headless-shell'))
    b=p.chromium.launch(executable_path=str(shells[-1]),args=['--disable-gpu'])
    page=b.new_page(viewport={'width':390,'height':844},offline=True)
    page.set_default_timeout(10000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(Path('index.html').resolve().as_uri())
    ev=page.evaluate
    wait=page.wait_for_function
    wait('v.readyState>=2')
    for w in (320,390,1100):
        page.set_viewport_size({'width':w,'height':844})
        assert ev('document.documentElement.scrollWidth<=innerWidth')
        if w!=320:page.screenshot(path='/tmp/ai-round2-'+str(w)+'.jpg')
    for scene,n,cut in [('music',3,510),('game',4,287)]:
        page.click('#'+scene);wait('!loading && v.readyState>=2')
        page.check('#hold');page.click('#cue')
        wait('!v.paused')
        wait('v.paused && !hold.checked')
        assert ev('frame()')==cut, ev('frame()')
        for i in range(n):
            page.locator('#variants button').nth(i).click()
            wait('!loading && v.readyState>=2 && !v.seeking')
            assert ev('frame()')==cut
            assert ev('v.videoHeight')==960
            page.click('#next');assert ev('frame()')==cut+1
            page.click('#prev');assert ev('frame()')==cut
        page.click('#back');wait('!v.paused && v.currentTime>.1')
        page.click('#play')
    assert not errors,errors
    print('All checks passed')
