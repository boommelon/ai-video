'use strict';
const cv=document.querySelector('canvas'), W=540,H=960,D=cv.width/W,durations=[8,9,8];
function layer(w=W,h=H,d=D){const s=document.createElement('canvas');s.width=w*d;s.height=h*d;s.getContext('2d').scale(d,d);return s}
let g=cv.getContext('2d',{alpha:false});g.scale(D,D);
const {cos,sin,PI,abs,sqrt,floor,exp,min,max}=Math, T=2*PI;
const clamp=(a,l=0,h=1)=>max(l,min(h,a)), lerp=(a,b,t)=>a+(b-a)*t;
function ease(t,a=0,b=1){let u=clamp((t-a)/(b-a));return u*u*(3-2*u)}
function rng(n){return ()=>((n=Math.imul(n,1664525)+1013904223>>>0)/4294967296)}
function move(x=0,y=0,r=0,s=1,h=s){g.save();g.translate(x,y);g.rotate(r);g.scale(s,h)}
function end(){g.restore()}
function rect(x,y,w,h,c){g.fillStyle=c;g.fillRect(x,y,w,h)}
function oval(x,y,w,h,c,a=0){g.fillStyle=c;g.beginPath();g.ellipse(x,y,w,h,a,0,T);g.fill()}
function path(p,c,b,t=1){let q=new Path2D(p);if(c){g.fillStyle=c;g.fill(q)}if(b){g.lineJoin=g.lineCap='round';g.lineWidth=t;g.strokeStyle=b;g.stroke(q)}return q}
function grad(z,cs){cs.forEach((c,i)=>z.addColorStop(i/(cs.length-1),c));return z}
function line(x,y,a,b,...cs){return grad(g.createLinearGradient(x,y,a,b),cs)}
function glow(x,y,r,...cs){return grad(g.createRadialGradient(x,y,0,x,y,r),cs)}
function words(s,x,y,size,col,weight=600){g.textAlign='center';g.font=weight+' '+size+'px "Microsoft YaHei","PingFang SC",sans-serif';g.fillStyle=col;g.fillText(s,x,y)}
function on(c,fn){const was=g;g=c.getContext('2d');try{fn()}finally{g=was}}
const paper=layer(540,960,1);
on(paper,()=>{let r=rng(91),a=g.createImageData(W,H);for(let i=0;i<a.data.length;i+=4){a.data[i]=a.data[i+1]=a.data[i+2]=r()*256;a.data[i+3]=18}g.putImageData(a,0,0)})
function grain(alpha){move();g.globalAlpha=alpha;g.drawImage(paper,0,0,W,H);end()}
// Instant portrait. Persist only newly exposed strips, including during a drag.
const ink='#49232a',cream='#fff1ce',fur='#ff9e2b',sienna='#bd451d';
function frame(x,y,w,h,r,c,b,l=3){
 g.beginPath();g.roundRect(x,y,w,h,r);
 if(c){g.fillStyle=c;g.fill()}if(b){g.lineWidth=l;g.strokeStyle=b;g.stroke()}
}
function curve(t,seq){
 for(let i=1;i<seq.length;i++)if(t<seq[i][0])return lerp(seq[i-1][1],seq[i][1],ease(t,seq[i-1][0],seq[i][0]));
 return seq.at(-1)[1]
}
function kitten(x,y,r,t,gaze,live){
 move(x,y,r);
 let blink=1-.97*max(...[.61,4.26,5.49,5.86,7.24].map(h=>exp(-((t-h)**2)/.0026)));
 for(let d of [-1,1]){
  move(0,0,0,d,1);
  path('M50 -63 Q112 -141 116 -116 L119 -3 L54 -23',fur,ink,6);
  path('M65 -51 L102 -96 L105 -33','#ff8370');
  end()
 }
 path('M-109 -41 Q-82 -80 -26 -78 Q7 -84 57 -74 Q104 -65 119 -20 L129 11 L120 9 Q137 28 135 39 L122 37 C118 124 -113 124 -122 37 L-135 39 Q-134 24 -121 11 L-131 11 Q-124 -15 -109 -41Z',fur,ink,6);
 path('M-43 -72Q-35 -29 -26 -77L-9 -78Q4 -16 11 -78L26 -77 Q39 -31 45 -72 Q10 -83 -43 -72',sienna);
 path('M-92 56Q-98 16 -42 24 Q-12 28 0 -5 Q12 28 42 24 Q98 16 92 56 Q65 87 0 85 Q-65 85 -92 56',cream);
 for(let d of [-1,1]){
  move(d*55,-4,0,1,blink);
  oval(0,0,36,37,ink);oval(0,0,31,32,'#f3fcbe');
  let u=gaze*13;
  oval(u,2,live?(t>5.52?21:20):20,28,'#251c2e');
  oval(u-9,-10,7,7,'white');oval(u+9,10,3,3,'#9bf3df');end();
  move(0,0,0,d,1);
  oval(97,35,13,7,'#f56949');
  path('M79 42L145 28M82 51L141 59',null,ink,3);
  path('M114 -7Q83 2 118 9M117 16Q82 22 120 29',sienna);
  end()
 }
 path('M-12 18 Q0 14 12 18 Q12 24 0 30 Q-12 24 -12 18','#e56660',ink,4);
 path('M0 30 Q-5 49 -21 38 M0 30 Q6 49 21 38',null,ink,4);
 if(t>6.58&&live)path('M-8 45Q-3 71 8 45','#ef6b77',ink,3);
 end()
}
let dragPath=[];
function flyX(t){
 if(dragPath.length){
  let i=dragPath.length-1;while(i>0&&dragPath[i][0]>t)i--;
  return dragPath[i][1]
 }
 return curve(t,[[0,315],[1.28,289],[1.88,380],[2.31,418],[2.88,83],[3.61,420],[4.06,176],[4.64,355],[5.53,409],[6.33,327],[7,270]])
}
function bug(x,y,t){
 move(x,y+.0,sin(t*13)*.25,1.33);
 for(let d of [-1,1]){oval(15*d,-14,11,18+4*sin(92*t),ink,.75*d);oval(15*d,-14,8,15+4*sin(92*t),'#d4fcff',.75*d)};
 oval(0,1,15,14,ink);oval(0,-3,9,8,'#363343');oval(-5,-6,4,4,'white');oval(4,-6,3,4,'white');
 end()
}
function sway(t,alt){
 if(alt)return 0;
 let v=0;for(let i=0;i<10;i++)v+=flyX(t-.085-i*.014)-270;
 return clamp(v/10,-169,169)*ease(t,1.93,2.41)*(1-ease(t,3.84,4.63))*.89
}
function pose(t,alt){
 let lean=sway(t,alt),dx=lean*.36,x=270+dx,y=287+4*sin(t*4)+abs(dx)*.13;
 rect(0,0,W,H,glow(250,332,530,'#b8f3d8','#56bdb8','#188493'));
 for(let i=0;i<13;i++){let x=62+(i%4)*129,y=167+148*floor(i/4)+(i%2)*51;
 move(x,y,0,.75);path('M0 -16Q2 0 13 0Q2 3 0 16Q-3 3 -13 0Q-2 -2 0 -16','#faffed7d');end()}
 oval(274,741,187,24,'#17686477');
 move();g.transform(1,0,-lean*.64/395,1,lean*.64*725/395,0);
 // A single continuous flexible spine. The tail stays behind the sitter.
 for(let c of [ink,fur]){
 path('M339 695 Q462 738 434 597 T452 473',null,c,c==ink?56:44)}
 path('M412 529l42 7M411 562l44 -5M427 597l34 -6',null,sienna,13);
 move(270,0);
 path('M-110 700Q-174 642 -108 581Q-101 530 -78 475 Q'+(dx-67)+' 401 '+(dx-69)+' 310 L'+(dx+68)+' 310 Q'+(dx+60)+' 399 78 475 Q101 529 113 583 Q177 653 110 700 Q0 726 -110 700Z',fur,ink,6);
 path('M-56 675Q-86 590 -34 480 Q'+(dx-38)+' 404 '+(dx-34)+' 321 L'+(dx+38)+' 321 Q'+(dx+35)+' 400 34 480 Q86 590 56 675Z',cream);
 for(let d of [-1,1]){
  move(0,0,0,d,1);
  path('M55 524Q45 591 29 684Q62 717 83 689L92 574',fur,ink,5);
  path('M57 551l31 9 -33 9M49 583l34 10 -36 8',sienna);
  frame(11,658,84,67,31,cream,ink,6);
  path('M36 717L36 704 M62 719L62 706',null,ink,4);end()
 }
 end();
 move(x,y+84,-dx*.0013);
 frame(-76,-11,152,30,14,'#dc273c',ink,5);
 oval(0,25,19,19,'#ffcf32');oval(-4,21,6,6,cream);oval(0,31,6,5,ink);end();
 kitten(x,y,-lean*.0014,t,clamp((flyX(t)-270-lean)/95,-1,1),true);end()
}
const exposed=layer(),studio=layer();
let lastRow=120,lastAlt=-1;
function paperTime(t){return t+1.15*max(0,t-3.56)}
function studioRow(t,alt){
 let row=120+floor(660*clamp((paperTime(t)-.54)/4.2));
 if(lastAlt!==alt||row<lastRow)lastRow=120;
 lastAlt=alt;
 // Always sample at fixed intervals, even if a phone drops frames.
 while(lastRow<row){
  let n=lastRow+3;if(n>row)break;let at=.54+((lastRow+n)*.5-120)*4.2/660;
  at-=max(0,at-3.56)*1.15/2.15;marks[(lastRow-120)/3]=sway(at,alt);on(exposed,()=>{move();g.beginPath();g.rect(0,lastRow,W,n-lastRow);g.clip();pose(at,alt);end()});
  lastRow=n;
 }
 return lastRow
}

const marks=[];
function booth(t,alt){
 let row=studioRow(t,false),out=ease(t,4.17,5.04),x=flyX(t),y=curve(t,[[0,214],[1.2,123],[2.3,435],[2.86,518],[3.6,641],[4.25,693],[4.86,518],[6.12,431],[7,293]])+12*sin(19*t);
 rect(0,0,W,H,'#c94134');
 for(let k=-2;k<12;k++)rect(k*58,0,58,H,line(k*58,0,k*58+58,0,'#842137','#c83b32','#972334'));
 rect(0,0,W,H,line(0,0,0,H,'#29052485','#ef532900','#2b0317a6'));
 // Ease from the viewfinder to two subjects standing together.
 if(out>0){
  move();g.globalAlpha=out;
  rect(0,623,540,360,line(0,623,0,960,'#e55338','#9a1932'));
  for(let i=-4;i<5;i++)path('M270 0L'+(270+119*i)+' 982',null,'#f28353a3',3);
  rect(0,0,540,623,glow(334,422,577,'#ffefb6','#ffc558','#ff863f'));
  for(let j=-6;j<12;j++){
   move(270,450,PI*j/9);g.beginPath();g.rotate(-PI*j/9);g.rect(-270,-450,540,623);g.clip();g.rotate(PI*j/9);path('M0 0L-48 -660L48 -660Z','#fff1bb52');end()
  }
  rect(0,623,540,6,'#ffeb90');end()
 }
 move(270-130*out,480-30*out,-.067*out,1-.47*out);g.translate(-270,-480);
 move();g.shadowColor='#2d1422b3';g.shadowOffsetY=14*D;g.shadowBlur=23*D;
 frame(21,38,498,875,15,'#fff2d2',ink,5);end();
 words('坐 好 ，别 动',270,94,32,ink,900);
 for(let u of [85,450]){move(u,78,0,1.1);path('M-18 0Q-2 -2 0 -18Q3 -3 18 0Q3 3 0 18Q-2 2 -18 0','#e84638');end()}
 move();g.beginPath();g.rect(43,120,454,660);g.clip();
 if(row<780)pose(t,false);
 if(row>120){g.drawImage(exposed,0,120*D,W*D,(row-120)*D,0,120,W,row-120);
 rect(0,120,W,row-120,'#46378e20')}
 end();
 frame(43,120,454,660,1,null,ink,5);
 if(t<4.14){
  move();g.shadowBlur=D*18;g.shadowColor='#ebfd93';rect(31,row-5,478,10,'#ff3735');rect(32,row-2,476,4,'#fff5c9');end();
  for(let d of [-1,1]){move(270,row,0,d,1);path('M200 0L243 -18L243 18Z','#f5422b',ink,3);end()}
 }
 // A live contact monitor below the paper makes the two timeframes comparable.
 let u=1-ease(t,4.09,4.5);
 if(u>0){
  move();g.globalAlpha=u;frame(162,795,216,105,48,'#5bc8bb',ink,4);
  move();g.beginPath();g.roundRect(164,797,212,101,46);g.clip();move(270+sway(t,false)*.43,857,-sway(t,false)*.0014,.5);kitten(0,0,0,t,(x-270)/175,true);end();end();
  oval(126,840,10,10,'#ee3925');end()
 }
 if(u<1){move();g.globalAlpha=1-u;
 for(let d of [0,1,2]){move(178+d*90,846,d*.26-.2);oval(0,1,14,10,sienna);for(let k=-1;k<2;k++)oval(k*12,-14+k*k*4,5,7,sienna);end()}
 end()}
 end();
 if(t>4.35){
  let s=ease(t,4.35,5.14), hop=sin(s*PI);
  move(674-279*s,630-92*hop,0,.642);
  actor(t,alt);
  end()
 }
 if(t<5.27)bug(x+ease(t,4.23,5.24)*520,y-ease(t,4.13,5)*369,t);
 let flash=exp(-((t-4.133)**2)/.0027);move();g.globalAlpha=flash;rect(0,0,W,H,'#fffadd');end();
 if(t>6.45)for(let [x,y,w] of [[326,218,23],[477,342,16],[422,186,10],[305,507,12]]){
   move(x,y,t*1.2,w*ease(t,6.45,6.79)*(.76+.23*cos(9*t+y)));
   path('M0 -1.35Q.1 -.1 1 0Q.1 .1 0 1.35Q-.1 .1 -1 0Q-.1 -.1 0 -1.35','#fffef6');end()
 }
 // The second shutter catches both poses.
 let freeze=ease(t,7.23,7.58);
 if(freeze){
  move();g.globalAlpha=freeze;frame(12,14,516,932,20,null,cream,33);end();
  move();g.globalAlpha=exp(-((t-7.3)**2)/.0014)*.86;rect(0,0,W,H,'#fffadd');end()
 }
 grain(.56)
}
// Reconstruct a flexible cartoon spine from the actual shutter log.
// New outlines, paws, tail, face and collar are drawn independently of the print.
function spine(y){
 let v=0;
 for(let j=-3;j<=3;j++)v+=(4-abs(j))*(marks[floor((y-120)/3)+j]||0)/16;
 return v*(.64*(725-y)/395+.36*(1-ease(y,334,484)))
}
function actor(t,alt){
 let follow=ease(t,5.07,5.51)*(1-ease(t,5.76,6.48));
 let nod=33*ease(t,5.29,5.56)*(1-ease(t,5.62,5.99));
 let pulse=sin(clamp((t-6.26)/.46)*PI),p=alt?0:ease(t,5.64,6.47)+.10*pulse;
 let z=30*sin(4*t);
 oval(3,13,188,25,'#60213379');
 g.translate(0,-725);
 function ax(y){
  let at=clamp(p*1.42-(y-335)/850,0,1.11);
  return spine(y)*at - 55*follow*(1-ease(y,322,614))
 }
 for(let c of [ink,fur]){
  path('M74 679Q188 752 164 592T'+(156+z)+' 467',null,c,c===ink?54:42)
 }
 path('M139 582l48 -6 M135 548l44 -5 M'+(132+z*.43)+' 507l43 4',null,sienna,12);
 function body(inner){
  let s='';
  for(let d of [-1,1])for(let j=0;j<=96;j++){
   let y=d<0?310+j*4:694-j*4;
   let w=inner?35+33*ease(y,470,610):66+42*ease(y,404,581)+29*sin(PI*clamp((y-560)/142));
   s+=(s?'L':'M')+(ax(y)+w*d)+' '+y
  }
  path(s+'Q0 728 '+(ax(694)-(inner?68:108))+' 694Z',inner?cream:fur,inner?null:ink,6)
 }
 body(false);body(true);
 for(let d of [-1,1]){
  let a=(ax(542))*d;
  move(0,0,0,d,1);
  path('M'+(54+a)+' 531 Q'+(45+a)+' 584 31 688Q64 720 84 690L'+(93+a*.62)+' 565',fur,ink,5);
  move(a*.68,0);path('M57 551l31 9 -33 9M49 583l34 10 -36 8',sienna);end();
  frame(11,658,84,67,31,cream,ink,6);path('M36 717L36 704 M62 719L62 706',null,ink,4);end()
 }
 move(ax(377),378+nod*.48,.13*sin(10*t)*follow);
 frame(-76,-11,152,30,14,'#df2636',ink,5);
 oval(0,25,19,19,'#ffcf32');oval(-4,20,6,6,cream);oval(0,31,6,5,ink);end();
 let bounce=sin(PI*clamp((t-6.29)/.48));
 kitten(ax(321),291+nod+5*sin(5*t)-bounce*14,-.34*follow+.12*bounce,t,.8*(1-ease(t,5,5.23))-follow,true);
 if(t>5.18&&t<5.8){
  move(89,179,-.18,1.12*sin(PI*(t-5.18)/.62));
  path('M0 0 L-8 -64 L16 -64 L11 0Z',ink);oval(6,20,9,9,ink);end()
 }
}
// Distant windows in the rain. Six lanes, five glasses.
// Each entry gives a rim-crossing frame and a lane. A miss falls to the sill.
const notes=[392,493.883,587.33,739.99,880],hues=['#41c6ff','#5dffd7','#ffbb47','#fe87aa','#bc9eff'];
const score=[[15,1],[36,2],[70,2],[85,1],[100,0],[110,1],[120,2],[130,4],[145,5],[160,4],[175,2],[185,1],[195,3],[205,1],[215,2],[237,2]];
let plays=null,night;
function positionAt(t,alt){
 if(plays!==null){
  for(let i=plays.length-1;i>=0;i--)if(plays[i][0]<=t)return plays[i][1];
  return 314
 }
 return 314-88*ease(t,1.52,2.08)+88*ease(t,5.96,6.42)-(alt?0:88*ease(t,6.55,7.05))
}
function hits(alt){
 return score.map(([f,l])=>{
  let x=50+88*l,j=[0,1,2,2,3,4][l],ok=j!==2||abs(positionAt(f/30,alt)-x)<35;
  return {t:(ok?f:f+4)/30,rim:f/30,x,j:ok?j:-1,freq:ok?notes[j]:0}
 })
}
function nightscape(){
 if(night)return night;
 night=layer();
 on(night,()=>{
  let r=rng(8772);
  rect(0,0,540,960,line(0,0,0,785,'#040a1d','#10243b','#0b4056','#171633'));
  rect(0,0,540,740,glow(102,399,423,'#216c8392','#02528700'));
  for(let i=0;i<22;i++){
   let x=i*33-65,y=220+r()*255;
   rect(x,y,60,770-y,line(x,y,x+56,y+150,'#081727','#0e2540'));
   for(let j=0;j<23;j++)for(let l=0;l<3;l++)if(r()<.28){
    let u=x+6+16*l,v=y+j*19+8,c=r()<.35?'#ffa963':'#61bcca';
    rect(u,v,8,10,c+'36');oval(u,v,24,24,glow(u,v,23,c+'44',c+'00'))
   }
  }
  for(let j=0;j<116;j++){
   let x=r()*540,y=r()*210+380,a=r()*16+3,c=['#ffac4d','#ff496c','#0083da','#36efe0'][j%4];
   oval(x,y,a*2,a*2,glow(x,y,a*2,c+'69',c+'00'));oval(x,y,a,a,c+'33')
  }
  for(let i=0;i<780;i++){
   let x=r()*540,y=r()*720,k=r()**4*3;
   oval(x,y,k,k*1.7,'#0210275e');oval(x,y+k,k*.66,k*.47,'#6bdbff53')
  }
  rect(0,0,W,742,line(0,0,0,762,'#01122a43','#04122963','#000a1dcc'));
  rect(0,741,W,219,line(0,740,0,950,'#0d2a40','#0f1b30','#020b19'));
  rect(0,742,W,2,'#b6f4ff83');
  for(let i=0;i<614;i++)rect(r()*540,744+217*r(),r()*50,r()*2,'#9fffff0d')
 });
 return night
}
function rim(x,y,w,h,c,l){
 g.strokeStyle=c;g.lineWidth=l;g.beginPath();g.ellipse(x,y,w,h,0,0,T);g.stroke()
}
function glass(x,j,t,events){
 let c=hues[j],last=events.filter(e=>e.t<=t&&e.j===j).at(-1);
 let dt=last?t-last.t:10,f=exp(-(j===2&&t>7?2.2:4.5)*dt),v=sin(53*dt)*f;
 let fill=[41,68,97,122,152][j];
 move(x,760,0,1+.04*v,1-.045*v);
 oval(0,7,63,13,glow(0,0,59,c+'74',c+'00'));
 rect(-38,0,76,201,line(0,0,0,189,c+'54',c+'00'));
 for(let l=0;l<11;l++)rect(-31+6*sin(l*18+t*2),36+l*11,23+18*sin(l*3.1),1.6,c+'4a');
 g.translate(0,-204);
 if(f>.002){
  oval(0,29,158,230,glow(0,45,158,c+Math.floor(191*f).toString(16).padStart(2,'0'),c+'00'))
 }
 let outline='M-38 0L-33 187C-32 205 32 205 33 187L38 0';
 path(outline,line(-38,0,38,0,'#a8faff77','#15457560','#040e1a72','#194a6963','#c8faff8a'),'#c5faffc7',2);
 rim(0,188,32,9,c+'cc',3);
 move();g.clip(new Path2D(outline));
 rect(-40,fill,80,190-fill,line(0,fill,0,194,c+'cb',c+'45',c+'7e'));
 oval(0,fill,37,7+2*v,c);rim(0,fill,36,7,'#ffffffc9',1.4);
 for(let l=0;l<7;l++)oval(24*sin(315*l+j),fill+7+(l*33+151-t*12)%(175-fill),l%2+1,l%2+1,'#f9ffff77');
 path('M-31 7L-26 177 M26 18L24 81',null,'#e8ffff8b',3.5);
 path('M-24 8L-20 63 M30 92L26 175',null,'#ffffff67',1.4);end();
 oval(0,0,38,8,'#83ecff25');rim(0,0,38,8,j===2?'#ffe89b':'#d1ffff',j===2?4:2.4);
 if(f>.007){
  move();g.globalAlpha=f;
  oval(0,0,38,10,'#fffdea');
  rect(-37,-202,74,205,line(0,-202,0,0,c+'00',c+'93'));
  oval(0,fill,34,8,'#fffdfa');rim(0,-43*dt,40+dt*94,8+dt*38,c,3);
  for(let k=0;k<11;k++){
   let u=sin(k*14.7)*dt*138,h=(282+sin(5*k)*115)*dt-460*dt*dt;
   oval(u,-h,4,6,'white',k)
  }end()
 }
 end()
}
function rain(t,alt){
 g.drawImage(nightscape(),0,0,W,H);
 let r=rng(666);
 for(let i=0;i<160;i++){
  let x=r()*540,y=(r()*750+t*(341+r()*544))%727;
  path('M'+x+' '+y+'l-3 17',null,i%7?'#a5dcff28':'#7aedff54',r()*.9+1)
 }
 let list=hits(alt),mid=positionAt(t,alt);
 // A small pair of brass stops remains in view when the cup slides.
 frame(203,807,134,8,4,'#f5af5361');oval(mid,811,8,8,'#ffd887');
 for(let j of [0,1,3,4,2])glass([50,138,mid,402,490][j],j,t,list);
 for(let e of list){
  let a=t-e.rim,x=e.x;
  if(a>=-.8&&t<e.t){
   let u=1+a/.8,y=50+506*u*u;
   move(x,y,0,.79+.24*u);
   let c=hues[[0,1,2,2,3,4][(e.x-50)/88]];
   oval(0,-4,54,74,glow(0,-4,56,c+'86',c+'00'));
   rect(-1,-131,2,119,line(0,-135,0,-13,c+'00',c+'c4'));
   path('M0 -36C1 -23 16 -11 16 1A16 16 0 0 1 -16 1C-16 -11 -1 -23 0 -36',line(0,-33,0,16,c+'33',c,'#fffdda'),'#efffff',2.5);
   oval(-6,-3,3,7,'white',.26);end()
  }
  if(e.j===-1&&t>=e.t&&t<e.t+.68){
   let d=t-e.t;
   move(x,754);
   oval(0,0,151,106,glow(0,0,136,'#f492375e','#ffa33a00'));
   g.globalAlpha=1-ease(d,.25,.68);
   for(let h=0;h<3;h++)rim(0,0,14+183*d+9*h,4+22*d+h*2,'#ffd58b',2);
   for(let l=-4;l<=4;l++)oval(l*75*d, min(0,d*(784*d-386-128*sin(l*41))),5,8,'#ffdfac',l);
   end()
  }
 }
 let slide=plays===null?max(exp(-(((t-1.8)/.47)**4)),exp(-(((t-6.26)/.37)**4)),alt?0:exp(-(((t-6.81)/.32)**4))):0;
 if(slide>.002){
  move(mid,689);g.globalAlpha=slide;
  rim(0,0,25,25,'#ffdf9d',3);oval(0,0,13,13,'#fff7d1');end()
 }
 grain(.45)
}
// A / B share exactly the same move. Only A's release time changes.
const distance=(a,b)=>Math.hypot(b.x-a.x,b.y-a.y);
function strain(a,b,seconds){return Math.pow(distance(a,b)/370,2)+.11*seconds}
function demoHands(t,alt){
 let u=ease(t,2.52,5.87),v=ease(t,5.01,6.94);
 let a={x:166-91*u,y:555-15*u+12*sin(3*t)};
 let b={x:276+162*u-125*v,y:565-35*u-94*v+10*cos(3*t)};
 let release=alt?6.17:4.80;
 return {a,b,start:2.54,release}
}
function breakAt(alt){
 for(let k=77;k<=190;k++){
  let t=k/30,{a,b,start,release}=demoHands(t,alt);
  if(t>=release)return null;
  if(strain(a,b,t-start)>=1)return t
 }
 return null
}
let manualFlow=null;
function sceneState(t,alt){
 if(manualFlow)return manualFlow;
 let h=demoHands(t,alt),snap=breakAt(alt);
 h.snap=snap;
 if(snap!==null&&t>=snap)h.origin=demoHands(snap,alt);
 return h
}
function gleam(x,y,r,phi){
 move(x,y,phi,r);path('M0 -1.5Q.05 -.08 1 0 Q.06 .08 0 1.5Q-.06 .08 -1 0 Q-.05 -.08 0 -1.5','#fffcde');end()
}
let velvet;
function theatre(t){
 if(!velvet){
  velvet=layer();
  on(velvet,()=>{
   rect(0,0,540,960,line(0,0,0,960,'#100b21','#241537','#142346','#070f25'));
   let r=rng(891);
   for(let j=0;j<3;j++){
    let x=[472,11,265][j],y=[536,321,974][j],c=['#1262ce','#b72064','#024b82'][j];
    oval(x,y,412,471,glow(x,y,390,c+'67',c+'00'))
   }
   for(let j=0;j<110;j++){
    let x=540*r(),y=r()*960,u=r()**5*22+1;
    oval(x,y,u,u,j%2?'#ffa99e13':'#66e8f614')
   }
  })
 }
 g.drawImage(velvet,0,0,540,960);let r=rng(9847);
 for(let j=0;j<100;j++){
  let x=r()*540,y=(r()*960+1920-t*(9+11*r()))%960,u=.56+.42*sin(t*2+34*j);
  if(j%12===1)gleam(x,y,u*5,.4);else oval(x,y,u*1.7,u*1.7,'#ffd2c49e')
 }
}
// Parametric lobes meet at a variable waist. Surface bands stay inside the same outline.
function membrane(x,y,d,r,p,t,angle){
 move(x,y,angle);
 let half=d/2,w=half+r,k=r*.552,neck=r*(1-.96*p),q=half*.47;
 let edge='M0 '+(-neck);
 edge+='C'+q+' '+(-neck)+' '+q+' '+(-r)+' '+half+' '+(-r);
 edge+='c'+k+' 0 '+r+' '+(r-k)+' '+r+' '+r+'s'+(k-r)+' '+r+' '+(-r)+' '+r;
 edge+='C'+q+' '+r+' '+q+' '+neck+' 0 '+neck;
 edge+='C'+(-q)+' '+neck+' '+(-q)+' '+r+' '+(-half)+' '+r;
 edge+='c'+(-k)+' 0 '+(-r)+' '+(k-r)+' '+(-r)+' '+(-r)+'s'+(r-k)+' '+(-r)+' '+r+' '+(-r);
 edge+='C'+(-q)+' '+(-r)+' '+(-q)+' '+(-neck)+' 0 '+(-neck)+'Z';
 let colors=['#ffe6ac','#eb79af','#6ddded','#7479ff','#f980db','#64ffe9','#ffdfb0'];
 let coat=grad(g.createConicGradient(t*.69,0,0),colors);
 move();g.shadowBlur=D*21;g.shadowColor='#9ddeff';path(edge,'#7d4e9638',coat,4);end();
 move();g.clip(new Path2D(edge));
 rect(-w,-r,w*2,r*2,line(0,-r,0,r,'#ffeba194','#ed5cd348','#16145512','#080e3564','#66ecff90'));
 for(let side of [-1,1]){
  move(half*side,0,0,side,1);
  oval(0,0,r,r,glow(0,0,r,'#53125000','#5feaff04','#639df411','#e09aff27','#92fff746','#92fff700'));
  for(let u=0;u<8;u++){
   let z=.82+.082*sin(2*t+u*.21+side);
   g.beginPath();g.ellipse(0,r*.04,r*(z+u*.016),r*(.78+u*.02),.28*sin(t),-.6,1.55);
   g.lineWidth=2.4;g.strokeStyle=colors[(u+2)%6]+'66';g.stroke()
  }
  end()
 }
 for(let j=0;j<11;j++){
  move(0,0,0,1,1-j*.013);g.globalAlpha=.22-j*.018;
  path(edge,null,coat,7);end()
 }
 move(-half,0,0,r);
 path('M-.87 -.29Q-.69 -.93 .03 -.91Q-.4 -.78 -.52 -.56L-.57 -.6Q-.79 -.43 -.87 -.29','#fffadcce');
 oval(-.85,-.12,.033,.117,'#fffddeae',.13);end();
 move(half,0,0,r);
 path('M.21 -.86 Q.64 -.77 .81 -.38L.64 -.3Q.53 -.55 .19 -.7Z','#ffe8ec8c');
 path('M.17 -.85L.15 -.7L.068 -.71L.07 -.86Z','#f8fffc98');
 path('M.32 .81 Q.73 .6 .88 .17Q.88 .68 .32 .81','#f4ffffd4');end();
 end();
 path(edge,null,'#fffef2ab',1.7);
 gleam(-half-.63*r,-.76*r,8+3*sin(t*5),.42);
 gleam(half+.8*r,.56*r,5+2*sin(t*6),.64);
 end()
}
function hand(x,y,side,pressed,seen){
 // Fingertips approach from opposite edges.
 let cold=side===1;
 let rimColor=cold?'#65eeff':'#ff8a83';
 move(x,y,-side*.39,side,1);
 let contour='M-46 388C-26 282 -36 145 -33 52 C-33 -9 30 -17 32 48 L34 190 Q66 195 72 231 Q115 238 117 289 Q159 307 186 462L260 822L-87 822Z';
 path(contour,cold?line(-44,100,93,100,'#ffdfa8','#ed927a','#c35b7e','#561d59'):line(-44,100,93,100,'#ffba86','#c2584b','#973b51','#581438'),rimColor,3);
 path('M-22 41 C-21 11 20 11 21 36L21 78 Q2 93 -22 77Z',cold?line(0,20,0,85,'#ccedf4','#3eb7cf','#1a669e'):line(0,20,0,85,'#ffd0ae','#f36967','#aa304e'),'#ffeaccab',2);
 path('M-14 46Q-14 32 -4 30',null,'#fffce9cc',4);
 path('M-19 123Q0 134 20 128M-11 139L12 142M34 190Q32 221 34 237',null,'#3f14445b',3);
 path('M-28 71L-24 190',null,'#ffd1959e',3);
 if(pressed){
  oval(0,5,75,75,glow(0,5,75,rimColor+'cb',rimColor+'00'));
  oval(0,3,20,6,'#ffffe6')
 }
 end()
}
function shower(origin,t){
 let r=rng(918),x=(origin.a.x+origin.b.x)/2,y=(origin.a.y+origin.b.y)/2-90;
 move(x,y);
 let f=1-ease(t,0,.38);
 if(f){move();g.globalAlpha=f;oval(0,0,388,344,glow(0,0,333,'#fbfeff','#8dcbff00'));rim(0,0,48+t*890,27+t*620,'#ffffffa6',5);end()}
 for(let i=0;i<115;i++){
  let k=r()*T,u=90+r()*336,dx=(i%2?1:-1)*(130+r()*42)+u*cos(k)*t,dy=u*sin(k)*t+253*t*t,rad=1+7*r(),s=rad*(1-ease(t,.16+r()*.9,1.82));
  oval(dx,dy,s,s,i%2?'#ffe3c8cc':'#b2ebffbb');oval(dx-1,dy-1,.49*s,.49*s,'#fff')
 }
 end()
}
function transfer(t,alt){
 theatre(t);
 let h=sceneState(t,alt),{a,b,start,release,snap}=h;
 let both=t>=start&&t<release,done=t>=release,burst=snap!==null&&t>=snap;
 let u=Number.isFinite(start)?ease(t,start,start+.27):0,letgo=Number.isFinite(release)?ease(t,release,release+.53):0;
 let off=manualFlow?(Number.isFinite(start)?1:0):ease(t,1.30,2.54);
 let strainVal=both?clamp(strain(a,b,t-start)):0;
 let v=manualFlow?1:ease(t,0,1.55);
 let s=done?t-release:0;
 let dx=(b.x-a.x)*u*(1-letgo),dy=(b.y-a.y)*u*(1-letgo);
 let l=Math.hypot(dx,dy);
 let rad=(53+77*v)/(1+.00188*l)+sin(t*4)*2;
 if(done&&!burst)rad=min(rad,532-b.x);
 let recoil=done?sin(15*s)*exp(-3*s)*28:0;
 let cx=lerp(a.x,b.x,letgo)+dx*.5,cy=lerp(a.y,b.y,letgo)+dy*.5-rad+recoil;
 if(manualFlow&&!off){rim(368,526,28+3*sin(t*7),28+3*sin(t*7),"#7cf6ff",3);oval(368,526,14,14,"#7cf6ff8a")}
 if(!manualFlow&&!done&&t<start){cx+=sin(3*t)*5}
 let gone=burst?.25*sin(PI*ease(t,snap,snap+1.48)):0;
 let retreat=done?ease(t,release,release+1.05):0;
 if(burst){
   a={x:lerp(h.origin.a.x,142,ease(t,snap,snap+1.48)),y:548};
   b={x:lerp(h.origin.b.x,392,ease(t,snap,snap+1.48)),y:548};
   retreat=0;
 }
 
 if(retreat<1)hand(a.x-87*retreat,a.y+429*retreat+321*gone,-1,!burst&&!done);
 if(off>0&&gone<1)hand(b.x+205*(1-off),b.y+420*(1-off)+321*gone,1,t>=start&&!burst);
 if(burst){
  let dt=t-snap;
  shower(h.origin,dt);
  for(let q of [0,1]){
   let age=dt-.68-q*.27;
   if(age>0){
    let r=6+34*ease(age,0,.62)+2*sin(9*age),pt=q?b:a;
    membrane(pt.x,pt.y+321*gone-r-124*(1-ease(age,0,.44)),0,r,0,t,0)
   }
  }
 }
 else{
  let pinch=done?(1-letgo)*clamp(strain(a,b,release-start)):strainVal;
  membrane(cx,cy,l,rad,pinch,t,Math.atan2(dy,dx));
  if(done&&s>.43)for(let j=0;j<7;j++){
   let k=PI*1.1+j*PI*.14;
   gleam(cx+166*cos(k),cy+166*sin(k),7*ease(s,.43,.74)*(.8+.2*cos(t*9+j)),k)
  }
 }
 grain(.39)
}
