import React,{useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Study, studies, directions, total, type Direction} from './Study';
import {duckPositions,lineState,type ReleaseCount,type Gates} from '../../src/ExplanationScenes';
import plan from './shotlist.json';

declare const samples:Partial<Record<Direction,string>>;
const resolve=(k:Direction)=>samples[k] || (location.pathname.includes('/out/directions/')?'../../public/directions/':'')+k+'.png';
const args=new URLSearchParams(location.search);
const init=studies.find(k=>k===args.get('s'))||'twins';
function Lab() {
  const [kind,select]=useState<Direction>(init);
  const [frame,setFrame]=useState(Number(args.get('f')??directions[kind].frame));
  const [play,setPlay]=useState(false);
  const [capacity,setCapacity]=useState<ReleaseCount>(1);
  const [openings,setOpenings]=useState<Gates>(3);
  const [blind,setBlind]=useState(false);
  const meta=directions[kind], frames=total(kind), progress=frame/(frames-1);
  const moving=meta.motion!=='still';
  function jump(key:Direction) {
    setPlay(false); select(key); setFrame(directions[key].frame);
  }
  function replay() {
    if (!play && (frame===frames-1 || frame===meta.frame)) setFrame(0);
    setPlay(!play);
  }
  useEffect(()=>{
    if(!play) return;
    let raf:number;
    const start=performance.now()-frame/plan.fps*1000;
    const tick=(t:number)=>{
      const f=Math.min(frames-1,Math.max(0,Math.floor((t-start)*plan.fps/1000)));
      setFrame(f);
      if(f===frames-1) setPlay(false); else raf=requestAnimationFrame(tick);
    };
    raf=requestAnimationFrame(tick);
    return ()=>cancelAnimationFrame(raf);
  },[play,kind]);
  const show=<Study {...{kind,frame,capacity,openings,resolve}}/>;
  if(args.has('render'))return <div id="canvas" style={{width:'100vw',height:'100vh'}}>{show}</div>;
  const through=(num:Gates)=>duckPositions(progress,num).filter(d=>d.passed).length;
  const line=lineState(progress,capacity);
  return <main>
    <header><h1>哪里堵住了？</h1><span>同一件事，八种讲法</span></header>
    <nav>{studies.map((k,i)=><button key={k} id={'pick-'+k} aria-pressed={kind===k} onClick={()=>jump(k)}>
      {blind?String(i+1).padStart(2,'0'):directions[k].name}</button>)}</nav>
    <div id="canvas">{show}</div>
    <section className="controls">
      {moving?<><button id="play" onClick={replay}>{play?'暂停':frame===frames-1?'重播':'播放'}</button>
        <input aria-label="镜头进度" type="range" min={0} max={frames-1} value={frame} onChange={e=>{setPlay(false);setFrame(+e.target.value);}}/>
        <span>{(frame/plan.fps).toFixed(2)} s</span></>:<span>静态构图稿</span>}
      <button id="blind" onClick={()=>setBlind(!blind)}>{blind?'显示说明':'只看画面'}</button>
    </section>
    {kind==='twins'&&<section>下方出口
      {([1,3] as Gates[]).map(n=><button key={n} id={'gates-'+n} aria-pressed={n===openings} onClick={()=>setOpenings(n)}>{n} 个</button>)}
      {!blind&&<b id="count">已过闸　上 {through(1)} ／ 下 {through(openings)}</b>}</section>}
    {kind==='trace'&&<section>每拍放行
      {([1,2,3,4] as ReleaseCount[]).map(n=><button key={n} id={'rate-'+n} aria-pressed={n===capacity} onClick={()=>setCapacity(n)}>{n}</button>)}
      {!blind&&<b id="count">来了 {line.arrived} 人，已过 {line.through} 人</b>}</section>}
    {!blind&&<article><h2>{meta.family}　<small>{meta.text}</small></h2><p>{meta.read}</p>
      <details><summary>怎样用到别的选题</summary><p>{meta.reuse}</p><p>{meta.risk}</p><code>{meta.component}</code></details>
    </article>}
  </main>;
}
createRoot(document.getElementById('root')!).render(<Lab/>);
