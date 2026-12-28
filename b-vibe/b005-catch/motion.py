"""Pose in world coordinates. All contacts and sounds use the same frame clock."""
from math import sin,cos,exp,pi
import json
from pathlib import Path
from types import SimpleNamespace as Pose

FPS=30
FLOOR=845
bounds=json.loads(Path('synced.json').read_text('utf8'))['audio_plan']['boundaries_frames']
_,JUMP,GROW,SLIDE,RETURN,N=bounds
assert N==480
LAND=JUMP+15
LOST=LAND+9
LETGO=SLIDE-73
CATCH=LETGO+22
BOUNCE=CATCH+14
GRAB=SLIDE+50
REPLACE=RETURN-17
HOME=RETURN+37
TAPS=[HOME+15, HOME+27, HOME+38]

def sat(x): return max(0,min(1,x))
def ease(x):
    u=sat(x)
    return u*u*(3-2*u)
def e(f,a,b): return ease((f-a)/(b-a))
def mix(a,b,u): return a+(b-a)*u
def peak(f,a,b,c): return e(f,a,b)*(1-e(f,b,c))
def jump(f,a,b):
    u=sat((f-a)/(b-a))
    return 4*u*(1-u)
def damp(f,a,freq=0.36,fall=0.09):
    x=max(0,f-a)
    return sin(x*freq)*exp(-fall*x)
def track(f,*keys):
    for (a,*p),(b,*q) in zip(keys,keys[1:]):
        if f<b:return tuple(mix(i,j,e(f,a,b)) for i,j in zip(p,q))
    return keys[-1][1:]

def contacts():
    for obj,ix,frame,kind,gain,pan in [
        ('paw',0,6,'scratch',.32,-.36),('pup',0,20,'spring',.26,.06),
        ('pup',1,LAND,'thump',.40,.0),('stud',0,LOST,'metal',.44,.18),
        ('stud',1,LOST+18,'tink',.22,.35),('pup',2,GROW+1,'bloom',.32,0),
        ('kit',0,LETGO,'fall',.24,-.15),('kit',1,CATCH,'poof',.48,.02),
        ('kit',2,BOUNCE,'poof2',.31,.05),('ear',0,SLIDE+9,'rustle',.22,.42),
        ('paw',1,GRAB,'pat',.24,.4),('stud',2,REPLACE,'snap',.48,.1),
        ('pup',3,RETURN+3,'shrink',.25,0),('pup',4,HOME,'thump',.30,-.12),
        *(('tail',i,f,'pat',.23-.026*i,-.6) for i,f in enumerate(TAPS))]:
        yield dict(object=obj,ordinal=ix,frame=frame,kind=kind,gain=gain,pan=pan,
                   audible=True,source='motion.py')

def state(f):
    t=f/FPS
    flight=jump(f,20,LAND)
    spring=peak(f,11,19,23)
    fast_grow=1-(1-sat((f-GROW)/26))**2.2
    grow_pulse=(.045*peak(f,GROW+18,GROW+24,GROW+33)
                +.05*peak(f,GROW+38,GROW+45,GROW+55)
                +.04*peak(f,GROW+58,GROW+65,GROW+74))
    scale=(.94+.42*fast_grow+.56*e(f,GROW+12,LETGO+10)+grow_pulse+.08*e(f,CATCH+2,CATCH+20)
           -1.06*e(f,RETURN+2,HOME)+.035*damp(f,CATCH+20))
    squish=(.14*spring+.21*peak(f,LAND-1,LAND+3,LAND+9)
            +.14*peak(f,GROW,GROW+4,GROW+11)-.10*peak(f,GROW+9,GROW+17,GROW+30)
            +.08*peak(f,GROW+20,GROW+25,GROW+33)-.07*peak(f,GROW+39,GROW+45,GROW+55)
            +.07*peak(f,GROW+58,GROW+64,GROW+73)
            +.14*peak(f,CATCH-1,CATCH+2,CATCH+7)+.05*peak(f,BOUNCE-1,BOUNCE+2,BOUNCE+7)
            +.14*peak(f,HOME-1,HOME+2,HOME+9)-.11*peak(f,19,24,37))
    dx=278-30*e(f,20,LAND)-30*e(f,RETURN,HOME)
    dy=FLOOR-151*scale-178*flight
    tagy=dy+86*scale
    # Detached red diagonal springs visibly up-and-out, resting outside the rim on a cord.
    free=e(f,LOST,LOST+18)-e(f,GRAB+17,REPLACE)
    ring=damp(f,LOST+17,.33,.041)
    rx=13+29*free+18*jump(f,LOST,LOST+18)+7*ring+18*sin(pi*free)*(f>GRAB)
    ry=-18+40*free-26*jump(f,LOST,LOST+16)+5*ring
    if f>=REPLACE: rx,ry=13,-18
    turn=max(.12,abs(cos(pi*sat((f-18)/10))))
    tx=dx+scale*rx*turn
    ty=tagy+scale*ry
    # Cat is supported first by the ledge, then the dog's crown and collar.
    swing=sin(6*t)*11+13*peak(f,0,9,20)
    cx=211+swing
    cy=224+24*e(f,4,15)+4*sin(7*t)-13*e(f,LETGO-7,LETGO)
    angle=-7*sin(6*t)-10*peak(f,0,10,28)
    cs=.96
    if f>=LETGO:
        start=211+11*sin(6*LETGO/FPS)
        u=sat((f-LETGO)/(CATCH-LETGO))
        cx=mix(start,252,u)+14*jump(f,CATCH,BOUNCE)+23*e(f,CATCH,SLIDE)
        cy=mix(235,FLOOR-233*1.92-69,u*u)
        if f>=CATCH:
            cy=dy-82*scale-69+scale*(110*squish+1.7*sin(4*t))
            cy-=36*jump(f,CATCH+2,BOUNCE)+10*jump(f,BOUNCE+2,BOUNCE+9)
        angle=12*sin(7*t)*u-9*jump(f,CATCH,BOUNCE)
    if f>=SLIDE:
        cx,cy,angle=track(f,(SLIDE,275,310,-5),(SLIDE+12,405,353,29),
              (SLIDE+23,465,474,17),(SLIDE+37,426,590,-12),(GRAB,389,646,-19))
    if f>=GRAB:
        hug=e(f,HOME-5,HOME+12)
        cx=dx+mix(141,99,e(f,RETURN,HOME))-4*hug+2*sin(t*4)
        cy=mix(646,760,e(f,RETURN,HOME))+2*sin(t*4)*(1-hug)-6*peak(f,REPLACE-7,REPLACE,REPLACE+5)+8*peak(f,HOME,HOME+3,HOME+9)
        angle=-17-4*hug+3*sin(4*t)
    # Lens choices. Only the four snapped frames cut. Right 15% stays clear for mobile UI.
    if f<JUMP:
        cam=track(f,(0,210,279,1.86),(7,213,294,1.73),(23,249,550,1.00),(32,249,519,.96),(JUMP,250,509,.98))
    elif f<GROW:
        z=1.62+1.72*e(f,JUMP,JUMP+28)-.24*e(f,LOST+23,GROW)
        cam=(dx+24,tagy-26-26*(1-e(f,JUMP,JUMP+24))+10*damp(f,LAND)-14*e(f,LOST+23,GROW),z)
    elif f<SLIDE:
        cam=track(f,(GROW,258,540,1.00),(GROW+54,264,514,.94),
                  (CATCH-2,266,496,1.06),(CATCH+23,276,488,1.12),(SLIDE,292,494,1.14))
    elif f<RETURN:
        cam=track(f,(SLIDE,326,535,1.15),(SLIDE+18,356,565,1.24),(GRAB,356,668,1.38),
                (REPLACE-17,354,684,1.46),(RETURN,352,688,1.48))
    else:
        cam=track(f,(RETURN,316,575,1.08),(HOME,264,714,1.24),(N,256,710,1.32))
    return Pose(**locals())
