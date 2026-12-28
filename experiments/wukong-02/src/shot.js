let blocking=false, followRetreat=false
function init(w,h,options={}){
 renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});renderer.setSize(w,h)
 let gl=renderer.getContext(),dbg=gl.getExtension('WEBGL_debug_renderer_info');if(dbg)console.log(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL))
 if(!options.blocking)optics(w,h)
 initStage(w,h,options)
}
// The browser and the offline motion check build and pose the same scene.
function initStage(w,h,options={}){
 blocking=!!options.blocking;followRetreat=!!options.followRetreat
 scene=new T.Scene();cam=new T.PerspectiveCamera(52,w/h,.04,480)
 if(blocking){
  // Reuse the exact two rigs, lens and animation. Omit even the construction
  // of the crowd, debris, background and postprocessing pass.
  scene.background=new T.Color(0xc2d3dc)
  scene.add(new T.HemisphereLight(0xfff5de,0x557599,1.9))
  let key=new T.DirectionalLight(0xfff0de,2.2);key.position.set(-3,6,4);scene.add(key)
  palm()
 }else environment()
 hero=fighter();scene.add(hero.root)
 if(blocking)return
 for(let k=0;k<6;k++){
  let a=fighter(true),parts=[]
  a.root.traverse(o=>{if(o.isMesh){
   let m=new T.InstancedMesh(o.geometry,o.material,84);m.frustumCulled=false;scene.add(m);parts.push([o,m])}})
  actors.push({a,parts,ds:Array.from({length:84},(_,i)=>({d:r(2,74),s:i%2?1:-1,p:r(0,2*PI),w:r(.15,1),q:r(.68,1.1)}))})
 }
}
function mass(t,x){
 let tmp=new T.Object3D(),M=new T.Matrix4()
 actors.forEach(({a,parts,ds},k)=>{
 a.pose(min(4.48,max(1.71,t+.16-.083*k)),k/6)
 a.root.updateMatrixWorld(true)
 ds.forEach(({d,s,p,w,q},i)=>{
  let u=max(t-4.5,0),dist=d+5-19*u,hit=max(0,-dist/23),dx=dist>0?-dist:-hit*35
  let rad=4+min(14,abs(dx)*.34)+hit*12,ang=d*.069-t*1.92+p*.17
  let z=s*(rad*(.56+.47*w)+sin(ang)*4*w),y=15+rad*(cos(ang)*.55+sin(p)*.64)+hit*(9*sin(p)-7*hit)
  let xx=(t<4.5?x+2.65:0)+dx
  let keep=ease(3.02,3.43,t)*(1-ease(5.50,5.86,t))
  let lane=s>0?max(4,z)+5+keep*12:Math.min(z,-3.8)
  let grow=ease(1.18,1.83,t)
  xx+=grow*min(12,d*.44)*(1-ease(3,4.42,t))-12*(1-grow)
  if(s<0)lane+=2*grow*(1-ease(3,3.6,t))
  // Vanguard overtakes either side, then bends into the multi-armed guard.
  if(i<18){
   let a=(i+k*.14)/18, wave=ease(1.36+a*.68,2.44+a*.48,t), end=ease(3.32,4.72,t)
   let drift=sin(t*3+p)*1.23
   let tx=lerp(-48-a*25,x+.8+a*13+1.35*cos(p),wave)
   let tz=s*(2.2+2.2*w+2.1*sin(a*5.3+t*3))+sin(p)*.83
   let ty=15.2+3*sin((t-1.7)*1.35)+1.1*sin(p)+a*6.5+drift+2.5*sin(a*5.2+s+t)
   let run=max(0,t-4.84-a*.5)
   tx=lerp(tx,-3-a*7.8-run*(15+5*w),end)
   tz=lerp(tz,s*(1.3+5*w+run*5),end)
   ty=lerp(ty,16+4.9*sin(p)+run*(8*cos(p)-5*run),end)
   tmp.position.set(tx,ty,tz)
   hit=run
  }else tmp.position.set(xx,y+3.4*grow*(1-ease(3.1,4.52,t)),lane);
  // Separate silhouettes by altitude, and maintain the inner lane for the lead.
  if(t>=3.5&&t<5.5)tmp.position.y+=15+6*w
  if(i<18&&t<1.68)tmp.position.y+=lerp(6,0,ease(1.23,1.68,t))
  
  tmp.rotation.set(p*.24+hit*5,s*.19*sin(ang),cos(p)*.22+hit*6)
  tmp.scale.setScalar(q*(i<18?.53:.67+.18*w)*(.46+.54*grow));tmp.updateMatrix()
  for(let [o,m] of parts)m.setMatrixAt(i,M.multiplyMatrices(tmp.matrix,o.matrixWorld))
 })
 for(let [,m] of parts)m.instanceMatrix.needsUpdate=true
 })
}
function stageFrame(f){
 let t=f/24,u=t-4.5,v=max(0,t-5.125),push=1.55*ease(4.5,4.69,t)+.27*ease(4.69,4.93,t)-4.7*ease(4.96,5.28,t)+2.24*ease(5.31,6.35,t)
 hand.position.x=push+5*(1-ease(1,4.42,t))
 fingers.forEach((p,i)=>{p.rotation.x=(i-1.5)*(.095+.22*ease(1.5,4.4,t));p.rotation.z=.23-.46*ease(.6,3.84,t)-.37*ease(4.5,4.8,t)+.74*ease(5.11,5.48,t)})
 if(!blocking)giant.pose(t)
 hero.pose(t)
 let b=sat((t-1.5)/3),x=-43+40.35*(b+.095*sin(PI*b*2))+push-29*v,y=9.94-.11*ease(0,.86,t)-.28*ease(.86,1.29,t)+.39*ease(1.29,1.5,t)+2.96*b+5.4*sin(PI*b)+v*7-6*v*v,z=1.7*sin(b*PI*2)
 let br=ease(4.5,4.62,t)*(1-ease(4.62,4.94,t)),back=ease(4.94,5.12,t)
 // Pivot the hips around the anchored grip during compression.
 let rot=-.26*br+.22*back
 x+=2.65*(1-cos(rot))+1.10*sin(rot)
 y+=1.10*(1-cos(rot))-2.65*sin(rot)
 let retr=ease(5.55,7.69,t)
 if(t>=5.5){
   x=lerp(x,-90.1-3.5*(t-7.68),retr)
   y=lerp(y,5.22-.96*(t-7.66),retr)+2.8*sin(PI*retr)
   z=lerp(z,10.0-1.55*(t-7.7),retr)
 }
 hero.root.position.set(x,y,z);hero.root.rotation.z=rot+v*4*(1-ease(6.03,6.58,t)) + 5.7*retr
 hero.root.rotation.y=-.82*retr
 mass(t,x)
 for(let {p,time,s,i} of temple){
 let dt=max(0,t-time);p.position.y=(p.userData.y??=p.position.y)-dt*dt*(i>3?10:6)
 p.position.x=-dt*(i+1)*1.35;p.position.z=(p.userData.z??=p.position.z)+dt*s*(i+1)*.89;p.rotation.set(s*dt*(i>3?1.7:.48),dt*s*.43,dt*(i+1)*.52)
 }
 for(let {m,x,y,z} of clouds){
 let a=max(0,t-5.15-abs(x)*.028)
 m.position.set(x-t*.85-a*4,y+sin(t+x)*.47+a*4,z+Math.sign(z)*a*17)
 }
 for(let {m,org,v,st,i} of shards){
 let dt=t-st;m.visible=dt>=0&&dt<(i<64?.24:1.7)
 if(!m.visible)continue
 m.position.copy(org).addScaledVector(v,dt);m.position.y-=dt*dt*12
 if(i>=64)m.rotation.set(dt*i,dt*6,i)
 }
 rings.forEach((m,i)=>{
 let dt=u-[0,.073,.625][i],sz=.1+dt*(i===2?22:14)
 m.visible=dt>=0&&dt<1.94;m.position.x=i<2?push-.09-dt*1.4:-max(0,dt-.69)*60;m.scale.setScalar(sz);m.material.opacity=sat(1-dt/(i===2?2:.51))
 })
 if(!blocking){
  flash.position.set(push-.8,14,0);flash.intensity=u<0?0:14*exp(-u*16)+6*exp(-abs(t-5.125)*20)
 }
 let c,l,roll=0,fov=55
 if(t<1.5){
 let a=ease(0,1.68,t)
 c=V(-68+21.7*a,8.4+1.51*a,4.2-2.5*a);l=c.clone().add(V(1,.193-.01*a,-.092-.12*a));roll=-.07+a*.105;fov=52-9*a
 }else if(t<3.5){
 let a=(t-1.5)/2,j=sin(a*PI)
 c=V(x-3.8-6.6*j,y+.4+1.98*cos(a*PI),z+1.68+.54*j);l=V(x+1.26+3*j,y+.77+j*2.9,z-.3);roll=.17*cos(a*PI*2);fov=59+12*j
 }else if(t<5.5){
 let a=ease(3.5,4.52,t),k=ease(5.13,5.56,t),n=u<0?0:exp(-u*13)*sin(u*55)
 c=V(x-2.36+.61*a-2*k-.77*push*a,y-.88+.6*a+n*.21,z+4.8+2.95*a+2*k)
 l=V(x-.1+1.46*a-.76*k-.245*push*a-.48*sin(PI*a),y+.65+.23*sin(PI*a)-.64*br,z);fov=53+11*sin(PI*a)+n*4;roll=-.15*(1-a)-.034*n
 // Leave room for the far end of the backswing. Return to the original aim at contact.
 l.x-=.40*ease(3.94,4.23,t)*(1-ease(4.30,4.50,t))
 }else{
 let a=ease(5.5,7.87,t)
 c=V(-65-31*a,12-7*a,9+2*a);l=V(-4-15*a,19-11*a,0);fov=53+3*a;roll=.056-.128*a
 }
 if(followRetreat&&t>=3.5&&t<5.5){
  let exit=ease(5.0,5.29,t)
  l.x-=1.94*exit;l.y+=.27*exit
  c.z+=.54*sin(ease(3.5,4.5,t)*PI);c.y+=.84*exit;fov+=8.2*exit
 }
 cam.position.copy(c);cam.fov=fov;cam.lookAt(l);cam.rotateZ(roll);cam.updateProjectionMatrix()
 if(!blocking)sky.position.copy(c)
 cam.updateMatrixWorld()
 let pt=hero.tip.getWorldPosition(V()),hp=hand.worldToLocal(pt.clone())
 return {f,tip:pt.toArray(),local:hp.toArray(),screen:pt.project(cam).toArray(),camera:c.toArray(),look:l.toArray(),roll,fov}
}
function draw(f,lossless=false){
 const state=stageFrame(f)
 if(blocking)renderer.render(scene,cam)
 else finish(f/24)
 return {frame:renderer.domElement.toDataURL(lossless?'image/png':'image/jpeg',.969),...state}
}
