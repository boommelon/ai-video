'use strict';
const cv=document.getElementById('scene')||document.querySelector('canvas'),ctx=cv.getContext('2d',{alpha:false});
const sat=(x,a=0,b=1)=>Math.max(a,Math.min(x,b)), mix=(a,b,w)=>a+(b-a)*w;
function fade(t,a,b){let x=sat((t-a)/(b-a));return x*x*(3-2*x)}
const tones=[0,2,4,5,7,9,11,12], sample=[0,4,7,9,7,4,2,0,2,12], landings=[114,126,138,150,168,174,186,198,210,228];
function scoreFor(i,keys=null){
  const lead=i===5?60:0;
  let levels=keys||sample.slice();
  if(!keys&&i===3)levels[9]=levels[8];
  let nodes=levels.map((h,j)=>({x:128+j*28,y:560-10*h,f:landings[j]-lead,hz:440*2**((h-7)/12),draw:lead?[26,34,42,52,66,77,90,103,117,148][j]:[26,33,40,46,52,58,65,71,78,90][j]}));
  // The spring takes its extra impulse from the uphill interval. Check its
  // ballistic apex against the height of the roof, before selecting a landing.
  const last=nodes[9],vy=209+19.5*Math.max(0,levels[9]-levels[8]),gravity=1060;
  const top=last.y-vy*vy/(2*gravity),roof=top<=428;
  let y=roof?428:560,flight=(vy+Math.sqrt(vy*vy+2*gravity*(y-last.y)))/gravity;
  const end=(228-lead+Math.round(flight*30))/30, hello=end+7/30;
  return {lead,nodes,roof,end,hello,top,levels:Array.from(levels),vy}
}
function state(sc,t){
  let {lead,nodes,roof,end,hello}=sc, f=30*t, start={x:100,y:560,draw:18}, prev=start,progress=0,tip=[100,560];
  for(const b of nodes){
    let u=sat((f-prev.draw)/(b.draw-prev.draw));progress+=u;
    tip=[mix(prev.x,b.x,u),mix(prev.y,b.y,u)]; if(u<1)break;prev=b
  }
  const lastDraw=nodes[9].draw;
  const pen=fade(f,5,18)*(1-fade(f,lastDraw+1,lastDraw+10));
  const pt=[{x:70,y:560,f:102-lead},...nodes,{x:439,y:roof?428:560,f:Math.round(end*30)}];
  let x=57+9*fade(f,0,13)-9*fade(f,88-lead,96-lead)+13*fade(f,96-lead,102-lead),y=560,air=0,tilt=.12*fade(f,1,11)-.21*fade(f,24,45),squash=fade(f,89-lead,98-lead)*(1-fade(f,98-lead,102-lead)),look=fade(t,hello-.07,hello+.26);
  if(f>=102-lead){
    for(let j=1;j<pt.length;j++){
      let a=pt[j-1],b=pt[j],dt=b.f-a.f,u=sat((f-a.f)/dt),v=4*u*(1-u),dy=b.y-a.y;
      const height=j===11?530*(dt/30)**2/4:(10+dt*.41+Math.abs(dy)*.19)*(dt<9?.7:1);
      x=mix(a.x,b.x,u);y=mix(a.y,b.y,u)-v*height;air=v;
      tilt=.32*Math.tanh((dy+height*(8*u-4))*.014)*Math.sin(Math.PI*u)**.45;
      squash=.94*Math.exp(-Math.pow((f-b.f)/1.45,2))+.65*Math.exp(-Math.pow((f-a.f)/1.5,2));
      if(f<=b.f)break
    }
    if(t>end){squash=Math.exp(-7*(t-end))*Math.cos((t-end)*26);tilt=-look*.07;}
  }
  return {t,x,y,air,tilt,squash,look,friend:fade(t,hello,hello+.32),roof,end,nodes,tip,progress,pen}
}
function duet(){
 const a=scoreFor(5,sample.slice(0,9).concat(2)),b=scoreFor(5);
 b.lead-=96;b.end+=3.2;b.hello+=3.2;
 b.nodes.forEach(n=>{n.f+=96});b.nodes[9].draw=245;
 return {a,b,lift:[215,245]}
}
function pair({a,b,lift},t){
 const one=state(a,t),two=state(b,t),h=fade(t,lift[0]/30,lift[1]/30);
 const enter=fade(t,3.42,4.34),into=fade(t,6.16,6.93);
 if(t>6.16){
   one.x+=61*into;one.y-=7*Math.abs(Math.sin(into*Math.PI*2));
   one.tilt=0;one.air=.33*Math.abs(Math.sin(into*Math.PI*2))
 }
 two.x-=124*(1-enter);two.y-=8*Math.abs(Math.sin(enter*Math.PI*3));
 if(enter>0&&enter<1)two.air=.44*Math.abs(Math.sin(enter*Math.PI*3));
 let s={...two,first:one,enter,into,door:fade(t,5.95,6.32)*(1-fade(t,6.76,7.06)),h,tip:one.tip,progress:one.progress,pen:one.pen};
 s.nodes=one.nodes.map((p,k)=>{
   let q=b.nodes[k];
   return {...p,y:mix(p.y,q.y,h),f:t>=q.f/30?q.f:p.f,second:t>=q.f/30}
 });
 if(t>5.8){
   s.pen=fade(t,6.74,7.13)*(1-fade(t,8.18,8.61));s.tip=[380,s.nodes[9].y]
 }
 return s
}
