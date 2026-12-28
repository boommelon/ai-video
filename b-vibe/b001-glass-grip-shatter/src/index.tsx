import React,{useMemo} from 'react';
import {AbsoluteFill,Composition,registerRoot,useCurrentFrame,interpolate,Easing} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import * as T from 'three';

const W=1080,H=1920, FPS=30;
function rnd(i:number){const x=Math.sin(i*127.1+311.7)*43758.5453123;return x-Math.floor(x)}
const lerp=(t:number,a:number,b:number,c:number,d:number)=>interpolate(t,[a,b],[c,d],{extrapolateLeft:'clamp',extrapolateRight:'clamp',easing:Easing.inOut(Easing.cubic)});
function crystal(){
 const base=new T.IcosahedronGeometry(1.07,3).attributes.position;
 const out=[];
 for(let i=0;i<base.count;i+=3){
  const verts=[0,1,2].map(j=>new T.Vector3().fromBufferAttribute(base,i+j));
  const c=verts.reduce((v,p)=>v.add(p),new T.Vector3()).multiplyScalar(1/3);
  const coords=verts.flatMap(p=>p.clone().sub(c).multiplyScalar(.965).toArray());
  const apex=c.clone().multiplyScalar(.86).sub(c); const v=[...coords,...apex.toArray()];
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(v,3));g.setIndex([0,1,2,0,3,1,1,3,2,2,3,0]);g.computeVertexNormals();
  out.push({g,c,seed:rnd(i+77),twist:rnd(i+45)});
 }return out;
}
const particleVertex=`
attribute float aSize; attribute vec3 aTint; varying vec3 vTint;
void main(){vTint=aTint; vec4 mv=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*mv;gl_PointSize=clamp(aSize*350./max(1.,-mv.z),1.,44.);}
`;
const particleFragment=`
varying vec3 vTint;void main(){float r=length(gl_PointCoord-.5)*2.;float a=exp(-4.*r*r)*smoothstep(1.,.3,r); gl_FragColor=vec4(vTint,a);}
`;
const coreVert=`varying vec3 vN;varying vec3 vEye;varying vec3 vP;void main(){vec4 q=modelViewMatrix*vec4(position,1.);vN=normalize(normalMatrix*normal);vEye=normalize(-q.xyz);vP=position;gl_Position=projectionMatrix*q;}`;
const coreFrag=`
uniform float uTime;uniform float uPower;varying vec3 vN;varying vec3 vEye;varying vec3 vP;
void main(){float eye=abs(dot(normalize(vN),normalize(vEye)));float sw=sin(vP.x*13.+vP.z*7.+sin(vP.y*9.-uTime)*3.+uTime*1.4);float ray=pow(.5+.5*sw,2.2);
vec3 dark=vec3(.35,.086,.02),gold=vec3(1.,.58,.13),white=vec3(1.,.89,.60);
vec3 col=mix(dark,gold,pow(eye,.75)*(.55+ray*.35));
col=mix(col,white,ray*eye*.46);
gl_FragColor=vec4(col,uPower*(.24+.68*eye));}
`;
function Dust({secs,burst,release}:{secs:number;burst:number;release:number}){
 const g=useMemo(()=>{
  const ps=[],size=[],tint=[];
  for(let i=0;i<1450;i++){
   const q=i<1050,h=rnd(i+2867),az=rnd(i+22130)*6.283+secs*(q?.12:.026),z=rnd(i+9776)*2-1;
   let r=q?.10+Math.pow(h,.74)*.85:.8+3.1*h;
   r+=q?burst*(.28+rnd(i+7)*1.06):0;
   const y=(q?z*r*.89:3.5*z)+ (q?(burst*.22+release*.1)*Math.sin(i*.11):0);
   ps.push(Math.cos(az)*r*(q?1:1.5),y,Math.sin(az)*r);
   size.push(q?.025+rnd(i+93)*.050:.025+rnd(i+93)*.048);
   const hot=q && (i%4!==0 || release>.2);
   const f=(q?.26:.15)+rnd(i+390)*.45;
   tint.push(...(hot?[f,f*.56,f*.16]:[f*.22,f*.65,f]));
  }
  const geo=new T.BufferGeometry();
  geo.setAttribute('position',new T.Float32BufferAttribute(ps,3));
  geo.setAttribute('aSize',new T.Float32BufferAttribute(size,1));geo.setAttribute('aTint',new T.Float32BufferAttribute(tint,3));return geo;
 },[secs,burst,release]);
 return <points geometry={g}><shaderMaterial vertexShader={particleVertex} fragmentShader={particleFragment} transparent depthWrite={false} blending={T.AdditiveBlending}/></points>
}
function Wires({secs,burst,release,pressure}:{secs:number;burst:number;release:number;pressure:number}){
 const gs=useMemo(()=>Array.from({length:36},(_,i)=>{
  const az=i*2.39996,flip=i%2?1:-1, k=rnd(i+897);
  const a=[];
  for(let j=0;j<=74;j++){
   const u=j/74;if(burst>.05&&u>.51)break;
   const y=(u-.5)*(2.48+.38*k),shell=Math.sqrt(.09 + Math.log1p(Math.exp(11*(1.105-y*y*.72-.09)))/11);
   const r=shell*(1.06-pressure*.06)+.022*Math.sin(u*43+secs*8+i)+burst*.54*(1-Math.abs(.5-u)) + Math.pow(Math.abs(u-.5)*2,5)*.43;
   const t=az+(u-.5)*(2.15+.55*k)*flip;
   a.push(new T.Vector3(Math.cos(t)*r,y,Math.sin(t)*r));
  }
  const curve=new T.CatmullRomCurve3(a);
  return {outer:new T.TubeGeometry(curve,80,.009+k*.006,5,false),inner:new T.TubeGeometry(curve,80,.0032+k*.002,5,false)};
 }),[secs,burst,pressure]);
 return <group rotation={[.42,-.48,.61]}>{gs.map(({outer,inner},i)=>{
  const activation=i<3?1:lerp(pressure,.14+i*.014,.30+i*.016,0,1);
  return <group key={i} visible={activation>.015&&release<.77}>
   <mesh geometry={outer}><meshBasicMaterial color="#1197ed" transparent opacity={.22*activation*(1-release)} depthWrite={false} blending={T.AdditiveBlending}/></mesh>
   <mesh geometry={inner}><meshBasicMaterial color={i%3?'#47bdf8':'#b1edff'} transparent opacity={.88*activation*(1-release)} depthWrite={false}/></mesh>
  </group>
 })}</group>
}
function Scene({secs}:{secs:number}){
 const pieces=useMemo(crystal,[]);
 const pressure=lerp(secs,2,14,0,1);
 const burst=lerp(secs,18.96,19.57,0,1);
 const release=lerp(secs,22,29,0,1);
 const motion=secs<18.5?secs:secs<19?18.5+(secs-18.5)*.05:18.525+(secs-19);
 const flash=lerp(secs,19.04,19.46,1,0)*burst;
 const scale=lerp(secs,8,18,1,.89)+burst*.08;
 const p=lerp(secs,1,17,1,.56)+.39*burst;
 const uniforms={uTime:{value:motion},uPower:{value:p}};
 return <>
  <ambientLight intensity={.66} color="#a2b6df"/>
  <directionalLight position={[-3,4,3]} intensity={4.6} color="#8dd6fe"/>
  <directionalLight position={[3,1,0]} intensity={2.6} color="#5267a7"/>
  <pointLight position={[1,-1,2]} color="#ffb45c" intensity={14+24*burst}/>
  <pointLight position={[-2,1,-2]} color="#3e9df7" intensity={13*(1-release)}/>
  <group position={[-.18,.03,0]} scale={lerp(secs,24,30,1,.82)}>
   <Dust secs={motion} burst={burst} release={release}/>
   <mesh scale={.56-.19*pressure+.24*burst+.09*release}>
    <icosahedronGeometry args={[1,8]}/>
    <shaderMaterial vertexShader={coreVert} fragmentShader={coreFrag} uniforms={uniforms} transparent depthWrite={false} blending={T.AdditiveBlending}/>
   </mesh>
   <group rotation={[.20+.04*Math.sin(motion),.35+motion*.24,.19]} scale={[scale,1-.08*pressure,scale]}>
   {pieces.map(({g,c,seed,twist},i)=>{
    const ring=new T.Vector3(Math.cos(i*2.39996)*(1.57+seed*.48),.42*Math.sin(i*2.39996),Math.sin(i*2.39996)*(1.57+seed*.48));
    const pos=c.clone().multiplyScalar(1+burst*(.30+seed*1.44)).lerp(ring,release*.93);
    const hot=seed>.72;
    return <mesh geometry={g} key={i} position={pos} scale={1-release*.59}
      rotation={[burst*twist*.80,burst*(seed-.4)*1.3,burst*seed*.45]}>
      <meshPhysicalMaterial color={hot?'#6d431f':seed<.28?'#1c3c58':'#142032'}
       roughness={.19+seed*.16} metalness={.47} clearcoat={.88} side={T.DoubleSide}
       transparent opacity={(hot?.48:.66)-release*.15}
       emissive={hot?'#c3702b':seed<.28?'#123756':'#061222'}
       emissiveIntensity={(hot?.21:.13)+flash*(hot?1.5:.30)}/>
    </mesh>
   })}
   </group>
   <Wires secs={motion} burst={burst} release={release} pressure={pressure}/>
  </group>
 </>;
}
function Film(){
 const f=useCurrentFrame(),s=f/FPS;
 const warm=lerp(s,20,30,0,1);
 const eye=lerp(s,2,14,7.65,6.7)+lerp(s,18.85,19.25,0,.52)+lerp(s,23,30,0,2.05);
 const first=s<4.9,last=s>=27;
 const off=s<4.9?0:s<18.5?1:s<24.5?2:3;
 const glow=off===2?.27:off===1?.11:.22;
 const primary=first?'你越怕他走，':last?'爱不是把谁关进掌心，':off===1?'一句句「我是为你好」':'真正毁掉关系的，';
 const accent=first?'手里的光就碎得越快。':last?'是还敢让他自由发光。':off===1?'都在悄悄加力。':'从来不是距离。';
 return <AbsoluteFill style={{background:`radial-gradient(ellipse at 47% 46%,rgba(116,61,22,${glow}) 0%,transparent 40%), radial-gradient(ellipse at 48% 38%,rgba(20,49,80,${.43-warm*.29}),transparent 62%),linear-gradient(180deg,#080a11 0%,#05070b 65%,#0c0909 100%)`}}>
   <AbsoluteFill style={{background:'conic-gradient(from 146deg at 54% 9%,transparent 0deg, rgba(102,157,204,.055) 20deg,transparent 48deg)'}}/>
   <ThreeCanvas width={W} height={H} style={{position:'absolute', inset:0}} gl={{alpha:true,antialias:true,preserveDrawingBuffer:true}}
    camera={{position:[.04,.02,eye],fov:40,near:.1,far:55}}>
    <Scene secs={s}/>
   </ThreeCanvas>
   <AbsoluteFill style={{background:'radial-gradient(ellipse at 47% 46%,transparent 36%,rgba(3,4,8,.54) 88%),linear-gradient(to bottom,transparent 72%,rgba(4,5,9,.70) 94%)'}}/>
   <div style={{position:'absolute',display:s>=19&&s<19.4?'none':undefined,top:first?238:last?1244:off===1?178:248,left:104,width:780,textAlign:'center',
    fontFamily:'Noto Serif CJK SC, serif',color:'#ebe5da',fontSize:first?55:last?43:48,fontWeight:600,lineHeight:1.58,letterSpacing:2,textShadow:'0 3px 24px #020409'}}>
    <div>{primary}</div><div style={{color:off===1?'#a9d9ee':'#ffc779'}}>{accent}</div>
   </div>
   <div style={{position:'absolute',display:s>=19&&s<19.4?'none':undefined,top:first?442:last?1431:off===1?304:426,left:469,width:50,height:2,background:off===1?'#5898b5':'#b28a5d',opacity:.65}}/>
 </AbsoluteFill>
}
registerRoot(()=> <Composition id="GlassGrip" component={Film} width={W} height={H} fps={FPS} durationInFrames={960}/>);

