import csv
"""Run after rebuilding the lab pages. Add a script-free view for the MambaBot file reader."""
import base64,re,json
from urllib.parse import quote
from pack import here,lab,b,files,clean,activate,tips,titles,escape
def raw(p):
    assert p.is_file(),p
    return '/api/files/raw?path='+quote(str(p.resolve()),safe='')
def jpg(p):
    return 'data:image/jpeg;base64,'+base64.b64encode(p.read_bytes()).decode()
def fold(title,body):
    return f'<details><summary>{title}</summary>{body}</details>'
def tabs(name,items):
    labels=css=panels=''
    for i,(title,body) in enumerate(items):
        key=f'{name}{i}'
        labels+=f'<label><input type="radio" name="{name}" id="{key}"'+(' checked' if not i else '')+f'><span>{title}</span></label>'
        css+=f'#reader-view:has(input[name={name}]:checked):not(:has(#{key}:checked)) .{key}{{display:none}}'
        panels+=f'<div class="{key}">{body}</div>'
    return f'<style>{css}</style><div class="tabs">{labels}</div>'+panels
def player(name,caption):
    p=lab/('round1' if '_' in name else 'round2')/(name+'.mp4')
    if name=='coda':p=b/'out/coda.mp4'
    if name=='edition_coda':p=b/'final/coda.mp4'
    poster=jpg(here/'posters'/(name+'.jpg'))
    return f'<video controls playsinline preload="none" aria-label="{caption}" poster="{poster}" src="{raw(p)}"></video><p>{caption}</p>'
def options(key,lst):
    return tabs(key,[(title,player(k,note)) for k,title,note in lst])
def gallery(first):
    rows=json.loads((lab/('round1/samples.json' if first else 'common/sources.json')).read_text())
    if first:rows=rows['rows']
    else:rows=list(csv.DictReader((lab/'common/features.csv').open(encoding='utf-8-sig')))
    groups={}
    for row in rows:
        k=row['id']
        pic=lab/('round1' if k.startswith('dy') else 'common/stills')/(k+'.jpg')
        title=escape(row['title'])
        metric=f' · 变化范围 {row["area"]:.1%}' if first else ''
        groups.setdefault(row['group'],[]).append(f'<div class="item">{title}{metric}<img loading="lazy" alt="五帧对照" src="{raw(pic)}"></div>')
    return ''.join(fold(f'{escape(g)} · {len(items)} 段',''.join(items)) for g,items in groups.items())
def body(i,s):
    if i==0:
        return options('tone',[('edition_coda','慢半拍 · 正片','金珠先停，红珠迟了 37 帧。听最后一串音从哪里开始。'),('together','同时到 · 对照','所有珠子一起停下，听听回应的音符提早了多少。')])
    if i==1:
        return tabs('scene',[('滑轨琴 · 3 版',options('keys',[('coda','慢半拍','十颗金珠停在中线，再过 37 帧红珠归位。'),('together','同时到','十一颗珠子一起归位。'),('linear','匀速起步','前十条轨道保持匀速，红珠单独放慢。')])),('打砖块 · 4 版',options('bricks',[('plain','基准','最后一块彩砖消失后，黑墙会怎样？'),('ball','只改球','只放大球的拉伸幅度，计分牌保持原样。'),('crack','裂缝和灯','每块黑砖的三盏灯对应同列的三块彩砖。'),('pause','晚倒墙','最后一块彩砖消失后再等 16 帧，重音与加分一起推迟。')]))])+fold('查看实验范围','累计 211 段样本，60 段竖屏，189 段可测声画。模型对静帧的预判不能代表真人留存。')
    if i==2:
        return tabs('scene',[('破次元 · 5 版',options('wall',[('wall_base','基准','原回弹强度约 57.76 毫秒减半。'),('wall_fast','短反馈','30 毫秒，留意计分牌。'),('wall_slow','长反馈','225 毫秒，注意连击时两次回弹是否接在一起。'),('wall_meter','数彩砖','顶栏跟着实际砖块数量变化。'),('wall_rule','讲规则','剩 10 块时，顶栏预告清零的结果。')])),('液态黄金 · 3 版',options('gold',[('gold_base','基准','看亮圈能否延续到下一次冲击。'),('gold_fast','短反馈','30 毫秒，光圈与闪光更快消退。'),('gold_slow','长反馈','225 毫秒，留意末次冲击后的光圈。')]))])+fold('看 45 组抽帧',gallery(True))
    if i==3:
        songs=lab.parents[1]/'b-vibe/b004-dimension-breakout/audio/comic_bgm'
        return '<p>工程曲原音试听。完整版可把配乐放到弹球轨迹上盲听。</p>'+tabs('song',[(f'工程曲 {j}',f'<audio controls preload="none" src="{raw(songs/("c"+str(j)+".mp3"))}"></audio>') for j in (1,2,3)])+fold('第一首的三个切入点','原轨迹的 15 次碎砖中，从 8.30 秒进入命中 7 次，从 8.00 秒进入命中 9 次，从 7.817 秒进入命中 7 次且正好对上倒墙。')
    if i==4:
        d=json.loads((lab/'common/decay.json').read_text())
        return '<p>反馈强度减半用时越长，下一次碎砖时保留的冲击就越多。选一个时长看实测结果。</p>'+tabs('decay',[(f'{a["half_ms"]:.2f} ms',f'<p>下一击来时，上一击还剩至少一半</p><div class="big">{a["over_half"]} / 14</div><p>原片相邻碎砖间隔，80 组模拟中为 {v["over_half"]} / 1068。</p>') for a,v in zip(d['original']['curves'],d['variants']['curves'])])+fold('看 41 组抽帧',gallery(False))
    groups={}
    for tag,card in re.findall(r'<article data-tag="([^"]+)"[^>]*>(.*?)</article>',s,re.S):
        card=card.split('<footer>')[0]
        groups.setdefault(tag,[]).append('<div class="item">'+card+'</div>')
    assert sum(map(len,groups.values()))==37
    return '<p>按来源展开 37 条线索。完整页附外部链接。</p>'+''.join(fold(f'{tag} · {len(cards)} 项',''.join(cards)) for tag,cards in groups.items())
def build(i,p):
    s=clean(p.read_text())
    css=(here/'preview.css').read_text()
    msg='先暂停，再切换版本。点画面上的播放键试听。' if i<3 else ''
    notice=f'<p class="notice">这里是简版。要{tips[i]}，请下载此 HTML，用 Edge 或 Chrome 打开。</p>'
    markup=f'<!--reader-start--><style>{css}</style><div id="reader-view"><div class="kicker">VIBE CODING　/　预览</div><h1>{titles[i]}</h1><p>{msg}</p>{notice}{body(i,s)}</div><div id="live-view" hidden><!--reader-end-->'
    assert len(markup.encode()) < 490*1024
    result=s.replace('</style>','</style>'+markup,1).replace('<script>','<script>'+activate,1).replace('</script></html>','</script></div><!--live-end--></html>')
    assert clean(result)==s
    p.write_text(result)
    print(p.name,len(markup.encode()))
if __name__=='__main__':
    for i,p in enumerate(files):build(i,p)
