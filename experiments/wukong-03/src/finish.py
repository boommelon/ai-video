START2,RATE2=26,1.20
START4,RATE4=0,1.0
RATE3=1.46
import numpy as np,cv2,subprocess,math,json,sys,os
from PIL import Image,ImageDraw
from pathlib import Path
for parent in Path(__file__).resolve().parents:
 if (parent/'_lib/canvas_delivery.py').is_file():
  sys.path.insert(0,str(parent/'_lib'))
  break
from timeline_guard import TimelineGuard
from canvas_delivery import export_cut
from mix import ff
cv2.setNumThreads(3)
def impact(im,k):
 h,w=im.shape[:2];p=(int(.735*w),int(.347*h));rng=np.random.default_rng(573)
 if k==2:return cv2.convertScaleAbs(zoom(im,1.04),alpha=1.2,beta=-10)
 g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY);edges=cv2.dilate(cv2.Canny(g,50,115),np.ones((5,5),np.uint8))
 ink=(g<15)|(edges>0)
 a=np.zeros_like(im)
 if k==0:a[:]=255;a[ink]=(27,21,3)
 else:a[edges>0]=(244,255,255);a[(g>172)&(edges>0)]=(0,185,255)
 z=Image.fromarray(a);d=ImageDraw.Draw(z)
 for j in range(64 if k==0 else 32):
  t=rng.random()*6.283
  if 1.91<t<2.84:continue
  u=np.array([math.cos(t),math.sin(t)]);v=np.array([-u[1],u[0]])
  s=rng.uniform(26,310);l=rng.uniform(110,1020);b=rng.uniform(3,19)
  d.polygon([tuple(p+u*s),tuple(p+u*(s+l*.18)+v*b),tuple(p+u*(s+l))],fill=(22,15,2) if not k else (0,191,255))
 if k:
  for t in [.17,1.74]:
   u=np.array([math.cos(t),math.sin(t)]);v=np.array([-u[1],u[0]])
   d.polygon([tuple(p+u*1200),tuple(p+v*14),tuple(p-u*1200),tuple(p-v*14)],fill=(0,201,255))
   d.line([tuple(p-u*850),tuple(p+u*850)],fill='white',width=4)
 return np.array(z)
def zoom(a,s,x=0,y=0):
 h,w=a.shape[:2];m=cv2.getRotationMatrix2D((w/2,h/2),0,s);m[:,2]+=[x,y];return cv2.warpAffine(a,m,(w,h),borderMode=cv2.BORDER_REFLECT_101)
def grid(frames,cols,path):
 cv2.imwrite('proof/'+path+'.jpg',np.vstack([np.hstack(frames[i:i+cols]) for i in range(0,len(frames),cols)]),[1,94])
def get(n):
 c=cv2.VideoCapture(f'raw/raw_s{n}.mp4');assert c.get(5)==24
 a=[]
 while True:
  ok,b=c.read()
  if not ok:break
  a.append(b)
 c.release();return a
def steps(n,start,count,rate):
 raw=get(n)
 for j in range(count):
  k=start+round(j*rate)
  yield raw[k],n,k,False
def sequence():
 yield from steps(1,8,50,1.25)
 yield from steps(2,START2,44,RATE2)
 a=get(3)[0];a=cv2.resize(a,(1080,1920),interpolation=cv2.INTER_CUBIC)
 for k in range(3):yield impact(a,k),3,0,True
 yield from steps(3,1,66,RATE3)
 if "--study" in sys.argv:
  from hood_study import study
  yield from study()
 else:yield from steps(4,START4,49,RATE4)
 for j in range(4):yield np.zeros_like(a),5,0,True
def encode():
 guard=TimelineGuard(fps=24);sheet=[];near=[]
 p=subprocess.Popen([ff,'-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s','1080x1920','-r','24','-i','-','-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-preset','fast','-threads','5','video.mp4'],stdin=subprocess.PIPE)
 for i,(a,n,k,still) in enumerate(sequence()):
  guard.record(i/24,"hood_study" if n==4 and "--study" in sys.argv else 'raw_s'+str(n) if n!=5 else 'black',k/24,is_still=still,intentional_freeze=still)
  if a.shape[1]!=1080:a=cv2.resize(a,(1080,1920),interpolation=cv2.INTER_LANCZOS4)
  if 97<=i<=107:
   j=i-97;h=math.exp(-j*.31);a=zoom(a,1+.05*h,14*h*(-1)**j,12*h*math.cos(2*j))
  p.stdin.write(a.tobytes())
 p.stdin.close();assert p.wait()==0 and i==215
 guard.save_trace('proof/trace.json');json.dump(guard.assert_valid(),open('proof/timeline.json','w'),indent=1)
 export_cut('video.mp4','premix.wav',216,24,folder='review' if '--study' in sys.argv else 'out',replace=True)
 c=cv2.VideoCapture("review/master.mp4" if "--study" in sys.argv else "out/master.mp4")
 for i in range(216):
  ok,a=c.read();assert ok
  if i in [0,13,30,49,54,73,93,94,95,96,109,138,162,171,192,211]:sheet.append(cv2.resize(a,(243,432),interpolation=cv2.INTER_AREA))
  if 90<=i<=101:near.append(cv2.resize(a,(378,672),interpolation=cv2.INTER_AREA))
 grid(sheet,4,'final_sheet');grid(near,4,'impact_zoom')
if __name__=='__main__':encode()
