// One stage for both solo skins. The event track is also the composer's input.
const stages = new Map();
function follow(s,t,sc) {
  const lead=sc.lead/30, u=t+lead;
  return [[2.92-lead,3.98-lead,6.22-lead,7.48-lead,2.04,145+70*(u-3.8),465+29*Math.cos((u-3.6)*1.9)],
          [7.86-lead,8.94-lead,10-lead,11-lead,2.12,441,s.roof?398:511]];
}
function both(s,t) {
  return [[.95,2.02,2.88,4.04,1.90,148+63*(t-1.8),460],
          [4.58,5.93,6.42,7.04,1.37,339,502],[6.58,7.78,8.3,8.97,1.93,346,473],
          [8.89,9.95,11.3,12,2.16,448,404]];
}
function stageFor(i) {
  if(i===2) return stageFor(0);
  if(!stages.has(i)) {
    const scene=i===4 ? {events:shoes.contact, state:(_,t)=>({t}),
      camera:()=>[[5.52,6.19,6.37,6.94,1.64,167,389]], skins:{street:shoes.paint}} :
      {events:i===6?duet():scoreFor(i), state:i===6?pair:state,
       camera:i===6?both:i===1?()=>[]:follow, skins:{frost,pixel}};
    stages.set(i,CanvasStage.create({width:540,height:960,fps:30,...scene}));
  }
  return stages.get(i);
}
function frameAt(i,t) {
  return stageFor(i).paint(ctx,Math.round(t*30),i===4?'street':i===2?'pixel':'frost');
}
