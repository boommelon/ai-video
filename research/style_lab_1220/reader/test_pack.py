from pack import *
import tempfile
from playwright.sync_api import sync_playwright
with tempfile.TemporaryDirectory() as root,zipfile.ZipFile(here/'Vibe-Lab.zip') as z,sync_playwright() as p:
    z.extractall(root)
    browser=p.chromium.launch(executable_path=str(sorted(here.home().glob('.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell'))[-1]),args=['--disable-gpu'])
    page=browser.new_page(offline=True,viewport=dict(width=390,height=844))
    page.set_default_timeout(6000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    for i in range(6):
        page.goto((Path(root)/'00-START.html').as_uri())
        page.locator('a').nth(i).click()
        page.wait_for_url('**/0%d.html'%(i+1))
        assert clean(files[i].read_text())==re.sub(r'<noscript>.*?</noscript>','',Path(root,f'0{i+1}.html').read_text())
        if i==0:
            page.click('#auto')
            page.wait_for_function("ac.state==='running'&&mode==='auto'")
            page.click('#free')
            page.locator('canvas').click(position={'x':35,'y':122})
            page.wait_for_function("Math.max(...pulses)>0")
        if i==1 or i==2:
            page.wait_for_function('v.readyState>=2')
            page.click('#play')
            page.wait_for_function('v.currentTime>.1&&!v.paused')
            page.click('#play')
        if i==3:
            page.click('#test')
            page.wait_for_function('frame>450&&node!==null')
        if i==4:
            page.click('button[data-v="100"]')
            assert page.inner_text('#one')=='3 / 14'
        if i==5:
            page.locator('article button').first.click()
            page.click('[data-type="star"]')
            assert page.locator('article:visible').count()==1
            page.locator('input').fill('xyz123')
            assert page.locator('article:visible').count()==0
        assert not errors,errors
        print('offline passed',i,flush=True)
