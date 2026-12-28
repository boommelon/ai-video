// Preserve the pause between taps. Equal pitches can carry two distinct rhythms.
const PRESET=null;
const originalDocument='<!doctype html>'+document.documentElement.outerHTML;
let answerTimes=[],against=0,compareAt=-1;
function seconds(seq){return seq.reduce((s,e)=>s+e.gap,0)}
function cue(seq,start){let at=start;for(let e of seq){at+=e.gap;ding(e.j,at)}return at}
function exportTune(){
 if(phase!=='write'||tune.length<2)return;
 let code=originalDocument.replace(/const PRESET=[^;]*;/,'const PRESET='+JSON.stringify(tune)+';');
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([code],{type:'text/html;charset=utf-8'}));
 a.download='听一次再弹.html';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
function meter(){
 let span=max(.1,seconds(tune),seconds(answerTimes));
 [tune,answerTimes].forEach((seq,r)=>{
  let at=0,y=406+42*r;
  words(r===0?'原':'回',56,y+6,20,'#f8edd6');rect(86,y,387,2,'#bbe9ff54');
  for(let e of seq){
   at+=e.gap;oval(86+387*at/span,y,7,7,hues[e.j])
  }
  let offset=r===1?against:.19,elapsed=compareAt-offset;
  if(elapsed>=0&&elapsed<=seconds(seq)+.22){
   rect(85+387*min(elapsed,seconds(seq))/span,y-13,3,27,'white')
  }
 })
}
function compare(){
 if(phase!=='read'||$('ab').disabled)return;
 wake();clearTimeout(timer);$('ab').disabled=true;
 against=cue(tune,.19)+.94;let until=cue(answerTimes,against)+.46;
 let token=generation;
 function frame(){
  if(token!==generation)return;
  let t=ctx?ctx.currentTime-started:until;compareAt=t;
  let active=t>=against?answerTimes:tune,when=t>=against?against:.19,j=-1;
  for(let e of active){when+=e.gap;if(t>=when&&t<when+.17)j=e.j}
  if(t>=until){compareAt=-1;$('ab').disabled=false;songBoard();return}
  songBoard(j);requestAnimationFrame(frame)
 }
 let started=ctx?.currentTime||0;frame()
}

const $=id=>document.getElementById(id);
const message=t=>$('status').textContent=t;
let mode=0,phase='idle',generation=0,ctx,mixer,epoch,timer=0;
const menu=[...document.querySelectorAll('nav button')];
const copy=[
 ['学得像吗','点「开拍」，左右拖动飞虫。红线扫到脖子的时候换个方向。也可以按 ← →。'],
 ['下一滴','点「开始」后，左右拖动或轻点半边屏幕移动黄杯。只管金色的雨。也可以按 ← →。'],
 ['趁它没破','先按住左边，再用另一根手指按右边。泡泡拉长时先松左手。电脑按住 A 再按 L。'],
 ['只听一遍','两人轮流。第一位点杯子留一串音，第二位听完，凭耳朵用同样的杯子接回来。按键 1 到 5 也能弹。']
];
function btn(id,s,f,hot=false){
 let b=document.createElement('button');b.id=id;b.textContent=s;b.className=hot?'hot':'';
 b.onclick=f;$('actions').append(b);return b
}
function wake(){
 try{ctx??=new (window.AudioContext||window.webkitAudioContext)();ctx.resume();
 if(!mixer){mixer=ctx.createGain();mixer.gain.value=.48;mixer.connect(ctx.destination)}}catch{}
}
function tone(f,d=.36,end=f,vol=.22,when=0,type='sine'){
 if(!ctx||!mixer)return;
 let s=ctx.currentTime+when,o=ctx.createOscillator(),a=ctx.createGain();
 o.type=type;o.connect(a);a.connect(mixer);
 o.frequency.setValueAtTime(f,s);o.frequency.exponentialRampToValueAtTime(max(1,end),s+d*.77);
 a.gain.setValueAtTime(.0001,s);a.gain.linearRampToValueAtTime(vol,s+.008);a.gain.exponentialRampToValueAtTime(.0001,s+d);
 o.start(s);o.stop(s+d+.01)
}
function ding(j,delay=0){
 if(j<0){tone(319,.18,57,.24,delay,'triangle');tone(794,.15,150,.125,delay+.018,'triangle');return}
 let f=notes[j];tone(f,1.45,f,.29,delay);tone(f*2.68,.54,f*2.68,.086,delay);tone(f*4.54,.29,f*4.54,.026,delay)
}
function reset(){
 generation++;clearTimeout(timer);
 if(mixer){mixer.disconnect();mixer=null}
 manualFlow=null;plays=null;phase='idle';fingers.clear();press=null
}
function start(next){
 reset();wake();phase=next;epoch=performance.now()
}
const now=()=>max(0,(performance.now()-epoch)*.001);
function loop(draw){
 let id=generation;
 function tick(){if(generation===id&&draw(now())!==false)requestAnimationFrame(tick)}
 tick()
}
function select(k){
 reset();mode=k;
 menu.forEach((m,i)=>{m.classList.toggle('on',i===k);m.setAttribute('aria-pressed',i===k)});
 $('num').textContent='0'+(k+1)+'  /  04     ·     手 指 实 验';$('title').textContent=copy[k][0];$('guide').textContent=copy[k][1];$('actions').replaceChildren();
 document.body.style.setProperty('--t',['#ffbe65','#67e6df','#f8acc3','#ffdc86'][k]);
 if(k===0){
  btn('shoot','开拍',()=>shoot(false),true);btn('demo','看示范',()=>shoot(true));
  btn('swap','学上一张',swap).hidden=true;btn('save','存合照',save).hidden=true;
  dragPath=[[0,270]];lastRow=120;booth(0,0);
  message('拍两次后，可以让它照着上一次的姿势再摆一次。')
 }else if(k===1){
  btn('go','开始',()=>drops(false),true);btn('demo','看示范',()=>drops(true));btn('repeat','重放我的操作',replay).hidden=!myCup;
  rain(.16,0);message('黄杯只有两个位置。留意雨滴落到杯口的那一刻。')
 }else if(k===2){
  btn('gentle','看交接',()=>showFilm(0));btn('burst','看拉破',()=>showFilm(1));btn('clear','重来',()=>select(2));
  transfer(2.34,0);message('直接按住画面左半边开始。太早松手或拉太远都接不住。')
 }else{
  btn('pass','交给朋友',pass,true);btn('card','存成听力题',exportTune);btn('ab','听两遍对比',compare).hidden=true;btn('listen','听一次',listen).hidden=true;btn('restart','换一段',()=>select(3));
  tune=[];reply=[];answerTimes=[];compareAt=-1;phase='write';songBoard();updateSong()
 }
}
let sample=null,prev=null,borrow=false,lastX=270;
function shoot(auto,x=270){
 start(auto?'demo':'shoot');x=clamp(x,84,456);let flashed=false,shaped=false,click=false;
 lastX=x;dragPath=auto?[]:[[0,x]];lastRow=120;marks.length=0;
 $('swap').hidden=$('save').hidden=true;
 message(auto?'注意小窗里的猫脸。':'趁红线还没到底，在画面上左右拖动。');
 tone(720,.12);
 loop(time=>{
  let t=min(7.86,time);booth(t,false);
  if(t>=4.133&&!flashed){
   flashed=true;tone(1200,.09,187);tone(820,.12,211,.2,.085);
   message('洗好了，先看它盯着哪里。')
  }
  if(t>=5.65&&!shaped){tone(228,.96,761);shaped=true}
  if(t>=7.3&&!click){tone(978,.17,209);click=true}
  if(time>=7.86){
   prev=sample;sample=marks.slice();borrow=false;phase='printed';
   $('save').hidden=false;$('swap').hidden=!prev;$('swap').textContent='学上一张';
   message(prev?'照片不换。点「学上一张」看看它记得哪条弯。':'再拍一次，试试朝相反的方向拖。');return false
  }
 })
}
function drag(x){
 if(phase==='shoot'&&now()<4.13){lastX=clamp(x,84,456);dragPath.push([now(),lastX])}
}
function swap(){
 if(phase!=='printed'||!prev)return;
 borrow=!borrow;marks.splice(0,marks.length,...(borrow?prev:sample));booth(7.86,false);
 $('swap').textContent=borrow?'学这一张':'学上一张';message(borrow?'它摆的是上一张。左边的照片还在。':'它又学回刚拍的这张了。')
}
function save(){
 let link=document.createElement('a');link.href=cv.toDataURL('image/png');link.download='两只猫.png';link.click()
}
let myCup=null;
function replay(){if(myCup)drops(false,myCup)}
function drops(auto,rec=null){
 start(auto?'demo':rec?'replay':'rain');plays=auto?null:rec||[[0,314]];
 let events=0,success=0,fail=0;
 message(rec?'正在重放你上次移动杯子的时刻。':'金色雨滴快到了。');
 loop(time=>{
  let t=min(8.99,time),list=hits(0);rain(t,0);
  while(events<list.length&&list[events].t<=t){
   let e=list[events++];ding(e.j);
   if([226,314].includes(e.x)){
    if(e.j<0)fail++;else success++;
    message('金色雨滴　接住 '+success+'　漏掉 '+fail)
   }
  }
  if(time>=9){
   if(!auto&&!rec){myCup=plays.slice();$('repeat').hidden=false}
   phase='result';message('金色雨滴接住了 '+success+' / '+(success+fail)+' 颗。'+(fail?'再试试最后那次折返。':'一个都没漏！'));return false
  }
 })
}
function cup(x){
 if(phase!=='rain')return;let v=x<270?226:314;
 if(plays.at(-1)[1]!==v)plays.push([now(),v])
}
// Two touches share a membrane. The capture order, extension and time determine the outcome.
const fingers=new Map();
let press=null,ending='',lastNote=0;
function filmNotes(t,h,prev){
 if(prev<h.start&&t>=h.start)tone(734,.45,920);
 if(prev<h.release&&t>=h.release&&(h.snap===null||h.release<h.snap))tone(460,.65,910);
 if(h.snap!==null&&prev<h.snap&&t>=h.snap){tone(1205,.25,74,.52,0,'triangle');tone(468,.12,64,.32,.02)}
 if(t>=h.start&&t<h.release&&(!h.snap||t<h.snap)&&t-lastNote>.115){
  lastNote=t;tone(235+415*clamp(strain(h.a,h.b,t-h.start)),.26)
 }
}
function showFilm(alt){
 start('demo');message(alt?'两根手指都不肯先松。':'留意左手松开的时刻。');lastNote=0;
 let prev=-1;tone(256,1.2,540);
 loop(t=>{
  let h=sceneState(t,alt);
  filmNotes(t,h,prev);prev=t;transfer(min(t,7.96),alt);
  if(t>=8){phase='result';message('按住左半边试一试。');return false}
 })
}
function join(id,x,y){
 if(phase!=='film'){
  if(x>=270){message('先用左手托起泡泡，再按右边。');return}
  start('film');ending='';lastNote=0;let prev=-1;
  manualFlow={a:{x:clamp(x,114,216),y:clamp(y,350,690)},b:{x:353,y:516},start:Infinity,release:Infinity,snap:null};
  fingers.set(id,'a');tone(256,1.2,540);message('保持左手按住。右手在旁边轻轻按一下。');
  loop(t=>{
   let h=manualFlow;
   if(ending==='early'){
    let u=min(1,(t-h.fail)/.82);
    theatre(t);membrane(h.a.x,h.a.y-84+629*u*u,0,85,0,t,0);
    if(u>=1){phase='result';message('没接上。等右边碰到再松左手。');return false}
    return
   }
   if(!ending&&t>=h.start&&strain(h.a,h.b,t-h.start)>=1)popNow(t);
   if(!ending&&h.start!==Infinity)message('先松左手　·　张力 '+Math.round(100*clamp(strain(h.a,h.b,t-h.start)))+'%');
   filmNotes(t,h,prev);prev=t;transfer(t,false);
   if(ending&&t-h.fail>2.45){
    phase='result';message(ending==='ok'?'接住了！换个人先按，再传一次。':'拉破了。下次早点松左手。');return false
   }
  })
 }else if(!ending&&manualFlow.start===Infinity&&x>=270&&!fingers.has(id)){
  fingers.set(id,'b');manualFlow.b={x:clamp(x,286,417),y:clamp(y,350,690)};
  manualFlow.start=now();message('松左手，右手接。')
 }
}
function popNow(t){
 let h=manualFlow;ending='pop';h.fail=h.snap=t;h.origin={a:{...h.a},b:{...h.b}};message('啪！')
}
function stretch(id,x,y){
 if(mode!==2||phase!=='film'||ending||!fingers.has(id))return;
 let side=fingers.get(id);
 manualFlow[side]={x:side==='a'?clamp(x,85,238):clamp(x,286,445),y:clamp(y,350,690)};
 if(manualFlow.start!==Infinity&&strain(manualFlow.a,manualFlow.b,now()-manualFlow.start)>=1)popNow(now())
}
function release(id){
 if(phase!=='film'||!fingers.has(id)||ending)return;
 let m=manualFlow,which=fingers.get(id),t=now();fingers.delete(id);
 if(which==='b'){m.start=Infinity;message('右边松开了，再试一次。');return}
 m.fail=t;
 if(m.start===Infinity){ending='early';tone(364,.48,58);return}
 if(strain(m.a,m.b,t-m.start)>=1){popNow(t);return}
 ending='ok';m.release=t;message('交接成功。')
}
// A hand-off by ear. Never show the first tune to the second player.
let tune=[],reply=[],lastSong;
function songBoard(j=-1){
 g.drawImage(nightscape(),0,0,W,H);
 rect(0,0,W,H,'#0608144d');
 let n=phase==='write'?tune.length:reply.length;
 words(({write:'你来出题',locked:'给下一位',hearing:'只用耳朵',answer:'轮到你了',read:tune.map(e=>e.j).join()===reply.join()?'听对了！':'差一点'})[phase],270,202,43,'#fff4db');
 if(phase==='read'){
  for(let row=0;row<=1;row++){
   let seq=row?reply:tune.map(e=>e.j);
   for(let k=0;k<seq.length;k++){
    let x=270+(k-(seq.length-1)/2)*44,y=286+54*row;
    oval(x,y,18,18,hues[seq[k]]);words(String(seq[k]+1),x,y+7,21,'#12182d');
    if(row&&seq[k]!==tune[k].j)rim(x,y,22,22,'#ff676a',3)
   }
  }
  meter()
 }else if(phase!=='locked'&&phase!=='hearing'){
  let count=phase==='answer'?tune.length:8;
  for(let k=0;k<count;k++)oval(270+(k-(count-1)/2)*36,298,8,8,k<n?'#ffdb92':'#6c758a')
 }
 if(!['hearing','locked'].includes(phase)){
  for(let m=0;m<5;m++){
   let x=54+m*108;
   glass(x,m,.12,m===j?[{j:m,t:.08}]:[]);
   words(String(m+1),x,511,24,hues[m])
  }
 }else{
  for(let m=-6;m<=6;m++)frame(262+m*24,592-23-47*cos(m*.64)**2,14,46+94*cos(m*.64)**2,7,'#ffcf8fb0')
 }
 grain(.34)
}
function updateSong(){
 $('pass').hidden=phase!=='write';$('pass').disabled=tune.length<2;
 $('listen').hidden=phase!=='locked';$('ab').hidden=phase!=='read';$('card').hidden=phase!=='write';$('card').disabled=tune.length<2;
 if(phase==='write')message(tune.length+' / 8　任点 2 到 8 个音，再交给朋友。');
 if(phase==='locked')message('戴上耳机或调大音量。你只能听一次。');
 if(phase==='hearing')message('听完再弹，杯子的顺序从低到高。');
 if(phase==='answer')message('已经弹了 '+reply.length+' / '+tune.length+' 个，也试试跟上节奏。');
 if(phase==='read')message('上排原句，下排回答。红圈是错音，光点间距表示停顿。')
}
function playCup(j){
 if(!['write','answer'].includes(phase)||j<0||j>4)return;
 wake();
 if(phase==='write'){
  if(tune.length===8)return;
  let t=performance.now();tune.push({j,gap:tune.length?clamp((t-lastSong)/1000,.12,2.5):0});lastSong=t
 }else{
  let t=performance.now();answerTimes.push({j,gap:reply.length?clamp((t-lastSong)/1000,.12,2.5):0});lastSong=t;
  reply.push(j);if(reply.length===tune.length)phase='read'
 }
 ding(j);songBoard(j);updateSong();clearTimeout(timer);timer=setTimeout(()=>songBoard(),186)
}
function pass(){
 if(phase!=='write'||tune.length<2)return;reset();phase='locked';songBoard();updateSong()
}
function listen(){
 if(phase!=='locked')return;
 wake();phase='hearing';songBoard();updateSong();let d=.31;
 for(let x of tune){d+=x.gap;ding(x.j,d)}
 timer=setTimeout(()=>{phase='answer';songBoard();updateSong()},1000*(d+.53))
}
function point(e){let b=cv.getBoundingClientRect();return [(e.clientX-b.left)*W/b.width,(e.clientY-b.top)*H/b.height]}
cv.onpointerdown=e=>{
 cv.setPointerCapture(e.pointerId);let [x,y]=point(e);
 if(mode===2){join(e.pointerId,x,y);return}
 press=e.pointerId;
 if(mode===0){if(phase!=='shoot')shoot(false,x);else drag(x)}
 if(mode===1){if(phase!=='rain')drops(false);cup(x)}
 press=e.pointerId;if(mode===3&&y>423)playCup(floor(x/108))
};
cv.onpointermove=e=>{
 let [x,y]=point(e);if(mode===2)return stretch(e.pointerId,x,y);
 if(e.pointerId!==press)return;
 if(mode===0)drag(x);if(mode===1)cup(x)
};
cv.onpointerup=cv.onpointercancel=e=>{if(press===e.pointerId)press=null;release(e.pointerId)};
window.onkeydown=e=>{
 let k=e.key.toLowerCase();
 if(mode===3&&/^[1-5]$/.test(k)&&!e.repeat)playCup(Number(k)-1);
 if(mode===2&&!e.repeat&&['a','l'].includes(k))join(k,k==='a'?132:388,545);
 if(mode<2&&['arrowleft','arrowright'].includes(k)){
  e.preventDefault();let d=k==='arrowleft'?-1:1;
  if(mode===0)drag(lastX+d*55);else cup(270+d*80)
 }
};
window.onkeyup=e=>release(e.key.toLowerCase());
menu.forEach((m,i)=>m.onclick=()=>select(i));
$('fallback').remove();document.querySelector('main').hidden=false;select(0)

if(PRESET){select(3);tune=PRESET;pass()}
