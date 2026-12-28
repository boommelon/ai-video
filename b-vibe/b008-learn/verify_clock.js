// Pass both actual film entrypoints a recording context. No drawing or browser required.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = [path.resolve(__dirname,'../..'),path.resolve(__dirname,'..')]
  .find(p=>fs.existsSync(path.join(p,'_lib','canvas_stage.js')));
const CanvasStage = require(path.join(root,'_lib','canvas_stage.js'));
const transforms=[];
const ctx={canvas:{width:1080,height:1920},save(){},restore(){},
  setTransform(...a){transforms.push(a)},translate(...a){transforms.push(a)},scale(...a){transforms.push(a)}};
let captured;
const env={CanvasStage,document:{querySelector:()=>({getContext:()=>ctx})},paint:(g,s,crt)=>{
  assert.equal(g,ctx);
  captured={s,crt,transforms:transforms.splice(0)};
}};
const src=['score.js','film.js'].map(f=>fs.readFileSync(path.join(__dirname,f),'utf8')).join('\n');
vm.runInNewContext(src,env);
function sample(k,skin){
  const shot=env.frameAt(skin,k/30);
  assert.equal(shot.frame,k);
  assert.equal(captured.crt,Boolean(skin));
  assert.equal(captured.s,shot.data);
  return {state:shot.data,lens:shot.view,transforms:captured.transforms};
}
for(let k=0;k<450;k++)assert.deepEqual(sample(k,0),sample(k,1));
const checks=env.checkStory();
for(const k of ['mirror','match','straight','equal'])assert.ok(checks[k]);
assert.ok(checks.peak>50 && checks.residual>25);
console.log(JSON.stringify({...checks,skinDispatchMatches:450},null,2));
