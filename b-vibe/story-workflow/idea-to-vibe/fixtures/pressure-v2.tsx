import React from 'react';
import {AbsoluteFill,Composition,registerRoot,useCurrentFrame} from 'remotion';
const shot='pressure',variant=2;
const frames=90;
const smooth=(x:number)=>{const t=Math.min(1,Math.max(0,x));return t*t*(3-2*t)};
function Draw(){
 const f=useCurrentFrame(),t=f/30;
 const pull=shot==='opening'?smooth((t-.15)/1.1):shot==='pressure'?1:1-smooth(t/.88);
 const clamp=shot==='opening'?.28*smooth((t-1.18)/.82):shot==='pressure'?.28+.72*smooth((t-.08)/1.24):1-smooth(t/.94);
 const flight=shot==='release'?smooth((t-1.03)/1.85):0;
 const struggle=shot==='pressure'?Math.sin(t*17)*.6*clamp:0;
 const wing=-12*pull+clamp*37+(flight>0?Math.sin(t*22)*12*(1-flight):0);
 const birdx=222+pull*21+flight*297, birdy=493-flight*348+struggle;
 const crease=clamp*(variant===2?.95:.37);
 const thumbTipX=317-70*clamp, thumbTipY=505-62*clamp;
 return <AbsoluteFill><svg xmlns="http://www.w3.org/2000/svg" width="540" height="960" viewBox="0 0 540 960">
   <defs>
     <linearGradient id="back" x1="0" x2=".94" y1="0" y2="1"><stop stopColor="#222432"/><stop offset="1" stopColor="#101724"/></linearGradient>
     <linearGradient id="paper" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#fff2bd"/><stop offset="1" stopColor="#e5a968"/></linearGradient>
     <linearGradient id="hand" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#bc8f79"/><stop offset="1" stopColor="#835a54"/></linearGradient>
   </defs>
   <rect width="540" height="960" fill="url(#back)"/>
   <ellipse cx="259" cy="689" rx="178" ry="21" fill="#0d111b" opacity=".65"/>
   <path d="M-20 632 C40 620 78 610 109 577 C137 546 170 534 203 542 L270 561 C299 570 308 588 289 596 L227 594 C207 598 206 608 227 612 L328 616 C349 618 352 635 331 643 L234 662 C197 670 162 657 144 650 L94 694 L-20 715Z" fill="url(#hand)" stroke="#432e38" strokeWidth="4"/>
   <path d="M166 612 Q195 587 216 600 M143 632 Q184 610 208 623" fill="none" stroke="#865e55" strokeWidth="3" strokeLinecap="round"/>
   <g transform={`translate(${birdx} ${birdy}) rotate(${-3-18*flight})`}>
     <path d="M-65 26 L-28 6 L-42 49 L-27 32 L-7 38 L24 17 L56 -17 L74 -11 L52 1 L35 35 L4 51 L-26 47Z" fill="#db9f59" stroke="#513d37" strokeWidth="2.5" strokeLinejoin="round"/>
     <path d="M53 -16 L65 -30 L77 -25 L90 -21 L76 -14L61 -8Z" fill="#ffedaf" stroke="#5f4937" strokeWidth="2" strokeLinejoin="round"/>
     <circle cx="74" cy="-23" r="2.1" fill="#37303a" />
     <g transform={`rotate(${wing} 10 27)`}>
       <path d="M9 34 L-66 -42 L-47 -50 L21 -19 L36 2 L19 25Z" fill="url(#paper)" stroke="#7c603f" strokeWidth="2.5" strokeLinejoin="round"/>
       <path d={`M-46 -49 L-13 ${-23+26*clamp} L20 26 L-23 ${-12+14*clamp}`} fill="none" stroke="#9a613c" strokeWidth={1.5+4*crease} opacity={.25+.75*crease} strokeLinejoin="round"/>
     </g>
   </g>
   <path d={`M286 603 C321 586 352 553 ${thumbTipX+21} ${thumbTipY+21} C${thumbTipX+8} ${thumbTipY-12} ${thumbTipX-17} ${thumbTipY-10} ${thumbTipX-15} ${thumbTipY+6} C${thumbTipX-13} ${thumbTipY+25} 310 565 268 588`} stroke="#3f323c" strokeWidth="20" strokeLinecap="round" fill="none"/>
   <path d={`M286 602 C321 586 352 553 ${thumbTipX+21} ${thumbTipY+21} C${thumbTipX+8} ${thumbTipY-12} ${thumbTipX-17} ${thumbTipY-10} ${thumbTipX-15} ${thumbTipY+6} C${thumbTipX-13} ${thumbTipY+25} 310 565 268 588`} stroke="#be9077" strokeWidth="15" strokeLinecap="round" fill="none"/>
   {shot==='pressure'&&variant===2&&clamp>.85?<path d="M244 462 l-13 -16 m21 11 l3 -23" stroke="#e7bb86" strokeWidth="1.65" strokeLinecap="round" opacity=".67"/>:null}
 </svg></AbsoluteFill>
}
registerRoot(()=> <Composition id="Draft" component={Draw} durationInFrames={frames} fps={30} width={540} height={960}/>);
