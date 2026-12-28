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
for(const mode of process.argv.slice(2)){
 const line='const popAmt = recentPop ? Math.exp(-(t - recentPop.t) * 12) : 0;';
 const extra = mode==="meter" || mode==="rule";
 if(extra)p.tracks[mode]=p.tracks.base;
 if(js.split(line).length!==2 || !p.tracks[mode])throw Error('bad variant');
 let s=js.replace(line,'const popAmt = '+JSON.stringify(p.tracks[mode])+'[frameIdx-'+p.first+'] ?? 0;');
 if(extra){
    if(mode==="rule"){
      const point="const roomBg = phase === 1";
      if(s.split(point).length!==2)throw Error('caption point');
      s=s.replace(point,()=>`
        if(phase===3){
          const remaining=sim.bricks_init.filter(b=>!b.iron && aliveMask[b.id]==="1").length;
          if(!collapsed && remaining<=10){
            caption="彩砖清零，黑墙就倒";
            capBg=C.COBALT; capFg=C.PAPER;
          }else if(collapsed){
            caption="彩砖清零，黑墙倒了！";
            capBg=C.YELLOW; capFg=C.INK;
          }
        }
      `+point);
    }
    const at='sim.bricks_init.map((b) => {';
    if(s.split(at).length!==2)throw Error("invalid insertion");
    s=s.replace(at,()=>fs.readFileSync("meter.js","utf8")+at);
 }
 fs.writeFileSync(dir+'/bundle.js',s);
 const opts={serveUrl:dir,browserExecutable,chromiumOptions:{gl:'angle'}};
 const composition=await selectComposition({...opts,id:'B004ClearStory'});
 if(composition.fps!==60)throw Error('fps');
 let prev=-1;
 await renderMedia({...opts,composition,frameRange:[p.first,p.first+p.n-1],codec:'h264',crf:15,pixelFormat:'yuv420p',imageFormat:'jpeg',jpegQuality:95,concurrency:3,outputLocation:path.resolve('wall_'+mode+'_raw.mp4'),onProgress:({progress})=>{let pct=Math.floor(progress*10);if(pct>prev){console.log(mode,pct*10);prev=pct}}});
}}
run().catch(e=>{console.error(e);process.exit(1)});
