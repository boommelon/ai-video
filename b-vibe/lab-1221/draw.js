'use strict';
const cv=document.querySelector('canvas'), W=540,H=960,D=cv.width/W,durations=[11,7,8];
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
const contact=[
[[0,-116],[.24,-58],[.49,7],[.73,69],[1,132],[1.24,197],[1.5,261],[1.75,325],[2,389],[2.26,453],[2.53,517],[2.8,580],[3.12,658],[3.52,761],[3.92,880],[4.31,1006],[4.71,1132],[5.10,1255],[5.52,1358],[5.94,1360],[6.9,1288],[7.38,1220],[7.82,1221],[8.54,1300],[9.2,1380],[9.86,1460],[10.52,1540]],
[[0,0],[.46,113],[.94,226],[1.42,339],[1.9,452],[2.38,565],[2.86,678],[3.34,791],[3.86,886],[4.44,958],[5.07,1024],[5.77,1082],[6.47,1140],[7.18,1198],[7.82,1220],[8.54,1300],[9.2,1380],[9.86,1460],[10.52,1540]]
];
// With no return she waits in place. No new red contacts until the shared restart.
const stop=contact[0].slice(0,20).concat(contact[0].slice(23).map(([t,y])=>[t,y+139]));
function gait(j,t,f,alt){
 let a=j===0&&alt?stop:contact[j], prev=[-.5,a[0][1]-(f?55:0)],next,begin;
 for(let k=f;k<a.length;k+=2){if(a[k][0]>t){next=a[k];begin=a[k-1][0];break}prev=a[k]}
 let p=next?ease(t,max(begin,next[0]-.52),next[0]):0;
 return [next?lerp(prev[1],next[1],p):prev[1],sin(PI*p)]
}
let road;
function pavement(){
 if(road)return road;
 road=layer(540,1536);
 on(road,()=>{let r=rng(111);
 rect(0,0,540,1536,line(0,0,540,0,'#39454c','#52606a','#404d53'));
 for(let i=-1;i<9;i++){
  let y=192*i;
  path('M -1 '+y+'l 550 0 0 102 -550 0Z',line(0,y,0,y+108,'#b3b7af','#ced0c0','#c4c4b4'));
  for(let j=0;j<2100;j++){let x=r()*540;oval(x,y+(j%2?102:0)+(r()-.5)*r()*15,1+r()*6,r()*1.6,'#37495152')}
 }
 for(let i=0;i<28500;i++){let x=r()*540,y=r()*1536;oval(x,y,r()*3,r()*1.5,r()>.33?'#23334635':'#fff6da36')}
 for(let i=0;i<16;i++){move(r()*540,r()*1536,r()*6,.55+r());
 path('M-5 26Q-4 5 9 -19M-3 14Q-25 -2 8 -19Q21 5 -3 14',i%2?'#dda54a':'#c47636','#785331',1);path('M-3 15L6 -13',null,'#f2ce78',1);end()}
 });return road
}
function shoe(x,y,j,f,z,h,age,turn){
 let red=!j;
 move(x,y,turn+(f?1:-1)*.105,(f?-1:1)*z,z);
 let base='M-28 -25C-29 -57 -14 -70 4 -68C26 -67 32 -44 29 -21Q24 22 25 46C25 69 -22 70 -22 49Q-22 16 -28 -25Z';
 move(-5-h*12,8+h*20);g.shadowColor='#172120bd';g.shadowBlur=8*D;path(base,'#14162085');end();
 move(0,-6*h,0,1+h*.055);
 path(base,red?'#ffebca':'#1c1715','#241e20',3.5);
 move(0,0,0,.925,.94);
 path(base,red?line(-25,0,28,0,'#801420','#df382a','#fa4a2d','#9c1f1e'):line(-25,0,26,0,'#221b1e','#5d3930','#71483b','#291d20'));
 oval(4,-45,19,15,glow(6,-48,21,'#fff4d347','#ffdbc800'));
 path('M-24 -38Q0 -28 26 -38',null,red?'#ffcbb5':'#3a2320',2);
 path('M-23 -42Q0 -32 26 -42',null,'#f4dbad90',1);
 oval(1,26,20,29,'#211b1e');
 for(let u=0;u<3;u++)path('M-12 '+(-21+u*8)+'l24 5m0 -5l-24 5',null,red?'#fff0ce':'#251817',red?3.4:2.5);
 if(red){path('M0 0C-38 -15 -21 14 0 0C37 -16 24 15 0 0M-2 1L-13 14M2 0L13 11',null,'#fff1d7',3)}
 else if(age>0){move();g.globalAlpha=age;path('M-19 -48l11 -6m1 7l9 -5M13 -40l7 -5M-18 -26q14 4 32 1M-19 -30q14 4 38 0',null,'#ecd6b379',1.8);end()}
 // Cuff and foreshortened shin
 oval(1,29,17,23,red?'#f4dfbc':'#393033');
 path('M-17 26Q0 18 19 27L21 74Q4 90 -19 78Z',red?'#f8e9d0':'#292634');
 path('M-23 46Q-4 54 23 43L26 85Q5 105 -27 85Z',red?line(-20,0,25,0,'#263a51','#5c7991','#344864'):line(-20,0,25,0,'#24252e','#44434a','#23232c'));
 path('M-24 54Q2 61 23 52',null,red?'#9fb0b5':'#70665a',2);
 end();end();end()
}
function street(t,alt){
 let age=ease(t,2.9,4.2),p=[0,1].map(j=>[0,1].map(f=>gait(j,t,f,alt)));
 let cam=0;
 for(let v=-4;v<=4;v++)for(let j of [0,1])for(let f of [0,1])cam+=gait(j,max(0,t+v*.057),f,false)[0]/36;
 cam-=12*ease(t,5.02,5.97)*(1-ease(t,6.12,7.35));
 move(270,465,-.1+age*.18,1.27);let tile=(cam+998)%1536-768;
 for(let k=-1;k<=1;k++)g.drawImage(pavement(),-270,tile+1536*k,540,1536);
 for(let j of [0,1]){
  let z=j?1.09:lerp(.59,.96,age);
  let x=(j?111:-107)+(j?-1:1)*ease(t,6.4,8)*21;
  for(let f of [0,1]){
   let [d,h]=p[j][f],y=cam-d;
   let turn=!j&&!alt?ease(t,5.72,6.55)*(1-ease(t,7.64,8.4))*.52:0;
   shoe(x+(f?44:-44)*z,y,j,f,z,h,age,turn);
  }
 }
 end();
 move();g.globalCompositeOperation='multiply';g.globalAlpha=.55-.25*age;rect(0,0,W,H,line(80,0,450,950,'#ffe4b0','#feb97d'));end();
 // A canopy between two ages.
 let r=rng(147),s=1450*(t-3.53);
 if(abs(s)<1400){move(260,460+s,-.38);for(let i=0;i<205;i++)oval(r()*1040-520,r()*400-200,14+70*r(),10+35*r(),i%7?'#20333064':'#ffd77f57');end()}
 rect(0,0,W,H,line(0,0,0,960,'#101924e8','#17202605','#0d192000','#1724331f','#152132d9'));
 let caption= t<3.5?'爸，等等我。':'二十多年后';
 move();g.globalAlpha=t<3.5?1-ease(t,2,2.76):ease(t,3.55,3.9)*(1-ease(t,5.05,5.7));words(caption,270,116,34,'#fff8e2');end();
 grain(.88)
}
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
 let blink=1-.97*max(...[.61,4.26,5.76,6.64].map(h=>exp(-((t-h)**2)/.0026)));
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
  let u=gaze*10;
  oval(u,2,live?(t>5.52?26:22):20,28,'#251c2e');
  oval(u-9,-10,7,7,'white');oval(u+9,10,3,3,'#9bf3df');end();
  move(0,0,0,d,1);
  oval(97,35,13,7,'#f56949');
  path('M79 42L145 28M82 51L141 59',null,ink,3);
  path('M114 -7Q83 2 118 9M117 16Q82 22 120 29',sienna);
  end()
 }
 path('M-12 18 Q0 14 12 18 Q12 24 0 30 Q-12 24 -12 18','#e56660',ink,4);
 path('M0 30 Q-5 49 -21 38 M0 30 Q6 49 21 38',null,ink,4);
 if(t>6.12&&live)path('M-8 45Q-3 71 8 45','#ef6b77',ink,3);
 end()
}
let dragPath=[];
function flyX(t){
 if(dragPath.length&&t>=dragPath[0][0]){
  let i=dragPath.length-1;while(i>0&&dragPath[i][0]>t)i--;
  return dragPath[i][1]
 }
 return curve(t,[[0,315],[1.28,289],[1.88,380],[2.31,418],[2.88,83],[3.61,420],[4.06,176],[4.64,355],[5.53,409],[6.33,327],[7,270]])
}
function bug(x,y,t){
 move(x,y+.0,sin(t*13)*.25,1.1);
 for(let d of [-1,1])oval(12*d,-11,9,14+6*sin(109*t),'#e4fff7',-.5*d);
 oval(0,1,15,14,ink);oval(0,-3,9,8,'#363343');oval(-5,-6,4,4,'white');oval(4,-6,3,4,'white');
 end()
}
function sway(t,alt){
 if(alt)return 0;
 let v=0;for(let i=0;i<10;i++)v+=flyX(t-.085-i*.014)-270;
 return clamp(v/10,-169,169)*ease(t,1.93,2.49)*(1-ease(t,3.84,4.63))*.89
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
  let n=min(row,lastRow+3),at=.54+((lastRow+n)*.5-120)*4.2/660;
  at-=max(0,at-3.56)*1.15/2.15;on(exposed,()=>{move();g.beginPath();g.rect(0,lastRow,W,n-lastRow);g.clip();pose(at,alt);end()});
  lastRow=n;
 }
 return row
}
function booth(t,alt){
 let row=studioRow(t,alt),out=ease(t,4.17,4.94),x=flyX(t),y=curve(t,[[0,214],[1.2,123],[2.3,435],[2.86,518],[3.6,641],[4.25,693],[4.86,518],[6.12,431],[7,293]])+12*sin(19*t);
 rect(0,0,W,H,'#c94134');
 for(let k=-2;k<12;k++)rect(k*58,0,58,H,line(k*58,0,k*58+58,0,'#842137','#c83b32','#972334'));
 rect(0,0,W,H,line(0,0,0,H,'#29052485','#ef532900','#2b0317a6'));
 if(out>0){
  move(270,480,0,1.1);g.beginPath();g.rect(-266,-430,532,860);g.clip();g.translate(-270,-480);
  rect(0,0,W,H,'#e7a55f');for(let i=0;i<15;i++)rect(0,i*80,W,37,'#e1924c');
  end();
 }
 let a=out*(-.137+.065*sin((t-4.63)*14)*exp(-4*max(0,t-4.68)));
 move(270-63*out,480-67*out,a,1-.27*out);g.translate(-270,-480);
 move();g.shadowColor='#2d1422b3';g.shadowOffsetY=14*D;g.shadowBlur=23*D;
 frame(21,38,498,875,15,'#fff2d2',ink,5);end();
 words('坐 好 ，别 动',270,94,32,ink,900);
 for(let u of [85,450]){move(u,78,0,1.1);path('M-18 0Q-2 -2 0 -18Q3 -3 18 0Q3 3 0 18Q-2 2 -18 0','#e84638');end()}
 move();g.beginPath();g.rect(43,120,454,660);g.clip();
 if(row<780)pose(t,alt);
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
  move();g.beginPath();g.roundRect(164,797,212,101,46);g.clip();move(270+sway(t,alt)*.43,857,-sway(t,alt)*.0014,.5);kitten(0,0,0,t,(x-270)/175,true);end();end();
  oval(126,840,10,10,'#ee3925');end()
 }
 if(u<1){move();g.globalAlpha=1-u;
 for(let d of [0,1,2]){move(178+d*90,846,d*.26-.2);oval(0,1,14,10,sienna);for(let k=-1;k<2;k++)oval(k*12,-14+k*k*4,5,7,sienna);end()}
 end()}
 end();
 if(t>4.5){
  let f=ease(t,4.52,5.23);
  move(670-245*f,825-141*f+6*sin(9*t),-.33,.93);
  frame(-86,53,180,386,74,fur,ink,6);oval(-7,142,53,99,cream);
  kitten(0,0,.14*sin(6*t),t,-1,true);
  for(let d of [-1,1])frame(-20+d*76,69,53,104,26,cream,ink,6);
  end()
 }
 bug(x,y,t);
 let flash=exp(-((t-4.133)**2)/.0027);move();g.globalAlpha=flash;rect(0,0,W,H,'#fffadd');end();
 grain(.56)
}
// The flow is mapped through a deforming set of cross sections. The image
// drawn into the lookup is never composited into the shot.
function profile(data){
 let s=layer(220,656,1);on(s,()=>path(data,'white'));
 let a=s.getContext('2d').getImageData(0,0,220,656).data,rows=[];
 for(let y=0;y<656;y++){
  let lo=220,hi=0;for(let i=0;i<220;i++)if(a[(y*220+i)*4+3]>90){lo=min(lo,i);hi=i+1}
  rows.push(hi?[lo,hi]:[0,0])
 }
 return rows
}
const spine=profile('M0 12C51 15 78 81 82 145 C85 206 72 252 67 295 Q62 357 42 407 C25 463 20 505 15 540 Q13 554 21 568 L0 578Z');
const fluke=profile('M0 508Q16 526 32 534 C101 544 129 576 151 634 Q120 603 75 600 Q27 598 6 576L0 587Z');
const pec=profile('M60 185 C83 178 98 191 127 222 Q158 254 159 264Q172 276 172 286Q187 303 186 312 Q202 340 206 368 Q196 369 184 358 C158 346 113 281 83 260 Q58 241 60 185Z');
const mote=layer(40,40,1);
on(mote,()=>{rect(0,0,40,40,glow(20,20,20,'#ffffff','#79ffe5ab','#00d9ff48','#137aff17','#085aff00'));oval(20,20,2.8,2.8,'#eeffff')});
const ions=(()=>{let a=[],r=rng(403);for(let i=0;i<48000;i++)a.push([r()*978-215,r()*1550-330,r(),r(),T*r()]);return a})();
function animal(cx,cy,sc,t,rot,amt){
 let cs=cos(rot),sn=sin(rot),rows=[];
 for(let i=0;i<656;i++){
  let [bl,bh]=spine[i],[pl,ph]=pec[i],[fl,fh]=fluke[i];
  let bend=sin(t*1.98-i*.009)*((i/651)**1.63)*97;
  let p=.92+.08*cos(t*1.8-i*.007),tail=.94+.09*cos(t*2.37-5);
  rows.push([bend,bh,pl*p,ph*p,fl*tail,fh*tail])
 }
 return {cx,cy,sc,t,cs,sn,rows,amt}
}
function divert(p,a){
 let {cx,cy,sc,t,cs,sn,rows,amt}=a;
 let v=((p[1]-cy)*cs-(p[0]-cx)*sn)/sc;
 if(v<0||v>=656)return;
 let [bend,b,lo,hi,f,h]=rows[floor(v)];
 let u=((p[0]-cx)*cs+(p[1]-cy)*sn)/sc-bend,d=u<0?-1:1,w=abs(u);
 if(w>335)return;
 function around(l,r){
  if(r<=l)return;
  let m=(r+l)*.5,side=w>=m?1:-1;
  if(l<1){m=0;side=1}
  let dist=abs(w-m),span=side>0?r-m:m-l;
  // Compressed bright bands at the stagnation line, dispersed into the wake.
  let reach=span*1.07+9,offset=span/(1+dist/reach);
  w+=amt*side*offset;
  let close=exp(-dist/(span*.48+8));
  p[2]+=close*amt*(v>508?1.72:1.12);
 }
 if(h>0){around(f,max(h,b))}
 else if(hi<=b+1||lo<b+3)around(0,max(b,hi));
 else{around(0,b);around(lo,hi)}
 let diff=(d*w-u)*sc;
 p[0]+=cs*diff;p[1]+=sn*diff
}
function tide(t,alt){
 let pull=ease(t,.1,3.48),zoom=1+2.67*(1-pull)**2;
 let travel=44*t+236*max(0,t-5.45)**1.65,cy=305-travel;
 let ax=314-19*t+6*sin(t*1.45),ay=cy;
 let x2=415+17*cos(t*2.1)-16*max(0,t-4),y2=1510-220*t-165*max(0,t-5.7)**2;
 let rotation=.075+.03*sin(t*1.4);
 let whale=animal(ax,ay,1,t,rotation,alt?0:ease(t,-.5,1.32));
 let calf=animal(x2,y2,.409,t*1.42,-.071+.09*cos(2*t),alt?0:ease(t,2.97,4.23));
 rect(0,0,W,H,line(0,0,123,919,'#063963','#02132e','#020716','#020616'));
 move();g.globalCompositeOperation='lighter';
 let r=rng(675);
 for(let i=0;i<29;i++){
  move(375+r()*298,-50,.29+.52*r()+sin(t*.69+i)*.054);
  g.globalAlpha=.06+.2*r();
  rect(-40,0,140,940,line(-35,0,89,0,'#0777aa00','#0078a84c','#0da1d200'));end()
 }
 g.globalCompositeOperation='source-over';
 rect(0,0,W,H,line(0,0,0,865,'#01041600','#010315bc','#000417f8'));
 let focusX=lerp(ax+71,270,pull),focusY=lerp(cy+93,480,pull);
 move(270,480,0,zoom);g.translate(-focusX,-focusY);
 g.globalCompositeOperation='lighter';
 let items=[],col=['#268dd9','#32cedd','#6af9fd','#c3fffc'];
 for(let k=0;k<ions.length;k++){
  let [x0,y0,q,z,phase]=ions[k],y=(y0+1550+t*(52+51*z)+16*sin(x0*.023+t*.67))%1550-330;
  if(y<focusY-520/zoom||y>focusY+520/zoom)continue;
  let x=x0+29*sin(y*.017+x0*.019+t)+9*cos(phase+t*.49)+18*sin(y*.007-t*1.3);
  if(abs(x-focusX)>275/zoom+180)continue;
  let p=[x,y,0]; if(!alt){divert(p,whale);divert(p,calf)}
  if(abs(p[0]-focusX)>295/zoom||abs(p[1]-focusY)>504/zoom)continue;
  let band=(.53+.45*sin(x0*.038+1.8*sin(y*.012)+t*.8))**2;
  let gain=(.2+q*.7)*(.64+.36*sin(t*(2+3*z)+phase))*(.17+band*.37+p[2]*1.76);
  let radius=.38+1.4*q**4+.56*p[2];
  g.globalAlpha=clamp(gain);
  if(q>.93||p[2]>.21){
   let w=radius*(q>.986?14:7.6);
   g.drawImage(mote,p[0]-w*.5,p[1]-w*.5,w,w);
  }else{
   g.fillStyle=col[floor(q*4)];
   g.fillRect(p[0],p[1],radius,radius*(1.27+z));
  }
 }
 // A pair of bright suspended wakes with a finite lifetime.
 // Consume the same random samples so both versions retain identical foreground motes.
 if(alt)for(let k=0;k<2470*4;k++)r();
 if(!alt)for(let k=0;k<2470;k++){
  let a=r(),u=max(0,t-a*1.47),height=305-44*u-236*max(0,u-5.45)**1.65;
  let xx=314-19*u+6*sin(u*1.45)-574*sin(.075+.03*sin(u*1.4))+sin(1.98*u-5.17)*78+(r()-.5)*(55+167*a);
  let yy=height+612+48*r()+75*a;
  g.globalAlpha=(1-a)*.55*r()*pull;g.drawImage(mote,xx,yy,9,9)
 }
 end();end();
 move();g.globalCompositeOperation='lighter';
 for(let i=0;i<73;i++){
  let x=r()*605-46+31*sin(t+i),y=(r()*1100+t*(22+r()*102))%1100-60,w=14+77*r();
  g.globalAlpha=r()**3*.21;g.drawImage(mote,x-w/2,y-w/2,w,w)
 }
 end();
 rect(0,0,W,H,line(0,0,0,H,'#04143611','#04091800','#00113100','#0105188f'));
}
