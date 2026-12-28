from playwright.sync_api import sync_playwright
from pathlib import Path
import json
with sync_playwright() as p:
    shells=sorted((Path.home()/'.cache/ms-playwright').glob('chromium_headless_shell-*/*/chrome-headless-shell'))
    b=p.chromium.launch(executable_path=str(shells[-1]),args=['--disable-gpu'])
    page=b.new_page(viewport={'width':390,'height':844},offline=True)
    page.set_default_timeout(6000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(Path('play.html').resolve().as_uri())
    ev=page.evaluate
    for w in (320,390,1100):
        page.set_viewport_size({'width':w,'height':844})
        assert ev('document.documentElement.scrollWidth<=innerWidth')
        if w!=320:page.screenshot(path='/tmp/play'+str(w)+'.jpg')
    orig=json.loads(Path('coda.json').read_text())
    expected=sorted([[t,j] for j,ts in enumerate(orig['hits']) for t in ts]+[[t,j] for j,t in enumerate(orig['response'])])
    page.click('#auto')
    assert sorted(ev("hits"))==expected
    assert ev("ac.state")=='running'
    page.click('#free')
    page.locator('canvas').click(position={'x':33,'y':138})
    page.wait_for_timeout(450)
    assert ev('Math.max(...pulses)>0 && xs.includes(405)')
    page.locator('input').fill('90')
    page.click('#end')
    assert ev('finish')==604
    page.wait_for_function("mode==='idle'")
    assert not errors,errors
    print(len(expected),'events verified')
