"""Run after regenerating HTML. Original scripts and media stay embedded for local use."""
import json,re,zipfile
from html import escape
from pathlib import Path
here=Path(__file__).resolve().parent
lab=here.parent
b=lab.parents[1]/'b-vibe/b007-last-note'
files=[b/'play.html',lab/'round2/index.html',lab/'round1/index.html',lab/'replay/compare.html',lab/'common/index.html',lab/'works.html']
titles=['慢半拍 · 滑轨琴','七版对照试映','六秒实验室','墙倒的那一拍','反馈变化曲线','作品卡片']
tips=['拖动珠子，调整红珠晚到的时间','切换同一帧，试试揭晓前停住','换音乐、试剪、逐帧比较和导出参数','盲听 A / B，改变轨迹和配乐','拖动滑块，查看 41 组抽帧','搜索、筛选、标记 37 项作品线索']
def clean(s):
    if '<!--reader-start-->' in s:
        head,tail=s.split('<!--reader-start-->',1)
        s=head+tail.split('<!--reader-end-->',1)[1].replace('</div><!--live-end-->','',1)
        s=s.replace(activate,'',1)
    return s.replace('new AudioContext()', 'new (window.AudioContext||window.webkitAudioContext)()').replace(';c.roundRect(18,12,774,1056,72);',';if(c.roundRect)c.roundRect(18,12,774,1056,72);else c.rect(18,12,774,1056);')
activate="document.getElementById('reader-view').remove();document.getElementById('live-view').hidden=false;\n"
def pack():
    links=''
    with zipfile.ZipFile(here/'Vibe-Lab.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as out:
        for i,path in enumerate(files):
            name=f'{i+1:02d}.html'
            s=clean(path.read_text())
            assert 'reader-view' not in s
            note='<noscript>当前预览不运行脚本。请解压后用 Edge 或 Chrome 打开此文件。</noscript>'
            out.writestr(name,s.replace('</style>','</style>'+note,1))
            links+=f'<a href="{name}"><span>0{i+1}</span><div><strong>{titles[i]}</strong><br>{tips[i]}</div></a>'
        out.writestr('00-START.html','''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vibe Coding · 实验室</title><style>
body{font:15px/1.6 system-ui;background:#0d1d20;color:#d2e2dc;max-width:650px;margin:5vh auto;padding:0 5vw}
a{display:flex;align-items:center;border-top:1px solid #355354;gap:20px;padding:18px 8px;text-decoration:none;color:#abc8c4}a:hover,a:focus{background:#173233}
span{font:17px monospace;color:#edc586}strong{font-size:19px;color:#edeee4}h1{font-weight:500;margin:0}
</style><h1>Vibe Coding 实验室</h1><p>点开一项开始体验，用浏览器后退键回到这里。离线可用，外部来源链接需联网。</p>'''+links+'</html>')
if __name__=='__main__':pack()
