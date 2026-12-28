"""A-line compositor. All shot decisions use seconds on the original audio clock."""
import json,subprocess,os,math,sys,wave,tempfile
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont,ImageOps,ImageEnhance
import numpy as np
from camera_plan import accents,schedule,surgery
FF=os.getenv('FFMPEG',str(Path.home()/'bin/ffmpeg'))
W,H=1280,720
ink='#0e2030';mint='#65ffd1';red='#ff513c';paper='#f6f2e6'
@lru_cache(None)
def font(n,mono=False):
 return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf' if mono else '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',n,index=0 if mono else 2)
def text(im,x,y,s,n,c,anchor='lm',mono=False,limit=1160):
 f=font(n,mono)
 if f.getlength(s)>limit:f=font(max(12,int(n*limit/f.getlength(s))),mono)
 ImageDraw.Draw(im).text((x,y),s,font=f,fill=c,anchor=anchor)
def push(im,z,x=.5,y=.5):
 w,h=im.size
 a=(w-w/z)*x;b=(h-h/z)*y
 return im.transform(im.size,Image.Transform.EXTENT,(a,b,a+w/z,b+h/z),Image.Resampling.BILINEAR)
def locate(rows,t):
 return next((r for r in rows if r['t']<=t+1e-5 and t+1e-5<r['end']),None)
def plan(src,d,fps,tl,stamps,sheet=None,shots=None):
 if sheet:
  q=json.loads(Path(sheet).read_text())
  if abs(q['duration']-d)>.12:raise ValueError('wrong edit duration')
 else:
  events=accents(stamps,tl)
  q=surgery([dict(metric='v_scene_diversity')],d,[],events,None,fps)
  # A cue can supply focus coordinates, an actual clip, or code without a separate storyboard.
  cues=json.loads(Path(tl).read_text()).get('cues',[])
  for item in q['edits']:
   cue=next((c for c in cues if c['t0']<=item['t']<c['t1']),{})
   spec=cue.get('camera') or {}
   for k in ('focus','code','clip','action','left_clip','right_clip'):
    if k in spec:item[k]=spec[k]
   if item['source']=='turn' and 'action' not in spec:item['action']='impact'
 rows=q['edits']
 if shots:
  storyboard=json.loads(Path(shots).read_text())
  if len(storyboard)!=len(rows):raise ValueError('storyboard count')
  for r,(action,title,arg) in zip(rows,storyboard):r.update(action=action,title=title,arg=arg)
 last=0
 for r in rows:
  if r['t']<last-1e-4 or r['end']<=r['t'] or r['end']>d+.12:raise ValueError('invalid interval')
  last=r['end']
 return rows
@lru_cache(4)
def clip(path):
 raw=subprocess.check_output([FF,'-nostdin','-v','error','-i',path,'-t','4','-vf','fps=12,scale=960:540','-f','rawvideo','-pix_fmt','rgb24','-'])
 return np.frombuffer(raw,np.uint8).reshape(-1,540,960,3)
def scene(r,t,base,assets):
 if not r:return base
 u=max(0,t-r['t']);p=min(1,u/(r['end']-r['t']));ease=1-(1-p)**2
 mode=r['action'];title=r.get('title');arg=r.get('arg')
 if not title:
  width,height=base.size
  if mode=='vs' and r.get('left_clip') and r.get('right_clip'):
   out=Image.new('RGB',base.size,'white')
   for i,k in enumerate(('left_clip','right_clip')):
    frames=clip(str(assets/r[k]))
    frame=Image.fromarray(frames[min(len(frames)-1,int(u*12))])
    out.paste(ImageOps.fit(frame,(width//2-2,height)),(i*(width//2+2),0))
   return out
  if r.get('clip'):
   frames=clip(str(assets/r['clip']))
   return Image.fromarray(frames[min(len(frames)-1,int(u*12))]).resize(base.size)
  if mode=='zoom':
   x,y=r.get('focus',[.5,.5])
   detail=push(base,1+1.5*ease,x,y)
   if r.get('focus'):
    # Keep the entire detail frame and jump into a bright contrasting matte.
    inset=Image.new('RGB',base.size,'#ffefce')
    iw=round(width*(.73+.11*ease));ih=round(height*iw/width)
    inset.paste(detail.resize((iw,ih)),((width-iw)//2,(height-ih)//2))
    return inset
   # Keep the source context and caption when the author has not marked a focal point.
   result=Image.new('RGB',base.size,'#e9e5da')
   w=int(width*.57);h=int(height*.57)
   result.paste(base.resize((w,h)),(int(width*.02),int(height*.21)))
   result.paste(detail.crop((int(width*.31),int(height*.10),int(width*.69),int(height*.9))),(int(width*.605),int(height*.1)))
   return result
  if mode=='code' and r.get('code'):
   lines=r['code'];canvas=Image.new('RGB',base.size,'#14234b')
   for j,line in enumerate(lines):
    y=int(height*(.12+.76*(j+.5)/len(lines)))
    text(canvas,width*.06,y,line,int(min(height*.06,height*.66/len(lines))),mint if j==int(p*len(lines)) else 'white',mono=True,limit=width*.88)
   return canvas
  if mode=='impact':
   bg=Image.new('RGB',base.size,'#c42b32' if u<.12 else '#290f22')
   # Put the focal phrase on the opposite side of the moving source.
   w=round(width*(.53+.105*ease))
   x=round(width*(.43-.096*ease))
   bh=round(w*9/16)
   bg.paste(base.resize((w,bh)),(x,(height-bh)//2))
   word=r.get('word','')
   if r.get('source') in ('clock','boundary','breath'):word=''
   if word:text(bg,width*.055,height*.49,word,round(height*(.11+.035*ease)), 'white',limit=width*.265)
   d=ImageDraw.Draw(bg)
   d.rectangle((width*.055,height*.65,width*(.055+.24*ease),height*.67),fill=red)
   return bg
  if mode in ('vs','architecture','code'):
   bg=Image.new('RGB',base.size,{'vs':'#034541','architecture':'#e9e5da','code':'#102c58'}[mode])
   w=round(width*(.76+.18*ease))
   bg.paste(base.resize((w,round(w*9/16))),((width-w)//2,round((width-w)*9/32)))
   return bg
  return push(base,1.06-.06*ease)
 light=mode in ('meter','zoom') or (mode=='architecture' and arg in ('multi','review'))
 bg=paper if light else {'impact':'#351126','code':'#14234b','architecture':'#034541'}.get(mode,ink)
 fg=ink if light else 'white';accent='#007766' if light else mint
 im=Image.new('RGB',(W,H),bg);g=ImageDraw.Draw(im)
 if mode=='wide':
  return push(base,1+.105*p,.5,.40)
 if mode=='zoom':
  shot=Image.open(assets/'quota.png').convert('RGB')
  z=1+1.5*ease
  w=int(1000*z);h=int(606*z)
  x=140-int((w-1000)*.98);y=134-int((h-606)*.31)
  im.paste(shot.crop((0,148,1000,287)).resize((w,int(139*z))),(x,340-int(60*z)))
  g.rectangle((0,0,W,122),fill=ink)
  text(im,72,60,title,43,'white');text(im,1205,62,f'{arg}  /  {z:.1f}×',26,mint,'rm')
  return im
 if mode in ('vs','terminal'):
  frames=clip(str(assets/('EvidenceVS.mp4' if mode=='vs' else 'EvidenceFullBleed.mp4')))
  im=Image.fromarray(frames[min(len(frames)-1,int(u*12))]).resize((W,H))
  if mode=='terminal':im=push(im,1+.06*p)
  im=im.crop((0,0,1280,650)).resize((1280,595))
  panel=Image.new('RGB',(W,H),ink);panel.paste(im);im=panel
  return im
 if mode=='impact':
  if u<.14:g.rectangle((0,0,W,H),fill='#a12b32')
  for j in range(-3,14):
   x=int(j*133+170*p)
   g.polygon([(x,150),(x+48,150),(x-92,536),(x-140,536)],fill='#611b31')
  text(im,640,324,arg,int(228+48*ease),'white','mm',True)
  g.rectangle((90,508,90+1100*(1-p),525),fill=red)
 elif mode=='meter':
  value=700 if arg=='700+' else 50
  text(im,65,290,arg,200,ink,'lm',True)
  for j in range(18):
   h=int((85+210*j/18)*min(1,max(0,3*p-j/11)))
   x=655+30*j;g.rectangle((x,457-h,x+20,457),fill=accent if value==700 else red)
  text(im,78,493,'本地 GPU  /  6 GB' if value==700 else '用户反馈示例  /  非统一消耗率',29,accent)
 elif mode=='code':
  lines=['def dispatch(task):','    if task == "scan": return lite','    if task in ("voice", "tag"): return gpu','    if quota > 0: return primary','    return reserve']
  if arg=='single':lines=['for task in queue:','    route = flagship','    if quota == 0:','        queue.pause()','        break']
  active=min(4,int(5*p)) if arg!='gpu' else min(2,int(4*p))
  for i,line in enumerate(lines):
   y=191+i*75
   if i==active:g.rounded_rectangle((66,y-30,1210,y+35),9,fill='#12665e')
   text(im,91,y,str(i+1).zfill(2),25,mint,'lm',True)
   text(im,160+int(20*(1-p)),y,line,35,'white' if i<=active else '#96aed6','lm',True)
  g.rectangle((66,565,66+1140*p,571),fill=mint)
 elif mode=='architecture':
  single=arg=='single'
  focus={'scan':0,'review':2}.get(arg,int(p*3)%3)
  for j,(label,dest) in enumerate(zip(['网页巡检','配音打标','决策改稿'],['轻量哨兵','本地显卡','旗舰模型'])):
   y=214+j*142;ey=356 if single else y
   c=accent if j==focus else ('#628f91' if light else '#91b5ad')
   text(im,82,y,label,38,fg)
   g.line((293,y,883,ey),c,width=6)
   for k in range(3):
    s=(p*1.6+k/3+j*.17)%1;x=293+590*s;yy=y+(ey-y)*s
    g.rounded_rectangle((x-26,yy-18,x+26,yy+18),8,fill=c)
   if not single or j==1:
    g.rounded_rectangle((891,ey-49,1182,ey+49),18,fill=red if single else c)
    text(im,1036,ey,'单一模型' if single else dest,36,'white' if light else ink,'mm')
  im=push(im,1+.085*ease,.55,.51)
 else:raise ValueError(mode)
 text(im,72,78,title,54,fg)
 text(im,1200,79,'ROUTING  /  017',24,accent,'rm',True)
 return im
def caption(im,t,cues):
 cue=next((c for c in cues if c['t0']<=t<c['t1']),None)
 if not cue:return
 s=cue['text'];n=min(38,int(1110/max(1,font(38).getlength(s))*38))
 w=font(n).getlength(s)/2+24
 ImageDraw.Draw(im).rounded_rectangle((640-w,605,640+w,673),10,fill='#09121f')
 text(im,640,637,s,n,'white','mm')
def foley(rows,d,path):
 sr=48000;buf=np.zeros(int(sr*d))
 for r in rows:
  hit=r['action']=='impact' or r['foley']=='hit'
  hz=110 if hit else 1220 if r['foley']=='key' else 540
  a=round(sr*r['t']);t=np.arange(min(int(.24*sr),len(buf)-a))/sr
  y=np.sin(2*np.pi*hz*(t-1.65*t*t))*np.exp(-t*(20 if hit else 50))
  noise=np.random.default_rng(a).normal(size=len(t))*np.exp(-t*(24 if r['foley']=='swish' else 190))
  buf[a:a+len(t)]+=(.085 if hit else .038)*y+.016*noise
 with wave.open(str(path),'wb') as f:
  f.setparams((1,2,sr,0,'NONE',''));f.writeframes((buf*32767).astype('<i2').tobytes())
def render(src,out,tl,stamps=None,sheet=None,shots=None,preview=False):
 tl=Path(tl);meta=json.loads(tl.read_text());d=meta['durationSec'];fps=meta['fps']
 width,height=(W,H) if shots else (meta.get('width',W),meta.get('height',H))
 rows=plan(src,d,fps,tl,stamps,sheet,shots)
 assets=Path(out).parent
 Path(out).with_suffix('.edl.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False))
 def paint(base,t):
  r=locate(rows,t);im=scene(r,t,base,assets)
  if shots and r and r['action']!='wide':caption(im,t,meta['cues'])
  return im
 if preview:
  montage=Image.new('RGB',(1200,676))
  for i,t in enumerate([5.6,7.2,17.5,43]):
   im=paint(None,t)
   montage.paste(im.resize((600,338)),(600*(i%2),338*(i//2)))
  montage.save(assets/'gate.jpg',quality=92);return
 with tempfile.TemporaryDirectory(dir=assets) as tmp:
  f=Path(tmp)/'sync.wav';foley(rows,d,f)
  read=subprocess.Popen([FF,'-nostdin','-v','error','-threads','2','-i',str(src),'-vf',f'fps={fps},scale={width}:{height}','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE)
  write=subprocess.Popen([FF,'-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{width}x{height}','-r',str(fps),'-i','-','-i',str(src),'-i',str(f),'-filter_complex','[1:a][2:a]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.91:level=false:latency=1[a]','-map','0:v','-map','[a]','-c:v','libx264','-threads','2','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',str(Path(tmp)/'render.mp4')],stdin=subprocess.PIPE)
  n=0
  try:
   while True:
    raw=read.stdout.read(width*height*3)
    if not raw:break
    im=paint(Image.frombytes('RGB',(width,height),raw),n/fps)
    write.stdin.write(im.tobytes());n+=1
    if n%300==0:print(n,flush=True)
  finally:
   read.stdout.close();write.stdin.close();rc=read.wait(),write.wait()
  if any(rc) or abs(n/fps-d)>.12:raise RuntimeError((rc,n,d))
  Path(tmp,'render.mp4').replace(out)

if __name__=='__main__':
 import argparse
 a=argparse.ArgumentParser(description='Compose A-line shots or apply an audit_v3 surgery JSON to a new file')
 a.add_argument('source',type=Path);a.add_argument('output',type=Path)
 for k in ('timeline','stamps','sheet','shots'):a.add_argument('--'+k,type=Path,required=k=='timeline')
 args=a.parse_args()
 if args.output.resolve()==args.source.resolve() or args.output.exists():a.error('choose a new output path')
 args.output.parent.mkdir(exist_ok=True,parents=True)
 render(args.source,args.output,args.timeline,args.stamps,args.sheet,args.shots)
