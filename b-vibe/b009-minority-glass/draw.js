'use strict'
const cv=document.querySelector('canvas'),g=cv.getContext('2d',{alpha:false})
const {frames,rounds}=Sim.run(SEED),{hits,starts}=Sim
const names=['','抢跑','压哨','反骨','躺平'],ink='#1A2233',white='#fff',gold='#ffdc34',navy='#14345d',red='#ff3543',blue='#147af7'
const outfits=['','#ff831b','#04e2f5','#55ef52','#fff9dc'],shade=['','#ee420c','#048cbd','#139739','#ffbb18']
const {sin,cos,PI,floor,abs,min,max}=Math
const cl=(x,l=0,h=1)=>max(l,min(x,h)),ramp=(x,l,h)=>{let p=cl((x-l)/(h-l));return p*p*(3-2*p)}
let bounds=[540,960,0,0]
function push(x=0,y=0,s=1,r=0,sy=s){g.save();g.translate(x,y);g.rotate(r);g.scale(s,sy)}
function pop(){g.restore()}
// CSS grayscale(1) applied to the tiny portrait's flat sRGB paints.
// Avoid allocating full-size filter surfaces for every dot in the eyes.
let portraitMono=false
const neutralInk=new Map()
function gray(value){
 if(!value||typeof value!=='string'||value[0]!=='#')return value
 if(neutralInk.has(value))return neutralInk.get(value)
 let rgb=value.slice(1)
 if(rgb.length<=4)rgb=rgb.split('').map(v=>v+v).join('')
 const n=parseInt(rgb.slice(0,6),16)
 let grayByte=Math.round(.2126*(n>>16)+.7152*((n>>8)&255)+.0722*(n&255))
 let color='#'+grayByte.toString(16).padStart(2,'0').repeat(3)+rgb.slice(6)
 neutralInk.set(value,color)
 return color
}
function paint(p,c,b,w=1.6){
 if(portraitMono){c=gray(c);b=gray(b)}
 if(c){g.fillStyle=c;g.fill(p)}
 if(b){g.strokeStyle=b;g.lineWidth=w;g.stroke(p)}
 return p
}
function dot(x,y,a,b,c,l,w,r=0){let p=new Path2D();p.ellipse(x,y,a,b,r,0,2*PI);return paint(p,c,l,w)}
function svg(d,...args){return paint(new Path2D(d),...args)}
function rect(x,y,w,h,r,...args){let p=new Path2D();p.roundRect(x,y,w,h,r);return paint(p,...args)}
function pts(a,c,l,w){let p=new Path2D();for(let i=0;i<a.length;i+=2)p.lineTo(a[i],a[i+1]);if(c)p.closePath();return paint(p,c,l,w)}
function line(a,c,w){return pts(a,null,c,w)}
function grad(x,y,u,v,...cs){let p=g.createLinearGradient(x,y,u,v);cs.forEach((c,i)=>p.addColorStop(i/(cs.length-1),c));return p}
function txt(t,x,y,h,c=white,width=408,b=2,edge=ink){
 g.font='900 '+h+'px "Microsoft YaHei UI","Microsoft YaHei",sans-serif'
 g.textAlign='center';g.textBaseline='middle'
 const m=g.measureText(t),q=min(1,width/m.width),a=g.getTransform(),scale=cv.width/540
 const xx=[x-m.actualBoundingBoxLeft*q-b,x+m.actualBoundingBoxRight*q+b],yy=[y-m.actualBoundingBoxAscent-b,y+m.actualBoundingBoxDescent+b]
 for(let u of xx)for(let v of yy){
  let X=(a.a*u+a.c*v+a.e)/scale,Y=(a.b*u+a.d*v+a.f)/scale
  if(X<28||X>456||Y<56||Y>768)throw Error('text unsafe '+[t,X,Y])
  bounds=[min(bounds[0],X),min(bounds[1],Y),max(bounds[2],X),max(bounds[3],Y)]
 }
 if(b){g.lineWidth=2*b;g.strokeStyle=edge;g.strokeText(t,x,y,width)}
 g.fillStyle=c;g.fillText(t,x,y,width)
}
function star(x,y,s,c=white,r=0){push(x,y,s,r);svg('M0 -1 Q.08 -.06 .81 0 Q.11 .09 0 1 Q-.1 .09 -.81 0 Q-.12 -.08 0 -1',c);pop()}
function crown(x,y,s,r=-.14){
 push(x,y,s,r)
 svg('M-19 -13 L-8 -4 L0 -18 L8 -4 L19 -13 L15 6 H-15Z',gold,ink,2)
 rect(-16,3,32,6,2,'#ff9e13',ink,2)
 for(let [x,y] of [[-19,-13],[0,-18],[19,-13]])dot(x,y,3,3,'#fff276',ink,1.6)
 dot(0,-3,3,4,red);pop()
}
function glasses(){
 svg('M-12 -3 H12 L11 2 Q8 7 3 4 L0 0 L-3 4 Q-9 7 -11 2Z',ink,ink,1.6)
 svg('M-10 -2 L-7 -2 L-10 1 M-8 2 L-5 -2 M4 2 L7 -2 M8 2 L11 -2',null,'#9bf5fa',1.25)
}
function head(id,t,mode,look=1,blink=false){
 const falling=mode==='fall',panic=falling||mode==='panic',hero=id<=4
 const c=hero?outfits[id]:'#f7f7ef',d=hero?shade[id]:'#adc6d9'
 const skin=hero?'#ffd295':['#ffd6a4','#ffe2b6','#f5b480','#ffcf9e'][id%4]
 if(id===1){
  for(let j of [-1,1]){
   push(-11,-5,1,sin(t*.53)*.15+j*.22)
   svg('M0 -2 Q-6 -5 -13 -2 L-23 -3 L-19 0 L-23 3 Q-14 6 -7 2 L0 3Z','#ff2b32',ink,1.55)
   svg('M-16 0 L-11 0 L-5 -1',null,'#ff9c5f',.9);pop()
  }
 }
 dot(0,0,14,13.1,d,ink,1.95)
 dot(0,-1.5,13.25,10.7,c)
 svg('M-10 -6 Q-7 -11 -2 -11',null,'#ffffffbb',1.55)
 dot(.8,2.2,11.4,9.6,skin,ink,1.3)
 svg('M-9 4 Q-1 13 11 4 Q10 10 1 11 Q-7 11 -9 4','#ef88574f')
 if(id===1){
  svg('M-14 -7 Q0 -12 14 -8 L14 -2 Q1 -5 -14 -1Z','#ff1f36',ink,1.55)
  svg('M-12 -5 Q-4 -7 4 -7',null,'#ff986a',1.1)
  dot(-14,-4,3,3,'#ff1f36',ink,1.35)
 }else if(id===3){
  push(-1,-6,1,-.17)
  svg('M-13 -1 Q-10 -12 3 -10 Q12 -9 15 1 L-12 4Z','#52fa3a',ink,1.7)
  svg('M-7 2 Q-5 -4 3 -3 L6 2Z','#143855',ink,1.2)
  svg('M-10 -1 Q-20 -2 -24 3 Q-23 8 -10 5 L13 2 L14 -1Z','#00bb56',ink,1.55)
  svg('M-21 3 L-14 2',null,'#baff81',1.3);dot(0,-10,2.8,1.6,'#009845',ink,1.2);pop()
 }else if(id===4){
  svg('M-13 -6 Q-13 -15 2 -14 Q-8 -22 -16 -12 L-19 -5 Q-14 -9 -11 -7','#fff9c2',ink,1.3)
  dot(-18,-5,3.5,3.5,gold,ink,1.3)
  svg('M-12 -8 Q0 -13 12 -8 L13 -5 Q0 -8 -13 -4Z',gold,ink,1.2)
  star(0,-8,3,white)
 }
 for(let a of [-1,1]){
  let x=.8+a*4.7,y=2.3
  dot(.7+a*8,5.25,2.4,1.45,'#ff8474')
  if(id===2&&!panic)continue
  if(blink||mode==='smug')svg('M'+(x-2.7)+' 3 q2.6 -3.8 5.4 0',null,ink,1.55)
  else if(id===4)line([x-2.5,2,x+2.4,2],ink,1.55)
  else if(panic){
   dot(x,y,3.45,4,white,ink,1);dot(x+.5,y,1.35,2,ink)
  }else{
   dot(x+.7*look,2,1.7,2.4,ink)
   dot(x-.2+.7*look,1,.57,.64,white)
   if(id===1||id===3)line([x-a*1.8,-.4,x+a*2.5,-2.2],ink,1.55)
  }
 }
 if(id===2&&!panic){push(.6,1.3,.95,-.07);glasses();pop()}
 if(panic){
  dot(1,8,3.15,3.3,ink)
  dot(1,9.6,2,1.1,'#ff6972')
 }else if(id===1){
  svg('M-3 5 L6 4 Q6 11 1 10 Q-2 10 -3 5Z',mode==='grit'?white:'#a51e30',ink,1.1)
  svg('M-2 5.6 L5 5.1',null,white,1.55)
 }else if(id===3||id===2||mode==='smug')svg('M-2 7 Q2 10 6 5',null,ink,1.4)
 else if(id===4)line([0,7,3,7],ink,1.1)
 else if(mode==='run')dot(1,7,1.7,1.8,ink)
 else svg('M-1 7 L3 7.4',null,ink,1.15)
 if(panic||mode==='run'&&id>4){
  push(-12,-8-1.8*sin(t*.7),1,-.46)
  svg('M0 -5 Q6 4 0 4 Q-5 4 0 -5Z','#27d9ff',ink,1.2)
  dot(-.7,1,.65,1,white);pop()
 }
}
function limb(path,w,c){
 line(path,ink,w+3.2);line(path,c,w)
}
function body(id,f,o={}){
 let {dir=1,mode='idle',phase=id,run=false,slide=false,stand=1}=o
 const hero=id<5,chair=id===4,fall=mode==='fall',c=hero?outfits[id]:'#fffdf6',d=hero?shade[id]:'#96acc1'
 const t=f+phase*9,stride=sin(t*.72),bob=abs(stride)*2,low=id===2&&!fall&&!slide
 push(0,0,dir,0,1)
 if(chair){
  for(let a of [-1,1])limb([-6*a,-10,9*a,0],2,'#b65320')
  dot(0,-5,1.5,1.5,white,ink,1);rect(-12,-14,23,5,1.6,red,ink,1.5)
 }
 if((run||slide||id===1)&&!chair&&!fall){
  for(let i=0;i<3;i++){
   let x=(slide?-27:-14)-5*cos(t*.5+i),y=-3-i*4
   line([x-(slide?28:hero?17:6),y,x,y],id===2?'#03ffff':'#fffbd7',hero?2.45:1.35)
  }
  if(!hero||slide){
   for(let j=0;j<2;j++){
    let k=(t*.1+j*.5)%1
    dot(-8-17*k,-1-6*k,1+3*k,1+2*k,'#ffffffbf')
   }
  }
 }
 let hip=chair?-14:fall?-9:slide?-6:low?-7:-10-(run?bob:0)
 for(let a of [-1,1]){
  let x=run?a*stride*10:5*a,y=run?-2-max(0,-a*cos(t*.72))*5:-2
  if(fall){x=9*a;y=-4+a*3*cos(t)}
  if(chair){x=a<0?11:17;y=a<0?-4:-10+sin(t*.14)}
  if(slide){x=a<0?10:21;y=a<0?-2:-6}
  if(low){x=a<0?-10:9;y=-2}
  limb([a*3,hip,(x+a*3)/2+3,(y+hip)/2-2,x,y],3.8,d)
  push(x,y,1,slide?-.53:chair?-.38:0)
  rect(-3,-2,8,4.1,2,hero?c:ink,ink,1.45)
  if(hero)line([-2,1,3,1],white,1.2)
  pop()
 }
 push(0,hip,1,fall?0:slide?-.81:low?.37:chair?0:run||id===1?.28:.02)
 rect(-7.2,-13,14.4,14,4.5,d,ink,1.75);rect(-6,-12.8,12,11,4,c)
 if(hero){
  line([1,-9,1,-1],ink,.92)
  svg('M-4 -8 L-3 -4 M4 -8 L4 -5',null,id===4?'#e49500':white,1.2)
 }
 for(let a of [-1,1]){
  let x=a*(run?10:8.7),y=run?-6+a*stride*5:-2
  if(id===3&&!fall){x=a>0?15:-10;y=a>0?-10:-1}
  if(chair){x=a>0?12:-5;y=a>0?-4:-3}
  if(slide){x=a>0?13:-14;y=a>0?-4:-14}
  if(fall){x=a*17;y=-22+3*sin(t+a)}
  if(mode==='wipe'&&a>0){x=12+3*cos(f*.76);y=-24+3*sin(f*.76)}
  limb([a*5,-8,x,y],4.4,c)
  dot(x,y,3.1,3.2,'#ffd8a9',ink,1.45)
 }
 push(0,-20+(chair?0:low?2:0),1,slide?.34:chair?-.045:0)
 head(id,t,mode,sin(t*.16),o.blink)
 pop();pop()
 if(chair){
  let sip=o.sip??(.5+.5*sin(f*.145))
  push(15-4*sip,-19-5*sip,1,-sip*.17)
  dot(6,0,3.5,3.2,'#ffe6a1',ink,1.4)
  svg('M-6 -4 H6 L5 2 Q4 6 0 6 Q-5 6 -5 2Z',white,ink,1.4)
  line([-4,2,4,2],'#2178ba',1.4)
  dot(0,-4,6,2.25,'#ae500c',ink,1.1)
  for(let i of [0,1]){
   let x=2*sin(f*.15+i)+i*4-2
   svg('M'+x+' -8 q-4 -3 0 -6 t0 -6',null,'#fff',1.55)
  }
  pop()
 }
 pop()
}
function cloud(x,y,s,alpha=1){
 push(x,y,s);g.globalAlpha*=alpha
 const contour='M-128 0 Q-117 -29 -90 -27 Q-89 -48 -59 -47 C-57 -81 -9 -94 16 -60 Q53 -70 64 -30 Q102 -42 119 -4 C157 26 53 25 14 19 C-45 27 -147 19 -128 0Z'
 svg(contour,grad(0,-66,0,23,'#fffefa','#f6ffff','#b2edff','#68b7ef'))
 svg('M-95 -16 Q-80 -41 -55 -31 Q-42 -64 -8 -45 Q-41 -48 -48 -19 Q-71 -27 -95 -16 M0 1 Q27 -22 54 -9 Q76 -25 94 -9 Q80 -17 57 0 Q32 -11 0 1','#fff9ed')
 pop()
}
function sky(f,advance=0){
 rect(-80,-100,700,1200,0,grad(0,-50,0,960,'#1eabfa','#9cefff','#d7fbff','#559fde','#2975ba','#145095'))
 push(439,126)
 for(let i=0;i<14;i++){g.rotate(2*PI/14);pts([0,0,-65,-740,65,-740],'#fff9bb30')}
 dot(0,0,68,68,'#fff8ba70');dot(0,0,54,54,'#fff9c2')
 pop()
 for(let i=0;i<8;i++)cloud(((i*253+f*.27)%900)-180,172+i*33,.38+.45*(i%3),.78)
 for(let i=-1;i<=5;i++){
  push(57+113*i,514+73*sin(i*7.5)+advance*30,1+.36*cos(i*8))
  svg('M-103 313 L-65 2 L-52 -6 L-47 -59 L-29 -78 L-6 -110 L21 -82 L38 -18 L62 20 L83 290Z',grad(0,-90,0,200,'#5aabcd','#286eb0','#1b5996'))
  svg('M-7 -110 L21 -82 L38 -18 L62 20 L83 290 L-11 235 L12 7 L-11 -14','#2266a354')
  svg('M-44 -60 L-5 -112 L21 -83 L29 -46 L-5 -72 L-16 -54 L-18 -72','#dbfaff');pop()
 }
 for(let s of [-1,1]){
  push(270,0,s,0,1)
  for(let y of [75,297,405])svg('M0 '+(y+230)+' Q225 '+(y+181)+' 310 '+(y-125),null,'#277eaa88',2)
  push(224,175,.75)
  pts([-10,0,10,0,55,580,19,580,0,45,-22,580,-54,580],'#246294',navy,3)
  for(let j=0;j<10;j++)line([-9-2*j,j*52,11+2*j,52+j*52,-11-2*j,52+j*52,9+2*j,j*52],'#80c4db',5)
  rect(-12,-8,24,22,3,'#ff8152',navy,3);rect(-4,-18,8,10,3,red)
  for(let a=0;a<2;a++)svg('M0 5 Q-22 285 '+(-260-a*55)+' 340',null,'#365c7c',4)
  pop();pop()
 }
 for(let j=0;j<10;j++)cloud(((j*331+f*.43)%946)-193,580+((j*63+advance*260)%440),.78+.33*(j%3),.67)
 for(let i=0;i<5;i++){
  let x=22+((i*93+f*.82)%496),y=798+49*sin(i+f*.042)+advance*110
  push(x,y,.8+.3*cos(i*34))
  svg('M-12 -4 Q-5 -5 0 1 Q5 -5 12 -4',null,'#225c91',2.2);pop()
 }
}
function mist(){
 // Sunlit atmospheric foreground behind the platform's mobile controls.
 rect(415,0,125,960,0,grad(415,0,540,0,'#ceefff00','#bce6ffa8','#cdf1ffe9','#e3f6fffc'))
 rect(0,735,540,225,0,grad(0,735,0,960,'#c7efff00','#d4efff80','#eaf9ff96'))
}
function foreground(f){
 for(let i=0;i<5;i++)cloud(30+i*125+32*sin(f*.015+i),925+46*sin(i*5+f*.024),1.25+.15*cos(i*15))
}
function bolt(x,y,r=3){
 dot(x,y,r,r,'#cadcf5',ink,1.15);line([x-r*.42,y+r*.42,x+r*.42,y-r*.42],'#44547a',.95)
}
function rails(f){
 for(let s of [-1,1]){
  push(270,0,s,0,1)
  line([306,9,182,254,215,649,280,873],ink,9)
  line([306,9,182,254,215,649,280,873],'#97bbd0',4)
  for(let j=0;j<6;j++){
   let x=182+j*12,y=252+j*101
   line([x,y,x+47,y-166],navy,3)
   line([x-1,y,x+46,y-166],'#bfdfea',1.6)
  }
  pts([170,228,181,228,314,1022,274,1022],'#294369',ink,3)
  line([173,230,287,1022],'#c2dfef',5)
  for(let j=0;j<21;j++){
   let y=229+j*38,x=181+.16*(y-229)
   line([x-8-j*.75,y,x,y+23,x-9-j*.75,y+38],'#88aecb',3)
  }
  pop()
 }
}
const topY=253,btm=742
function perspective(y){return .785+(y-topY)*.00056}
function X(x,y){return 270+(x-270)*perspective(y)}
function beam(){
 pts([261,248,279,248,284,753,256,753],grad(255,0,285,0,'#445378','#a9cee1','#f7ffff','#748289','#293f63'),ink,2)
 for(let y=252;y<744;y+=31){
  let r=perspective(y)*9
  pts([270-r,y,270+r,y,270+r,y+26,270-r,y+26],ink)
  pts([270-r,y+13,270+r,y+1,270+r,y+12,270-r,y+25],'#ffbf0c')
 }
 rect(254,743,32,28,3,'#4e7394',ink,3);bolt(262,753);bolt(277,753)
}
function crack(x,y,angle,s,seed){
 let u=Sim.rng(seed)
 push(x,y,s,angle)
 for(let j=0;j<8;j++){
  push(0,0,1,(j+u()*.4)*PI/4)
  let dx=u()*32-10,dy=55+u()*47
  let path=[0,0,7,25,-4,39,dx,dy,dx-4,dy+16,dx+15,dy+24+u()*54]
  line(path,'#18275790',5);line(path,white,3.25)
  line([-4,39,15,43,33,35],white,1.7)
  line([7,25,24,13,37,18],white,1.4)
  pop()
 }
 star(0,0,18);pop()
}
function deck(s,f,load=0,alarm=0){
 const warm=s<0,hard=warm?'#ca193d':'#1351ba',tint=warm?'#ff4e5e':'#2596ff',hi=warm?'#ffaaa3':'#77e5ff'
 const [a,b,c,d]=[X(270+s*12,topY),X(270+s*227,topY),X(270+s*227,btm),X(270+s*12,btm)]
 const T=topY,B=btm
 push(0,load)
 // A separate beveled steel cradle, exposed glass core and lower reflection.
 pts([a,T,b,T,c,B,c,B+35,d,B+35,a,T+26],grad(0,T,0,B+35,'#c7f4ff','#294b79','#203857'),ink,3.2)
 pts([d,B-5,c,B-5,c,B+21,d,B+21],grad(0,B,0,B+25,hard,tint,hi),ink,2.5)
 for(let i=0;i<7;i++){
  let x=d+(c-d)*(i+.25)/7
  pts([x,B,x+12*s,B,x+6*s,B+20,x-5*s,B+20],'#ffffff61')
  bolt(x,B+28,3)
 }
 line([d,B+22,c,B+22],'#aacfe4',3)
 let rim=[a,T,b,T,c,B,d,B]
 pts(rim,'#cce6ec',ink,4)
 pts(rim,null,'#7492af',2)
 const panel=[a+s*6,T+7,b-s*7,T+7,c-s*9,B-8,d+s*6,B-8]
 push()
 g.clip(pts(panel,grad(0,T,0,B,hi,tint+'f5',tint+'d6',hard+'e2'),ink,3))
 for(let i=-4;i<9;i++){
  let x=i*115+30*sin(f*.026)
  pts([x,T,x+50,T,x-214,B,x-264,B],'#ffffff24')
  pts([x+58,T,x+64,T,x-200,B,x-206,B],'#ffffff42')
 }
 for(let y of [380,545,676]){
  let x=X(270+s*227,y)
  line([x,y,270,y],'#ffffff66',1.2)
  line([x,y+2,270,y+2],hard+'66',1.2)
 }
 for(let i=0;i<7;i++)star(270+s*(42+(111*i)%131),302+(173*i)%401,3+3*(1+sin(f*.13+i*7)),'#fffcea')
 if(alarm>0){
  g.globalAlpha*=cl(alarm)
  crack(270+s*143,563,s*.24,1.2,71);crack(270+s*67,361,s*.6,.93,115)
  if(alarm>1.2)crack(270+s*149,327,1.3,.74,86)
 }
 pop()
 pts(panel,null,hi,3)
 line([b-s*11,T+13,a+s*9,T+13,d+s*9,B-15],'#ffffffcb',3)
 for(let j=0;j<10;j++){
  let y=T+11+52*j,x=X(270+s*224,y)
  if(j%2)bolt(x,y,3.15)
  else {
   let c=alarm>0?(sin(f*1.55)>0?'#fff532':'#ff1e22'):'#70f5c3'
   rect(x-6,y-10,12,21,4,ink,ink,2);rect(x-4,y-8,8,16,3,c)
   if(alarm>0){
    line([x-s*4,y-5,x-s*4,y+5],white,2)
    for(let a of [-1,0,1])line([x+s*11,y+a*6,x+s*19,y+a*15],c,3)
   }
  }
 }
 if(alarm>0)pts(rim,null,sin(f*1.55)>.1?'#ffef33':'#ff2513',4.3)
 for(let u of [c,d]){rect(u-10,B-4,20,38,2,'#6d8aaf',ink,2);bolt(u,B+5,4);bolt(u,B+26,4)}
 pop()
}
// Jittered triangulation of the actual blue surface. Each facet has two spin axes.
function fracture(age,k){
 let u=Sim.rng(518+k),a=age/30
 let grid=Array.from({length:7},(_,j)=>Array.from({length:5},(_,i)=>{
  let y=topY+j*(btm-topY)/6+(j===0||j===6?0:(u()-.5)*42)
  return [X(282+215*i/4+(i===0||i===4?0:(u()-.5)*26),y),y]
 }))
 for(let j=0;j<6;j++)for(let i=0;i<4;i++){
  let A=grid[j][i],B=grid[j][i+1],C=grid[j+1][i+1],D=grid[j+1][i]
  for(let tri of [[A,B,D],[B,C,D]]){
   let x=tri.reduce((t,v)=>t+v[0]/3,0),y=tri.reduce((t,v)=>t+v[1]/3,0)
   let path=tri.flatMap(([a,b])=>[a-x,b-y]),v=(x-378)*1.52+u()*240-120
   let z=cl(1-a*.95,.06,1)
   push(x+v*a,y+1370*a*a-(u()*380-85)*a,z,(u()-.5)*a*12,z*(.16+.84*abs(cos((6+u()*10)*a))))
   push(0,7);pts(path,'#2050a8',navy,2);pop()
   pts(path,grad(-20,-22,24,19,'#d6ffff','#46daff',u()<.5?'#1556e5':'#73f4ff'),white,2.3)
   line(path.slice(0,4),white,3.7);pop()
  }
 }
 for(let i=0;i<10;i++){
  let x=i<6?X(497,280+i*82):302+53*(i-6),y=i<6?280+82*i:750
  push(x+(u()-.5)*280*a,y+1170*a*a+100*a,.98-a*.7,(i<6?PI/2:0)+a*(u()-.5)*10)
  rect(-28,-6,56,12,2,'#6a94b4',ink,2);line([-27,-4,27,-4],'#d4f4ff',2);bolt(15,0);pop()
 }
 for(let j=0;j<55;j++){
  let x=380+(u()-.5)*(165+a*550),y=259+u()*470+750*a*a
  star(x,y,(4+u()*16)*cl(1-a*1.5),white,.33)
 }
}
function position(p,load){
 // Monotone perspective expansion around the narrow crossing. The midline,
 // the tea seat and both edges stay fixed. No change to decisions or distances.
 let d=p.x-270,u=abs(d)/152
 let offset=u<1?Math.sign(d)*73*(1-u)**2*(1-Math.exp(-abs(d)/25)):0
 return [X(p.x+offset,p.y),p.y+load]
}
function player(p,f,k,dy,fall=-1,handoff=false){
 let {id,x,y,vx,vy}=p,[px,py]=position(p,dy),chair=id===4,hero=id<=4
 let age=f-hits[k],running=!chair&&(abs(vx)>44||abs(vy)>35||handoff||(!k&&f<72&&id!==2))
 const z=(hero?1.45:1)*(1+.00032*(y-450))*(k===3?1.29:k===2?1.12:1)
 let slide=id===2&&p.dir&&age>=-10&&age<=0,panic=age>=-12&&id===1||age>=-9&&k===3&&!chair
 let dir=chair?1:abs(vx)>42?Math.sign(vx):x<270?1:-1
 if(id===1&&f<72)dir=1
 let mode=fall>=0?'fall':panic?'panic':id===2&&k===1&&age>0&&!handoff?'wipe':running?'run':'idle'
 let rot=0,scale=z
 if(fall>=0){
  const a=fall/30
  px+=a*(sin(id*4)*144+85+(px-376)*.44)
  py+=1220*a*a-(150+sin(id)*72)*a
  rot=a*(id%2?-1:1)*(3.3+abs(cos(id))*5)
  scale*=cl(1-1.18*a,.05,1)
  if(fall>21)return
  slide=false
 }else{
  if(chair){
   dot(px,py+1,33*z,9*z,'#88301561','#fff6cf',1.6)
   if(age>=0&&age<15){
    for(let i=0;i<4;i++)star(px+sin(i*18+2)*51,py-24+cos(i*18+2)*39,7*cl(1-age/17),gold)
   }
   txt('0.0m',px,py+15,age>=0&&age<15?20:15,age>=0?gold:white,78,2)
  }
  dot(px,py+1,chair?20*z:13*z,4.2*z,'#33194151')
  if(k===3&&id>4&&age>=-10)py-=24*sin(PI*cl((age+10)/11))
 }
 push(px,py,scale,rot)
 const sip=chair&&age>=0&&age<=23?.5+.5*cos((age-14)*PI/10):undefined
 if(chair&&k===3&&age>=10)mode='smug'
 body(id,f,{mode,slide,dir,sip,run:running,blink:chair&&(age>=6&&age<=8||f%73<3)})
 if(chair&&abs(age-14)<5)star(20,-29,8*(1-abs(age-14)/5))
 if(chair&&(age>=-22&&age<-6||f<30)){
  push(21,-44,.84);svg('M-9 5 Q-17 1 -11 -6 Q-7 -11 7 -9 Q17 -9 15 0 Q13 6 -2 6 L-9 10Z',white,ink,1.35)
  for(let x of [-4,1,6])dot(x,-1,1.5,1.5,ink)
  pop()
 }
 pop()
 if(id===2&&fall>=0&&fall<=20){
  push(px-10-fall*4.1,py-29-15*fall+.34*fall*fall,1.84,fall*.52);glasses();pop()
 }
}
function label(id,x,y,f){
 let w=78
 x=cl(x,74,410);y+=2*sin(f*.27)
 push(x,y)
 svg('M-39 -14 H39 L36 12 H6 L-1 21 L-7 12 H-36Z',outfits[id],ink,2.4)
 txt(id+names[id],0,-1,19,ink,68,0);pop()
}
function status(f,k,L,R,age){
 // Title on the sky. The counter is a weighted beam on a small brass pivot.
 txt('人多那侧立刻碎',242,87,39,'#09457e',399,4,navy)
 txt('人多那侧立刻碎',242,85,39,white,399,3.4)
 txt('碎',359,85,39,gold,48,2.5)
 let u=cl((L-R)/max(1,L+R)*2.9,-1,1)
 push(240,121)
 pts([-12,12,0,-6,12,12],gold,ink,2)
 push(0,0,1,-u*.078)
 for(let s of [-1,1]){
  let c=s===-1?red:blue
  line([0,0,s*121,0],ink,12)
  line([0,0,s*121,0],c,8)
  line([s*11,-2,s*118,-2],'#ffffff99',1.6)
  push(s*153,-1,1,u*.078)
  txt(s<0?L:R,0,0,34,c,64,4,ink);txt(s<0?L:R,0,0,34,c,64,1.75,white)
  pop()
 }
 dot(0,0,7,7,gold,ink,2);bolt(0,0,3);pop();pop()
 for(let id=1;id<=4;id++){
  const gone=rounds.some(r=>r.end<=f&&!r.live.includes(id))
  push(62+(id-1)*101,156,1)
  dot(0,0,18.2,18.2,gone?'#abc0cc':white,navy,2)
  push(0,1,id===1?.86:.99)
  portraitMono=gone
  head(id,f,gone?'panic':'idle',1,false);portraitMono=false;pop()
  txt(id+names[id],51,0,19,gone?'#c0ccde':outfits[id],60,2.55)
  if(gone){
   for(let s of [-1,1]){
    line([-12,-13*s,12,13*s],ink,7);line([-12,-13*s,12,13*s],red,4.9)
   }
  }
  pop()
 }
 if(f<72){
  txt('4轮淘汰，你押谁？',240,216,36,gold,403,4)
 }else{
  let c=events.count.filter(a=>a.f<=f).at(-1)
  if(age<0){
   txt(k===3?'决赛':'第'+(k+1)+'轮',192,216,27,white,116,3)
   let bounce=cl(1-(f-c.f)/9)
   txt(c.n,280,211,52+10*bounce,c.n===1?'#ff653b':gold,62,3.8)
  }else if(k===3){
   txt('4号胜出！',240,214,41,gold,400,4)
  }else if(age<17){
   txt(k===3?'决赛':'第'+(k+1)+'轮',238,215,26,white,128,3)
  }else txt(k===2?'决赛':'第'+(k+2)+'轮',238,215,27,gold,150,3)
 }
}
function celebration(f){
 for(let i=0;i<46;i++){
  let t=f+i*23
  push((i*179+40*sin(t*.03)+540)%540,(t*4.2+cos(i)*73)%945,1,t*.13)
  rect(-3,-6,6,12,1,[gold,red,'#1effb7','#fff9ac','#ff68a9'][i%5]);pop()
 }
}
function result(f){
 let u=ramp(f,540,547),x=241
 sky(f);celebration(f);foreground(f)
 push(0,0)
 for(let i=0;i<6;i++){
  let a=i*PI/3+f*.025
  star(x+147*cos(a),263+96*sin(a),8+6*sin(i*3+f*.16),'#fff7c4')
 }
 pts([39,309,395,309,468,378,12,378,12,399,468,399,468,378,395,309],'#cd3446',ink,3)
 pts([39,307,399,307,468,378,12,378],grad(0,307,0,380,'#ff9092','#ff516e'),ink,3)
 line([28,373,451,373],'#ffcab5',4)
 for(let j=0;j<7;j++)bolt(36+66*j,388,5)
 dot(x,341,102,19,'#6a204866','#fffadd',3)
 push(x,341,4.24+.065*sin(f*.12));body(4,f,{mode:'smug',blink:f%61<4});pop()
 crown(x+27,160+4*sin(f*.16),1.62,.17)
 txt('他死占左桥1个坑，',x,78,28,white,403,3)
 txt('把聪明人全吓去挤爆了右边',x,112,27,gold,403,3)
 pop()
 push(0,14*(1-u));g.globalAlpha=u
 rect(37,401,407,267,16,'#c76329',ink,4)
 rect(37,396,407,265,16,'#ffbc48',ink,4)
 rect(45,409,391,245,11,'#fff7dd',ink,1.6)
 rect(81,383,320,44,9,navy,ink,3)
 txt('4轮奔跑里程战绩榜',241,405,26,gold,310,0)
 for(let x of [59,422])bolt(x,414,4)
 let metres=[0,...[1,2,3,4].map(id=>rounds.flatMap(r=>r.finals).filter(a=>a.id===id).at(-1).metres)]
 for(let id=1;id<=4;id++){
  let y=453+54*(id-1),win=id===4
  if(win)rect(49,y-20,383,53,9,'#ffe558')
  push(74,y+1,1.01);head(id,f,win?'smug':'idle');pop()
  txt(id+'号·'+names[id],133,y,19,ink,83,0)
  txt((metres[id].toFixed(win?2:1))+'米',235,y,win?27:23,win?'#c53914':navy,106,0)
  if(win)crown(326,y+1,.69)
  else for(let s of [-1,1])line([307,y-s*7,321,y+s*7],red,4.8)
  txt(win?'独活':'第'+(id===1?1:3)+'轮',383,y,win?23:19,win?'#a32714':navy,81,0)
  rect(98,y+15,314,8,4,'#dad0b9')
  let w=314*metres[id]/max(...metres)*ramp(f,541+id,553+id)
  if(w>0)rect(98,y+15,w,8,4,outfits[id],shade[id],1.2)
  if(win)line([98,y+14,98,y+24],'#ab3000',3)
 }
 pop()
 txt('所有人都太聪明时，',240,699,32,white,408,3.3)
 txt('原地不动的赢了',240,741,39,gold,407,3.6)
}
const count=starts.flatMap((f,i)=>[0,1,2].map(n=>({f:f+Math.round((hits[i]-f)*n/3),n:3-n})))
const creak=rounds.map(r=>{
 let values=r.trace.slice(-37,-15)
 return r.end-36+values.lastIndexOf(max(...values))
})
const events={hits,starts,count,creak,cups:hits.map(f=>f+14),air:[498.5,503],win:529,review:540,
 swarm:rounds.map(r=>frames.slice(r.start,r.end+1).map(row=>{
  let a=row.filter(p=>p.id!==4)
  return {rush:a.reduce((s,p)=>s+Math.hypot(p.vx,p.vy),0)/a.length/200,pan:a.reduce((s,p)=>s+(p.x-270),0)/a.length/127}
 }))}
events.anchors=[...hits,...events.cups,...creak,...count.map(c=>c.f),events.win,events.review].sort((a,b)=>a-b)
function scene(f){
 g.lineCap='round';g.lineJoin='round'
 if(f>=540){result(f);mist();return}
 let k=starts.findLastIndex(s=>f>=s);k=max(k,0)
 const r=rounds[k],age=f-r.end,fall=age>=0
 let after=k<3?ramp(f,r.end+17,starts[k+1]):0,team=frames[f]
 const transit=fall&&k<3&&age>=17
 const L=fall&&!transit?r.left:team.filter(p=>p.x<270).length,R=fall&&!transit?r.right:team.length-L
 let shake=fall?6*cl(1-age/8):0
 sky(f,after)
 push(243+shake*sin(age*4+1),480+shake*cos(age*2.6))
 let zoom=1+(k===3?.12*ramp(f,435,456):k===1?.1*ramp(f,255,269)*(1-ramp(f,288,301)):0)+.04*sin(PI*after)
 g.scale(.933*zoom,zoom);g.translate(-270,-480)
 rails(f)
 const danger=cl(abs(L-R)/(L+R)*3),heavy=L>R?-1:R>L?1:0
 let sag=fall?0:3+danger*7
 let alarm=fall?0:f>=r.end-36?1+danger*.6:.2*danger
 const load=s=>s===heavy?sag:0
 function bridge(s){
  push(s===heavy?alarm*sin(f*4)*1.3:0,0)
  deck(s,f,load(s),s===heavy?alarm:0);pop()
 }
 if(transit){
  // A telescoping truss carries the runners across the empty side until
  // the next pair arrives. Keep its leading edge ahead of their feet.
  let reach=64+165*ramp(age,17,26),edge=270+reach
  pts([263,249,edge-15,249,edge,748,263,748],'#729abb',ink,3)
  for(let y=260;y<745;y+=22){
   let x=edge-(748-y)*.03
   line([270,y,x-5,y],'#304862',8)
   line([270,y-4,x-5,y-4],'#bfdfef',2)
  }
  for(let j=0;j<=1;j++){
   let x=270+reach*(.48+j*.49)
   line([x-16,252,x,746],ink,9)
   line([x-16,252,x,746],'#ffbf0c',5)
  }
 }
 push(0,540*after)
 if(fall&&k===3)g.translate(0,-7*sin(age*.67)*cl(1-age/13))
 bridge(-1)
 if(!fall)bridge(1)
 beam()
 if(fall&&age<23)fracture(age,k)
 pop()
 if(after>0){
  push();g.clip(rect(-60,248,700,780,0))
  // The open grating joins the two decks at their transverse track.
  let y=topY+540*after
  pts([39,y-169,511,y-169,484,y+4,59,y+4],'#7096af',ink,3)
  for(let i=0;i<12;i++)line([51,y-162+14*i,490,y-162+14*i],'#2e5066',6)
  for(let i=0;i<7;i++)line([67+i*69,y-161,67+i*69,y+1],'#d4e5ff',4)
  push(270,-510*(1-after),.83+.17*after);g.translate(-270,0)
  deck(-1,f);deck(1,f);beam();pop();pop()
 }
 if(k===3&&fall){
  push();g.globalAlpha=ramp(age,0,6)
  pts([79,140,197,140,246,500,27,500],grad(0,140,0,487,'#ffe85c00','#fffada77','#ffda4d90'))
  dot(X(118,460),460,64+sin(f*.3)*5,24,'#ffbf2b6a',gold,4)
  for(let i=0;i<16;i++)star(128+79*cos(i*2+age*.024),410+77*sin(i*2+age*.024),5+sin(i+f*.14)*4,gold)
  if(f>=events.win)crown(X(118,460),352,1.1)
  pop()
 }
 // Survivors ride the moving beam to the next deck. Departing faces and
 // arriving faces translate at fixed size; the seated runner stays seated.
 if(fall&&age<22){
  for(let p of [...frames[r.end]].sort((a,b)=>b.id-a.id))if(!r.live.includes(p.id))player(p,f,k,9,age)
 }
 let actors=fall?team.filter(p=>r.live.includes(p.id)):team
 for(let p of [...actors].sort((a,b)=>Number(a.id<=4)-Number(b.id<=4)||a.y-b.y)){
  let side=p.x<270?-1:1
  if(after>0&&p.id===4){
   let x=X(118,460)
   rect(x-47,457,94,14,5,'#f7a921',ink,2)
   for(let i of [-1,1])bolt(x+39*i,464,4)
  }
  player(p,f,k,load(side),-1,after>0)
 }
 if(k===2&&f>=396&&f<=402){
  const p=team.find(p=>p.id===2)
  star(position(p,0)[0]-6,p.y-32,23*(1-ramp(f,397,403)),gold,-.24)
 }
 if(f<65)for(let p of actors.filter(p=>p.id<=4)){
  if(f>=6+13*(p.id-1)&&f<23+13*(p.id-1)){
   let [x,y]=position(p,load(p.x<270?-1:1));label(p.id,x+(p.id===3?32:0),y-(p.id===3?90:81),f)
  }
 }
 pop()
 foreground(f)
 mist()
 if(f>=498&&f<503)rect(0,0,540,960,0,'#02224d50')
 status(f,k,L,R,age)
}
const stage=CanvasStage.create({width:540,height:960,fps:30,events,state:(_,t,f)=>f,skins:{minority:(_,f)=>scene(f)}})
function frameAt(i,t){stage.paint(g,Math.round(t*30),'minority')}
function cover(){
 g.setTransform(cv.width/540,0,0,cv.height/960,0,0);g.lineJoin='round';g.lineCap='round'
 sky(0);rails(0)
 push(0,43);deck(-1,2);deck(1,2);beam()
 for(let i=0;i<60;i++){
  let x=270+(i%2?1:-1)*(45+floor(i%10/2)*38),y=289+floor(i/10)*77+5*sin(i)
  push(X(x,y),y,.86);body(9+i,i,{run:true,mode:'run',dir:i%2?1:-1});pop()
 }
 pop()
 let u=Sim.rng(43),x=270
 for(let y=280;y<810;y+=32){
  let b=cl(x+u()*54-27,249,287)
  line([x,y,b,y+32],navy,14);line([x,y,b,y+32],white,8)
  if(y%3)line([b,y+32,b+24*(u()>.5?1:-1),y+30,b+68*(u()>.5?1:-1),y+40],white,3)
  x=b
 }
 for(let [id,x,y,dir,size] of [[1,137,469,1,4.11],[2,377,466,-1,4.37],[3,138,728,1,4.36],[4,381,727,1,4.25]]){
  dot(x,y,99,19,'#13224666')
  push(x,y,size)
  body(id,2,{dir,run:id===1||id===3,slide:id===2,mode:id===1?'grit':'idle'});pop()
  let xx=cl(x,87,391)
  push(xx,y+15,1,id%2?-.045:.045)
  rect(-54,-17,108,34,6,outfits[id],ink,3)
  txt(id+names[id],0,-1,25,ink,92,0);pop()
 }
 txt('人多那侧立刻碎！',241,103,58,white,403,5.5)
 txt('你押谁？',240,212,94,gold,393,7)
 star(66,175,18);star(424,239,17);foreground(0)
}
