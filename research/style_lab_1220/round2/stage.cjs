const fs=require('fs'),path=require('path'),crypto=require('crypto');
const folder='E:/tools/b004_comic_render';
const {selectComposition,renderMedia}=require(folder+'/node_modules/@remotion/renderer');
const p=require('./plan.json').wall;
const src=folder+'/dist_v4',dir=path.resolve('scratch_wall');
const js=fs.readFileSync(src+'/bundle.js','utf8');
if(crypto.createHash('sha256').update(js).digest('hex')!=='894e6298704dfdee5f1f3661ad45fdbe4e1cd441d7f815a10cd8fbcea8078469')throw Error('bundle mismatch');
const browserExecutable=['C:/Program Files/Google/Chrome/Application/chrome.exe','C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(x=>fs.existsSync(x));
async function run(){
fs.cpSync(src,dir,{recursive:true});
const {renderStill}=require(folder+'/node_modules/@remotion/renderer');
fs.cpSync(src,dir,{recursive:true});
const still=process.argv[2]==='proof';
for(const mode of process.argv.slice(3)){
 const lag=mode==='pause'?16:0;
 let s=js;
 function sub(a,b){if(s.split(a).length!==2)throw Error(a);s=s.replace(a,()=>b)}
 sub("left: 690,","visibility:\x22hidden\x22,left: 690,");
 sub("left: 634,","visibility:\x22hidden\x22,left: 634,");
 sub('backgroundColor: capBg,','visibility:"hidden",backgroundColor: capBg,');
 sub("px, score, phase, aliveMask, cracksStr] = sim.frames[safeF];","px, finalScore, phase, aliveMask, cracksStr] = sim.frames[safeF]; const score = t>=sim.iron_collapsed_t && t<sim.iron_collapsed_t+"+lag+"/60 ? sim.events.find(e=>e.type===\"brick_pop\"&&e.combo===15).score:finalScore;");
 sub('const collapsed = sim.iron_collapsed_t','const chipped='+['crack','pause'].includes(mode)+'; const delay='+lag+'/60; const collapsed = sim.iron_collapsed_t');
 sub('t >= sim.iron_collapsed_t;', 't >= sim.iron_collapsed_t+delay;');
 sub('t - sim.iron_collapsed_t : -1;', 't - sim.iron_collapsed_t-delay : -1;');
 sub('const isAlive = aliveMask[b.id] === "1";','if(b.iron&&!collapsed)return null; const isAlive = aliveMask[b.id] === "1";');
 const point='activePops.map(({ ev, dt: pdt }, idx) =>';
 sub(point,fs.readFileSync('marks.js','utf8')+point);
 if(mode!=='plain'){
 sub('stretchX: 1 + (clangAmt + popAmt) * 0.25,','stretchX: 1 + popAmt * 0.72,');
 sub('stretchY: 1 - (clangAmt + popAmt) * 0.18','stretchY: 1/(1+popAmt*0.72)');
 }
 fs.writeFileSync(dir+'/bundle.js',s);
 const opts={serveUrl:dir,browserExecutable,chromiumOptions:{gl:'angle'}};
 const composition=await selectComposition({...opts,id:'B004ClearStory'});
 if(still){
 for(const j of [24,151,231,270,287,294,301,317,342])await renderStill({...opts,composition,frame:p.first+j,scale:.35,output:path.resolve(mode+j+'.jpg'),imageFormat:'jpeg'});
 }else await renderMedia({...opts,composition,frameRange:[p.first,p.first+p.n-1],codec:'h264',crf:15,pixelFormat:'yuv420p',imageFormat:'jpeg',jpegQuality:95,concurrency:3,outputLocation:path.resolve(mode+'_raw.mp4')});
 console.log(mode);
}}
run().catch(e=>{console.error(e);process.exit(1)});
