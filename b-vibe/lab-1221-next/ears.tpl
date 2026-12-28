<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>闭眼听两遍</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#161523;color:#fff1cd;font:16px/1.6 system-ui,sans-serif}
main{max-width:530px;margin:5vh auto;padding:22px}button{cursor:pointer;font:600 15px/1.3 system-ui;background:#32313f;color:white;border:1px solid #5f5964;border-radius:12px;padding:15px;margin:5px 3px;min-height:52px}button:disabled{opacity:.4}small{color:#75e8d8;letter-spacing:.11em}p{color:#d5d2d9}.row{display:flex}.row button{flex:1}
button.hot{background:#ffcf7a;color:#161523}.active{outline:2px solid #7de4dd}progress{width:100%;height:9px;accent-color:#7de4dd}textarea{width:100%;margin-top:18px;background:#242433;color:#fff;border:1px solid #51495f;border-radius:10px;padding:12px;font:inherit;resize:vertical}h1{margin:12px 0 2px}#reveal{color:#ffe4a3;margin-top:12px}
</style>
<main>
<small id="count">声音对照</small><h1>闭眼听两遍</h1><p>先听两条，再看问题。画面藏起来以后，你脑海里出现了什么？</p>
<div class="row"><button id="one">听 A</button><button id="two">听 B</button></div><progress value="0" max="1"></progress>
<textarea aria-label="自己的猜测" placeholder="可选，记下一句猜测。内容只留在当前页。" rows="2"></textarea>
<p id="ask">下载 HTML 后用浏览器打开。完整听过两条，问题才会出现。</p>
<div id="choices" hidden><button id="a">选 A</button><button id="b">选 B</button><button id="unsure">听不出来</button></div>
<div id="reveal" hidden></div><button class="hot" id="next" hidden>下一组</button></main>
<script>
const clips=CLIPS;
const by=id=>document.getElementById(id),buttons=[by('one'),by('two')],bar=document.querySelector('progress');
const questions=[
 ['哪一条在最后又漏接了两滴水？','黄杯先向右挪。赶回左边的那条，最后两声是杯口的清响。留在右边的那条，最后两滴打在台面上。','留意一开始的啪声还会不会回来。'],
 ['哪一条里两个人都没先松手？','左手及时松开，泡泡会弹回右手。如果一直拉，滑音会在快到第五秒时断开，随后两声小跳音对应两颗新泡泡。','留意不断升高的声音怎样收尾。']
];
let round=0,order,heard,solved,scores=[],current;
function begin(){
 if(current)current.pause();current=null;
 by('count').textContent='盲 听　 /　0'+(round+1)+'　共两组';
 order=Math.random()<.5?[0,1]:[1,0];heard=[false,false];solved=false;
 buttons.forEach((b,i)=>{b.className='';b.textContent='听 '+('AB'[i])});
 for(let id of ['choices','reveal','next'])by(id).hidden=true;
 document.querySelector('textarea').value='';bar.value=0;
 by('ask').textContent='完整听过两条后再选。可以重听。'
}
function play(i){
 if(current)current.pause();let q=current=new Audio(clips[round][order[i]]);
 buttons.forEach((b,j)=>b.classList.toggle('active',j===i));
 q.ontimeupdate=()=>{if(current===q)bar.value=(q.currentTime/q.duration)||0};
 q.onended=()=>{
  if(q!==current)return;
  buttons[i].className='';buttons[i].textContent='重听 '+('AB'[i]);heard[i]=true;
  if(heard.every(Boolean)&&!solved){by('ask').textContent=questions[round][0];by('choices').hidden=false}
 };
 q.play().catch(()=>{if(q===current)by('ask').textContent='播放没有开始。请用支持 MP3 的浏览器重新打开。'})
}
function choose(i){
 if(solved||!heard.every(Boolean))return;
 solved=true;by('choices').hidden=true;
 let right=order.indexOf(1),ok=i===right;scores.push(ok);
 by('reveal').textContent=(ok?'猜中了。':'答案是 '+('AB'[right])+'。')+questions[round][1]+(round?'　这次听对了 '+scores.filter(Boolean).length+' / 2 组。':'');
 by('reveal').hidden=by('next').hidden=false;by('next').textContent=round?'重新打乱':'下一组'
}
buttons.forEach((b,i)=>b.onclick=()=>play(i));
by('a').onclick=()=>choose(0);by('b').onclick=()=>choose(1);by('unsure').onclick=()=>choose(-1);
by('next').onclick=()=>{if(round)scores=[];round=1-round;begin()};begin()
</script></html>
