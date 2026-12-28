import sys,base64,time,json,subprocess,os
from pathlib import Path
from playwright.sync_api import sync_playwright
import imageio_ffmpeg as ff
from PIL import Image,ImageDraw
import io
w=int(sys.argv[1]); h=w*16//9; mode=sys.argv[2]
test=[0,17,32,40,49,60,68,81,85,94,102,106,108,110,117,124,130,134,149,161,176,190]
frames=list(map(int,sys.argv[3:])) or (test if mode=='test' else list(range(192)))
sheet=Image.new('RGB',(5*218,((len(frames)+4)//5)*404),'#11151f')
F=ff.get_ffmpeg_exe()
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',headless=True,args=['--enable-webgl','--ignore-gpu-blocklist','--enable-gpu','--use-angle=d3d11','--enable-unsafe-swiftshader'])
 page=b.new_page(viewport=dict(width=w,height=h))
 page.on('pageerror',lambda s:print(s,flush=True))
 page.on('console',lambda s:print(s.text[:300],flush=True) if s.type!='warning' or 'GL_' in s.text else None)
 for f in ['three.min.js','fighter.js','buddha.js','world.js','shot.js']:
  if Path(f).exists():page.add_script_tag(path=f)
 page.evaluate('init('+str(w)+','+str(h)+')')
 if mode!='test':
  enc=subprocess.Popen([F,'-loglevel','error','-y','-f','image2pipe','-framerate','24','-i','-','-an','-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-crf','15','-movflags','+faststart',mode+'.mp4'],stdin=subprocess.PIPE)
 data=[]; start=time.time()
 for i,f in enumerate(frames):
  d=page.evaluate('draw('+str(f)+')')
  img=base64.b64decode(d.pop('frame').split(',')[1]);data.append(d)
  if mode!='test':enc.stdin.write(img)
  if i%16==0: print(i,round(time.time()-start,2),d,flush=True)
  if mode=='test' or f in test:
   im=Image.open(io.BytesIO(img));im.save(mode+str(f)+'.jpg',quality=94)
   j=i if mode=='test' else test.index(f)
   x=j%5*218;y=j//5*404;sheet.paste(im.resize((216,384)),(x,y));ImageDraw.Draw(sheet).text((x,y+384),str(f))
 if mode!='test':enc.stdin.close();assert enc.wait()==0
 sheet.crop((0,0,1090,404*((len(frames if mode=='test' else test)+4)//5))).save(mode+'.jpg',quality=90)
 Path(mode+'.json').write_text(json.dumps(data,indent=1))
 b.close()
