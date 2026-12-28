"""Build the interactive HTML and the pairwise player. No video processing."""
from pathlib import Path
import base64,json,sys,hashlib,zipfile
from urllib.parse import quote
root=Path(__file__).resolve().parent
def encode(pic):return 'data:image/jpeg;base64,'+base64.b64encode((root/'out'/pic).read_bytes()).decode()
def cat():
    s=(root/'draw.js').read_text()
    js=s[:s.index('const contact=')]+s[s.index('// Instant portrait'):s.index('// The flow')]
    html=(root/'cat.tpl').read_text().replace('POSTER',encode('booth.jpg')).replace('SKETCH',js)
    (root/'cat.html').write_text(html)
if __name__=='__main__':cat()
items=[
 ('等等我',11,'walk','wait','折回去','原地等',6.36,'红鞋停下以后，先看脚尖，再听左右脚步什么时候合在一起。B 里红鞋原地等到同一拍再出发，爸爸的步子没有改变。'),
 ('坐好，别动',7,'booth','still','追着虫子','坐稳了',2.92,'看小窗里的活猫，还能不能纠正扫描线已经扫过的地方。B 的眼睛照样追虫，身体坐直。'),
 ('暗流',8,'tide','open','光点绕行','光点穿行',5.1,'先只看暗处。两版用同一批光点和相同的声音，B 关掉了绕行、边缘增亮和尾后的光迹。')]
def build(local=False):
    nav='';panels=''
    for j,(title,d,k1,k2,label1,label2,t,more) in enumerate(items):
        nav+=f'<label><input id="s{j}" name="s" type="radio"'+(' checked' if not j else '')+f'><span>{title}</span></label>'
        panels+=f'<section id="stage{j}"><div class="pair">'
        for letter,k,label in [('A',k1,label1),('B',k2,label2)]:
            ref='out/'+k+'.mp4' if local else '/api/files/raw?path='+quote(str(root/'out'/(k+'.mp4')),safe='')
            thumb='out/'+k1+'_start.jpg' if local else encode(k1+'_start.jpg')
            panels+=f'<figure><video controls playsinline preload="none" data-id="{k}" src="{ref}" poster="{thumb}" aria-label="{title} {letter}"></video><figcaption><em>{letter}</em> {label}</figcaption></figure>'
        panels+=f'</div><div hidden class="run"><button>一起放</button><button>暂停</button><button data-t="{t}">看关键帧</button><input type="range" aria-label="同步时间" min="0" max="{d}" step="0.01" value="0"><output>0.00 s</output></div>'
        if j==1:panels+='<p id="door">要给猫拍照，请下载 cat.html 后在浏览器里打开。</p>'
        panels+=f'<details><summary>看过再展开　·　{d} 秒里改了什么</summary><p>{more}</p></details></section>'
    return (root/'player.tpl').read_text().replace('MENU',nav).replace('STAGES',panels)
def pack():
    (root/'index.html').write_text(build())
    (root/'00-START.html').write_text(build(True))
    with zipfile.ZipFile(root/'Vibe-07.zip','w',zipfile.ZIP_STORED) as z:
        for p in ['cat.html','00-START.html']:z.write(root/p,p)
        for item in items:
            z.write(root/'out'/(item[2]+'_start.jpg'),'out/'+item[2]+'_start.jpg')
            for k in item[2:4]:
                audit=json.loads((root/'out'/(k+'_audit.json')).read_text())
                for ext in ['.mp4','.jpg']:
                    path='out/'+k+ext
                    if ext=='.mp4':
                        assert audit[path]['sha256']==hashlib.sha256((root/path).read_bytes()).hexdigest()
                    z.write(root/path,path)
if __name__=='__main__' and '--pack' in sys.argv:pack()
