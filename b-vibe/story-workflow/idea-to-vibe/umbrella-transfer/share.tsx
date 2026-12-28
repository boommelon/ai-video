const OFFSET=150,FRAMES=90;
import React from 'react';
import {AbsoluteFill, Composition, registerRoot, useCurrentFrame} from 'remotion';
const W=540,H=960;
const clamp=(x:number)=>Math.min(1,Math.max(0,x));
const e=(x:number)=>{x=clamp(x); return x*x*(3-2*x)};
const rnd=(i:number)=>{const v=Math.sin(i*73.113+4.167)*43758.54;return v-Math.floor(v)};
const mix=(a:number,b:number,p:number)=>a+(b-a)*p;
function Person({x,y,amber,turn,t,walk}:{x:number;y:number;amber:boolean;turn:number;t:number;walk:number}){
 const g=amber?'warm':'light',skin=amber?'#c99175':'#d6a285';
 const left=walk*Math.sin(t*13);
 return <g transform={`translate(${x},${y})`}>
  <ellipse cx="4" cy="36" rx="47" ry="54" fill="#071019" opacity=".58"/>
  <g opacity=".93">
   <ellipse cx="-15" cy={61+15*left} rx="11" ry="22" fill={amber?'#09141c':'#273239'} transform={`rotate(${-8+8*left} -15 61)`}/>
   <ellipse cx="17" cy={60-15*left} rx="11" ry="22" fill={amber?'#09141c':'#273239'} transform={`rotate(${9+8*left} 17 60)`}/>
  </g>
  <path d="M-48 5 Q-44 -18 -25 -20 Q-18 -32 0 -31 Q18 -31 29 -20 Q44 -17 49 3 L42 37 Q22 61 -1 61 Q-31 61 -43 40Z" fill={`url(#${g})`} stroke={amber?'#632d32':'#3d5157'} strokeWidth="2.6"/>
  <path d="M-37 6 Q-31 -12 -19 -12 M16 -12 Q35 -13 40 5" fill="none" stroke={amber?'#f19a78':'#f4e3b7'} opacity=".6" strokeWidth="2.5" strokeLinecap="round"/>
  <path d="M2 24 Q-2 38 3 53 L5 27" fill="none" stroke={amber?'#482835':'#6c6d50'} opacity=".7" strokeWidth="2"/>
  <g transform={`rotate(${turn} 0 0)`}>
   <ellipse cx="1" cy="-6" rx="24" ry="28" fill="#111c26" opacity=".48"/>
   <ellipse cx="-17" cy="-9" rx="5" ry="7" fill={skin}/>
   <ellipse cx="17" cy="-9" rx="5" ry="7" fill={skin}/>
   <ellipse cx="0" cy="-14" rx="19" ry="23" fill={amber?'url(#hair-dark)':'url(#hair-light)'}/>
   <path d="M-13 -20 Q-16 -31 3 -34 Q12 -35 16 -24" fill="none" stroke={amber?'#696267':'#a87750'} opacity=".72" strokeWidth="4" strokeLinecap="round"/>
   <path d="M-5 -34 Q0 -42 5 -34" fill={skin} opacity=".85"/>
  </g>
 </g>
}
function Story(){
 const fr=useCurrentFrame()+OFFSET,t=fr/30;
 const notice=e((t-2.02)/.72), reach=e((t-2.62)/.94), shift=e((t-3.68)/1.62), walk=e((t-5.45)/2.55);
 const bob=Math.sin(t*12)*1.8*walk;
 const cx=mix(328,268,shift), cy=472-63*walk+bob;
 const y=503-63*walk+bob, xl=183+5*walk, xr=337-5*walk;
 const rx=144,ry=130;
 const holderX=cx-9,holderY=cy+23;
 const secondX=mix(xr+40,cx+11,reach),secondY=mix(y+52,cy+27,reach);
 const splashes=e((t-.03)/.75)*(1-e((t-4.0)/1.1));
 return <AbsoluteFill style={{background:'#172833'}}>
 <svg width={W} height={H} viewBox="0 0 540 960" xmlns="http://www.w3.org/2000/svg">
 <defs>
  <radialGradient id="street" cx="49%" cy="47%" r="75%"><stop stopColor="#456069"/><stop offset=".68" stopColor="#1c3641"/><stop offset="1" stopColor="#102533"/></radialGradient>
  <radialGradient id="canopy" cx="42%" cy="30%" r="78%"><stop stopColor="#a9d6ce" stopOpacity=".15"/><stop offset=".74" stopColor="#73a8ad" stopOpacity=".20"/><stop offset="1" stopColor="#456577" stopOpacity=".38"/></radialGradient>
  <linearGradient id="warm" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#d67d67"/><stop offset=".69" stopColor="#a94c53"/><stop offset="1" stopColor="#673345"/></linearGradient>
  <linearGradient id="light" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#f2dfaa"/><stop offset=".68" stopColor="#bfaa7b"/><stop offset="1" stopColor="#7d876c"/></linearGradient>
  <linearGradient id="hair-dark" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#45414b"/><stop offset="1" stopColor="#111e27"/></linearGradient>
  <linearGradient id="hair-light" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#775341"/><stop offset="1" stopColor="#362e32"/></linearGradient>
  <linearGradient id="pavement" x1="0" x2="1" y1="0" y2="0"><stop stopColor="#a4bcaf" stopOpacity=".04"/><stop offset=".58" stopColor="#c0c5a2" stopOpacity=".15"/><stop offset="1" stopColor="#c0c5a2" stopOpacity=".01"/></linearGradient>
  <mask id="outside"><rect width={W} height={H} fill="white"/><ellipse cx={cx} cy={cy} rx={rx-2} ry={ry-2} fill="black"/></mask>
  <radialGradient id="vignette"><stop offset=".50" stopColor="#0a1721" stopOpacity="0"/><stop offset="1" stopColor="#0a1721" stopOpacity=".55"/></radialGradient>
 </defs>
 <rect width={W} height={H} fill="url(#street)"/>
 <path d="M-20 753 L479 655 L546 675 L-20 803 Z M-20 276 L498 180 L546 202 L-20 315Z" fill="url(#pavement)"/>
 {Array.from({length:36},(_,i)=>{
  const x=rnd(i+413)*560,y=rnd(i+713)*960,w=23+rnd(i+939)*81;
  return <path key={i} d={`M${x} ${y} q${w*.4} -10 ${w} -12`} fill="none" stroke={i%6===0?'#b8a076':'#8cbbbf'} strokeWidth={1+rnd(i+82)} opacity={.018+rnd(i+1)*.12} strokeLinecap="round"/>
 })}
 <g mask="url(#outside)">
 {Array.from({length:38},(_,i)=>{
  const x=rnd(i+851)*540,y=rnd(i+971)*960,ph=(t*(.54+rnd(i+911)*.33)+rnd(i+9711))%1;
  return <ellipse key={i} cx={x} cy={y} rx={2+ph*19} ry={1+ph*7} fill="none" stroke="#aed0ca" strokeWidth="1.1" opacity={(1-ph)*.31}/>
 })}
 </g>
 <ellipse cx={cx+13} cy={cy+17} rx={rx} ry={ry} fill="#102632" opacity=".23"/>
 <Person x={xl} y={y} amber={true} turn={12+notice*9-shift*15} t={t} walk={walk}/>
 <Person x={xr} y={y} amber={false} turn={-6-notice*(1-shift*.7)*72} t={t} walk={walk}/>
 <path d={`M${xl-45} ${y+0} Q${xl-48} ${y+24} ${xl-35} ${y+42} Q${xl-40} ${y+23} ${xl-29} ${y+9} Q${xl-29} ${y-1} ${xl-30} ${y-12} Q${xl-42} ${y-14} ${xl-45} ${y}`} fill="#48344b" opacity={.45+.38*e(t/2.6)}/>
 <path d={`M${xl+33} ${y+25} Q${xl+56} ${y+51} ${holderX-21} ${holderY+24} L${holderX} ${holderY}`} fill="none" stroke="#633747" strokeWidth="22" strokeLinecap="round" strokeLinejoin="round"/>
 <path d={`M${xl+33} ${y+25} Q${xl+56} ${y+51} ${holderX-21} ${holderY+24} L${holderX} ${holderY}`} fill="none" stroke="#d17b64" strokeWidth="16" strokeLinecap="round"/>
 <path d={`M${xr+28} ${y+20} Q${xr+63-47*reach} ${y+53-18*reach} ${secondX} ${secondY}`} fill="none" stroke="#64776a" strokeWidth="20" strokeLinecap="round"/>
 <path d={`M${xr+28} ${y+20} Q${xr+63-47*reach} ${y+53-18*reach} ${secondX} ${secondY}`} fill="none" stroke="#d9cca0" strokeWidth="14" strokeLinecap="round"/>
 <path d={`M${cx} ${cy} L${cx+2} ${cy+27} Q${cx+3} ${cy+37} ${cx+15} ${cy+34}`} fill="none" stroke="#222f3c" strokeWidth="8" strokeLinecap="round"/>
 <circle cx={holderX} cy={holderY} r="9" fill="#e6a681" stroke="#6a4d53" strokeWidth="2"/>
 <circle cx={secondX} cy={secondY} r="8" fill="#efd0a1" stroke="#6e6660" strokeWidth="1.7"/>
 <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="url(#canopy)" stroke="#74aeb3" strokeWidth="2.9" />
 <ellipse cx={cx} cy={cy} rx={rx-4} ry={ry-4} fill="none" stroke="#c1e4dc" opacity=".5" strokeWidth="1.1"/>
 {Array.from({length:8},(_,i)=>{
  const a=i*Math.PI/4+.17,ex=cx+rx*Math.cos(a),ey=cy+ry*Math.sin(a);
  return <path key={i} d={`M${cx} ${cy} Q${mix(cx,ex,.52)+Math.sin(a)*13} ${mix(cy,ey,.49)-Math.cos(a)*12} ${ex} ${ey}`} stroke="#c8e7dc" strokeWidth={i%2?.9:1.5} opacity=".38" fill="none"/>
 })}
 <circle cx={cx} cy={cy} r="4.6" fill="#c0dbd1"/>
 <g mask="url(#outside)">
  {Array.from({length:195},(_,i)=>{
   const x=((rnd(i+702)*568+t*(40+rnd(i+311)*25))%568)-19;
   const y=((rnd(i+5236)*1040+t*(391+rnd(i+156)*305))%1040)-45;
   const len=8+rnd(i+829)*28;
   return <line key={i} x1={x} y1={y} x2={x-6} y2={y-len} stroke={i%8===0?'#f1dad0':'#b9d8d9'} strokeWidth={.6+rnd(i+991)} opacity={.23+rnd(i+32)*.48} strokeLinecap="round"/>
  })}
 </g>
 {Array.from({length:14},(_,i)=>{
  const ph=(t*1.5+rnd(i+19))%1, sx=xl-41+rnd(i+187)*15, sy=y-6+rnd(i+119)*24;
  return <line key={i} x1={sx+ph*(-10-12*rnd(i+75))} y1={sy+ph*(9-28*rnd(i+19))} x2={sx+ph*(-10-12*rnd(i+75))-3} y2={sy+ph*(9-28*rnd(i+19))-4} stroke="#f0e5bd" strokeWidth="1.7" opacity={splashes*(1-ph)*.9} strokeLinecap="round"/>
 })}
 <rect width={W} height={H} fill="url(#vignette)"/>
 </svg></AbsoluteFill>
}
registerRoot(()=> <Composition id="Draft" component={Story} durationInFrames={FRAMES} fps={30} width={W} height={H}/>);
