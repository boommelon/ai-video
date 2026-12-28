"""Reopen the exported challenge and compare same pitches with different rests."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import json,hashlib
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
    pg=b.new_page(viewport={'width':375,'height':812},has_touch=True)
    errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.set_default_timeout(10000)
    def openfile(f):
        pg.goto(Path(f).resolve().as_uri());pg.wait_for_selector('canvas')
    openfile('口袋实验.html')
    pg.locator('nav button').nth(3).click()
    for k,delay in [('1',0),('2',230),('3',730),('5',225)]:
        if delay:pg.wait_for_timeout(delay)
        pg.keyboard.press(k)
    first=pg.evaluate('tune')
    with pg.expect_download() as dw:pg.locator('#card').click()
    dw.value.save_as("proof/question.html")
    openfile("proof/question.html")
    assert pg.evaluate("phase==='locked'&&$('ab').hidden&&$('card').hidden"),errs
    assert pg.evaluate('tune')==first
    pg.locator('#listen').click()
    assert pg.evaluate("phase==='hearing'&&$('listen').hidden")
    pg.wait_for_function("phase==='answer'")
    for k,delay in [('1',0),('2',750),('3',240),('5',245)]:
        if delay:pg.wait_for_timeout(delay)
        pg.keyboard.press(k)
    assert pg.evaluate("phase==='read'&&reply.join()==='0,1,2,4'")
    second=pg.evaluate('answerTimes')
    assert first[1]['gap']<first[2]['gap'] and second[1]['gap']>second[2]['gap']
    pg.locator('#ab').click()
    pg.wait_for_timeout(490);pg.screenshot(path='proof/rhythm.jpg',quality=92)
    pg.wait_for_function("!$('ab').disabled")
    print('reopened',first,second,flush=True)
    openfile('听一次再弹.html')
    assert pg.evaluate("phase==='locked'&&tune.length===5")
    pg.locator('#listen').click()
    pg.wait_for_function("phase==='answer'")
    for k in '12353':pg.keyboard.press(k)
    assert pg.evaluate("phase==='read'&&reply.join()===tune.map(e=>e.j).join()")
    assert not errs,errs
    Path('proof/relay.json').write_text(json.dumps(dict(original=first,reply=second,from_download=True,preset=True),indent=2))
    print('relay ok',flush=True)
    b.close()
