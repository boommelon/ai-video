import assert from 'node:assert/strict';
import {build} from 'esbuild';
import {dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
const dir=dirname(fileURLToPath(import.meta.url));
const script=await build({absWorkingDir:dir,bundle:true,platform:'node',format:'cjs',write:false,stdin:{
  resolveDir:dir,loader:'tsx',contents:`
    import React from 'react';
    import {renderToStaticMarkup as markup} from 'react-dom/server';
    import {directions,Study,studies} from './Study';
    export * from '../../src/ExplanationScenes';
    export const stills=studies.map(k=>[k,markup(<Study kind={k} frame={directions[k].frame}/>)]);
  `
}});
const module={exports:{}};
import {createRequire} from 'node:module';
new Function('module','exports','require',script.outputFiles[0].text)(module,module.exports,createRequire(import.meta.url));
const {lineState,duckPositions,stills}=module.exports;
assert.equal(stills.length,8);
for (const [key,frame] of stills) {
  assert.doesNotMatch(frame,/class="headline|style_skin|style_skin_id|AI-VIDEO|RISOGRAPH|PRINT|PANEL|<h[1-6]|NaN|Infinity/);
  if(['post','lock','twins','reaction'].includes(key))assert.doesNotMatch(frame,/<text[ >]/);
}
for (const n of [1,3]) {
  let last=0,min=Infinity;
  for(let f=0;f<105;f++) {
    const ducks=duckPositions(f/104,n);
    assert.equal(ducks.length,12);
    const through=ducks.filter(x=>x.passed).length;
    assert.ok(through>=last);
    last=through;
    for (let i=0;i<ducks.length;i++) {
      const {x,y}=ducks[i];
      if(n===1&&Math.abs(x-825)<80) assert.ok(Math.abs(y)<10);
      for(const {x:a,y:b} of ducks.slice(i+1)) min=Math.min(min,Math.hypot((x-a)/119,(y-b)/86));
    }
  }
  console.log('openings',n,'min normalized separation',min,'through',last);
  assert.ok(min>=1);
  assert.equal(last,n===1?5:12);
}
for(const n of [1,2,3,4]) {
  let served=0;
  for(let f=0;f<90;f++) {
    const {waiting,through,arrived,positions}=lineState(f/89,n);
    assert.equal(waiting+through,arrived);
    assert.equal(waiting,positions.filter(x=>x<1270).length);
    assert.ok(through>=served);
    served=through;
  }
  assert.equal(served,3*n);
}
console.log('8 compositions + duck trajectories + queue accounting OK');
