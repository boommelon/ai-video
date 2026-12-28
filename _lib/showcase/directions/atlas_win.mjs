import path from 'node:path';
import {createRequire} from 'node:module';
import fs from 'node:fs';
const require=createRequire('E:/tools/b004_comic_render/package.json');
const {selectComposition,renderStill}=require('@remotion/renderer');
const options={serveUrl:path.resolve('bundle'),browserExecutable:'C:/Program Files/Google/Chrome/Application/chrome.exe',chromiumOptions:{gl:'angle'}};
const composition=await selectComposition({...options,id:'ExplanationAtlas'});
await renderStill({...options,composition,output:path.resolve('atlas.jpg'),imageFormat:'jpeg',jpegQuality:92,overwrite:true});
const dest='E:/Desktop/AI视频/组件库演示/讲法实验';
if(fs.existsSync(dest)){
  fs.copyFileSync('atlas.jpg',dest+'/八种讲法.jpg');
  fs.copyFileSync('offline.html',dest+'/讲法实验室.html');
}
