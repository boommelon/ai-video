"""Desktop Chrome, offline. Touch tests are simulated."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json
root=Path(__file__).resolve().parent
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
    page=b.new_page(viewport={'width':390,'height':844},has_touch=True)
    issues=[]
    page.on('pageerror',lambda e:issues.append(str(e)))
    page.set_default_timeout(7500)
    page.goto((root/'play.html').as_uri())
    data={}
    assert not issues,issues
    for w,h in [(320,650),(1060,768),(390,844)]:
        page.set_viewport_size(dict(width=w,height=h))
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if w!=320:page.screenshot(path='proof/play'+str(w)+'.jpg',quality=86,full_page=True)
    loc=page.locator('#board').bounding_box()
    page.touchscreen.tap(loc['x']+.96*loc['width'],loc['y']+.79*loc['height'])
    assert page.evaluate("melody[9]===0 && !sc.roof")
    page.locator('#last').tap()
    page.wait_for_function("mode==='done'")
    data['flat']=page.evaluate("[sc.nodes[9],statusBox.textContent]")
    assert data['flat'][1].startswith('在门口')
    page.locator('#high').tap()
    page.locator('#go').tap()
    page.wait_for_timeout(500)
    page.locator('#style').tap()
    assert page.evaluate("playing && art===2")
    page.locator('#go').tap()
    assert page.evaluate("!playing")
    page.locator('#last').tap()
    page.wait_for_function("mode==='done'")
    data['high']=page.evaluate("[sc.nodes[9],statusBox.textContent]")
    assert data['high'][1].startswith('飞上')
    page.mouse.move(loc['x']+4,loc['y']+24);page.mouse.down();page.mouse.move(loc['x']+loc['width']-2,loc['y']+loc['height']-7,steps=6);page.mouse.up()
    data['drag']=page.evaluate("melody")
    assert data['drag'][0]>=11 and data['drag'][9]==0 and data['drag']!=[0]*10
    page.locator('#board').press('ArrowUp')
    data['saved']=page.evaluate("melody")
    assert data['saved'][9]==2
    with page.expect_download() as dl:page.locator('#save').click()
    dl.value.save_as('proof/sample.html')
    page.goto((root/'proof'/'sample.html').as_uri())
    assert page.evaluate('melody')==data['saved'] and page.evaluate("art===2")
    page.locator('#style').click()
    page.locator('#random').click();page.locator('#reset').click()
    assert page.evaluate('JSON.stringify(melody)===JSON.stringify(sample)')
    data['versions']=page.evaluate("""()=>{
        let records=[];
        for(let last of tones)for(let prior of tones){
            let sc=scoreFor(5,[0,4,7,9,7,4,2,0,prior,last]);
            let ok=sc.nodes.every(p=>{let s=state(sc,p.f/30);return Math.abs(s.x-p.x)+Math.abs(s.y-p.y)<.001});
            let e=state(sc,sc.end);records.push({prior,last,roof:sc.roof,ok:ok&&e.x===439&&e.y===(sc.roof?428:560),end:sc.end})
        }return records
    }""")
    assert all(x['ok'] for x in data['versions'])
    assert not issues,issues
    Path("proof/trials.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print("OK",len(data['versions']),sum(x['roof'] for x in data['versions']),flush=True)
    b.close()
