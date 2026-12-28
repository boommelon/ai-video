"""Exercise both desktop and mobile using the local Windows rendering browser."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import json
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome",headless=True,args=['--disable-gpu'])
    for width,height in [(375,814),(1024,720)]:
        page=b.new_page(viewport=dict(width=width,height=height),has_touch=True)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((Path.cwd()/'cat.html').as_uri())
        page.wait_for_selector('main')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        el=page.locator('canvas')
        def export():
            page.locator('#save').wait_for(state='visible',timeout=8500)
            return page.locator('#save').get_attribute('href')
        page.locator('#shoot').click()
        one=export()
        box=el.bounding_box()
        def xy(x):return [box['x']+x*box['width'],box['y']+box['height']*.4]
        page.locator('#shoot').click()
        page.wait_for_timeout(1400)
        page.mouse.move(*xy(.84));page.mouse.down()
        page.wait_for_timeout(840)
        page.mouse.move(*xy(.17),steps=6)
        page.wait_for_timeout(480)
        page.mouse.move(*xy(.77),steps=6);page.mouse.up()
        two=export()
        assert one!=two and len(two)>9000
        page.wait_for_timeout(1580)
        page.screenshot(path=f'proof/UI{width}.jpg',quality=82)
        with page.expect_download() as d:page.locator('#save').click()
        assert d.value.path().stat().st_size>8000
        page.locator('#demo').click()
        assert export()!=one
        assert not errors,errors
        print(width,'passed',len(one),len(two),flush=True)
        page.close()
    b.close()
