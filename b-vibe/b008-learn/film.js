const cv=document.querySelector('canvas'), ctx=cv.getContext('2d',{alpha:false});
const stage=CanvasStage.create({width:540,height:960,fps:30,events:sequence(),state,camera,
  skins:{ink:(g,s)=>paint(g,s,false),crt:(g,s)=>paint(g,s,true)}});
function frameAt(i,t){return stage.paint(ctx,Math.round(t*30),i?'crt':'ink')}
function checkStory(){
  const normal=stage.sample(255).data.pose, halfway=stage.sample(226).data.pose;
  const shot=dir=>state(sequence(dir),8.5,255).pose;
  const reverse=shot(-1), straight=shot(0);
  const peak=a=>max(...a.map(abs));
  const score=dir=>CanvasStage.create({width:540,height:960,fps:30,events:sequence(dir),state,camera,skins:{}});
  const twin=score(1);
  return {frames:450,equal:Array.from({length:450},(_,i)=>JSON.stringify(stage.sample(i))===
            JSON.stringify(twin.sample(i))).every(Boolean),
    mirror:['body','photo'].every(k=>normal[k].every((v,i)=>abs(v+reverse[k][i])<1e-6)),
    straight:peak(straight.body)===0&&peak(straight.photo)===0,
    match:normal.body.every((v,i)=>v===normal.photo[i]),peak:peak(normal.body),
    residual:peak(halfway.photo.map((x,i)=>x-halfway.body[i]))};
}
