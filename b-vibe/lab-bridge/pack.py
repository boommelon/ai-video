"""Build one read-only reader page and a separate offline comparison kit."""
import json,html,hashlib,zipfile,shutil,base64
from pathlib import Path
from urllib.parse import quote
root=Path(__file__).resolve().parent
variants=[
 ('重逢','duet','chase','两只狗 · 11.2 秒','一只狗 · 8 秒',0,'看完再说说，第二只踩的路和第一只有哪里不同？两条片的编排和长度都不同，请分别播放。'),
 ('末笔','alpine','porch','挑高','放平',7.60,'画给它的前九个音完全一样。最后一步从 E4 换成 D5，落脚的高度、踏板的斜度和弹起的力度一起变了。分别听一遍，再对照画面。'),
 ('风格','candy','alpine','像素落日','雪山月夜',5.0,'同一条旋律、同一组落点、同一架相机。看耳朵、围巾和起跳动作，在手机上哪一版更清楚？'),
 ('镜头','alpine','wide','跟上脚步','留在全景',5.56,'同一条音轨，看近处有没有更容易读出脚下的音符。到最后一次起跳，视野会重新拉开。'),
 ('迁移','step','walk','短暂推近','原来距离',6.39,'同一路段、同样的脚步声。看红鞋时，你还能知道爸爸离它有多远吗？')]
def page(local):
    template=Path('room.tpl').read_text()
    nav='';content=''
    for j,(title,a,b,label_a,label_b,at,hint) in enumerate(variants):
        nav+=f'<label><input id="s{j}" type="radio" name="s"'+(' checked' if not j else '')+f'><span>{title}</span></label>'
        content+=f'<section id="stage{j}"><div class="pair">'
        for letter,key,caption in [('A',a,label_a),('B',b,label_b)]:
            dest='out/'+key+'.mp4'
            src=dest if local else '/api/files/raw?path='+quote(str(root/dest),safe='')
            poster=''
            if key in ('duet','chase'):
                img='out/duet.jpg' if key=='duet' else 'proof/N3.jpg'
                cover=img if local else 'data:image/jpeg;base64,'+base64.b64encode(Path(img).read_bytes()).decode()
                poster=' poster="'+cover+'"'
            content+=f'<figure><video src="{src}" data-id="{key}" controls playsinline preload="metadata" aria-label="{caption}"{poster}></video><figcaption><em>{letter}</em>{caption}</figcaption></figure>'
        content+='</div>'
        if j:
            duration=11 if a=='step' else 10
            content+=f'<div hidden class="run"><button>一起放</button><button>暂停</button><button data-t="{at}">看关键帧</button><input type="range" aria-label="同步时间" min="0" max="{duration}" step="0.01" value="0"><output>0.00 s</output></div>'
        content+=f'<details><summary>看完再展开</summary><p>{hint}</p></details></section>'
    return template.replace('MENU',nav).replace('STAGES',content)
if __name__=='__main__':
    for ext in ['.mp4','_audit.json']:
        shutil.copyfile('../lab-1221/out/walk'+ext,'out/walk'+ext)
    Path("index.html").write_text(page(False))
    Path('00-START.html').write_text(page(True))
    keys=sorted(set([k for item in variants for k in item[1:3]]))
    with zipfile.ZipFile('最后一个音.zip','w',zipfile.ZIP_STORED) as z:
        for k in keys:
            dest='out/'+k+'.mp4'
            assert hashlib.sha256(Path(dest).read_bytes()).hexdigest()==json.loads(Path('out/'+k+'_audit.json').read_text())[dest]['sha256']
            z.write(dest)
        for p in ['out/duet.jpg','proof/N3.jpg','play.html','00-START.html']:z.write(p)
    with zipfile.ZipFile('最后一个音.zip') as z:assert not z.testzip()
