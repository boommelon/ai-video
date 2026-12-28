import React from 'react';
import {Composition,Img,staticFile,useCurrentFrame} from 'remotion';
import {Study, studies, directions, total, type Direction} from './Study';
import plan from './shotlist.json';

const OneStudy=({kind, frames}:{kind:Direction; frames:number})=><Study kind={kind} frames={frames} frame={useCurrentFrame()}
  Image={Img} resolve={k=>staticFile('directions/'+k+'.png')}/>;
const Atlas=()=> <div style={{width:'100%',height:'100%',display:'grid',gridTemplateColumns:'1fr 1fr',gridTemplateRows:'repeat(4,1fr)',gap:8,background:'#f7f3ed'}}>
  {studies.map(kind=><div key={kind} style={{overflow:'hidden'}}>
    <Study kind={kind} frame={directions[kind].frame} Image={Img} resolve={k=>staticFile('directions/'+k+'.png')}/>
  </div>)}
</div>;
export const ExplanationComps=()=> <>
  <Composition id="ExplanationAtlas" component={Atlas} fps={plan.fps} width={1928} height={2184} durationInFrames={1}/>
  {studies.map(kind=><Composition key={kind}
  id={`Explain-${kind}`} component={OneStudy} defaultProps={{kind, frames:total(kind)}}
  calculateMetadata={({props})=>({durationInFrames:props.frames})}
  fps={plan.fps} width={1920} height={1080} durationInFrames={total(kind)}/>)}</>;
