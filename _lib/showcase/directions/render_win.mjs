// Preview a pair of independent Remotion compositions. Never render a full reel here.
import path from 'node:path';
import {createRequire} from 'node:module';
import {readFileSync, existsSync, copyFileSync, mkdirSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
const require=createRequire('E:/tools/b004_comic_render/package.json');
const {selectComposition,renderMedia}=require('@remotion/renderer');
const serveUrl=path.resolve('bundle');
const browserExecutable='C:/Program Files/Google/Chrome/Application/chrome.exe';
const ff='E:/python/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe';
const plan=JSON.parse(readFileSync('sample_plan.json','utf8'));
const opts={serveUrl,browserExecutable,chromiumOptions:{gl:'angle'}};
const parts=[];
for(const {shot_id,duration_s,duration_frames} of plan.shots){
  const frames=duration_frames ?? Math.round(duration_s*plan.fps);
  const inputProps={frames};
  const composition=await selectComposition({...opts,inputProps,id:'Explain-'+shot_id});
  if(composition.fps!==plan.fps || composition.durationInFrames!==frames || frames!==Math.round(duration_s*plan.fps))throw Error('timing mismatch');
  const outputLocation=path.resolve(shot_id+'.mp4');
  console.log(composition.id,composition.durationInFrames);
  await renderMedia({...opts,inputProps,composition,outputLocation,codec:'h264',concurrency:3,crf:16,imageFormat:'jpeg',jpegQuality:96,overwrite:true});
  parts.push('-i',outputLocation);
}
const ffmpeg=(...args)=>execFileSync(ff,['-hide_banner','-v','error','-y',...args],{stdio:'inherit'});
const master='kitchen_study_1080p.mp4', preview='kitchen_study_720p.mp4';
ffmpeg(...parts,'-i','groove.wav','-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0[v]','-map','[v]','-map','2:a','-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',master);
ffmpeg('-i',master,'-vf','scale=1280:720:flags=lanczos','-c:v','libx264','-crf','19','-maxrate','2800k','-bufsize','3200k','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',preview);
const desktop='E:/Desktop/AI视频/组件库演示';
if (process.argv.includes('--copy-to-desktop') && existsSync(desktop)) {
  const dir=path.join(desktop,'讲法实验','synced');
  mkdirSync(dir,{recursive:true});
  for(const f of [master,preview])copyFileSync(f,path.join(dir,f));
}
console.log('done');
