// Space is 540 x 960. The portrait is exposed from local y=0 to 468.
const {min,max,cos,sin,PI,abs,exp,sqrt} = Math;
const limit = (n,a=0,b=1)=>max(a,min(b,n));
const smooth = u=>(u=limit(u),u*u*(3-2*u));
const ease = (t,a,b)=>smooth((t-a)/(b-a));
const mix = (a,b,k)=>a+(b-a)*k;
function ramp(t, keys) {
  for (let i=1;i<keys.length;i++) {
    const [a,x]=keys[i-1], [b,y]=keys[i];
    if(t<=b) return mix(x,y,ease(t,a,b));
  }
  return keys.at(-1)[1];
}
const beats = {
  start:0, crossed:18, expose:36, right:79, left:95, turn:110, shutter:126,
  print:142, question:152, chin:179, chest:199, waist:217, check:232,
  hip:250, proud:267, proud2:277, interrupt:300, land:329, glance:350,
  brush:375, nose:411, title:419, wink:430, close:440
};
const early = [[0,90,246],[.6,242,323],[1.16,352,208],[1.73,150,238],
               [2.15,238,344],[2.52,388,414],[3.04,90,502],[3.54,387,578],
               [4.09,248,642],[4.65,-45,705]];
function flight(t,dir=1) {
  let x=ramp(t,early.map(([at,x])=>[at,x]));
  return {x:242+dir*(x-242), y:ramp(t,early.map(([at,,y])=>[at,y]))+6*sin(16*t)};
}
const follow=(t,dir)=>(flight(t-.11,dir).x-242)*.49*ease(t,2.13,2.44);
function expose(events,dir=1) {
  const a=events.expose/30, b=events.shutter/30;
  return Array.from({length:235},(_,i)=>{
    const t=mix(a,b,i/234);
    return {t,offset:follow(t,dir),look:limit((flight(t,dir).x-242)/95,-1,1)};
  });
}
function sequence(dir=1) {
  return {beats,dir,history:expose(beats,dir)};
}
function state(track,t,frame) {
  const {history,dir,beats:b}=track;
  const p=(a,c)=>ease(frame,a,c), pulse=(a,w)=>exp(-(((frame-a)/w)**2));
  const out=p(b.shutter+2,b.print+3), lift=p(355,b.brush)*(1-p(379,410));
  const cut=468*pLinear(frame,b.expose,b.shutter);
  const live=follow(t,dir);
  const pose={photo:[],body:[]};
  for(let i=0;i<history.length;i++){
    const y=i*2, target=history[i].offset;
    // Head is rigid. The moving cat below the beam and the exposed rows share the same rig.
    const flex=ease(y,142,189)*(1-.82*ease(y,391,451));
    pose.photo.push((y<=cut?target:live)*flex);
    const neck = p(182,199), waist=p(196,217), rump=p(233,250);
    const weight=mix(mix(neck,waist,ease(y,239,284)),rump,ease(y,336,374));
    pose.body.push(target*weight*flex);
  }
  const card={x:mix(242,132,out),y:mix(193,316,out),s:mix(.995,.515,out)};
  const cat={x:mix(260,334,out),y:313-6*pulse(b.proud,7),s:.535};
  const dip=10*pulse(158,5)+16*pulse(175,6)+6*pulse(232,6)+6*pulse(351,5);
  const head={x:-13*pulse(151,6)-7*pulse(230,6)-12*pulse(337,9),
              y:110+dip+2*sin(5*t),r:-.18*pulse(151,6)-.14*pulse(230,5)-.12*pulse(337,7)};
  const nose={x:cat.x+cat.s*(head.x-19*sin(head.r)),y:cat.y+cat.s*(head.y+19*cos(head.r))-7};
  const fly=flight(t,dir);
  if(frame>=b.interrupt) {
    const x0=card.x, y0=card.y+129*card.s-7;
    const arc=(a,c)=>sin(PI*pLinear(frame,a,c));
    fly.x=ramp(frame,[[300,-27],[312,106],[319,192],[329,x0],[375,x0],[389,228],[411,nose.x]]);
    fly.y=ramp(frame,[[300,335],[311,313],[320,332],[329,y0],[375,y0],
                 [387,300],[395,312],[411,nose.y]])+10*arc(381,394);
  }
  const crossing=p(336,350)*(1-p(352,363))+p(398,411);
  const gaze= -p(143,150)+p(153,158)-p(218,225)+p(232,239)
              -p(301,307)+p(337,347)-p(352,360)+p(380,406);
  const s={frame,t,cut,out,card,cat,head,pose,fly,lift,nose,gaze,crossing,
    scanning:frame>=b.expose&&frame<b.shutter,
    face:{look:frame<51?limit((fly.x-242)/97,-1,1):history[80].look,
          cross:pulse(18,6),blink:pulse(32,1.8),t:Math.min(t,1.88)},
    blink:max(pulse(155,1.8),pulse(207,1.8),pulse(293,2.3)*.64,pulse(331,1.7)),
    wink:p(425,b.wink)*(1-p(437,447)),
    wing:frame<b.shutter||frame>=b.interrupt, perched:frame>=b.land&&frame<b.brush||frame>=b.nose,
    pawX:ramp(frame,[[354,313],[366,230],[375,145],[382,207],[393,278],[410,313]]),
    pawY:ramp(frame,[[354,544],[366,435],[375,385],[382,353],[393,423],[410,541]]),
    title:p(412,b.title), flash:max(pulse(b.shutter,1.7),pulse(b.close,1.7))};
  return s;
}
function pLinear(f,a,b){return limit((f-a)/(b-a))}
const camera=()=>[[5.6,7.7,8.45,9.55,1.04,270,454],[10,11.5,13.6,14.2,1.09,268,410]];
