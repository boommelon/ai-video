"""Windows Chrome. Synthetic inputs plus a phone-size touch test. No network."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,hashlib
from PIL import Image
from io import BytesIO
from base64 import b64decode
def shot(page):
    url=page.evaluate("cv.toDataURL()")
    return Image.open(BytesIO(b64decode(url.split(',')[1]))).convert('RGB')
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome",headless=True,args=['--disable-gpu'])
    page=b.new_page(viewport={'width':375,'height':812},has_touch=True)
    page.set_default_timeout(7000)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(next(Path.cwd().glob('*实验.html')).as_uri())
    page.wait_for_selector('canvas')
    for w,h in [(320,640),(375,812),(1280,720)]:
        page.set_viewport_size({'width':w,'height':h})
        for i in range(4):
            page.evaluate('i=>select(i)',i)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.set_viewport_size({'width':375,'height':812})
    report={}
    print('layout',errors,flush=True)
    # Fixed scans independent of frame cadence. Earlier shutter rows must be immutable.
    page.evaluate('select(0)')
    tests=[[[0,270]],[[0,444],[2.67,93],[3.06,436]],[[0,96],[2.67,447],[3.06,105]],[[0,299],[2.01,145],[2.3,375],[2.86,125],[3.27,380]]]
    results=[];thumbs=[]
    for track in tests:
        page.evaluate('a=>{dragPath=a;lastRow=120;marks.length=0;booth(2.8,0)}',track)
        before=page.evaluate('marks.slice(0,(lastRow-120)/3)')
        page.evaluate('booth(7.86,0)')
        points=page.evaluate('Array.from({length:20},(_,j)=>Math.round(spine(365+12*j)))')
        assert page.evaluate('marks.slice()')[:len(before)]==before
        pic=shot(page)
        photo=pic.crop((0,245,258,644));actor=pic.crop((288,245,540,644))
        def sig(p):return hashlib.sha256(p.tobytes()).hexdigest()[:12]
        row=dict(spine=points,photo=sig(photo),live=sig(actor))
        page.evaluate('lastRow=120;booth(7.86,0)')
        assert sig(shot(page))==sig(pic)
        results.append(row);thumbs.append(pic.crop((0,159,540,699)).resize((320,320)))
    assert results[0]['spine']==[0]*20
    assert all(x*y<=0 for x,y in zip(results[1]['spine'],results[2]['spine']))
    assert len(set(e['live'] for e in results))==len(set(e['photo'] for e in results))==4
    report['cat']=results
    out=Image.new('RGB',(640,640))
    for i,pic in enumerate(thumbs):out.paste(pic,(i%2*320,i//2*320))
    out.save('proof/tracks.jpg',quality=91)
    page.evaluate('''a=>{
      prev=marks.slice();dragPath=a;lastRow=120;booth(7.86,0);
      sample=marks.slice();phase="printed";borrow=false
    }''',tests[0])
    one=shot(page);page.evaluate('swap()');two=shot(page)
    assert sig(one.crop((0,0,260,960)))==sig(two.crop((0,0,260,960)))
    assert sig(one.crop((280,0,540,960)))!=sig(two.crop((280,0,540,960)))
    page.evaluate('swap()');assert sig(shot(page))==sig(one)
    print('tracks passed',flush=True)
    report['rain']=page.evaluate('''()=>{
      let rows=[];
      for(let p of [null,[[0,226]],[[0,314]],[[0,226],[6.45,314],[6.99,226]]]){
       plays=p;
       let list=hits(false);rows.push(list.filter(e=>e.j===-1).map(e=>+e.t.toFixed(3)));
      }
      plays=null;
      rows.push(hits(true).filter(e=>e.j===-1).map(e=>+e.t.toFixed(3)));return rows
    }''')
    assert [len(a) for a in report['rain']]==[1,1,6,0,3],report['rain']
    report['film']=page.evaluate('''()=>{
      let list=[];
      for(let delta of [-.4,0,.07,.6,1.2,1.8,2.2,2.4,2.6]){
       let t=2.54+delta,{a,b}=demoHands(t,0);
       list.push([delta,delta<0?'early':t>=breakAt(1)?'pop':'ok'])
      }
      return {split:breakAt(1),outcomes:list}
    }''')
    Path('proof/trials.json').write_text(json.dumps(report,indent=2))
    print('data passed',errors,flush=True)
    # Actual pointer and keyboard events in a touch-enabled phone-sized viewport.
    page.evaluate('select(2)')
    box=page.locator('canvas').bounding_box()
    def pt(x,i=1):
        return dict(x=box['x']+x*box['width'],y=box['y']+box['height']*.57,id=i)
    session=page.context.new_cdp_session(page)
    def touch(kind,*a):session.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':list(a)})
    touch('touchStart',pt(.29));page.wait_for_timeout(200)
    touch('touchStart',pt(.29),pt(.69,2));page.wait_for_timeout(520)
    assert page.evaluate('fingers.size===2')
    touch('touchEnd',pt(.29,1));page.wait_for_timeout(120)
    print('touch outcome',page.evaluate('[phase,ending,[...fingers]]'),flush=True)
    assert page.evaluate('ending')=='ok'
    touch('touchEnd')
    page.wait_for_timeout(500);page.screenshot(path='proof/fingers.jpg')
    page.evaluate('select(2)')
    page.keyboard.down('a');page.keyboard.up('a');assert page.evaluate("ending==='early'")
    page.evaluate('select(2)')
    page.keyboard.down('a');page.keyboard.down('l')
    page.evaluate('stretch("a",85,611);stretch("l",445,351)')
    assert page.evaluate("ending==='pop'")
    page.keyboard.up('a');page.keyboard.up('l')
    page.evaluate('select(3)')
    for ix in '153':page.keyboard.press(ix)
    page.locator('#pass').click();page.locator('#listen').click()
    assert page.evaluate('phase==="hearing"&&$("listen").hidden')
    page.wait_for_function('phase==="answer"')
    for ix in '123':page.keyboard.press(ix)
    assert page.evaluate('phase==="read"&&reply.join()==="0,1,2"')
    page.screenshot(path='proof/tune.jpg')
    page.evaluate('select(0)')
    page.locator('#shoot').click()
    page.wait_for_timeout(1500)
    touch('touchStart',pt(.85));page.wait_for_timeout(780)
    touch('touchMove',pt(.17));page.wait_for_timeout(510)
    touch('touchMove',pt(.83));touch('touchEnd')
    page.wait_for_function('phase==="printed"',timeout=14000)
    assert page.evaluate('dragPath.length>=3')
    with page.expect_download() as d:page.locator('#save').click()
    assert Image.open(d.value.path()).size==(540,960)
    page.screenshot(path='proof/studio.jpg')
    page.evaluate('select(1)');page.locator('#go').click()
    page.touchscreen.tap(pt(.22)['x'],pt(.22)['y'])
    page.wait_for_timeout(1400);page.screenshot(path='proof/cups.jpg')
    assert page.evaluate('plays.at(-1)[1]===226')
    page.wait_for_function('phase==="result"',timeout=12000)
    page.locator('#repeat').click();assert page.evaluate('phase==="replay"&&plays.length>1')
    assert not errors,errors
    print('all checks passed',flush=True)
    b.close()
