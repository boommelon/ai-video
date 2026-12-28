<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>最后一个音 · 画条路给小狗</title>
<style>
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 10% 10%,#273349,transparent 68%),#0c1424;color:#fff4dd;font:15px/1.6 system-ui,"PingFang SC","Microsoft YaHei",sans-serif}button{cursor:pointer;touch-action:manipulation;color:inherit;appearance:none;border:1px solid #40516b;border-radius:13px;background:#1b293f;padding:10px 13px;font:inherit}button:hover{border-color:#ffd984}button:focus-visible,canvas:focus-visible{outline:2px solid #ffcf71}button[aria-pressed=true]{background:#3b4a62;border-color:#8c9fbd}button:active{transform:translateY(1px)}#go{background:#ffdd86;border:0;color:#232335;font-weight:750;flex:1.45}
main{display:grid;grid-template-columns:min(44vw,47svh) min(43vw,455px);gap:clamp(20px,6vw,84px);justify-content:center;align-items:center;min-height:100svh;padding:20px}#scene{display:block;width:100%;aspect-ratio:9/16;border-radius:22px;box-shadow:0 24px 70px #050a1977;touch-action:none}h1{font-weight:720;font-size:clamp(30px,3.9vw,48px);margin:4px 0;letter-spacing:.08em}small{letter-spacing:.19em;color:#90e2de;font-size:11px}p{color:#bfcee4;margin:0 0 15px}section{min-width:0}section header:has(output){clear:both;float:none;display:flex;gap:4px}#save{padding:4px;flex:none}header,.row{display:flex;align-items:center;gap:7px;justify-content:space-between}.row{margin:12px 0}.row button{flex:1;padding-inline:5px}header button,.link{font-size:13px;padding:6px 11px;border-radius:50px}.link{background:none;border:0;color:#97d9e3}#board{display:block;touch-action:none;cursor:crosshair;width:100%;background:#101d31;border-radius:16px;border:1px solid #334761}output{font-size:13px;color:#ffdf96}footer{color:#92aaca;font-size:12px;margin-top:14px}button{white-space:nowrap}#finish{min-height:24px;display:block}
@media(max-width:710px){main{display:flex;flex-direction:column;padding:10px 12px calc(env(safe-area-inset-bottom) + 10px);gap:10px;min-height:0}#scene{height:clamp(240px,49svh,490px);width:auto;max-width:100%;border-radius:14px}section{width:min(100%,460px)}h1{font-size:21px;line-height:1.25}p{font-size:13px;margin-bottom:8px}#board{height:clamp(89px,15svh,140px)}.row{margin:8px 0}.row button{font-size:14px;padding:9px 2px}header small{display:none}header:first-child{float:right;margin-top:-1px}header button{font-size:12px;padding:4px 9px}footer{margin-top:8px}}
</style></head>
<body><main>
<canvas id="scene" width="810" height="1440" aria-label="小狗过桥。在桥上滑动可改旋律"></canvas>
<section><header><small>VIBE CODING　/　10 NOTES</small><button id="style" aria-pressed="false">换成像素</button></header>
<h1>最后一个音</h1>
<p>在下面画十个音。最后一笔，往哪儿走？</p>
<canvas id="board" width="900" height="316" tabindex="0" aria-label="横向划动写音符，方向键选音和改音高，空格播放"></canvas>
<div class="row"><button id="go">▶　出发</button><button id="last">只看结尾</button><button id="reset">恢复原曲</button></div>
<div class="row"><button id="low">末笔放平</button><button id="high">末笔上挑</button><button id="random">换首曲子</button></div>
<header><output id="finish" aria-live="polite"></output><button class="link" id="save">存下这首歌 ↓</button></header>
<footer>左右选音，上下调音高。电脑可用方向键和空格。保存后用浏览器打开文件，就能再演奏一次。</footer>
</section>
</main>
<script>
/*CODE*/
</script>
<script id="seed" type="application/json">null</script>
<script>
const $=id=>document.getElementById(id), preset=JSON.parse($('seed').textContent);
const board=$('board'),c=board.getContext('2d'),statusBox=$('finish');
let melody=preset?.keys||sample.slice(),art=preset?.art||0,sel=9,ac,bus,frame=0,playing=false,runningTime=-1,sc,mode='edit';
const letters=['D','E','F♯','G','A','B','C♯','D⁺'];
function graph(active=-1){
 c.clearRect(0,0,900,316);
 for(let j=0;j<10;j++){
   c.fillStyle=j===active?'#6ad9d835':j===sel?'#ffde9530':'#ffffff05';c.fillRect(j*90+6,10,78,296);
   for(let k=0;k<8;k++){c.fillStyle='#62718c';c.beginPath();c.arc(45+j*90,247-k*31,2.9,0,7);c.fill()}
 }
 c.beginPath();melody.forEach((v,j)=>c.lineTo(j*90+45,247-tones.indexOf(v)*31));c.strokeStyle='#f6ca72';c.lineWidth=6;c.lineJoin='round';c.stroke();
 c.font='bold 23px system-ui';c.textAlign='center';
 melody.forEach((v,j)=>{
   const k=tones.indexOf(v),x=j*90+45,y=247-k*31;
   c.beginPath();c.arc(x,y,j===sel||j===active?16:12,0,7);c.fillStyle=j===active?'#69ffe6':j===sel?'#ff9673':'#ffdf87';c.fill();c.fillText(letters[k],x,294)
 })
}
function artName(){ $('style').textContent=art?'换成雪山':'换成像素';$('style').setAttribute('aria-pressed',!!art)}
function refresh(msg='试试把最后一个音往下拉'){
 mode='edit';sc=scoreFor(5,melody);let a=scoreFor(0,melody),s=state(a,3.1);Object.assign(s,{pen:0,squash:0,z:1});
 ctx.save();ctx.scale(cv.width/540,cv.width/540);if(art)pixel(ctx,s);else frost(ctx,s,{});ctx.restore();
 artName();graph();statusBox.textContent=msg;$('go').textContent='▶　出发'
}
function silence(){cancelAnimationFrame(frame);playing=false;if(bus){bus.disconnect();bus=null}}
function sound(){
 if(!ac){let AC=window.AudioContext||window.webkitAudioContext;if(!AC)return;ac=new AC()}
 if(ac.state==='suspended')ac.resume();
 if(!bus){bus=ac.createGain();bus.gain.value=.5;bus.connect(ac.destination)}
}
function key(hz,at,volume=.21,len=.47,slide=1){
 if(!ac||!bus)return;
 for(let [ratio,level] of [[1,1],[2,.32],[3.003,.09]]){
   let osc=ac.createOscillator(),gain=ac.createGain();
   osc.frequency.setValueAtTime(hz*ratio,at);
   osc.frequency.exponentialRampToValueAtTime(hz*ratio*slide,at+len*.58);
   gain.gain.setValueAtTime(.0001,at);gain.gain.exponentialRampToValueAtTime(volume*level,at+.008);
   gain.gain.exponentialRampToValueAtTime(.0001,at+len);osc.connect(gain);gain.connect(bus);osc.start(at);osc.stop(at+len+.03)
 }
}
function drawNow(t){
 frameAt(art?2:5,t,sc);let active=-1;
 sc.nodes.forEach((p,j)=>{if(t>=p.f/30&&t<sc.end)active=j});graph(active)
}
function start(from=0){
 silence();sound();playing=true;mode='run';sc=scoreFor(5,melody);
 const now=()=>ac?ac.currentTime:performance.now()/1000;
 let zero=now()+.035-from,at=(t,hz,vol,len,slide)=>{if(t>=from)key(hz,t+zero,vol,len,slide)};
 for(const p of sc.nodes){at(p.draw/30,p.hz*2,.053,.17);at(p.f/30,p.hz,.32,.88);at(p.f/30,p.hz/2,.09,.24)}
 at(.13,415,.15,.39,1.4);at(5.65,sc.nodes[9].hz*.5,.12,.53,sc.roof?2.42:.76);
 at(sc.end,146.83,.25,.51);at(sc.hello,587.33,.24,.31,1.3);at(sc.hello+.32,440,.19,.32,.68);
 [293.6648,369.995,440,587.33].forEach((h,j)=>at(sc.hello+.6+j*.045,h,.14,.63));
 statusBox.textContent='听听每一步。';$('go').textContent='■　停下';
 function tick(){
   runningTime=Math.max(from,now()-zero);drawNow(Math.min(7.99,runningTime));
   if(runningTime<8)frame=requestAnimationFrame(tick);
   else{playing=false;mode='done';$('go').textContent='▶　再来';statusBox.textContent=sc.roof?'飞上屋顶啦！':'在门口碰头了！'}
 } tick()
}
$('go').onclick=()=>{if(playing){silence();refresh()}else start()};
$('last').onclick=()=>start(4.48);
$('style').onclick=()=>{art=art?0:2;artName();if(!playing){if(mode==='done')drawNow(7.99);else refresh('保留刚才画的十个音。')}};
function change(which){
 silence();if(which==='reset')melody=sample.slice();
 if(which==='random')melody=melody.map(()=>tones[Math.floor(Math.random()*8)]);
 if(which==='low')melody[9]=melody[8];
 if(which==='high'){melody[8]=Math.min(7,melody[8]);melody[9]=12}
 sel=9;refresh(which==='high'?'最后两点组成上坡。':'按出发，听听这条路。')
}
for(const id of ['reset','high','low','random'])$(id).onclick=()=>change(id);
function edit(index,k){
 let newPitch=tones[sat(Math.round(k),0,7)];
 melody[index]=newPitch;sel=index;refresh('第 '+(index+1)+' 个音　'+letters[tones.indexOf(newPitch)]);if(ac)key(sc.nodes[sel].hz,ac.currentTime)
}
for(const el of [board,cv]){
 let drag=null;
 function dragTo(e){
   let r=el.getBoundingClientRect(),x=(e.clientX-r.left)/r.width,y=(e.clientY-r.top)/r.height;
   let j=el===cv?Math.round((540*x-128)/28):Math.floor(x*10);
   let h=(560-y*960)/10;
   let k=el===cv?tones.reduce((best,val,l)=>Math.abs(h-val)<Math.abs(h-tones[best])?l:best,0):Math.round((247-y*316)/31);
   j=sat(j,0,9);k=sat(k,0,7);
   if(drag.j===j&&drag.k===k)return;
   if(drag.j>=0){let d=j-drag.j;for(let m=1;m<Math.abs(d);m++)melody[drag.j+Math.sign(d)*m]=tones[Math.round(mix(drag.k,k,m/Math.abs(d)))]}
   drag.j=j;drag.k=k;edit(j,k)
 }
 el.onpointerdown=e=>{
   if(drag||e.button!==0)return;
   if(el===cv){let r=cv.getBoundingClientRect(),yy=(e.clientY-r.top)/r.height;if(yy<.385||yy>.66)return}
   silence();sound();el.setPointerCapture(e.pointerId);drag={j:-1,id:e.pointerId};dragTo(e)
 };
 el.onpointermove=e=>{if(drag?.id===e.pointerId)dragTo(e)};
 el.onpointerup=el.onlostpointercapture=el.onpointercancel=e=>{if(drag?.id===e.pointerId)drag=null}
}
board.onkeydown=e=>{
 if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown',' '].includes(e.key))return;
 e.preventDefault();if(e.key===' ')return $('go').click();
 silence();sound();sel=sat(sel+(e.key==='ArrowLeft'?-1:e.key==='ArrowRight'?1:0),0,9);
 edit(sel,tones.indexOf(melody[sel])+(e.key==='ArrowUp'?1:e.key==='ArrowDown'?-1:0))
};
$('save').onclick=()=>{
 $('seed').textContent=JSON.stringify({keys:melody,art});
 let a=document.createElement('a'),url=URL.createObjectURL(new Blob(['<!doctype html>\n'+document.documentElement.outerHTML],{type:'text/html;charset=utf-8'}));
 a.href=url;a.download='我的十个音.html';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),8000)
};
document.addEventListener('visibilitychange',()=>{if(document.hidden&&playing){silence();refresh('回来啦，点出发重新演奏。')}});
refresh(preset?'听听这条路会把它送去哪儿。':undefined)
</script></body></html>
