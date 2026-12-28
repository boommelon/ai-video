import React from 'react';
import {EvidenceScene, GlyphPressure, WaitReceipt, DuckTrial, GrowingLine, RewriteLine, type Gates, type ReleaseCount} from '../../src/ExplanationScenes';
import data from '../../visual_atoms/directions.json';
import plan from './shotlist.json';

export const directions = data;
export type Direction = keyof typeof data;
export const studies = plan.shots.map(s=>s.shot_id as Direction);
export const total = (key:Direction)=>Math.round(plan.fps*plan.shots.find(s=>s.shot_id===key)!.duration_s);
type Params = {
  kind:Direction; frame:number; frames?:number; openings?:Gates; capacity?:ReleaseCount;
  Image?:React.ElementType; resolve?:(kind:Direction)=>string;
};
export function Study({kind, frame, frames=total(kind), openings=3, capacity=1, Image, resolve=k=>k+'.png'}:Params) {
  const progress=Math.max(0,Math.min(1,frame/Math.max(1,frames-1)));
  switch(kind) {
    case 'type':return <GlyphPressure progress={progress}/>;
    case 'receipt':return <WaitReceipt progress={progress}/>;
    case 'twins':return <DuckTrial progress={progress} openings={openings}/>;
    case 'trace':return <GrowingLine progress={progress} capacity={capacity}/>;
    case 'edit':return <RewriteLine progress={progress} src={resolve(kind)} Image={Image}/>;
    default:return <EvidenceScene alt={directions[kind].name} src={resolve(kind)} Image={Image}/>;
  }
}
