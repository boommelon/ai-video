'use strict'
// Each bridge is its own moving coordinate system. Only the transverse and
// longitudinal motion of the runners on the deck counts as running distance.
const Sim=(()=>{
const starts=[72,195,315,435], hits=[162,285,405,503], pxPerM=32
const clip=(x,a,b)=>Math.min(b,Math.max(a,x)),side=x=>x<270?-1:1
function rng(seed){
 return ()=>{let t=seed+=0x6D2B79F5;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296}
}
function agents(seed){
 const u=rng(seed)
 return Array.from({length:64},(_,i)=>{
  const id=i+1,tau=(11+Math.floor(u()*15))/60,margin=3*u()**2,v=145+75*u(),hold=.24+.2*u(),phase=u()*6.28
  return {id,tau:id===1?.05:id===2?0:tau,margin:id<4?0:margin,v:id===1?470:id===2?680:id===3?360:v,hold,phase}
 })
}
function shuffle(a,r){
 for(let j=a.length-1;j;j--){let i=Math.floor(r()*(j+1));[a[i],a[j]]=[a[j],a[i]]}
 return a
}
function run(seed,control=false,record=true,prefix=null,stop=4,sameLaunch=false){
 let frames=[],rounds=[],live=prefix?prefix.map(p=>({...p})):agents(seed[0]).map(p=>({...p,x:0,y:0,dist:0}))
 const anchor=p=>p.id===4&&!control
 const save=f=>{if(record)frames[f]=live.map(({id,x,y,vx,vy,dist,dir})=>({id,x,y,vx,vy,dist,dir}))}
 function move(p,x,y,dt){
  p.vx=(x-p.x)/dt;p.vy=(y-p.y)/dt
  if(p.x)p.dist+=Math.hypot(x-p.x,y-p.y)
  p.x=x;p.y=y
 }
 for(let k=prefix?stop-1:0;k<stop;k++){
  const start=starts[k],end=hits[k],N=live.length,begin=k?hits[k-1]+1:0
  const u=rng(100003*seed[k]+1947),fixed=live.some(p=>p.id===4)&&(!control||sameLaunch)
  // The unclaimed centre position goes left. The seated passenger has
  // a separate place outside the running lanes. No count is set in play.
  const leftSlots=Math.ceil((N-Number(fixed))/2)+Number(fixed)
  const order=shuffle(live.map(p=>p.id),u)
  const assigned={},slots={1:[],[-1]:[]}
  function assign(id,s){assigned[id]=s;slots[s].push(id)}
  if(fixed)assign(4,-1)
  if(order.includes(1))assign(1,-1)
  for(const id of order)if(!assigned[id])assign(id,slots[-1].length<leftSlots?-1:1)
  for(const s of [-1,1]){
   let ids=slots[s].filter(id=>id>4||id===4&&!fixed)
   let cells=[]
   for(let j=0;j<9;j++)for(let i=0;i<5;i++){
    const d=43+i*36+(j%2)*5, y=307+j*49
    if(slots[s].some(id=>id===1&&Math.abs(y-359)<45&&d<95||
      id===2&&Math.abs(y-603)<46&&d<95||id===3&&Math.abs(y-500)<46&&Math.abs(d-91)<45||
      id===4&&fixed&&Math.abs(y-460)<52&&Math.abs(d-152)<47))continue
    cells.push({d,y})
   }
   shuffle(cells,u)
   for(let id of slots[s]){
    let p=live.find(a=>a.id===id),d,y
    if(id===4&&fixed){d=152;y=460}
    else if(id===1){d=53;y=359}
    else if(id===2){d=49;y=603}
    else if(id===3){d=91;y=500}
    else {
     let j=ids.indexOf(id)
     if(N>30){let c=cells[j];d=c.d+u()*7-3;y=c.y+u()*8-4}
     else {d=38+u()*(N<=4?65:N<=14?101:133);y=294+(j+.45+.15*u())*413/ids.length
      if(s<0&&Math.abs(y-460)<56&&d>100)d-=59}
    }
    Object.assign(p,{x0:p.x,y0:p.y,tx:270+s*d,ty:y,dir:0,lock:0,vx:0,vy:0})
   }
  }
  for(let f=begin;f<=start;f++){
   let a=k?clip((f-begin-14)/(start-begin-14),0,1):1;a=a*a*(3-2*a)
   for(let p of live){
    let w=p.phase+f*.158,still=p.id===4&&fixed
    let x=p.x0*(1-a)+(p.tx+(still?0:Math.cos(w)*6))*a,y=p.y0*(1-a)+(p.ty+(still?0:Math.sin(w)*7))*a
    if(still){x=118;y=460}
    move(p,x,y,1/30)
    if(!f){p.vx=still?0:-Math.sin(w)*29;p.vy=still?0:Math.cos(w)*33}
   }
   save(f)
  }
  const count=()=>live.reduce((n,p)=>n+(p.x<270),0)
  let L=count(),hist=[2*L-N],trace=[L],cross=[],flows=[0]
  for(let j=1;j<=2*(end-start);j++){
   let f=start+j/2,remain=(end-f)/30,flow=0
   for(let p of live){p.rx=0;p.ry=0}
   for(let i=0;i<N;i++){
    let a=live[i]
    for(let h=0;h<i;h++){
     let b=live[h],dx=a.x-b.x,dy=(a.y-b.y)*.80,R=(a.id<4||anchor(a)?30:15)+(b.id<4||anchor(b)?30:15)
     if(Math.abs(dx)>R||Math.abs(dy)>R)continue
     let d=Math.sqrt(dx*dx+dy*dy)||.01
     if(d>=R)continue
     let q=(R-d)*8/d;a.rx+=dx*q;b.rx-=dx*q;a.ry+=dy*q;b.ry-=dy*q
    }
   }
   let trend=flows.at(-1)-flows[Math.max(0,j-7)]
   for(let p of live){
    if(anchor(p))continue
    let s=side(p.x), diff=hist[Math.max(0,j-1-Math.round(60*p.tau))]
    let vx=0,vy=Math.cos(p.phase+j*.051)*17+(p.ty-p.y)*1.8
    if(p.id===2){
     if(remain<.35&&!p.dir&&hist.at(-1)*s<0)p.dir=-s
     vx=p.dir?p.dir*p.v:(270+s*(38+6*Math.cos(j*.15))-p.x)*13
    }else if(p.id===3){
     if(j>(end-start)*.68&&Math.abs(trend)>Math.max(34,N*1.55))p.dir=-Math.sign(trend)
     vx=p.dir?clip((270+p.dir*105-p.x)*22,-p.v,p.v):(270+s*49-p.x)*6
    }else{
     if(p.id===1){
      if(j===4&&!hist[0])p.dir=-s  // tie off the mark: the impatient runner goes anyway
      else if(j>3&&(hist[0]||j>42)&&diff*s<0)p.dir=-s
     }else if(j>=p.tau*60&&j>=p.lock){
      p.dir=diff*s < -p.margin ? -s : 0
     }
     vx=p.dir*p.v
    }
    vx+=p.rx*(p.id<=3?.1:p.dir?.46:1);vy+=p.ry
    let q=Math.max(1,Math.sqrt(vx*vx+vy*vy)/p.v)
    let before=p.x
    move(p,clip(before+vx/q/60,p.id<4?69:68,p.id<4?434:472),clip(p.y+vy/q/60,297,710),1/60)
    if(p.id>4||p.id===4&&control)flow+=p.x-before
    if(side(p.x)!==s){
      p.lock=j+Math.round(p.hold*60*Math.min(1,.44+N*.038))
      cross.push({id:p.id,f,dir:-s,flow:Math.round(trend)})
    }
   }
   flows.push(flows.at(-1)+flow);L=count();hist.push(2*L-N)
   if(!(j%2)){save(f);trace.push(L)}
  }
  let right=N-L
  const finals=live.filter(p=>p.id<=4).map(p=>({id:p.id,x:p.x,gap:Math.abs(p.x-270),metres:p.dist/pxPerM}))
  if(L!==right)live=live.filter(p=>(p.x<270)===(L<right))
  rounds.push({start,end,opening:[trace[0],N-trace[0]],left:L,right,broken:L===right?'tie':L>right?'left':'right',live:live.map(p=>p.id),trace,cross,finals})
 }
 if(record && stop===4)for(let f=hits[3]+1;f<630;f++)save(f)
 return {frames,rounds,live}
}
return {run,agents,rng,starts,hits,pxPerM}
})()
if(typeof module!=='undefined')module.exports=Sim
