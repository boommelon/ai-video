"""Local offline browser smoke test. No network, no video output."""
from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
    shells=sorted((Path.home()/'.cache/ms-playwright').glob('chromium_headless_shell-*/*/chrome-headless-shell'))
    browser=p.chromium.launch(executable_path=str(shells[-1]) if shells else None,headless=True,args=['--disable-gpu'])
    page=browser.new_page(viewport={'width':1060,'height':910},offline=True)
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(Path(__file__).with_name('compare.html').resolve().as_uri())
    ev=page.evaluate
    assert ev('choice.matches')==9
    page.screenshot(path='/tmp/b004-lab-check.png')
    page.click('#test')
    page.wait_for_function('frame>450 && node!==null',timeout=5000)
    print(ev('[frame,ctx.state,order]'))
    page.click('#right')
    page.wait_for_function('frame>440 && node!==null')
    page.click('#show')
    assert ev("!order && $('message').textContent.includes('A')")
    for key in ['c2','c3','c1']:
        page.select_option('#song',key)
        page.click('#modes button:nth-child(3)')
        page.wait_for_function('frame>440 && node!==null',timeout=5000)
        assert ev('choice.gap')==0
        page.click('#play')
    page.click('#modes button:last-child')
    assert ev('mode===3 && choice.gap<=3')
    page.click('#miss')
    assert ev("run.c===null && $('test').disabled && $('cue').textContent.includes('12.40')")
    page.click('#labels button:last-child')
    assert ev("$('cue').textContent==='不显示'")
    page.click('#late')
    assert ev('run.c')==777
    page.set_viewport_size({'width':375,'height':860})
    page.screenshot(path='/tmp/b004-lab-mobile.png',full_page=True)
    for width in [320,375,400,768,980]:
        page.set_viewport_size({'width':width,'height':840})
        assert ev('document.documentElement.scrollWidth<=innerWidth'),width
    assert ev("""()=>{for(const r of d.runs){for(const k of ['pull','shift','step'])$(k).value=r[k];for(const s of Object.keys(d.songs)){$('song').value=s;for(let i=0;i<4;i++){switchMode(i);if(run!==r||!choice)return false;}}}return true}""")
    page.click('#reset')
    page.click('#play')
    page.wait_for_function('!node && frame===935',timeout=11500)
    print('complete',ev('[frame,run.c,ctx.state]'),errors)
    assert not errors
    browser.close()
