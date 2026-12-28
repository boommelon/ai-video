"""Local offline browser smoke test. No network, no video output."""
from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
    shells=sorted((Path.home()/'.cache/ms-playwright').glob('chromium_headless_shell-*/*/chrome-headless-shell'))
    browser=p.chromium.launch(executable_path=str(shells[-1]) if shells else None,headless=True,args=['--disable-gpu'])
    page=browser.new_page(viewport={'width':1060,'height':910},offline=True)
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(Path(__file__).with_name('index.html').resolve().as_uri())
    for w in [320,390,1200]:
        page.set_viewport_size({'width':w,'height':800})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert page.evaluate('document.images.length===41&&[...document.images].every(i=>i.naturalWidth>0)')
    for value,count,total in [('30',0,8),('57.76',1,39),('100',3,125),('225.22',6,460)]:
        page.click(f'button[data-v="{value}"]')
        assert page.inner_text('#one')==f'{count} / 14'
        assert page.inner_text('#all')==f'{total} / 1068'
    for val,n in [('av',20),('change',15),('net',41)]:
        page.select_option('#order',value=val)
        assert page.locator('article').count()==n
    page.select_option('#group',value='本地对照')
    assert page.locator('article').count()==5
    assert not errors,errors
    browser.close()
    print('ok')
