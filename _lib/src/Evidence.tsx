import React from 'react';
import {AbsoluteFill, OffthreadVideo, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';

type Media = {src:string; kind:'recording'|'footage'; label:string};
export const EvidenceFullBleed: React.FC<{media:Media}> = ({media}) => {
  const frame = useCurrentFrame();
  const {fps,width} = useVideoConfig();
  const t = interpolate(frame,[0,fps*.22],[0,1],{extrapolateRight:'clamp'});
  if (!media.src || !media.label.trim() || [...media.label].length>12) throw Error('Missing footage or invalid label');
  return <AbsoluteFill style={{overflow:'hidden',background:'#07090b'}}>
    <OffthreadVideo muted src={media.src} style={{width:'100%',height:'100%',objectFit:'cover'}}/>
    <AbsoluteFill style={{background:'radial-gradient(ellipse at 50% 36%, transparent 24%, #0009 96%),linear-gradient(transparent 66%, #000c 89%)'}}/>
    <div style={{position:'absolute',left:'7%',bottom:'18%',color:'white',fontWeight:900,
      fontSize:width*.034,lineHeight:1.1,opacity:t,transform:'translateY('+(1-t)*28+'px)',textShadow:'0 3px 12px #000'}}>
      {media.label}
    </div>
  </AbsoluteFill>;
};
export const EvidenceVS: React.FC<{left:Media;right:Media}> = ({left,right}) => {
  const {width} = useVideoConfig();
  return <AbsoluteFill style={{flexDirection:'row',background:'#fff'}}>
    {[left,right].map((media,i)=><div key={i} style={{position:'relative',flex:1,marginLeft:i?3:0}}>
      <EvidenceFullBleed media={media}/>
    </div>)}
    <AbsoluteFill style={{justifyContent:'center',alignItems:'center',transform:'translateY(-30%)',fontSize:width*.048,
      fontWeight:1000,fontStyle:'italic',color:'#ffe041',textShadow:'0 4px 12px #000,0 0 5px #000'}}>VS</AbsoluteFill>
  </AbsoluteFill>;
};
