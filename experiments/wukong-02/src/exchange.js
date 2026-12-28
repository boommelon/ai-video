// Choreography in frame space. Sample by frame, never integrate from the last
// render: sparse review, resuming and playing straight through must agree.
function exchange(f) {
  const {contact, compression, counter, release, wide} = beats
  const step = (a,b) => ease(a,b,f)
  const pulse = (a,b,c) => step(a,b)*(1-step(b,c))
  const settle = step(contact+1,compression+1)
  const strain = pulse(compression,compression+3,counter)
  const drive = step(compression+2,counter)
  const reverse = step(counter,release+1)
  const toss = step(release-1,wide)
  const press = pulse(contact,compression,compression+4)
  // The palm takes a short dent first. The wrist yields afterwards; a
  // second effort nearly breaks the guard before the fingers close.
  const dent = .27*press + .12*pulse(compression+3,counter-1,release)
  const wrist = 1.02*settle - .17*strain + .80*drive
    - 4.53*step(counter,release+3) + 2.24*step(release+4,152)
  const pivot = -.34*press + .045*strain - .14*pulse(compression+3,counter-1,release-1)
    + .28*reverse
  const recoil = max(0,f-release+1)
  // The tip leaves on F123 itself. Lift the front knee later than the
  // wrists and let the body uncoil into the wide shot.
  const dx = -recoil*(.31+.86*step(release-1,release+5))
  const dy = .21*recoil + .75*toss - 6*((recoil-1)/24)**2
  return {dent,wrist,pivot,dx,dy,press,strain,reverse,toss,drive}
}

// The dolly stays on the attacker's side. Keep a window on both opponents
// through the shove, then pan with the airborne fighter before cutting wide.
function fightCamera(f,heroPos,push) {
  const {swing,contact,release,wide} = beats
  const {x,y,z} = heroPos
  const arc = ease(swing,contact,f)
  const catchUp = ease(release-4,wide-1,f)
  const whip = ease(release,release+5,f)
  const jolt = f<contact ? 0 : exp(-(f-contact)*.74)*sin((f-contact)*2.1)
  const bend = ease(contact-2,contact,f)
  const travel = .64*(1-arc) + 1.26*arc - 2.1*catchUp - .32*whip
  // Frame the staff above the head at the apex without erasing its arc.
  const lead = travel - 1.37*ease(swing+8,contact-6,f)*(1-ease(contact-5,contact,f))
  const baseY = lerp(y,12.9,bend*(1-whip))
  const c = V(x-2.5+.8*arc-.62*push*arc,baseY-.6+jolt*.2+3.9*whip,z+6+3.3*arc+2.6*catchUp)
  const l = V(x+lead-.14*push*arc,baseY+.6+.53*sin(PI*arc)+.44*whip,z)
  const roll = -.14*(1-arc)-.035*jolt+.14*whip
  const fov = 56+6*sin(PI*arc)+jolt*3+3*catchUp
  return {c,l,fov,roll}
}

// The fighter tumbles towards the lens while the gates break behind him.
// Ease the dolly backwards along its axis to preserve the gate perspective,
// tilt down for the low sweep, then pan into the final rotation. Never chase
// individual vertices from frame to frame: the camera must have its own arc.
function retreatCamera(f) {
  const {wide,frames,gates} = beats
  const a = ease(wide, frames-3, f)
  const c = V(-65-31*a,15-10*a,9+2*a)
  const l = V(-4-15*a,19-11*a,0)
  const pull = ease(gates[0],gates[2]+5,f)
  c.addScaledVector(c.clone().sub(l).normalize(),2*pull)
  l.y -= 3.4*pull
  l.z -= 3.5*ease(frames-13,frames-1,f)
  return {c,l,fov:53+3*a,roll:.056-.128*a}
}

// Position of the returning pressure front along the gate axis. The
// disturbance, loose fragments and the foley all reach each gate together.
const gates=[[-10,1.05],[-32,.93],[-56,.85]]
function frontX(f) {
  const end=[beats.release,...beats.gates]
  const x=[exchange(beats.release).wrist,...gates.map(g=>g[0])]
  let i=1
  while(i<end.length-1 && f>end[i])i++
  return lerp(x[i-1],x[i],(f-end[i-1])/(end[i]-end[i-1]))
}

function approach(t) {
 const b=sat((t-1.5)/3)
 return V(-43+40.35*(b+.095*sin(PI*b*2)),
    9.94-.11*ease(0,.86,t)-.28*ease(.86,1.29,t)+.39*ease(1.29,1.5,t)+2.96*b+5.4*sin(PI*b),
    1.7*sin(b*PI*2))
}

// Two tapered strokes follow the actual 3D end cap over the previous
// exposures. Stop at contact. Depth testing keeps the stroke behind limbs.
const strokes=[],steps=16
function makeTrail(){
 for(const [inset,width,color,opacity] of [[.015,.065,0xfff7be,.92],[.16,.36,0xff9c26,.43]]) {
  const geometry=new T.BufferGeometry(),index=[]
  geometry.setAttribute('position',new T.BufferAttribute(new Float32Array((steps+1)*6),3))
  for(let i=0;i<steps*2;i+=2)index.push(i,i+1,i+2,i+1,i+2,i+3)
  geometry.setIndex(index)
  const material=new T.MeshBasicMaterial({color,opacity,transparent:true,depthWrite:false,side:T.DoubleSide})
  const mesh=new T.Mesh(geometry,material)
  mesh.frustumCulled=false
  scene.add(mesh)
  strokes.push({mesh,inset,width,opacity})
 }
}
function drawTrail(f){
 const visible=f>beats.apex && f<=beats.contact
 for(const {mesh} of strokes)mesh.visible=visible
 if(!visible)return
 hero.root.rotation.set(0,0,0)
 for(let i=0;i<=steps;i++){
  const u=i/steps,t=(f-1.62*(1-u))/beats.fps
  hero.root.position.copy(approach(t))
  hero.pose(t)
  const tip=hero.tip.getWorldPosition(V())
  const axis=hero.tip.parent.getWorldPosition(V()).sub(tip).normalize()
  for(const {mesh,inset,width,opacity} of strokes){
   const pos=mesh.geometry.attributes.position
   for(let j=0;j<2;j++){
    const v=tip.clone().addScaledVector(axis,inset+j*width*u*u)
    pos.setXYZ(i*2+j,v.x,v.y,v.z)
   }
   pos.needsUpdate=true
   mesh.material.opacity=opacity*(f===beats.contact?.33:1)
  }
 }
}
