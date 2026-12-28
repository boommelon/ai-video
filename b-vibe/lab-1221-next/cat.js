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
