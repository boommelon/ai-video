let blocking=false, followRetreat=false
function init(w,h,options={}){
 renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});renderer.setSize(w,h)
 let gl=renderer.getContext(),dbg=gl.getExtension('WEBGL_debug_renderer_info');if(dbg)console.log(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL))
 if(!options.blocking)optics(w,h)
 initStage(w,h,options)
 return dbg?gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER)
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
 if(renderer)makeTrail()
 for(let k=0;k<6;k++){
  let a=fighter(true),parts=[]
  a.root.traverse(o=>{if(o.isMesh){
   let material=o.material.clone()
   material.color.lerp(new T.Color(0x506784),.25)
   material.emissive.multiplyScalar(.38)
   let m=new T.InstancedMesh(o.geometry,material,84);m.frustumCulled=false;scene.add(m);parts.push([o,m])}})
  actors.push({a,parts,ds:Array.from({length:84},(_,i)=>({d:r(2,74),s:i%2?1:-1,p:r(0,2*PI),w:r(.15,1),q:r(.68,1.1)}))})
 }
}
function mass(t,x){
 // Cull whole figures together before uploading any per-bone instances.
 const frustum=new T.Frustum().setFromProjectionMatrix(
   new T.Matrix4().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse))
 const bound=new T.Sphere()
 const lead=hero.root.position.clone().project(cam)
 const screenRight=V(1,0,0).applyQuaternion(cam.quaternion)
 const opening=ease(1.36,2.24,t)*(1-ease(3.16,3.49,t))+ease(5.25,5.5,t)*(1-ease(6.6,7.18,t))

 let tmp=new T.Object3D(),M=new T.Matrix4()
 actors.forEach(({a,parts,ds},k)=>{
 a.pose(min(4.48,max(1.71,t+.16-.083*k)),k/6)
 a.root.updateMatrixWorld(true)
 let count=0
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
  tmp.position.y+=(15+6*w)*ease(3.24,3.56,t)*(1-ease(5.36,5.73,t))
  if(i<18&&t<1.68)tmp.position.y+=lerp(6,0,ease(1.23,1.68,t))
  
  // Clear a lane through the charge in screen space. Redirect each file
  // of doubles to its own side instead of letting it pass through the lead.
  const view=tmp.position.clone().applyMatrix4(cam.matrixWorldInverse)
  if(opening && view.z<-.04){
    const sx=view.x*cam.projectionMatrix.elements[0]/-view.z
    const sy=view.y*cam.projectionMatrix.elements[5]/-view.z
    const gap=(t<3.5?.52:.38)*(1-ease(.07,.43,abs(sy-lead.y)))
    const side=Math.tanh(8*(sx-lead.x))
    const slide=max(0,gap-abs(sx-lead.x))*opening
    tmp.position.addScaledVector(screenRight,side*slide*(-view.z)/cam.projectionMatrix.elements[0])
  }
  tmp.rotation.set(p*.24+hit*5,s*.19*sin(ang),cos(p)*.22+hit*6)
  tmp.scale.setScalar(q*(i<18?.53:.67+.18*w)*(.46+.54*grow));bound.center.copy(tmp.position)
  bound.radius=3.5*tmp.scale.x
  if(!frustum.intersectsSphere(bound))return
  tmp.updateMatrix()
  for(let [o,m] of parts)m.setMatrixAt(count,M.multiplyMatrices(tmp.matrix,o.matrixWorld))
  count++
 })
 for(let [,m] of parts){m.count=count;m.visible=count>0;m.instanceMatrix.needsUpdate=true}
 })
}
// In the wide shot the staff, boots, scarf and tail sweep beyond the joint
// centres. Project the rigid mesh vertices, not a loose world-space box.
function fighterBounds(){
 const vp=new T.Matrix4().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse)
 const mvp=new T.Matrix4(),p=V()
 const lo=V(Infinity,Infinity,Infinity),hi=V(-Infinity,-Infinity,-Infinity)
 hero.root.updateMatrixWorld(true)
 hero.root.traverseVisible(o=>{
   if(!o.isMesh)return
   mvp.multiplyMatrices(vp,o.matrixWorld)
   const pos=o.geometry.attributes.position
   for(let i=0;i<pos.count;i++){
     p.fromBufferAttribute(pos,i).applyMatrix4(mvp)
     lo.x=min(lo.x,p.x);lo.y=min(lo.y,p.y);lo.z=min(lo.z,p.z)
     hi.x=max(hi.x,p.x);hi.y=max(hi.y,p.y);hi.z=max(hi.z,p.z)
   }
 })
 return [lo.toArray(),hi.toArray()]
}
function stageFrame(f){
 const t=f/beats.fps,u=(f-beats.contact)/beats.fps,v=max(0,t-5.125)
 const {dent,wrist,pivot,dx,dy,reverse,toss}=exchange(f)
 const push=wrist+dent
 hand.position.x=push+5*(1-ease(1,4.42,t))
 if(renderer)compressPalm(dent)
 fingers.forEach((p,i)=>{
   const lag=abs(i-1.5)*1.4
   p.rotation.x=(i-1.5)*(.095+.22*ease(1.5,4.4,t)-.13*reverse)
   p.rotation.z=.23-.46*ease(.6,3.84,t)-.46*ease(109+lag,114+lag,f)
     +.94*ease(116+lag,123+lag,f)-.17*ease(126,140,f)
 })
 if(!blocking)giant.pose(t)
 if(renderer&&!blocking)drawTrail(f)
 hero.pose(t)
 let {x,y,z}=approach(t)
 x+=push
 // Rotate the pelvis about the planted cap, then move the whole rig clear.
 const rot=pivot*(1-toss)
 x+=2.65*(1-cos(rot))+1.10*sin(rot)+dx
 y+=1.10*(1-cos(rot))-2.65*sin(rot)+(f>=beats.release?dy:0)
 let retr=ease(5.55,7.69,t)
 if(t>=5.5){
   x=lerp(x,-90.1-3.5*(t-7.68),retr)
   y=lerp(y,5.22-.96*(t-7.66),retr)+2.8*sin(PI*retr)
   z=lerp(z,10.0-1.55*(t-7.7),retr)
 }
 hero.root.position.set(x,y,z);hero.root.rotation.z=rot+(.52*toss+v*3.4)*(1-ease(6.03,6.58,t)) + 5.7*retr
 hero.root.rotation.y=-.82*retr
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
 m.position.copy(org).addScaledVector(v,dt)
 if(i<200){
   // Shards shed from the moving contact point, not a fixed point in air.
   const origin=exchange(st*beats.fps)
   m.position.x+=origin.wrist+origin.dent
   if(abs(v.y)<4 && v.x<0)m.visible=false
 }
 m.position.y-=dt*dt*12
 if(i>=64)m.rotation.set(dt*i,dt*6,i)
 }
 rings.forEach((m,i)=>{
 let dt=u-[0,.073,(beats.release-beats.contact)/beats.fps][i],sz=.1+dt*(i===2?22:14)
 m.visible=dt>=0&&dt<1.94;m.position.x=i<2?push-.09-dt*1.4:frontX(f);m.scale.setScalar(sz);m.material.opacity=sat(1-dt/(i===2?2:.51))
 })
 if(!blocking){
  flash.position.set(push-.8,14,0);flash.intensity=u<0?0:4.5*exp(-u*16)+4*exp(-abs(t-5.125)*20)
 }
 let c,l,roll=0,fov=55
 if(t<1.5){
 let a=ease(0,1.68,t)
 c=V(-68+21.7*a,8.4+1.51*a,4.2-2.5*a);l=c.clone().add(V(1,.193-.01*a,-.092-.12*a));l.z-=.208*ease(.71,1.5,t);roll=-.07+a*.105;fov=52-9*a
 }else if(t<3.5){
 let a=(t-1.5)/2,j=sin(a*PI)
 c=V(x-3.8-6.6*j,y+.4+1.98*cos(a*PI),z+1.68+.54*j);l=V(x+1.26+3*j,y+.77+j*2.9,z-.3);roll=.17*cos(a*PI*2);fov=59+12*j
 }else if(f<beats.wide){
 ;({c,l,roll,fov}=fightCamera(f,hero.root.position,push))
 }else{
 ;({c,l,roll,fov}=retreatCamera(f))
 }
 if(followRetreat&&t>=3.5&&t<5.5){
  let exit=ease(5.0,5.29,t)
  l.x-=.46*exit;l.y+=.27*exit
  c.z+=.54*sin(ease(3.5,4.5,t)*PI);c.y+=.84*exit;fov+=8.2*exit
 }
 cam.position.copy(c);cam.fov=fov;cam.lookAt(l);cam.rotateZ(roll);cam.updateProjectionMatrix()
 if(!blocking)sky.position.copy(c)
 cam.updateMatrixWorld()
 if(renderer&&!blocking)mass(t,x)
 let pt=hero.tip.getWorldPosition(V()),hp=hand.worldToLocal(pt.clone())
 const point = o => o.getWorldPosition(V())
 const screen = o => point(o).project(cam).toArray()
 return {f,palm:hand.position.toArray(),pelvis:hero.root.position.toArray(),
         ...(f>=beats.wide?{fighterBounds:fighterBounds()}:{}),
         bodyScreen:screen(hero.root),headScreen:screen(hero.head),dent,
         grips:hero.limbs.map(o=>point(o.hand).toArray()),
         shoulders:hero.limbs.map(o=>point(o.shoulder).toArray()),
         feet:hero.limbs.map(o=>screen(o.foot)),tip:pt.toArray(),local:hp.toArray(),screen:pt.project(cam).toArray(),camera:c.toArray(),look:l.toArray(),roll,fov}
}
function draw(f,lossless=false){
 const state=stageFrame(f)
 if(renderer.getContext().isContextLost()) throw Error("WebGL context lost at "+f)
 if(blocking)renderer.render(scene,cam)
 else finish(f/24)
 return {frame:renderer.domElement.toDataURL(lossless?'image/png':'image/jpeg',.969),...state}
}

// Projection cannot tell if a roof sits between the lens and the performer.
// Check opaque set geometry only. The crowd, transparent FX and self-occlusion
// still need the beauty pass. Use both sides to catch a camera inside a wall.
function sightlines(){
 const ray=new T.Raycaster()
 const solids=[]
 for(const node of scene.children){
  if(node===hero.root||node===hand||node===sky||node===giant.root||node.isInstancedMesh)continue
  node.traverseVisible(o=>{
   if(o.isMesh&&!o.material.transparent&&!o.userData.particle)solids.push(o)
  })
 }
 scene.updateMatrixWorld(true)
 const results={}
 const sides=new Map(solids.map(o=>[o.material,o.material.side]))
 for(const m of sides.keys())m.side=T.DoubleSide
 for(const [name,bone] of [['face',hero.head],['waist',hero.root],['staff',hero.tip]]){
  const dir=bone.getWorldPosition(V()).sub(cam.position)
  ray.far=dir.length()-.035
  ray.set(cam.position,dir.normalize())
  const [hit]=ray.intersectObjects(solids,false)
  if(hit)results[name]={distance:+hit.distance.toFixed(3),part:hit.object.geometry.type}
 }
 for(const [m,side] of sides)m.side=side
 return results
}
