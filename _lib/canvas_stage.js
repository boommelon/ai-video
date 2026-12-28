// No DOM or style dependency. Scene time is seconds on the original frame clock.
'use strict';
const CanvasStage = (() => {
  // Object.isFrozen only describes the outer object supplied by the scene.
  const deepFrozen = new WeakSet();
  function freeze(value) {
    if (value && typeof value === 'object' && !deepFrozen.has(value)) {
      Object.freeze(value);
      deepFrozen.add(value);
      Object.values(value).forEach(freeze);
    }
    return value;
  }
  function lens(t, cues, width, height) {
    if (![t,width,height].every(Number.isFinite) || width<=0 || height<=0)
      throw new RangeError('invalid time or canvas extent');
    const clip=(x,a,b)=>Math.max(a,Math.min(x,b));
    const ease=(a,b)=>{
      if(a===b) return Number(t>=a);
      const u=clip((t-a)/(b-a),0,1);
      return u*u*(3-2*u);
    };
    let z=1, x=width/2, y=height/2;
    // Superimpose ramps before clamping, preserving the existing overlap rule.
    for(const cue of cues) {
      const [a,b,c,d,scale,fx,fy]=cue;
      if(cue.length!==7 || !cue.every(Number.isFinite) || !(a<=b && b<=c && c<=d && scale>=1))
        throw new RangeError('expected [in, hold, release, out, zoom>=1, x, y]');
      const q=ease(a,b)*(1-ease(c,d));
      z+=(scale-1)*q; x+=(fx-width/2)*q; y+=(fy-height/2)*q;
    }
    const dx=width/2/z, dy=height/2/z;
    return {z,cx:clip(x,dx,width-dx),cy:clip(y,dy,height-dy)};
  }
  function create({width,height,fps,events,state,camera,skins,framing,matte="#000"}) {
    if(![width,height,fps].every(x=>Number.isFinite(x)&&x>0)) throw new RangeError('invalid clock or size');
    const plan=framing===undefined ? null : freeze(structuredClone(framing));
    if(framing!==undefined) {
      if(camera!==undefined) throw new RangeError('choose a framing plan or lens cues');
      if(plan?.ok!==true || plan.target?.[0]!==width || plan.target?.[1]!==height ||
         !Array.isArray(plan.source) || plan.source.length!==2 ||
         !plan.source.every(x=>Number.isInteger(x)&&x>0) ||
         !Array.isArray(plan.views) || !plan.views.length ||
         !plan.views.every(v=>v && [v.cx,v.cy,v.z].every(Number.isFinite)&&v.z>0))
        throw new RangeError('invalid framing plan or target');
    }
    const cues=camera===undefined ? ()=>[] : camera;
    const track=freeze(structuredClone(events));
    const paints=Object.freeze({...skins});
    function sample(frame) {
      if(!Number.isInteger(frame)||frame<0) throw new RangeError('invalid frame');
      if(plan && !plan.views[frame]) throw new RangeError('frame outside framing plan');
      const time=frame/fps;
      const data=freeze(state(track,time,frame));
      const view=plan ? plan.views[frame] : lens(time,cues(data,time,track),width,height);
      return freeze({frame,time,data,view});
    }
    function paint(g,frame,skin) {
      if(!Object.hasOwn(paints,skin)) throw new RangeError('unknown skin: '+skin);
      if(g.canvas.width*height!==g.canvas.height*width) throw new RangeError('canvas aspect mismatch');
      const shot=sample(frame), {cx,cy,z}=shot.view;
      g.save();
      try {
        g.setTransform(g.canvas.width/width,0,0,g.canvas.height/height,0,0);
        if(plan) {
          g.fillStyle=matte;
          g.fillRect(0,0,width,height);
        }
        g.translate(width/2,height/2); g.scale(z,z); g.translate(-cx,-cy);
        if(plan) {
          g.beginPath();
          g.rect(0,0,...plan.source);
          g.clip();
          g.beginPath();
        }
        paints[skin](g,shot.data,shot.view);
      } finally { g.restore(); }
      return shot;
    }
    return Object.freeze({events:track,sample,paint,fps});
  }
  return {create,lens};
})();
if(typeof module!=='undefined') module.exports=CanvasStage;
