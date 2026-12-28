<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>坐好，别动　·　流动照相馆</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#fcf1d6;color:#46242a;font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif}
main{width:min(100% - 32px,850px);min-height:100svh;margin:auto;display:grid;grid-template-columns:1.2fr 1fr;gap:6%;align-items:center;justify-items:center;padding:3vh 0}
canvas{display:block;width:min(100%,49svh);height:auto;border-radius:20px;touch-action:none;box-shadow:0 10px 0 #51272a27;cursor:crosshair;background:#ac2929}
aside{width:100%}h1{font-size:clamp(28px,4vw,46px);line-height:1.2;margin:12px 0 22px;letter-spacing:.07em}
small{font:700 12px monospace;letter-spacing:.22em;color:#a4292e}
p{margin:0 0 20px} button,a{display:inline-flex;align-items:center;justify-content:center;cursor:pointer;text-decoration:none;border:2px solid #46242a;color:#46242a;background:#fff8e6;border-radius:14px;min-height:46px;font:inherit;font-weight:700;padding:8px 15px;box-shadow:0 3px #46242a}
button:active{transform:translateY(2px);box-shadow:none}
#shoot{background:#d83028;color:#fff5dc}#save{background:#64d7c2}
#desk{display:flex;gap:11px;flex-wrap:wrap}
#note{margin:23px 0 0;font-size:14px;color:#7a3e2f}
[hidden]{display:none!important}
#static{max-width:520px;margin:8vh auto;padding:22px}#static img{float:left;width:43%;margin:0 14px 0 0;border-radius:10px}
@media(max-width:650px){
 main{grid-template-columns:1fr;align-content:center;gap:19px;padding:14px 0}canvas{width:min(100%,40svh)}aside{text-align:center}#desk{justify-content:center}
 h1,small{display:none}p{font-size:14px;margin:0 0 12px}#note{margin-top:13px;font-size:13px}
 button,a{padding:6px 11px;min-height:42px;font-size:15px}}
</style>
<div id="static"><img src="POSTER" alt="小猫证件照"><h2>坐好，别动</h2><p>这是照相馆的预览。下载这份 HTML，在浏览器里打开，就能拖动飞虫给猫拍照。</p></div>
<main hidden><canvas width="1080" height="1920" aria-label="猫咪照相馆，按住并左右拖动小飞虫，或按方向键"></canvas>
<aside><small>一 寸 照　 /　 01</small><h1>坐好，别动</h1>
<p>按住画面左右拖动飞虫。<br>红线扫过的地方，猫就动不了了。</p>
<div id="desk"><button id="shoot">拍一张</button><button id="demo">看示范</button><a id="save" hidden download="我的猫咪证件照.png">存照片</a></div>
<div role="status" aria-live="polite" id="note">不碰飞虫，试试它能坐多直。</div></aside></main>
<script>
SKETCH
const $=id=>document.getElementById(id);
let elapsed=0,run=false,start=0,last=270,manual=true,token=0,ctx;
function audioStart(){
 try{ctx=ctx||new (window.AudioContext||window.webkitAudioContext)();ctx.resume()}catch{}
}
function beep(f,d=.12){
 if(!ctx)return;
 const o=ctx.createOscillator(),a=ctx.createGain(),s=ctx.currentTime;
 o.connect(a).connect(ctx.destination);o.frequency.value=f;
 a.gain.setValueAtTime(.001,s);a.gain.linearRampToValueAtTime(.12,s+.007);a.gain.exponentialRampToValueAtTime(.001,s+d);
 o.start(s);o.stop(s+d+.01)
}
function photo(){
 const p=layer(498,804,2);
 on(p,()=>{rect(0,0,498,804,cream);g.drawImage(exposed,43*D,120*D,454*D,660*D,22,22,454,660);words('坐 好 ，别 动',249,754,31,ink,900)});
 $('save').href=p.toDataURL('image/png');$('save').hidden=false
}
function now(){return (performance.now()-start)/1000}
function take(user,x=270){
 let id=++token;
 audioStart();beep(880);start=performance.now();elapsed=0;manual=user;run=true;last=x;lastRow=120;
 dragPath=user?[[0,x]]:[];$('save').hidden=true;$('shoot').textContent='重新拍';
 $('note').textContent=user?'左右拖动，趁它还没拍完。':'留意红线下方和底下的小窗。';
 function tick(){
  if(token!==id)return;
  let t=min(now(),6.91);
  booth(t,false);
  if(elapsed<4.133&&t>=4.133){beep(1450,.052);setTimeout(()=>{if(id===token)beep(790,.08)},70);photo();$('note').textContent='相片洗好了。点「存照片」留下这一张。'}
  elapsed=t;
  if(t<6.91)requestAnimationFrame(tick);else run=false
 }
 tick()
}
function steer(x){
 x=clamp(x,85,455);
 if(!run||!manual||now()>=4.133)take(true,x);
 else{last=x;dragPath.push([now(),x])}
}
function pointer(e){let b=cv.getBoundingClientRect();steer((e.clientX-b.left)*W/b.width)}
cv.onpointerdown=e=>{cv.setPointerCapture(e.pointerId);pointer(e)};
cv.onpointermove=e=>{if(cv.hasPointerCapture(e.pointerId)&&elapsed<4.133)pointer(e)};
window.onkeydown=e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();steer(last+(e.key==='ArrowLeft'?-45:45))}};
$('shoot').onclick=()=>take(true);$('demo').onclick=()=>take(false);
dragPath=[[0,270]];booth(0,0);$('static').remove();document.querySelector('main').hidden=false
</script></html>
