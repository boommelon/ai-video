from playwright.sync_api import sync_playwright
from pathlib import Path
import json
with sync_playwright() as p:
    shells=sorted((Path.home()/'.cache/ms-playwright').glob('chromium_headless_shell-*/*/chrome-headless-shell'))
    b=p.chromium.launch(executable_path=str(shells[-1]),args=['--disable-gpu'])
    page=b.new_page(viewport={'width':390,'height':844},offline=True)
    page.set_default_timeout(6000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(Path('index.html').resolve().as_uri())
    ev=page.evaluate
    page.wait_for_function('v.readyState>=2')
    for w in (320,390,1100):
        page.set_viewport_size({'width':w,'height':844})
        assert ev('document.documentElement.scrollWidth<=innerWidth')
        if w!=320:page.screenshot(path='/tmp/ai-round1-'+str(w)+'.jpg')
    page.click('#before')
    page.wait_for_function('!v.seeking')
    for i in range(5):
        page.locator('#modes button').nth(i).click()
        assert ev('Math.abs(v.currentTime-4.7)<0.01')
        assert ev('Math.abs(v.getBoundingClientRect().x+mode*screenEl().width-screenEl().x)<1'.replace('screenEl()', 'document.getElementById("screen").getBoundingClientRect()'))
    page.click('#next')
    assert ev('Math.floor(v.currentTime*60)')==283
    page.click('#prev')
    page.click('#again')
    page.wait_for_function('v.currentTime>.15 && !v.paused')
    page.click('#play')
    for k in ['c1','c2','c3']:
        page.select_option('#song',k)
        for c in ['fixed','many','last']:
            page.select_option('#cut',c)
            print(k,c,page.inner_text('#musicInfo'))
        page.click('#again');page.wait_for_function('src!=null && v.currentTime>.1')
        page.click('#play')
    expected=json.loads(Path('cues.json').read_text())
    for name in ['gold','wall']:
        page.click('#'+name)
        for k in ['c1','c2','c3']:
            page.select_option('#song',k)
            for method in ['last','many','fixed']:
                page.select_option('#cut',method)
                got=ev('choice')
                want=expected[f'{name}-{k}-{method}']
                assert (got['o'],got['dist'],got['pairs'])==(want['start_frame'],want['nearest_last_frames'],want['pairs'])
    with page.expect_download() as pending:
        page.click('#export')
    edit=json.loads(pending.value.path().read_text())
    assert edit['start_frame']==516 and edit['frames']==360 and edit['music']=='c3'
    page.click('#gold')
    page.wait_for_function('v.readyState>=2 && v.videoWidth===1080')
    assert page.locator('#modes button').count()==3
    page.set_input_files('#file',str(next(Path('../../../b-vibe').glob('b004*/audio/comic_bgm/c1.mp3'))))
    page.wait_for_function('song.value==="own"')
    page.click('#again');page.wait_for_function('src!=null && v.currentTime>.1')
    page.select_option('#song','')
    assert ev('!v.muted && !src')
    page.click('#play')
    for key,n in [('dom',4),('all',45),('portrait',7),('audio',24),('1',17),('2',14),('3',14)]:
        page.select_option('#group',key)
        assert page.locator('article').count()==n
        page.wait_for_function('[...document.images].every(i=>i.naturalWidth>0)')
    page.locator('article button').first.click()
    assert page.locator('article').count()==45
    assert not errors and not page.inner_text('#error'),errors
    print('OK')
    b.close()
