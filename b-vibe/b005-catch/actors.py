"""Puppy and kitten rigs, drawn in world units. The plate carries real strokes."""
from functools import lru_cache
from contextlib import contextmanager
import skia as sk
from motion import *

INK='382635'; DARK='282138'; W='fff8df'; SUN='ffbe37'; GOLD='f28c23'
CAT='34334c'; GREY='545676'; WHITE='fff9ea'; R='ee3940'
@lru_cache(512)
def rgb(s):
    return int(s if len(s)==8 else 'ff'+s,16)

def paint(col,w=0):
    p=sk.Paint(AntiAlias=True)
    if isinstance(col,str): p.setColor(rgb(col))
    else:p.setShader(col)
    if w:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(w)
        p.setStrokeCap(sk.Paint.kRound_Cap)
        p.setStrokeJoin(sk.Paint.kRound_Join)
    return p

def grad(top,bot,a,b,x=0):
    return sk.GradientShader.MakeLinear([(0,top),(x,bot)],[rgb(a),rgb(b)])

def unpack(args):
    p=sk.Path()
    p.moveTo(*args[0])
    for a in args[1:]:
        if a is None: p.close()
        else:{2:p.lineTo,4:p.quadTo,6:p.cubicTo}[len(a)](*a)
    return p

def path(c,col,*args,edge=None,w=3):
    p=unpack(args)
    if col:c.drawPath(p,paint(col))
    if edge:c.drawPath(p,paint(edge,w))
def line(c,col,w,*args):
    c.drawPath(unpack(args),paint(col,w))
def oval(c,x,y,a,b,col,edge=None,w=3):
    rect=sk.Rect.MakeXYWH(x-a,y-b,a*2,b*2)
    if col:c.drawOval(rect,paint(col))
    if edge:c.drawOval(rect,paint(edge,w))
def dot(c,x,y,r,color): c.drawCircle(x,y,r,paint(color))
@contextmanager
def local(c,x,y,s=1,rot=0,sy=None):
    c.save()
    c.translate(x,y)
    if rot:c.rotate(rot)
    c.scale(s,s if sy is None else sy)
    try: yield
    finally:c.restore()

def star(c,x,y,r,col):
    with local(c,x,y,r):
        path(c,col,(0,-1.3),(.1,-.32,.17,-.14,.92,0),(.2,.12,.12,.21,0,1.3),
             (-.17,.21,-.17,.12,-.92,0),(-.15,-.14,-.12,-.22,0,-1.3))

def heart(c,x,y,r,col,rot):
    with local(c,x,y,r,rot):
        path(c,col,(0,-.39),(-.55,-1.26,-1.64,-.3,0,.91),(1.64,-.3,.55,-1.26,0,-.39))

def eye(c,x,y,dx,dy,blink=0,happy=False,cat=False):
    if happy:
        line(c,INK,4,(x-10,y+3),(x-4,y-9,x+5,y-7,x+10,y+1))
        return
    if blink>.55:
        line(c,DARK if cat else INK,3.6,(x-10,y+2),(x,y+6,x+10,y+2))
        return
    with local(c,x,y,1,0,max(.25,1-blink)):
        if cat:
            oval(c,0,0,15,17,'ffdd87',DARK,2.5)
        else: oval(c,0,0,13,16,WHITE,INK,2)
        dx,dy=dx*4,dy*4
        oval(c,dx,dy,10.5 if cat else 9.1,13 if cat else 12,DARK)
        oval(c,dx+.5,dy+6,6,4,'70403e' if not cat else '5e6887')
        dot(c,dx-3,dy-6,4.1,WHITE)
        dot(c,dx+4,dy+4,1.55,WHITE)

def foot(c,x,y,s=1,rot=0,col=W):
    with local(c,x,y,s,rot):
        oval(c,0,0,16,11,col,INK,2.7)
        line(c,INK,1.6,(-6,9),(-7,5,-5,3))
        line(c,INK,1.6,(3,10),(2,5,4,4))

def tail(c,p):
    f=p.f
    a=sin(p.t*10)*.5+.5
    if f>HOME:
        a=sum(peak(f,q-7,q,q+6) for q in TAPS)
    # Root follows the pelvis. On the final three beats the tip reaches the ground.
    y=53+83*a
    curve=((-39,114),(-98,154,-111,y+12,-137,y))
    for col,w in [(INK,33),(GOLD,27),('ffc24e',21)]:
        line(c,col,w,*curve)
    line(c,W,25,(-123,y+8),(-129,y+2,-137,y))

def puppy(c,p):
    f,t=p.f,p.t
    hop=p.flight
    landing=peak(f,CATCH-1,CATCH+2,CATCH+10)
    hug=e(f,HOME-6,HOME+10)
    excited=peak(f,GROW,GROW+37,CATCH)
    with local(c,p.dx,p.dy,p.scale):
        tail(c,p)
        oval(c,0,99,65,52,grad(59,151,SUN,GOLD),INK,4)
        oval(c,0,107,43,40,W)
        for i in (-1,1):
            x=i*(51+8*hop)
            with local(c,x,121+4*hop,1,-i*hop*24):
                oval(c,0,0,21,29,SUN,INK,3.5)
                foot(c,0,16,1.27)
        # Arms reach during the failed jump, puff joyfully during growth, and hug back in S5.
        puff=peak(f,GROW+2,GROW+34,CATCH)
        for i in (-1,1):
            arm=e(f,16,28)-e(f,43,LAND)
            hug_arm=hug if i==1 else 0
            xx=i*(71+7*arm+14*puff)+24*hug_arm
            yy=95-202*arm-28*puff-14*hug_arm
            curve=((i*39,87),(i*(103+9*arm+12*puff)+14*hug_arm,81-62*arm-22*puff-6*hug_arm,xx,yy))
            line(c,INK,31,*curve)
            line(c,SUN,24,*curve)
            foot(c,xx,yy,1.15,i*(27+151*arm+26*puff)-24*hug_arm)
        line(c,INK,24,(-55,56),(0,86,55,56))
        line(c,'167594',17,(-55,56),(0,86,55,56))
        line(c,'51c3c1',4,(-52,54),(0,81,52,54))
        face_y=85*p.squish+1.7*sin(4*t)-6*excited
        s4_tilt=4*e(f,SLIDE+10,GRAB)-7*e(f,GRAB+12,REPLACE-6)+5*peak(f,REPLACE-2,REPLACE+5,RETURN)
        tilt=(2*sin(t*3)+5*peak(f,6,20,45)+11*hug+6*peak(f,LOST+14,LOST+34,GROW+7)
              -5*peak(f,GROW+6,GROW+35,LETGO)+s4_tilt)
        with local(c,0,face_y,1+p.squish*.46,tilt,1-p.squish*.4):
            for i in (-1,1):
                earflap=(hop*34-17*damp(f,LAND)+18*excited+14*damp(f,CATCH)
                         +15*damp(f,REPLACE,.42,.11)+8*hug)
                with local(c,i*55,-46,i,-i*(earflap+3*sin(5*t)),1):
                    path(c,grad(-15,94,'c45c22','8f3925'),(-15,-5),(10,-21,39,-2,48,33),
                         (58,70,45,102,20,93),(8,92,1,81,-6,68),(-15,-5),None,edge=INK,w=4)
                    path(c,'ec7524',(0,-4),(37,-6,53,50,42,68),(37,27,26,15,0,-4))
            path(c,grad(-77,63,'ffd548','ffa42c',29),(0,-82),(60,-82,70,-49,76,-6),
                 (80,9,89,19,91,25),(87,26,83,24),(89,37,85,43),(80,40),(62,74,-48,79,-78,42),
                 (-85,46),(-87,38,-83,29),(-90,32),(-90,20,-77,1,-76,-11),
                 (-71,-55,-55,-79,-13,-81),(-23,-90,-22,-94),(-6,-90,3,-85),
                 (0,-95,11,-101),(22,-91,23,-76),None,edge=INK,w=4)
            # Forelock, rim light and a cream blaze running down to the nose.
            line(c,'fff092',3.8,(-66,-35),(-60,-62,-33,-74,-18,-74))
            path(c,'ffe781',(-45,-56),(-25,-70,-15,-45,-40,-48),(-48,-49,-50,-51,-45,-56))
            path(c,W,(-18,-65),(4,-77,22,-65,14,-37),(8,-18,6,-6,27,8),
                 (83,14,84,53,24,62),(-50,76,-93,32,-49,11),(-20,2,-6,2,-13,-32),(-16,-45,-26,-56,-18,-65))
            blink=max(peak(f,q-2,q,q+3) for q in [33,LAND+2,GROW+28,BOUNCE+15,SLIDE+34,HOME-12])
            look=e(f,SLIDE+3,SLIDE+42)
            peek=peak(f,LOST+4,LOST+23,GROW+4)
            # In S4, track the kitten down the ear -> red stud -> restored 「犬」 slot.
            gaze_x=-.4+1.1*look+1.05*peek
            gaze_y=-1+1.4*look+1.96*peek
            if f>=SLIDE:
                track_k=e(f,SLIDE,SLIDE+14)
                kx=max(-1.2,min(1.4,(p.cx-p.dx)/(110*p.scale)))
                ky=max(-1.2,min(1.3,(p.cy-p.dy)/(125*p.scale)))
                watch_stud=e(f,GRAB+10,REPLACE-6)-e(f,REPLACE+4,RETURN)
                sx=max(-1.2,min(1.4,(p.tx-p.dx)/(95*p.scale)))
                sy=max(-1.2,min(1.3,(p.ty-p.dy)/(115*p.scale)))
                gaze_x=mix(gaze_x,mix(kx,sx,watch_stud),track_k)
                gaze_y=mix(gaze_y,mix(ky,sy,watch_stud),track_k)
            for i in (-1,1):
                xx=i*36
                eye(c,xx,-10,gaze_x,gaze_y,blink,landing>.44 or hug>.42)
                with local(c,xx,-38,i,0,1):
                    line(c,'97401e',4,(-9,-4+7*hug),(2,-3,9,3-6*hug))
                oval(c,52*i,14,12,6,'ff9170')
                for j in range(3):
                    line(c,'df6042',1.2,(i*52-6+j*5,16),(i*52-4+j*5,12))
            with local(c,0,12-4*(1-look)):
                path(c,INK,(-13,-1),(-15,-11,13,-11,13,-1),(13,7,2,11,0,11),(-4,11,-12,5,-13,-1))
                oval(c,-4,-4,4,1.8,'916357')
                if f<GROW+32:
                    oval(c,0,22,7+4*hop,9+4*hop,INK)
                    oval(c,0,26,5,4,'f46a65')
                else:
                    path(c,INK,(-16,18),(0,24,16,18),(9,42,-8,42,-16,18))
                    path(c,'fd756a',(-9,28),(0,24,9,28),(4,36,-5,36,-9,28))
                    line(c,INK,2.8,(-19,16),(-11,23,-3,19,0,14),(4,20,11,23,19,16))
        # Brass bezel rests over the collar. Recessed socket appears once the red stud detaches.
        with local(c,0,86,p.turn,0,1):
            oval(c,0,4,37,36,'9b4729',INK,3)
            dot(c,0,0,36,grad(-36,36,'fff59a','ee9420',7))
            oval(c,0,0,31.6,31.6,grad(-32,32,'fffaeb','fff0bf'), 'a65b2a',1.5)
            if p.free>.02:
                with local(c,13,-18,1.18):
                    path(c,'e6cfa0',(-5,-4),(-6,-9,7,-4,6,2),(5,5,3,6,0,3),(-5,-4),edge='c49a6c',w=1.1)
            line(c,WHITE,1.6,(-28,-18),(-20,-30,-7,-33))
            line(c,'dd9651',.85,(-25,16),(-17,29,0,29))

def glyph(c):
    # The three strokes stay identical even while the stud moves.
    path(c,DARK,(-23,-9),(-16,-8,8,-10,20,-11),(23,-10,25,-5,22,-4),
         (5,-4,-13,-2,-22,-2),(-24,-3,-25,-9,-23,-9))
    path(c,DARK,(-4,-22),(1,-24,6,-21,5,-19),(3,4,-1,16,-20,22),
         (-23,21,-23,19,-21,18),(-6,7,-3,-5,-4,-22))
    path(c,DARK,(3,-5),(8,9,18,14,24,17),(21,18,19,24,15,22),
         (7,17,1,6,0,-4),None)

def stud(c):
    with local(c,0,0,1.18):
        path(c,'9a1f24',(-5,-3),(-6,-8,7,-3,6,3),(5,7,3,7,0,4),(-5,-3),edge=INK,w=.9)
        path(c,'ff3b42',(-5,-4),(-6,-9,7,-4,6,2),(5,5,3,6,0,3),(-5,-4))
        oval(c,-1.3,-3.3,2.0,1.1,'ffe3b8')

def string(c,p):
    if p.free>.001:
        # Retractable leash exits the outer rim on the right.
        q=((33,-5),(max(p.rx+5,38),p.ry-6,p.rx,p.ry))
        line(c,INK,1.6,*q)
        line(c,'f6ac43',.7,*q)
        dot(c,33,-5,1.6,INK)


def arm(c,root,elbow,end,rot=0):
    for col,wid in [(DARK,22),(CAT,16)]:
        line(c,col,wid,root,(*elbow,*end))
    foot(c,*end,.91,rot,WHITE)

def kitten(c,p):
    f,t=p.f,p.t
    x,y=p.cx,p.cy
    grip=e(f,SLIDE+21,GRAB)
    cuddle=e(f,HOME-5,HOME+11)
    slip=e(f,4,12)
    falling=e(f,LETGO-3,LETGO+6)
    relax=e(f,CATCH,CATCH+7)
    # Back limb visually hooks the collar before reaching for the loose stroke, then hugs shoulder in S5.
    if f>SLIDE+19:
        a=e(f,SLIDE+19,GRAB)
        if f<RETURN:
            tip=(mix(x-67,p.dx+41*p.scale,a),mix(y+61,p.dy+59*p.scale,a))
            arm(c,(x+5,y+31),(x-20,y+34),tip,-19)
        else:
            u=e(f,RETURN,HOME)
            tip=(mix(p.dx+41*p.scale,p.dx+54*p.scale,u),mix(p.dy+59*p.scale,p.dy+68*p.scale,u))
            arm(c,(x+5,y+34),(x-18,y+44),tip,-14)
    if f<LETGO+5:
        for i in [-1,1]:
            drop=slip if i==-1 else 0
            reach=(mix(mix(211+47*i,x-53,drop),x+i*65,falling),
                   mix(mix(134,y+35,drop),y-39,falling))
            arm(c,(x+26*i,y+36),(x+74*i,y-38+102*drop),reach,10*i+drop*24)
    elif f<=SLIDE+19:
        for i in (-1,1):
            arm(c,(x+22*i,y+32),(x+i*43,y+27),(x+i*67,y-39+relax*100),20*i)
    # Swinging striped tail, scissoring hind legs, white bib.
    with local(c,x,y,p.cs,p.angle):
        wag=sin(t*8)
        curl=e(f,LETGO-18,LETGO+4)-e(f,SLIDE+9,SLIDE+27)
        hx=92+17*wag
        curve=((24,70),(76,117,hx+15,49-29*wag,hx-3,40-24*wag))
        line(c,DARK,21,*curve)
        line(c,GREY,15,*curve)
        dot(c,hx-2,42-24*wag,8,W)
        for i in (-1,1):
            u=sin(t*13)*i
            tip=(i*(18+10*curl+8*u*(1-grip))-25*cuddle,108-11*u*(1-grip)-43*curl-19*grip+3*cuddle)
            arm(c,(16*i,52),(29*i+u*7*(1-grip)-21*cuddle,87-29*curl),tip,-20*i)
        oval(c,0,50,34,36-6*curl,CAT,DARK,3)
        oval(c,-4,56,20,22,W)
        with local(c,0,0,1+.1*peak(f,CATCH-1,CATCH+3,CATCH+8),0,1-.2*peak(f,CATCH-1,CATCH+3,CATCH+8)):
            # Tall ears fold as the kitten pitches onto the crown.
            for i in (-1,1):
                with local(c,i*36,-26,i,(8+25*peak(f,CATCH-2,CATCH+4,CATCH+10))*i,1):
                    path(c,CAT,(-27,0),(-11,-21,14,-41,21,-38),(28,-37,29,-5,18,20),None,edge=DARK,w=3.3)
                    path(c,'ee9c91',(-14,-6),(0,-15,13,-31,17,-28),(21,-27,21,-11,16,8),None)
            path(c,grad(-43,46,'494b6c','28273f'),(-54,-19),(-55,-43,-22,-47,-5,-46),
                 (-10,-52,-12,-53),(-4,-54,4,-48),(9,-54,14,-55),(12,-50,14,-46),
                 (48,-45,55,-34,57,-8),(57,1,64,7,67,9),(64,13,59,13),
                 (64,17,64,20),(61,21,56,21),(48,49,-26,53,-52,26),
                 (-58,24,-63,25),(-62,19,-58,17),(-63,17,-67,15),(-57,9,-54,-19))
            for i in (-1,1):
                for j in range(2):
                    line(c,DARK,1.6,(49*i,16+j*5),(66*i,14+j*9,78*i,10+j*16))
                line(c,'6d7192',3.5,(i*44,-28),(i*35,-35,i*20,-37))
            for j in (-1,0,1):
                with local(c,j*11,-43,1,10*j):
                    oval(c,0,6,3.4,8 if j else 12,'303047')
            path(c,WHITE,(0,-23),(8,-20,4,10,35,17),(45,19,51,20,55,21),
                 (43,48,-29,53,-53,23),(-4,21,-12,-20,0,-23))
            scared=f<LETGO-20
            relieved=LETGO-20<=f<CATCH
            shuts=max(peak(f,q-2,q,q+2) for q in (14,91,154,CATCH+2,BOUNCE+1,SLIDE+23,REPLACE,HOME-10))
            for i in (-1,1):
                eye(c,i*25,-2,.25-i*.25-.86*grip,.84-.62*relax+.44*grip,
                    shuts, cuddle>.35 or CATCH+6<f<SLIDE-5,True)
                with local(c,25*i,-26,i,0,1):
                    line(c,W,2.5,(-7,-5 if scared else 1),(0,-3,7,0 if scared else -4))
                oval(c,i*42,15,8,4,'e98a89')
            path(c,'d66d73',(-6,12),(0,9,6,12),(0,22,-6,12))
            if scared:
                oval(c,0,28,7,9,DARK)
                oval(c,0,31,5,4,'f28b81')
            elif relieved:
                oval(c,0,27,5.5,6.5,DARK)
                oval(c,0,29,3.8,3,'f5928a')
            else:
                line(c,DARK,2.8,(-11,20),(-8,27,-2,24,0,20),(3,25,8,26,12,21))
            if f<LETGO-22:
                v=(t*1.83)%1
                with local(c,71+v*8,-30+v*34,1.1*sin(v*pi)):
                    path(c,'5fcbe0',(0,-10),(-19,17,15,13,0,-10),edge=WHITE,w=1.8)
    if f>SLIDE+19:
        reach=e(f,GRAB-3,GRAB+14)-e(f,REPLACE,REPLACE+9)
        end=(mix(x-33,p.tx+29,reach),mix(y+72,p.ty+4,reach))
        drift=e(f,SLIDE+19,SLIDE+36)
        end=(mix(x+67,end[0],drift),mix(y+61,end[1],drift))
        elbow=(x+43-53*drift,y+27+72*drift)
        root=(x+14,y+44)
        rot=-12+reach*44
        if f>=RETURN:
            u=e(f,RETURN,RETURN+34)
            root=(x+14+4*u,y+44+12*u)
            end=(mix(x-33,p.dx+66*p.scale,u),mix(y+72,p.dy+104*p.scale,u))
            elbow=(mix(x-10,x-4,u),mix(y+99,y+70,u))
            rot=-12-8*u
        arm(c,root,elbow,end,rot)
    if f<14:
        # Flying chips indicate loss of grip, before the camera pulls back.
        for j in range(5):
            u=sat((f-j-3)/10)
            dot(c,163+u*(j-3)*21,142+u*u*96,3*sin(pi*u),'b35933')

def accents(c,p):
    f=p.f
    for q,x,y,r in [(4,272,181,46),(LAND,p.dx,849,122),(LOST,p.dx+6,p.tagy-33,47),
                    (CATCH,p.dx,365,111),(REPLACE,p.tx,p.ty-25,87),(HOME,224,848,118)]:
        u=sat((f-q)/13)
        if not 0<u<1:continue
        for i in range(7):
            a=-pi*(i+.3)/7
            rr=r*(.45+.9*u)
            vy=.14 if q==HOME else (.23 if q==LAND else .68)
            star(c,x+cos(a)*rr,y+sin(a)*rr*vy,7*sin(pi*u),'fffdee' if i%2 else 'ffbd31')
    if LOST+19<f<GROW:
        # Cast light from the changed rim onto the dog's chest.
        u=sat((f-LOST-19)/40)
        for j in range(9):
            a=2*pi*(j+.5)/9
            x=p.dx+(40+u*18)*cos(a)
            y=p.tagy+(40+u*18)*sin(a)
            if not (cos(a)>.48 and sin(a)>.05):
                star(c,x,y,5*sin(pi*u)**2,'fffcb3')
    if GROW<=f<GROW+42:
        # Immediate golden magic pulse radiating outside the medallion so S3 growth reads on frame 1.
        u=sat((f-GROW)/42)
        fade=sin(pi*u)
        for j in range(10):
            a=2*pi*(j+.35)/10-u*.45
            rr=(70+58*u)*p.scale
            sx=p.dx+rr*cos(a)
            sy=p.tagy+rr*sin(a)*.85-18*u*p.scale
            star(c,sx,sy,(9.2-2.6*(j%2))*fade,'fffdee' if j%2 else 'ffcf48')
    if f<20:
        for j in range(3):
            with local(c,293,209,sin(pi*sat((f+3)/23)),-31+j*27):
                line(c,'fff6cd',10,(5,0),(30-7*(j%2),0))
                line(c,'f45743',6,(5,0),(30-7*(j%2),0))
    for q in TAPS:
        u=sat((f-q)/12)
        if 0<u<1:
            tx=p.dx-134*p.scale
            for sgn in (-1,1):
                oval(c,tx+sgn*(12+24*u),FLOOR-3-6*u,5*(1-u)+1.5,2.5*(1-u)+.8,'fff7d6')
            star(c,tx-8-14*u,FLOOR-12-16*u,4.5*sin(pi*u),'fffdee')
    for j,q in enumerate([HOME+3,HOME+16,HOME+27]):
        u=sat((f-q)/50)
        heart(c,256+(j-1)*37+9*sin(4*u),633-64*u,16*e(f,q,q+9)*(1-.6*u),
              ['ef5157','ff8365','f94457'][j],-12+j*12)

