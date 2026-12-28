'use strict'
const fs=require('fs'),assert=require('assert/strict')
const {run,agents,starts,hits,pxPerM}=require('./sim')
const on=(r,id)=>r.live.includes(id)
const late=(r,n,d=1)=>r.cross.filter(c=>c.f>=r.end-n&&c.dir===d)
function measures(r){
 let n=r.left+r.right
 let warning=r.trace.flatMap((l,i)=> l>n/2&&r.end-r.start-i>=15&&r.end-r.start-i<=36?[r.start+i]:[])
 let lastLeft=r.trace.findLastIndex(l=>l>n/2)
 let flip=r.trace.findLastIndex(l=>l>=n/2)+1
 return {warning,lastLeft:r.start+lastLeft,flip:r.start+flip,alarmPeak:Math.max(...r.trace.slice(-37,-15))}
}
function passes(r,k){
 let {warning,lastLeft,flip}=measures(r)
 if(r.opening[1]<1||r.opening[0]-r.opening[1]>2||r.left>=r.right||!on(r,4)||warning.length<5||lastLeft<r.end-13||flip>r.end-2||r.finals.some(p=>p.gap<28))return false
 if(!k)return r.left>=22&&r.left<=30&&!on(r,1)&&on(r,2)&&on(r,3)&&r.cross[0]?.id===1&&r.cross[0].dir===1&&late(r,12).length>=6
 if(k===1)return r.left>=10&&r.left<=14&&on(r,2)&&on(r,3)&&late(r,10.5,-1).some(c=>c.id===2)&&r.cross.some(c=>c.id===3&&c.dir===-1&&c.flow>0)
 if(k===2)return r.left===4&&!on(r,2)&&!on(r,3)&&late(r,9).some(c=>c.id===2)&&late(r,9).length>=3
 return r.left===1&&r.trace.slice(-19,-8).includes(4)&&new Set(late(r,9).map(c=>c.id)).size===3
}
let tries=[0,0,0,0],ok=[0,0,0,0]
function seek(seed=[],prefix=null){
 const k=seed.length
 for(let i=k?1:Number(process.argv[2]||1);i<=[30000,850,40000,900][k];i++){
  let test=[...seed,i],s=run(test,false,false,prefix,k+1)
  tries[k]++
  if(!k&&!(i%200))console.log(i,tries,ok)
  if(!passes(s.rounds[0],k))continue
  ok[k]++;if(k<3)console.log(test,tries,ok)
  if(k===2&&s.live.filter(p=>p.id!==4&&p.margin>=2).length>1)continue
  if(k<3){let win=seek(test,s.live);if(win)return win;continue}
  let ctrl=run(test,true,false),same=run(test,true,false,null,4,true)
  if(!ctrl.rounds.some(r=>r.broken==='left')||on(ctrl.rounds[3],4)||on(same.rounds[3],4))continue
  return test
 }
 return null
}
// Optionally resume a verified prefix of the deterministic search.
const prefix=process.argv.length>2?process.argv.slice(3).map(Number):[6654,674]
const prev=prefix.length?run(prefix,false,false,null,prefix.length):null
if(prev) assert(prev.rounds.every(passes))
const seed=seek(prefix,prev?.live)
console.log({seed,tries,ok})
assert(seed)
let sim=run(seed),ctrl=run(seed,true),same=run(seed,true,true,null,4,true)
assert(sim.rounds.every(passes))
assert(sim.frames.length===630&&sim.frames.every(row=>row.some(p=>p.id===4&&p.x===118&&p.y===460&&p.dist===0)))
assert.deepEqual(sim.frames[72],same.frames[72])
function audit(s){
 let maxSpeedRatio=0,travel4Px=0
 for(let r of s.rounds){
  Object.assign(r,measures(r))
  for(let f=r.start;f<=r.end;f++)for(let p of s.frames[f]){
   if(p.id>4&&f>r.start)maxSpeedRatio=Math.max(maxSpeedRatio,Math.hypot(p.vx,p.vy)/agents(seed[0])[p.id-1].v)
   if(p.id===4)travel4Px=p.dist
  }
 }
 assert(maxSpeedRatio<=1+1e-9)
 return {survivors:[64,...s.rounds.map(r=>r.live.length)],winner:s.rounds[3].live,travel4Px,maxSpeedRatio}
}
const report={verifiedPrefix:prefix,seed,tries,ok,starts,hits,pxPerM,params:agents(seed[0]),rounds:sim.rounds,control:ctrl.rounds,sameLaunchControl:same.rounds,
 actual:audit(sim),counterfactual:audit(ctrl),matched:audit(same)}
report.description='60 Hz simultaneous integration during play. The same seed drives agent traits and four independent shuffled launches. trace is L by frame. cross direction +1 is right, flow measures previous 100 ms. Ties spare both sides. Control removes the reserved seat, so ID4 joins the balanced draw. Matched control also keeps the same seat placement but lets ID4 run. Distances sum deck-local path lengths including the run between positions, not the camera or falls. Not a statistical win rate.'
assert(!on(ctrl.rounds.at(-1),4)&&!on(same.rounds.at(-1),4))
console.log(report.actual,report.counterfactual,report.matched)
fs.writeFileSync(process.env.SIM_OUT||'proof/sim_verify.json',JSON.stringify(report,null,2))
