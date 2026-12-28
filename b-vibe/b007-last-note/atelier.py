"""A brass-and-enamel musical instrument. All coordinates in portrait master pixels."""
from clockwork import *
import cv2 as cv,sys,subprocess
from math import cos,exp,sqrt
cv.setNumThreads(2)
W,H=1080,1920
X=518
Y=lambda j:390+110*j
aa=cv.LINE_AA
ink=(6,15,21)
bronze=(112,78,43)
gold=(225,178,97)
ivory=(255,231,166)
def line(img,x,y,u,v,col,w=1):
    cv.line(img,(int(x),int(y)),(int(u),int(v)),col,w,aa)
def ring(img,x,y,r,col,w=1):
    cv.circle(img,(int(x),int(y)),int(r),col,w,aa)
def box(img,x,y,w,h,r,c,t=1):
    for side in [0,1]:
        line(img,x+r,y+side*h,x+w-r,y+side*h,c,t)
        line(img,x+side*w,y+r,x+side*w,y+h-r,c,t)
    for i,(cx,cy) in enumerate([(x+w-r,y+h-r),(x+r,y+h-r),(x+r,y+r),(x+w-r,y+r)]):
        cv.ellipse(img,(cx,cy),(r,r),0,90*i,90*i+90,c,t,aa)
def star(img,x,y,r,c):
    pts=[]
    for i in range(8):
        a=i*pi/4
        s=r*(.225 if i%2 else 1)
        pts.append((round(x+s*cos(a)),round(y+s*sin(a))))
    cv.fillPoly(img,[np.int32(pts)],c,aa)
def radial(img,x,y,field):
    h,w=field.shape[:2]
    x,y=int(x)-w//2,int(y)-h//2
    a,b=max(0,-x),max(0,-y)
    patch=img[y+b:y+h,x+a:x+w]
    if patch.size:cv.add(patch,field[b:b+len(patch),a:a+patch.shape[1]],patch)
@lru_cache(maxsize=250)
def glow(r,c,level):
    y,x=np.ogrid[-r:r+1,-r:r+1]
    return np.uint8(np.minimum(255,np.exp(-5*(x*x+y*y)/(r*r))[:,:,None]*np.array(c)*level/20))
def light(img,x,y,r,c,a):
    if a>.03:radial(img,x,y,glow(r,c,round(a*20)))
def face():
    rng=np.random.default_rng(383)
    y,x=np.ogrid[:H,:W]
    d=((x-X)/540)**2+((y-931)/1040)**2
    a=.34+.66*np.exp(-1.35*d)
    pat=np.sin(.037*x+.8*np.sin(y*.002)+1.3*np.sin(x*.04))*.9
    v=a[...,None]*np.array([13,61,64])+np.array([1,6,10])
    v+=(rng.normal(0,2.4,(H,W))+pat)[...,None]
    im=np.uint8(np.clip(v,0,255))
    for r in range(164,1150,46):ring(im,X,940,r,(26,64,63),1)
    for x,y,w,h,r,c,t in [(47,118,942,1644,148,bronze,1),(60,132,916,1616,138,gold,3),(69,140,898,1600,130,bronze,1),(88,302,860,1276,68,bronze,2),(95,309,846,1262,62,gold,1)]:
        box(im,x,y,w,h,r,c,t)
    for center,top in [(222,1),(1658,-1)]:
        for r,c,t in [(66,bronze,1),(49,gold,2),(40,bronze,1)]:
            ring(im,X,center,r,c,t)
        for i in range(60):
            a=i*pi/30
            r=60 if i%5==0 else 55
            line(im,X+52*cos(a),center+52*sin(a),X+r*cos(a),center+r*sin(a),gold,2)
        for sign in [-1,1]:
            for i in range(3):
                yy=center+top*(i-1)*11
                line(im,X+sign*74,yy,X+sign*(327-45*abs(i-1)),yy,bronze if i!=1 else gold,1)
            star(im,X+sign*351,center,15,gold)
            for idx in range(4):
                star(im,X+sign*(107+idx*48),center+top*(29+6*sin(idx)),4+idx%2*3,bronze)
                star(im,X+sign*(131+idx*48),center-top*(29+6*sin(idx)),7-idx%2*3,gold)
        star(im,X,center,33,ivory)
        ring(im,X,center,7,ink,-1)
    for off in [-6,6]:
        line(im,X+off,290,X+off,1590,bronze,2)
    line(im,X,290,X,1590,ivory,2)
    for j in range(N):
        y=Y(j)
        for dx in [-1,1]:
            for i in range(1,18):
                x=X+dx*i*20
                h=10 if i%4==0 else 4
                line(im,x,y-h,x,y+h,(60,105,91),2)
            for i in [-1,1]:
                line(im,X+386*dx,y+i*20,X+399*dx,y,bronze,2)
                line(im,X+375*dx,y+i*20,X+388*dx,y,gold,2)
            ring(im,X+360*dx,y,6,ivory,-1)
        for off,c,t in [(2,(60,105,91),7),(0,ink,8),(-2,bronze,3),(-3,ivory,1)]:
            line(im,X-355,y+off,X+355,y+off,c,t)
        for r,c,w in [(36,ink,-1),(35,bronze,2),(30,gold,2),(25,(20,64,66),1)]:
            ring(im,X,y,r,c,w)
        star(im,X,y,18,ivory)
    # Taper the brass frame before the phone’s action rail.
    edge=np.clip((np.abs(np.arange(W)[None,:]-X)-364)/94,0,1)
    im=np.uint8(im*(1-.46*edge**2*(3-2*edge))[:,:,None])
    return im
@lru_cache(None)
def gem(red):
    r=39
    v,u=np.mgrid[-54:55,-54:55]/r
    d=np.hypot(u,v)
    z=np.sqrt(np.maximum(0,1-d*d))
    def f(x):return x[...,None]
    def spot(cx,cy,rx,ry):
        return np.exp(-(((u-cx)/rx)**2+((v-cy)/ry)**2))
    a=(.5+.5*(-.42*u-.78*v+.44*z))**2
    core=np.array([253,49,23] if red else [254,225,163])
    b=f(.19+.98*a)*core+f(spot(.18,.60,.56,.25))*([215,52,0] if red else [112,84,46])
    b+=f(spot(-.29,-.49,.26,.15)+spot(-.43,-.33,.11,.09)*.45)*255
    b+=f(spot(.61,.31,.07,.27))*[85,108,117]
    rim=(d>.83)&(d<1.02)
    phi=np.arctan2(v,u)
    brass=.53+.22*np.sin(3*phi)+.20*np.cos(7*phi)+.24*np.cos(57*d)
    b[rim]=f(brass)[rim]*[276,204,104]
    b+=f(np.exp(-((d-.96)*95)**2))*[118,104,67]
    b+=f(np.exp(-((d-.81)*62)**2))*[75,52,29]
    alpha=f(np.clip((1.02-d)*38,0,1))
    shadow=f(.70*spot(.08,.19,.86,.96))
    return np.float32((1-alpha)*(1-shadow)),np.float32(np.clip(b,0,255)*alpha)
def sprite(im,x,y,red):
    roi=im[y-54:y+55,x-54:x+55]
    a,b=gem(red)
    roi[:]=roi*a+b
def draw(bg,k,f):
    im=bg.copy()
    hits=score(k)
    final_hit=final(k)
    # First a column of collisions, then a rising sympathetic chord.
    for j in range(N):
        x,y=xx(k,j,f),Y(j)
        last=next((p for p in hits[j][::-1] if p<=f),-500)
        age=f-last
        reply=f-pluck(k,j)
        pulse=exp(-age/8)+ (exp(-reply/15) if reply>=0 else 0)
        red=j==N-1
        col=(255,47,16) if red else (255,170,56)
        if f< hits[j][-1]:
            for a in range(7,0,-1):
                s=xx(k,j,max(0,f-a))
                end=xx(k,j,max(0,f-a+1))
                if abs(s-x)<32:continue
                line(im,s,y,end,y,tuple(int(v*(8-a)/9) for v in col),max(1,17-2*a))
                for z in [-1,1]:
                    dot=4+int(19*sin(.35*f+a*5+j))
                    ring(im,s,y+z*dot,1+(a<4),gold,-1)
        else:
            light(im,X,y,107,col,.36)
        if f>=LOCK and f<final_hit and red:
            ring(im,X,y,42+4*sin(.4*f),(253,88,46),3)
            light(im,X,y,100,col,.5+.32*sin(f*.4))
        if pulse>.05:
            light(im,X,y,124,col,.75*pulse)
            for sign in [-1,1]:
                line(im,X,y,X+sign*int(310*pulse),y,ivory,2)
        sprite(im,x,y,red)
        if abs(x-X)<32 and age<8:light(im,x,y,60,(245,132,60),.47*pulse)
        if reply>=0 and reply<40:
            for z in [-1,1]:
                sx=X+z*min(350,reply*14)
                if reply<=25:
                    star(im,sx,y,13,ivory)
                    light(im,sx,y,56,col,.7)
                for a in range(5):
                    t=reply-a*2
                    if 0<t<26:
                        ring(im,X+z*t*14,y+int(15*sin(a+t*.22)),5-a,ivory,-1)
            light(im,x,y,90,col,.65*exp(-reply/15))
    # Recurrent coincidences (thirds and halfway); only the matching tracks resonate.
    for m in (2,3,4):
        j0=hits[0][m]
        age=f-j0
        if not 0<=age<33:continue
        at=[j for j in range(N) if j0 in hits[j]]
        for j in at:
            y=Y(j)
            col=(84,240,216)
            fade=(1-age/33)**2
            light(im,X,y,133,col,.37*fade)
            for side in [-1,1]:
                front=min(350,22*age+40)
                back=max(40,front-150,22*age-190)
                if back>front:continue
                line(im,X+side*back,y,X+side*front,y,(138,244,219),4)
                star(im,X+side*front,y,18*(1-age/33),ivory)
                light(im,X+side*front,y,81,col,fade*.69)
    for j in range(N-1):
        if f>=pluck(k,j+1):
            line(im,X,Y(j+1)-40,X,Y(j+1)-40-min(30,(f-pluck(k,j+1))*6),ivory,7)
    for y,at in [(1658,final_hit),(222,pluck(k,0)+6)]:
        if f>=at:
            light(im,X,y,190,(245,182,69),exp(-(f-at)/38))
            a=min(1,(f-at)/32)
            star(im,X,y,30+40*sin(pi*a),ivory)
    return im
def panel(bg,k,a,name):
    out=np.hstack([cv.resize(draw(bg,k,f),(270,480),interpolation=cv.INTER_AREA) for f in a])
    cv.imwrite(name+'.jpg',out[:,:,::-1],[1,94])
def film(bg,k):
    from mux import ff
    proc=subprocess.Popen([ff,'-v','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','1080x1920','-framerate','60','-i','-','-an','-c:v','libx264','-crf','16','-threads','4','-preset','veryfast','-pix_fmt','yuv420p',k+'_raw.mp4'],stdin=subprocess.PIPE)
    for f in range(LENGTH):
        proc.stdin.write(draw(bg,k,f))
        if f%120==0:print(k,f,flush=True)
    proc.stdin.close()
    assert proc.wait()==0
if __name__=='__main__':
    bg=face()
    for k in sys.argv[2:]:
        if sys.argv[1]=='proof':
            for n,row in enumerate([[1,22,36,78,133],[200,268,380,465,500],[515,531,543,551,577,617]]): panel(bg,k,row,k+str(n))
        elif sys.argv[1]=='mid':
            t=score(k)[0][3];panel(bg,k,[t-16,t,t+5,t+10,t+18,t+40],'mid')
        else:film(bg,k)
