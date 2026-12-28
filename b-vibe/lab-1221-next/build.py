"""Prepare the two screening pages, standalone interactive edition and offline pack."""
from pathlib import Path
import base64,json,sys,hashlib,zipfile
from urllib.parse import quote
root=Path(__file__).resolve().parent
def encode(pic):return 'data:image/jpeg;base64,'+base64.b64encode((root/'out'/pic).read_bytes()).decode()
def hear():
    def mp3(k):return 'data:audio/mpeg;base64,'+base64.b64encode((root/'out'/(k+'.mp3')).read_bytes()).decode()
    groups=[[mp3('chime'),mp3('miss')],[mp3('hold'),mp3('pop')]]
    html=(root/'ears.tpl').read_text(encoding='utf8').replace('CLIPS',json.dumps(groups))
    (root/'闭眼听两遍.html').write_text(html,encoding='utf8')
def play():
    drawing=''.join((root/name).read_text(encoding='utf8') for name in ['cat.js','rain.js','film.js'])
    (root/'draw.js').write_text(drawing,encoding='utf8')
    html=(root/'play.tpl').read_text(encoding='utf8').replace('SKETCH',drawing).replace('CLIENT',(root/'client.js').read_text(encoding='utf8'))
    (root/'口袋实验.html').write_text(html,encoding='utf8')
    cue=[{'j':j,'gap':d} for j,d in [(0,0),(1,.26),(2,.28),(4,.82),(2,.44)]]
    (root/'听一次再弹.html').write_text(html.replace('const PRESET=null;', 'const PRESET='+json.dumps(cue)+';'),encoding='utf8')
if __name__=='__main__':play()
items=[
 ('学得像吗',8,'learn','sit','照着扭','坐直了',6.85,'飞虫和快门完全相同。右边的猫看完了还会不会学？两版共用同一条音轨。'),
 ('下一滴',9,'chime','miss','赶回去','留在右边',7.35,'先听最后两滴，再看金色杯子。它的第二次折返决定听到杯声还是水拍上台面。'),
 ('趁它没破',8,'hold','pop','松左手','都不松',5.19,'拉到最细时，左手还有一瞬间可以松开。这次两人分到了什么？')]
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
        if j==0:panels+='<p id="door">想亲手玩四个实验，下载「口袋实验.html」并用浏览器打开。</p>'
        panels+=f'<details><summary>看过再展开　·　{d} 秒里改了什么</summary><p>{more}</p></details></section>'
    return (root/'player.tpl').read_text().replace('MENU',nav).replace('STAGES',panels)
def pack():
    hear()
    (root/'index.html').write_text(build())
    (root/'00-START.html').write_text(build(True))
    with zipfile.ZipFile(root/'Vibe-08-15.zip','w',zipfile.ZIP_STORED) as z:
        for p in ['口袋实验.html','听一次再弹.html','闭眼听两遍.html','00-START.html']:z.write(root/p,p)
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
