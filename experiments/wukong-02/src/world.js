const T=THREE,V=(...a)=>new T.Vector3(...a),{sin,cos,PI,exp,sqrt,abs,max,min,pow}=Math;
let seed=333,rand=()=>((seed=seed*16807%2147483647)/2147483647),r=(a,b)=>a+(b-a)*rand(),sat=x=>max(0,min(1,x)),e=x=>(x=sat(x),x*x*(3-2*x)),ease=(a,b,t)=>e((t-a)/(b-a)),lerp=(a,b,t)=>a+(b-a)*t
let scene,cam,renderer,hero,giant,hand,actors=[],crowd=[],meshes=[],rings=[],shards=[],temple=[],clouds=[],fingers=[],halo,flash,sky
const box=new T.BoxGeometry(),orb=new T.SphereGeometry(1,32,22),ball=new T.DodecahedronGeometry(1,0),rock=new T.IcosahedronGeometry(1),cyl=new T.CylinderGeometry(.5,.5,1,12),mats={}
const group=(p,x=0,y=0,z=0)=>{let g=new T.Group;p.add(g);g.position.set(x,y,z);return g}
function mesh(p,geo,c,x,y,z,a=1,b=a,d=a){
 let m=new T.Mesh(geo,c.isMaterial?c:(mats[c]??=new T.MeshLambertMaterial({color:c,flatShading:geo===ball||geo===rock})))
 p.add(m);m.position.set(x,y,z);m.scale.set(a,b,d);return m
}
const light=c=>new T.MeshBasicMaterial({color:c})
const gold=0xe99b37,lit=light(0xffed9d),jade=0x174052,stone=0xb9c5bb,coal=0x142435
function ring(p,x,y,z,rad,thick,c){let m=mesh(p,new T.TorusGeometry(rad,thick,6,80),c,x,y,z);m.rotation.y=PI/2;return m}
// Keep the local origin on the cap. Displace the outer palm and wrist back
// from that origin so the centre yields locally before the whole hand moves.
let plate,restPalm
function compressPalm(depth) {
 if(plate.userData.depth===depth)return
 plate.userData.depth=depth
 const pos=plate.geometry.attributes.position
 for(let i=0;i<pos.count;i++){
  const {x,weight}=restPalm[i]
  pos.setX(i,x-depth*weight/plate.scale.x)
 }
 pos.needsUpdate=true
 plate.geometry.computeVertexNormals()
 for(const part of hand.children){
  if(part!==plate)part.position.x=(part.userData.restX??=part.position.x)-depth
 }
}
function palm(){
 hand=group(scene,0,14,0)
 plate=mesh(hand,new T.SphereGeometry(1,96,80),gold,2.35,0,0,2.35,6.5,5.55)
 const pos=plate.geometry.attributes.position
 restPalm=Array.from({length:pos.count},(_,i)=>{
  const x=pos.getX(i),y=pos.getY(i)*6.5,z=pos.getZ(i)*5.55
  return {x,weight:x>=0?1:1-exp(-(y*y+z*z)*1.8)}
 })
 mesh(hand,orb,gold,3,-4,0,2.3,3.9,4.5)
 for(let i=0;i<4;i++){
 let f=group(hand,2,3.05,i*2.48-3.72);fingers.push(f)
 let l=[8.2,10.2,9.5,7.2][i]
 mesh(f,orb,gold,0,l*.44,0,1.24,l*.63,1.26)
 for(let j=1;j<=2;j++)mesh(f,cyl,0xb66b28,0,l*j*.32,0,2.37,.13,2.34)
 }
 let th=group(hand,2.37,-4.12,-3.4);th.rotation.x=-1.14;th.rotation.z=.08
 mesh(th,orb,gold,0,3,0,1.8,5,1.92)
 let wrist=group(hand,3,-5,0);wrist.rotation.order="YXZ";wrist.rotation.y=.40;wrist.rotation.z=-1.97
 mesh(wrist,cyl,gold,0,17,0,8.5,34,8.5)
 for(let i=1;i<=3;i++)mesh(wrist,cyl,i===2?jade:gold,0,i*1.3,0,10,1.26,10)
 for(let k=0;k<2;k++){
  let pts=[]
  for(let i=0;i<=56;i++){let a=(i/56)*2.8+k,y=(k+.75)*.54*sin(a),z=(k+.75)*.54*cos(a)
  pts.push(V(2.35*(1-sqrt(1-(y/6.5)**2-(z/5.55)**2)),y,z))}
  mesh(hand,new T.TubeGeometry(new T.CatmullRomCurve3(pts),64,.022,6),k%2?0xd68729:lit,0,0,0)
 }
}
function gate(x,scale,time){
 let g=group(scene,x,-12,0);g.scale.setScalar(scale)
 for(let s of [-1,1]){
 let col=group(g,0,0,s*9)
 for(let i=0;i<3;i++){
 let p=group(col,0,6*i,0);mesh(p,cyl,stone,0,3,0,2.25,6,2.25)
 for(let j of [.1,.55,5.8])mesh(p,cyl,j===.55?gold:jade,0,j,0,2.62,.27,2.62)
 temple.push({p,s,time:time+.12*(2-i),i})
 }
 for(let k=0;k<2;k++){
 let p=group(g,0,17.9+k*3.1,s*5.6),w=k?9.4:12.2
 mesh(p,box,stone,0,.4,0,2.6,1.6,11.2)
 for(let j of [-.3,1.13])mesh(p,box,gold,0,j,0,2.84,.21,11.3)
 for(let i=0;i<6;i++){
 let part=group(p,0,1.37+i*.268,s*(i*.2-.37));
 if(i===0){
  for(let j=0;j<17;j++){
   let post=mesh(part,cyl,0x345262,0,.11,-w*.49+j*w/16,.32,6.32,.32)
   post.rotation.z=PI/2
   for(let edge of [-1,1])mesh(part,cyl,gold,edge*3.16,.11,post.position.z,.34,.13,.34).rotation.z=PI/2
  }
  for(let j=0;j<6;j++){
   let blade=mesh(part,box,j%2?jade:gold,0,.2+j*.13+j*j*.022,s*(w*.43+j*.39),6-j*.55,.24,.59)
   blade.rotation.x=-s*(.21+.12*j)
  }
 }
 part.rotation.x=-s*.03*i
 mesh(part,box,i?jade:gold,0,0,0,6-i*.88,.39,w+.9-i*.32)
 }
 for(let i=-4;i<=5;i++)mesh(p,box,0xa53c28,0,1,i,3.65,.52,.42)
 mesh(p,box,gold,0,2.9,0,1,.25,w+1)
 temple.push({p,s,time:time+.045*k,i:4+k})
 }
 }
}
function environment(){
 scene.background=new T.Color(0x86b3b8);scene.fog=new T.FogExp2(0x60879b,.0074)
 sky=mesh(scene,new T.SphereGeometry(370,40,24),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,vertexShader:'varying vec3 v;void main(){v=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec3 v;void main(){float a=normalize(v).y; vec3 c=mix(vec3(.84,.91,.83),vec3(.009,.066,.092),smoothstep(-.08,.47,a)); c=mix(c,vec3(.003,.012,.046),smoothstep(.38,.95,a));gl_FragColor=vec4(c,1.);}' }),0,0,0)
 scene.add(new T.HemisphereLight(0xfff5de,0x557599,1.53))
 let sun=new T.DirectionalLight(0xffdda0,2.3);sun.position.set(-23,40,-18);scene.add(sun)
 let rim=new T.DirectionalLight(0xb8eaff,1.3);rim.position.set(5,3,-4);scene.add(rim)
 giant=window.buddha?buddha():{root:new T.Group,pose:()=>{}}
 giant.root.position.x=42;scene.add(giant.root);palm()
 gates.forEach(([x,s],i)=>gate(x,s,beats.gates[i]/beats.fps))
 for(let i=0;i<60;i++){
 let x=r(-68,120),z=(i%2?1:-1)*r(18,83),y=r(-5,30),a=r(1.4,4.4)
 let g=group(scene,x,y,z);mesh(g,cyl,0x527581,0,-25,0,a,50,a)
 for(let j=0;j<4;j++)mesh(g,cyl,j===2?gold:stone,0,-j*.54,0,a*1.34,.48,a*1.33)
 }
 for(let i=0;i<470;i++){
 let x=r(-95,130),z=r(-126,126),y=r(-21,-10)+abs(z)*.39,a=r(4,15)
 let m=mesh(scene,new T.IcosahedronGeometry(1,1),[0xacc5ca,0xc5d9d5,0x7797aa,0xf3efe1][i%4],x,y-2,z,a*1.32,a*.35,a*1.3)
 clouds.push({m,x,y:y-2,z})
 }
 let pad=group(scene,-43,9,0)
 for(let i=0;i<5;i++)mesh(pad,cyl,i===1?gold:stone,0,-i*.29-.15,0,3.3-i*.22,.30,3.3-i*.22)
 mesh(pad,cyl,jade,0,-17,0,2.22,31,2.22)
 for(let i=0;i<3;i++){let m=ring(scene,0,14,0,1,.009,light(i===1?0xff972f:0xfff0ac));m.material.transparent=true;rings.push(m)}
 for(let i=0;i<590;i++){
 const index=i%gates.length
 let a=r(0,PI*2),sz=i<200?r(.009,.04):r(.05,.52)
 const st=i<200?beats.contact/beats.fps+r(0,.08):i<270?beats.launch/beats.fps:
    beats.gates[index]/beats.fps+(i<273?0:r(0,.28))
 let org=st<2?V(-43,9,0):st<6?V(0,14,0):V(gates[index][0],r(3,11),r(-10,10))
 let v=V(-r(1,18),sin(a)*r(3,22),cos(a)*r(5,23))
 let m=mesh(scene,i<64?box:rock,i<64?lit:i%2?stone:jade,0,0,0,sz*(i<64?8:1),sz,sz*.65)
 m.quaternion.setFromUnitVectors(V(1,0,0),v.clone().normalize())
 m.userData.particle=true;shards.push({m,org,v,st,i})
 }
 flash=new T.PointLight(0xffcf72,0,19);scene.add(flash)
}
// Full-screen refraction of the rendered 3D scene, only on the expanding front.
let target,post,flat,vars
function optics(w,h){
 target=new T.WebGLRenderTarget(w,h,{samples:4})
 target.texture.colorSpace=T.SRGBColorSpace
 flat=new T.OrthographicCamera(-1,1,1,-1,0,1)
 post=new T.Scene()
 vars={tex:{value:target.texture},px:{value:new T.Vector2(1/w,1/h)},focus:{value:new T.Vector2()},time:{value:0},hit:{value:beats.contact/beats.fps},off:{value:beats.release/beats.fps}}
 post.add(new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({uniforms:vars,
 vertexShader:'varying vec2 st;void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}',
 fragmentShader:`
 varying vec2 st;
 uniform sampler2D tex;uniform vec2 px,focus;uniform float time,hit,off;
 float luminance(vec3 x){return dot(x,vec3(.26,.61,.13));}
 float hash(vec2 p){return fract(52.982*fract(dot(p,vec2(.06711,.0058388))));}
 void main(){
 vec2 asp=vec2(.5625,1.);
 vec2 v=(st-focus)*asp;float rad=length(v);
 float dt=time-hit;
 float wave=dt>0.?exp(-abs(rad-dt*1.69)*55.)+.68*exp(-abs(rad-dt*1.22)*94.):0.;
 if(time>=5.5)wave=exp(-abs(rad-(time-5.13)*.5)*57.);
 // Spare the contact and the near-horizontal staff from refraction.
 float protect=smoothstep(.024,.09,abs(v.y-.16*v.x)) + smoothstep(-.015,.05,v.x);
 wave*=smoothstep(.05,.115,rad)*min(1.,protect);
 vec2 uv=st+normalize(v+.00001)*wave*.009/asp;
 vec3 c=texture2D(tex,uv).rgb;
 vec2 h=vec2(max(.0016,px.x),0.);
 float edge=length(c-texture2D(tex,uv+h).rgb)+length(c-texture2D(tex,uv+h.yx*.56).rgb);
 vec3 lit=vec3(0.);
 for(int i=0;i<10;i++){
  float a=float(i)*2.4;
  vec3 col=texture2D(tex,uv+vec2(cos(a),sin(a))*(.005+float(i)*.002)/asp).rgb;
  lit+=max(col-.56,0.)*.057;
 }
 c=c*mix(vec3(.68,.92,1.16),vec3(1.17,1.03,.88),smoothstep(.16,.85,c.r));
 c+=lit+wave*vec3(.15,.116,.072);
 // Ink the darker side of silhouettes. Soft clouds stay low contrast.
 float ink=smoothstep(.14,.68,edge)*(1.-smoothstep(.18,.68,luminance(c)));
 c=mix(c,vec3(.012,.008,.024),.78*ink);
 c=mix(vec3(luminance(c)),c,1.14);
 c+=max(0.,.042-luminance(c))*vec3(.02,.45,.62);
 vec2 center=st-.5;
 c*=1.04-.91*dot(center,center);
 // A short white-hot star opens across the palm. A negative-space wedge
 // along the staff keeps the end cap and the attacking arm legible.
 if(time>=hit && time<off+.16) {
   float k=(time<off?dt:time-off)*24.;
   float a=atan(v.y,v.x)+.16*sin(3.*atan(v.y,v.x))+(time>=off?.31:0.);
   float r=rad/(.75+.45*abs(sin(a)));
   float shaft=mix(smoothstep(.014,.065,abs(v.y-.16*v.x)),1.,smoothstep(-.025,.015,v.x));
   shaft*=smoothstep(.006,.023,rad);
   float spokes=pow(max(0.,cos(7.*a-.83)),18.)+.48*pow(max(0.,cos(13.*a+1.7)),14.);
   float len=(.038+.155*spokes)*(1.+k*.19);
   float star=(1.-smoothstep(.78*len,len,r))*exp(-.69*k);
   float sparks=pow(max(0.,cos(33.*a+.3)),7.)*hash(vec2(floor(a*41.),.7));
   float spray=smoothstep(.025,.06,r)*max(0.,1.-abs(r-.055-k*.049)*10.)*sparks*exp(-.62*k);
   float glow=exp(-rad*24.-.6*k);
   vec3 color=time<off?vec3(1.,.70,.18):vec3(.05,.72,1.);
   c*=1.-.39*exp(-1.1*k);
   c+=min(1.,shaft)*(color*(.58*glow+spray*1.65)+mix(color,vec3(1.),.44)*star*1.8);
 }
 if(time>1.49&&time<3.45){
 float angle=atan(center.y,center.x);
 float streak=pow(hash(vec2(floor(angle*237.),floor(time*12.))),26.);
 c+=.38*streak*smoothstep(.32,.68,length(center));
 }
 gl_FragColor=vec4(pow(max(c,0.),vec3(.47)),1.);
 }` })))
}
function finish(t){
 renderer.setRenderTarget(target);renderer.render(scene,cam)
 let p=hand.position.clone().project(cam)
 vars.focus.value.set(.5+.5*p.x,.5+.5*p.y);vars.time.value=t
 renderer.setRenderTarget(null);renderer.render(post,flat)
}
