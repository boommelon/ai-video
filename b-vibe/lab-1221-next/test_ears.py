from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as ps:
    exe=sorted((Path.home()/'.cache/ms-playwright').glob('chromium_headless_shell-*/*/chrome-headless-shell'))[-1]
    b=ps.chromium.launch(executable_path=str(exe),args=['--disable-gpu'])
    p=b.new_page(viewport={'width':350,'height':744})
    errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(Path('闭眼听两遍.html').resolve().as_uri())
    for rnd in range(2):
        assert p.locator('#choices').is_hidden()
        for i,k in enumerate(['one','two']):
            p.locator('#'+k).click()
            p.wait_for_function('j=>heard[j]',arg=i,timeout=15000)
            if not i:assert p.locator('#choices').is_hidden()
        assert p.locator('#choices').is_visible()
        p.locator('#'+p.evaluate("order[0]===1?'a':'b'")).click()
        assert '猜中了' in p.locator('#reveal').inner_text()
        print(p.locator('#reveal').inner_text(),flush=True)
        p.locator('#next').click()
    assert p.evaluate('round===0&&scores.length===0') and not errors
    b.close()
