"""Offline test of our own local render, with a new browser profile. No remote URLs."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json, sys, os
os.chdir(Path(__file__).parent)
d=json.loads(Path('directions.json').read_text(encoding='utf-8'))
base=Path('lab.html').resolve().as_uri()
errs=[]
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    page=browser.new_page(viewport={'width':1920,'height':1080})
    page.on('pageerror',lambda exc: errs.append(str(exc)))
    page.set_default_timeout(6000)
    def get(key,frame,save,**kwargs):
        page.goto(f'{base}?render=1&s={key}&f={frame}')
        page.wait_for_selector('#canvas')
        page.evaluate('async()=>{await document.fonts.ready;await Promise.all(Array.from(document.images,i=>i.decode()))}')
        page.screenshot(path=f'{save}.jpg',quality=94,**kwargs)
    for key,v in d.items():
        get(key,v['frame'],key)
    checks=[('type',10),('type',35),('type',56),('twins',0),('twins',50),('twins',104),('trace',0),('trace',45),('trace',89),('edit',13),('edit',40),('edit',70),('receipt',0),('receipt',32),('receipt',74)]
    page.set_viewport_size({'width':960,'height':540})
    for key,f in checks: get(key,f,key+str(f))
    def sheet(name,keys,n,w):
        h=w*9//16
        page.set_viewport_size({'width':w*n+8*(n-1),'height':(h+8)*((len(keys)+n-1)//n)-8})
        tiles=''.join(f'<img width="{w}" height="{h}" src="{k}.jpg">' for k in keys)
        Path('sheet.html').write_text(f'<body style="margin:0;background:#faf7ee;display:grid;gap:8px;grid-template-columns:repeat({n},1fr)">{tiles}</body>',encoding='utf-8')
        page.goto(Path('sheet.html').resolve().as_uri())
        page.evaluate('async()=>Promise.all(Array.from(document.images,i=>i.decode()))')
        page.screenshot(path=name+'.jpg',quality=91)
    sheet('eight',d,2,736)
    sheet('motion',[k+str(f) for k,f in checks],3,448)
    page.set_viewport_size({'width':390,'height':844})
    page.goto(base)
    assert page.locator('nav button').count()==8
    for key in d:
        page.click('#pick-'+key)
        page.evaluate('async()=>Promise.all(Array.from(document.images,i=>i.decode()))')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('#pick-twins')
    page.click('#gates-1')
    print(page.locator('#count').inner_text())
    page.click('#play')
    page.wait_for_function("document.querySelector('#play').textContent==='重播'")
    assert '上 5 ／ 下 5' in page.locator('#count').inner_text()
    page.click('#gates-3')
    assert '上 5 ／ 下 12' in page.locator('#count').inner_text()
    page.click('#pick-trace')
    page.click('#rate-4')
    assert '已过 12 人' in page.locator('#count').inner_text()
    page.click('#blind')
    assert not page.locator('article').count()
    page.click('#blind')
    page.click('#pick-twins')
    page.screenshot(path='mobile.jpg',quality=87)
    assert not errs,errs
    print('OK 8 stills + 15 checks + mobile controls')
    browser.close()
