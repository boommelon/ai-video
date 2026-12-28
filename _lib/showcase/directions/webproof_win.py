"""Render small web previews from the unmodified full-bleed stills with Chrome."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os,sys
os.chdir(Path(__file__).parent)
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    page=browser.new_page(viewport={'width':1280,'height':720})
    page.set_default_timeout(12000)
    page.on('pageerror', lambda exc: print(str(exc)))
    if '--test' in sys.argv:
        page.set_viewport_size({'width':360,'height':760})
        page.goto(Path('offline.html').resolve().as_uri())
        for b in page.locator('nav button').all():
            b.click()
            page.evaluate('async()=>Promise.all(Array.from(document.images,i=>i.decode()))')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert page.locator('nav button').count()==8
        assert page.evaluate('performance.getEntriesByType("resource").filter(r=>r.name.match(/^(file|http)/)).length')==0
        print('8 offline studies, no external assets')
    else:
        for key in ('edit','lock','post','reaction'):
            Path('single.html').write_text(f'<body style="margin:0"><img style="display:block;width:100%;height:100%;object-fit:cover" src="{key}.png"></body>')
            page.goto(Path('single.html').resolve().as_uri())
            page.evaluate('async()=>document.images[0].decode()')
            page.screenshot(path=key+'.web.jpg',quality=87)
    browser.close()
