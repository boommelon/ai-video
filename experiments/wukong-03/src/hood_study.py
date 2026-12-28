"""Editorial timing study only. Two approved art plates and a hand-keyed cloth edge. Never a Clico source."""
import numpy as np,cv2
from PIL import Image,ImageDraw
def plate(name):return cv2.resize(cv2.imread('art/s4_'+name+'.png'),(1080,1920),interpolation=cv2.INTER_LANCZOS4)
def study():
 a,b=plate('start'),plate('hood')
 y,x=np.indices(a.shape[:2],dtype=np.float32)
 rng=np.random.default_rng(31)
 chips=rng.uniform(size=(21,5))
 for j in range(49):
  t=j/24
  u=np.clip((t-.29)/1.05,0,1)
  u=u*u*(3-2*u)
  edge=1200-1540*u-.20*(x-655)+np.sin(.014*x-10*t)*24+np.sin(.036*x+6*t)*11
  edge+=np.interp(x,[0,220,290,360,470,530,660,850,1000,1080],[5,15,-105,48,-12,-121,29,-22,67,-12])
  over=(y>edge)
  v=a.copy()
  v[over]=b[over]
  if u<.01:v=a.copy()
  if u>=.999:v=b.copy()
  if .01<u<.995:
   rim=(a[:,:,2]>150)&(a[:,:,1]>121)&(a[:,:,0]>78)&(b[:,:,1]<145)
   v[rim&(y<edge)&(y>edge-8)]=(13,13,12)
   v[rim&(y<edge-8)&(y>edge-12)]=(55,161,246)
  if j<8:
   X=1130-235*j;Y=590+37*j
   poly=np.array([[0,-440],[310,-335],[280,180],[80,340],[-220,86],[-120,-245]])+[X,Y]
   cv2.fillPoly(v,[poly],(17,21,16));cv2.fillPoly(v,[poly[[0,1,5]]],(53,67,60))
   v=cv2.blur(v,(31,3))
  if .18<t<1.55:
   for a1,a2,a3,a4,a5 in chips:
    X=int(a1*1750+560-t*(1200+440*a3));Y=int(a2*1300+80-180*t+90*t*t)
    cv2.fillConvexPoly(v,np.array([[X,Y],[X+int(90*a4),Y-15],[X+16,Y+int(10*a5)]]),(27,38,32))
  if 32<=j<=38:
   alpha=np.sin((j-32)*np.pi/6)
   cx,cy=595,889
   mask=np.exp(-((x-cx)**2/5200+(y-cy)**2/88))+np.exp(-((x-cx)**2/38+(y-cy)**2/2020))
   v=np.clip(v+mask[:,:,None]*alpha*168,0,255).astype('uint8')
  yield v,4,j,False
