<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>最后一个音 · 看两次</title>
<style>
*{box-sizing:border-box}
body{background:#17191d;color:#efece6;margin:0;font:15px/1.6 system-ui,"PingFang SC","Microsoft YaHei",sans-serif}
main{width:min(970px,94vw);margin:20px auto 60px}header{display:flex;justify-content:space-between;align-items:baseline;border-bottom:1px solid #414348}h1{font-weight:500;letter-spacing:.09em;margin:0 0 12px;font-size:27px}
small,em{color:#f2c07a;font:12px/1.6 system-ui;letter-spacing:.09em}
nav{display:flex;gap:6px;margin:16px 0;flex-wrap:wrap}
label{flex:1;cursor:pointer;position:relative}label span{display:block;padding:11px 6px;text-align:center;background:#272b30;color:#cccdd0;border-radius:8px;font-size:15px;white-space:nowrap}input[type=radio]{position:absolute;width:1px;height:1px;opacity:0}input:checked+span{background:#ffdaad;color:#222;font-weight:650}input:focus-visible+span{outline:2px solid #ffda87}
section{display:none}main:has(#s0:checked) #stage0,main:has(#s1:checked) #stage1,main:has(#s2:checked) #stage2{display:block}
.pair{display:flex;justify-content:center;gap:10px}figure{margin:0;width:min(48.5%,35vh);min-width:0}
video{width:100%;display:block;border-radius:8px;background:#0e0f12;aspect-ratio:9/16}figcaption{display:flex;gap:7px;align-items:baseline;margin:5px 0;font-size:14px}
em{font-family:monospace;color:#ffdaad}p{color:#b8b6b4;margin:13px 0;font-size:14px}
details{background:#212428;border-radius:10px;padding:10px 14px;margin:14px 0}summary{cursor:pointer}summary:focus-visible{outline:1px solid #ffd599}
a{color:#ffdb9d}button{font:inherit;border:0;border-radius:7px;color:#ece7da;background:#3e424a;cursor:pointer;padding:9px 12px;min-height:42px}button:first-child{background:#ffdaad;color:#232427}
.run:not([hidden]){display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:8px;margin:10px auto}
.run input{width:min(95%,340px);accent-color:#f9ce91;cursor:pointer}
@media(max-width:500px){main{margin-top:12px}h1{font-size:21px}label span{font-size:13px;padding:11px 4px}small{font-size:11px}figcaption{font-size:12px}button{font-size:14px}nav{gap:4px}p{font-size:13px}.pair{gap:6px}}
main:has(#s3:checked) #stage3,main:has(#s4:checked) #stage4{display:block}
body{background:#10192a}main{max-width:790px}label span{background:#24334c}a{color:#9ee6df;text-decoration:none}
details{background:#1c2a41}#link{margin-top:-6px}nav{gap:4px}figcaption{gap:5px}
@media(max-width:410px){label span{font-size:13px;padding-inline:1px}figcaption{font-size:11px}}
</style>
<main><header><h1>最后一个音</h1><small>VIBE CODING　 /　 16 – 20</small></header>
<nav>MENU</nav>
<p id="hint">分别点开 A 和 B 听声音。换片前先暂停上一条。</p>
<p hidden id="link"><a href="play.html">画十个音，让小狗沿着你的曲子跑 ↗</a></p>
STAGES
</main>
<script>
const stages=[...document.querySelectorAll('section')];
const stop=()=>document.querySelectorAll('video').forEach(v=>v.pause());
document.querySelectorAll('input[type=radio]').forEach(el=>el.onchange=stop);
document.querySelector('#hint').textContent='先看左边的故事。切到其他组可同步播放，同时播放只听 A。';
stages.forEach((stage,idx)=>{
 let [a,b]=stage.querySelectorAll('video');
 if(!idx){a.onplay=()=>b.pause();b.onplay=()=>a.pause();return}
 const bar=stage.querySelector('.run'), [play,pause,again]=bar.querySelectorAll('button');
 const slider=bar.querySelector('input'),clock=bar.querySelector('output');
 bar.hidden=false;
 let linked=false;
 for(let v of [a,b]){
  v.src='out/'+v.dataset.id+'.mp4';
  v.preload='metadata';
  v.onplay=()=>{
   if(!linked){let other=v===a?b:a;other.pause();v.muted=false}
  };
  v.onended=()=>{if(linked){linked=false;b.muted=false;stop()}};
  v.onpause=()=>{
   if(linked&&!v.ended){linked=false;stop();b.muted=false}
  };
  v.ontimeupdate=()=>{
   if(linked&&v===b)return;
   if(linked&&!b.seeking&&Math.abs(b.currentTime-a.currentTime)>.055)b.currentTime=a.currentTime;
   slider.value=v.currentTime;clock.value=v.currentTime.toFixed(2)+' s'
  }
 }
 const seek=t=>{linked=false;stop();b.muted=false;a.currentTime=b.currentTime=t;slider.value=t;clock.value=t.toFixed(2)+' s'};
 slider.oninput=()=>seek(+slider.value);
 play.onclick=async()=>{
   if(a.ended||b.ended)seek(0);
   linked=true;b.muted=true;a.muted=false;b.currentTime=a.currentTime;
   try{await Promise.all([a.play(),b.play()])}catch{linked=false;stop();b.muted=false}
 };
 pause.onclick=()=>seek(a.currentTime);
 again.onclick=()=>seek(Number(again.dataset.t));
});
document.querySelector('#link').hidden=false;
</script></html>
