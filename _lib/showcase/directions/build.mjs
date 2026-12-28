import {build} from 'esbuild';
import {existsSync,readFileSync as read,writeFileSync as write,mkdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {dirname} from 'node:path';
process.chdir(dirname(fileURLToPath(import.meta.url)));
const script=(await build({absWorkingDir:process.cwd(),entryPoints:['Lab.tsx'],write:false,minify:true,bundle:true,define:{'process.env.NODE_ENV':'"production"'}})).outputFiles[0].text;
const out='../out/directions';
mkdirSync(out,{recursive:true});
const samples={};
if(!process.argv.includes('--external')) {
  for (const k of ['post','reaction','lock','edit']) {
    const small=out+'/'+k+'.web.jpg';
    samples[k]=existsSync(small) ? 'data:image/jpeg;base64,'+read(small).toString('base64')
                                : 'data:image/png;base64,'+read('../public/directions/'+k+'.png').toString('base64');
  }
}
const html=`<!doctype html><html lang="zh-Hans"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>哪里堵住了？ · 八种讲法</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#faf8f2;color:#24231e;font:16px/1.5 system-ui,"Microsoft YaHei",sans-serif}
main{width:min(95%,1060px);margin:12px auto 64px}header,nav,section{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header{align-items:baseline;justify-content:space-between}h1,h2,p{margin:6px 0}h1{font-size:clamp(21px,3vw,33px)}h2{font-size:19px}header span,small,summary{color:#705c4b}nav{margin:8px 0 14px;gap:6px}
button{font:inherit;font-size:15px;cursor:pointer;color:#3b3632;background:transparent;border:1px solid #b4afa6;padding:6px 14px;border-radius:5px}
button[aria-pressed=true],#play{background:#154d43;color:white;border-color:#154d43}
nav button{flex:auto}#canvas{width:100%;aspect-ratio:16/9;overflow:hidden;position:relative}
input{flex:1;min-width:60px;accent-color:#154d43;cursor:pointer}
section{margin:12px 0}section span{font-variant-numeric:tabular-nums}#blind,b{margin-left:auto}summary{cursor:pointer}p{max-width:47em}article{border-top:1px solid #c6beb0;margin-top:15px;padding-top:9px}
@media(max-width:620px){main{margin-top:6px}nav{display:grid;grid-template-columns:repeat(4,1fr)}button{font-size:14px;min-height:37px;padding:4px 6px}body{font-size:14px}section{gap:7px}b{margin-left:0}}
</style><body><div id="root"></div><script>const samples=${JSON.stringify(samples)};\n${script.replaceAll('</script','<\\/script')}</script></body></html>`;
write(out+'/'+(Object.keys(samples).length?'讲法实验室.html':'lab.html'),html);
