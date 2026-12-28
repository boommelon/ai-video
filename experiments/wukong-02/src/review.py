from pathlib import Path
import base64,json
root=Path(__file__).parent.parent
b=lambda name:base64.b64encode((root/name).read_bytes()).decode()
d=json.loads((root/'proof/hd.json').read_text())
xy=[[round((i['screen'][0]+1)*50,2),round((1-i['screen'][1])*50,2)] for i in d]
html="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>天门 · 逐帧看撞掌</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#ecece1;background:#0b1b20;font:16px/1.5 system-ui}main{margin:auto;display:grid;max-width:900px;grid-template-columns:1fr 1fr;gap:30px;padding:20px}video{display:block;width:100%;max-height:84vh;aspect-ratio:9/16;background:#000}aside{align-self:center}b{color:#f9c467;font-weight:600;letter-spacing:.1em;font-size:13px}h1{font-size:30px;margin:.35em 0}p{color:#b7cacc}button{background:#234047;color:white;border:0;cursor:pointer;padding:11px 15px;border-radius:6px;font-size:15px}button:hover,button:focus{background:#375d62}.primary{background:#eead42;color:#132025}input{accent-color:#fabe62;width:100%;height:28px}#data{font:16px monospace;color:#fabe62}nav{display:flex;flex-wrap:wrap;gap:7px;margin:12px 0}small{color:#88a1a8}@media(max-width:660px){main{display:block;padding:12px}video{height:50vh}h1{font-size:21px}p{margin:6px 0}button{padding:8px 12px}aside{margin-top:10px}}
</style>
<main><video playsinline preload="auto" id="v" src="data:video/mp4;base64,VIDEO"></video>
<aside><b>天门 ／ 动作实验 02</b><h1 id="title"></h1><div id="data"></div><input aria-label="帧" id="s" type="range" min="0" max="191" step="1"><nav>
<button class="primary" id="play">播放</button><button onclick="go(n-1)">上一帧</button><button onclick="go(n+1)">下一帧</button><button onclick="go(0)">回开头</button></nav>
<p id="desc"></p><nav id="jumps"></nav><small>24 帧／秒，首帧为 0。左右方向键逐帧，空格播放。坐标来自三维相机投影，相对画面左上角。</small></aside></main>
<script>
let v=document.getElementById('v'),s=document.getElementById('s'),play=document.getElementById('play'),n=0,xy=POINTS
let cues=[[0,'对峙','看同一座门在巨掌前有多小。'],[36,'踏跳','追红巾穿过屋脊，分身从两侧越过。'],[84,'拧腰','看握棍的双手与重心如何改变。'],[102,'撤鼓','棍端向后收足，最后六帧扫下。'],[108,'撞掌','棍端贴住掌心，肩胯还在向前，红巾晚一步甩起。'],[123,'反推','掌根回推，棍端离开。'],[132,'切远','对照开场的天门与手掌。'],[144,'断门','三排门楼依次断开，主角翻回前景。'],[180,'收乐','留一缕金属尾声。']]
for(let a of cues){let el=document.createElement('button');el.textContent=a[0]+' '+a[1];el.onclick=()=>go(a[0]);document.getElementById('jumps').append(el)}
function show(x){n=Math.min(191,Math.max(0,x));s.value=n;let c=cues.filter(a=>n>=a[0]).pop();document.getElementById('title').textContent=c[1];document.getElementById('desc').textContent=c[2];document.getElementById('data').textContent='F'+n+'  '+(n/24).toFixed(3)+' s'+(n>=101&&n<=125?'  棍端 '+xy[n].join('% / ')+'%':'')}
function go(x){v.pause();show(x);v.currentTime=(n+.25)/24}
function tick(){if(!v.paused){show(Math.floor(v.currentTime*24));requestAnimationFrame(tick)}}
v.onplay=()=>{play.textContent='暂停';tick()};v.onpause=()=>play.textContent='播放';v.onended=()=>show(191);play.onclick=v.onclick=()=>v.paused?v.play():v.pause();s.oninput=()=>go(+s.value)
window.onkeydown=e=>{if(['ArrowRight','ArrowLeft',' '].includes(e.key)){e.preventDefault();if(e.key===' ')play.click();else go(n+(e.key==='ArrowRight'?1:-1))}}
show(0)
</script></html>"""
(root/'out/逐帧看撞掌.html').write_text(html.replace('VIDEO',b('out/preview.mp4')).replace('POINTS',json.dumps(xy)),encoding='utf8')
