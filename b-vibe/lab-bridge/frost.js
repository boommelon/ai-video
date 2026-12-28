// Colour study: the light reaching the valley comes from a strip of sunset below the clouds.
function frost(g,s,cam){
 const {sin,cos,PI,exp,abs,sqrt,min,max}=Math,{t,x,y,nodes}=s;
 const tau=2*PI;
 let seed=3071;
 function rand(){return (seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296}
 function open(x=0,y=0,r=0,w=1,h=w){g.save();g.translate(x,y);g.rotate(r);g.scale(w,h)}
 function close(){g.restore()}
 function rect(x,y,w,h,c){g.fillStyle=c;g.fillRect(x,y,w,h)}
 function fill(grad,a){a.forEach((c,i)=>grad.addColorStop(i/(a.length-1),c));return grad}
 function sky(y1,y2,...a){return fill(g.createLinearGradient(0,y1,0,y2),a)}
 function orb(x,y,r,...a){return fill(g.createRadialGradient(x,y,0,x,y,r),a)}
 function oval(x,y,w,h,c,r=0){g.beginPath();g.ellipse(x,y,w,h,r,0,tau);g.fillStyle=c;g.fill()}
 function line(q,c,e,n=1){let p=new Path2D(q);if(c){g.fillStyle=c;g.fill(p)}if(e){g.lineJoin=g.lineCap='round';g.strokeStyle=e;g.lineWidth=n;g.stroke(p)}return p}
 function star(x,y,k,c,rot=0){open(x,y,rot,k);line('M0 -1Q.06 -.09 .71 0Q.05 .12 0 1Q-.08 .1 -.71 0Q-.05 -.1 0 -1',c);close()}
 function tree(x,y,h,dark,ice){
   open(x,y,0,h/100);rect(-1,-92,2,94,dark);
   for(let i=0;i<6;i++){
     let u=-96+i*12,k=5+i*3.5;
     let b='M0 '+u+' Q'+(-k*.29)+' '+(u+14)+' '+-k+' '+(u+23)+' Q'+(-k*.69)+' '+(u+24)+' 0 '+(u+18)+' Q'+k*.55+' '+(u+23)+' '+k+' '+(u+21)+' Q'+k*.47+' '+(u+16)+' 0 '+u;
     line(b,dark);open(0,-1,0,.83,1);line(b,ice);close()
   } close()
 }
 function landscape(){
   rect(0,0,540,960,sky(0,660,'#101437','#132656','#16678a','#72bab3','#f8c186','#e37f6b'));
   oval(376,310,340,340,orb(376,310,331,'#fdb5769c','#6bf9d62c','#1aaae000'));
   for(let i=0;i<435;i++){
     let a=rand()*547,b=rand()*352,r=.12+rand()**3*1.3;
     oval(a,b,r,r,'#fff7d6a3')
   }
   // A curtain above the moon and a dark band of small clouds.
   for(let k=0;k<2;k++)for(let i=-120;i<560;i+=1.8){
     let b=172+54*sin(i*.010+k)-i*.07+33*k+1.3*rand();
     rect(i,b-162,1.9,164,sky(b-153,b,'#40ffe100','#38eec018',k?'#98ffc52e':'#b9ffef42','#98ffe800'))
   }
   oval(362,229,128,128,orb(362,229,126,'#fffec4d9','#ffdc8237','#ffdca000'));
   oval(362,229,52,52,sky(185,288,'#ffffec','#ffeeb4','#ffce84'));
   for(let i=0;i<34;i++){
     let a=rand()*670-102,b=236+rand()*130;
     open(a,b,rand()*.06-.03,rand()+.28);
     line('M-96 0 Q-84 -3 -42 -4 Q-30 -8 -11 -7 Q16 -18 32 -6 Q61 -4 80 0L13 2Z',i%3?'#ffd8a838':'#ffdac882');close()
   }
   for(let k=0;k<3;k++){
     let a=-90,b=315+78*k;
     for(let i=0;i<6;i++){
       let m=a+rand()*110+24,y=b+rand()*68-(i%3===1?58:0);
       open(m,y,0,.66+rand()*.6);
       let p=line('M-252 212L-129 117L-112 87L-101 89L-61 41L-44 45L-9 4L0 0L31 39L51 48L83 98L89 96L133 149L243 212Z',sky(0,206,['#526595','#304876','#18325a'][k],['#92a8bb','#556da4','#30426c'][k]));
       g.clip(p);
       line('M-200 135L-17 -31L54 -19L116 129L82 97L63 90L50 72L44 73L27 43L16 40L9 29L15 63L-3 19L-27 69L-22 44L-43 59L-61 82L-59 65L-76 91L-88 97L-124 131L-115 114Z',['#ffdea9','#ffb997','#849dc8'][k]);
       line('M1 4L-7 32L-4 42L-16 90L23 180L169 196L95 104L44 77L17 43L9 26L14 47Z','#23336361');close();
       a+=137
     }
   }
   rect(0,465,540,497,sky(465,740,'#25376400','#425181','#2c375c','#0d1937'));
   for(let i=0;i<135;i++){
     let a=rand()*541,b=542+rand()*150,h=14+rand()*46;
     tree(a,b,h,'#19305a','#395081');
   }
   for(let i=0;i<37;i++){
     let a=rand()*513,b=608+rand()*119,w=8+rand()*19;
     open(a,b,0,w/20);
     rect(-9,0,18,14,'#232644');line('M-12 0L-1 -10L3 -10L13 0Z','#697ead');
     for(let j=0;j<2;j++){let l=-6+j*8;rect(l,4,3,4,'#ffbd63');oval(l,5,13,13,orb(l,5,12,'#f383306e','#fa702300'))}close()
   }
   line('M0 637 Q134 692 255 754 Q371 670 540 624V960H0Z',sky(647,960,'#162346','#080d2b'));
   for(let i=0;i<60;i++){
     let a=rand()*556;tree(a,824-abs(a-268)*.36+rand()*124,70+rand()*123,'#071835','#16274b')
   }
   for(const side of [0,1]){
     open(side?540:0,560,0,side?-1:1,1);
     let edge=side?130:100;
     let clip=line('M-6 3L'+edge+' 0l-5 43 -9 14 -4 54 -13 14 -13 122 -11 6 -3 92 -53 37Z',sky(0,314,'#39466a','#121635','#090c1b'));
     open();g.clip(clip);for(let i=0;i<26;i++){
       open(rand()*edge,rand()*159);line('M0 0l14 -8 -18 142 -8 -31Z',i%2?'#15183181':'#638dc624');close()
     }close();
     for(let i=0;i<17;i++){
       let x=rand()*edge;
       line('M'+x+' 5l6 4 -3 '+(rand()*56+5)+'Z',i%2?'#9dd7f7a3':'#e7fffb9c')
     }
     open(0,0,0,edge/100,1);
     line('M-7 0Q9 -13 44 -9Q64 -6 91 -3Q107 -1 103 7Q95 21 73 13Q64 20 40 16L-9 21Z',sky(-6,19,'#fff6df','#dbedff','#7d9dde'));close();close()
   }
   tree(3,555,207,'#162444','#5278a4'); tree(18,553,125,'#173363','#85b4c8');
   tree(531,552,229,'#13294d','#6083a0')
 }
 if(!frost.bg){
   const pic=document.createElement('canvas');pic.width=1620;pic.height=2880;
   let dst=g;g=pic.getContext('2d');g.scale(3,3);landscape();g=dst;frost.bg=pic
 }
 g.drawImage(frost.bg,0,0,540,960);
 for(let j=0;j<16;j++)star((38+173*j)%532,64+(127*j)%274,3+2.5*sin(t*3+j),'#fffbcf');
 for(let j=0;j<7;j++){
   const k=31*((t*1.26+j)%7)/7;
   oval(488-.4*k+6*sin(k/7),372-1.57*k,k*.39,k*.27,'#ffe6d826');
 }
 const ink='#3c2431';
 function pup(x,y,r,scale,air,bump,head,buddy=false){
   open(x,y,r,scale*(1+.13*bump),abs(scale)*(1-.16*bump));
   const coat=buddy?'#673d39':'#f59a37', shade=buddy?'#453043':'#bb482a',white='#fff0cf';
   // Paws curl beneath the body at takeoff, forelegs stretch towards the next note.
   for(const k of [-1,1]){
     open(-5+k*10,-14,k*(.16+.73*air),1,1-.18*air);
     line('M-5 -3L-5 10C-5 15 7 15 7 10Q7 6 3 6L5 -3Z','#cc7650',ink,1.7);close()
   }
   open(-20,-18,-.16+.36*sin(19*t));
   line('M3 0C-11 1 -22 -6 -18 -18Q-10 -26 -8 -15Q-8 -9 2 -9',coat,ink,2);
   line('M-17 -10Q-22 -23 -11 -20Q-8 -19 -9 -12L-13 -14L-12 -11Z',white);close();
   line('M-20 -8C-32 -22 -16 -36 -2 -32L11 -37Q26 -36 20 -14C16 -5 -9 -3 -20 -8Z',sky(-30,-7,coat,shade),ink,2);
   line('M-14 -9Q2 -7 6 -27L20 -21Q21 -1 -14 -9',white);
   for(const k of [-1,1]){
     open(-1+13*k,-14,k*(.06+air*.96)-.2*(1-air),1,1+.05*air);
     line('M-5 -3L-5 10Q-4 14 5 13Q11 12 6 8L4 7L4 -3',white,ink,1.8);close()
   }
   open(3,-29,-.09+.18*sin(t*11)+.14*air);
   line('M5 -3Q-10 -13 -22 -10T-44 -14L-41 -6L-46 -2Q-40 1 -23 -3T4 5Z',buddy?'#03a7af':'#ff3034',ink,1.8);
   line('M-36 -10l1 8M-32 -10l1 7',null,'#ffcb82',1.6);close();
   line('M0 -37Q6 -30 22 -31L20 -22Q-1 -21 -4 -31Z',buddy?'#03babe':'#dd171e',ink,1.7);
   oval(12,-21,3.2,3.9,'#ffc332');
   open(12,-39,-.18*head-.18*air+.045*sin(t*6));
   line('M-6 -13Q-12 -25 -4 -24Q4 -24 9 -16',shade,ink,1.6);
   line('M-17 5C-22 -6 -13 -19 -6 -18Q-11 -24 -2 -20Q6 -24 12 -17Q20 -14 20 -5L26 -3C34 11 16 15 6 15Q-10 16 -17 5Z',sky(-18,13,coat,coat,shade),ink,2);
   line('M0 -17Q7 -22 10 -13L9 -5Q14 1 26 -3Q33 11 13 14Q0 19 -10 11Q6 9 6 -1Z',white);
   const shut=sin(4.38*t+(buddy?1.1:0))>.984;
   oval(13,-6,2.8,shut?.48:4,ink);if(!shut)oval(13.7,-7.4,.91,1.2,'white');
   oval(6,2,3.8,2,'#fa7e64');oval(26,-3,4,3.4,'#23162d',-.17);
   if(air>.24||t>8.5){line('M14 5q5 3 9 0q-1 8 -6 5Z','#82213b',ink,1);oval(18.7,9,2.1,2.4,'#fe7068')}
   else line('M15 5Q18 9 23 4',null,ink,1.5);
   open(-9,-14,.14+air*1.12+.13*sin(15*t));
   line('M4 1C-1 -7 -13 2 -15 12C-19 32 -1 29 3 17Q7 10 4 1Z',sky(-1,25,shade,ink),ink,1.7);
   line('M-10 10Q-8 3 -1 3',null,'#fff4bb7a',2);close();
   close();close()
 }
 // House and chimney. The front parapet masks the second dog as it wakes.
 const warm=fade(t,.23,.66);
 rect(472,384,37,68,'#743944');rect(476,382,30,53,'#b44c37');
 for(let i=0;i<5;i++)rect(472+6*(i%2),393+6*i,17,4,'#d97349');
 rect(466,380,48,12,ink);rect(465,378,48,9,'#f1eeed');
 rect(424,447,118,113,'#4c2635');
 for(let j=0;j<11;j++){
   rect(426,448+j*10,115,9,j%2?'#9f3b2c':'#b74831');
   rect(426,448+j*10,115,2,'#df7239')
 }
 oval(482,521,104,109,orb(482,521,106,'#ff982d99','#ff631300'));
 rect(432,490,29,37,'#532437');rect(435,493,23,31,sky(489,522,'#fff8a3','#ff8838'));
 rect(445,493,3,33,'#9a4635');rect(432,505,27,3,'#9a4635');rect(428,525,36,6,'#f7f2d7');
 for(let i=0;i<2;i++){
   open(429+34*i,489,0,i?-1:1,1);line('M0 0h14l-7 17 6 18H0Z','#8e152d');close()
 }
 rect(469,482,53,78,ink);rect(472,485,47,75,sky(485,556,'#ffd75b','#fff6b0'));
 let door=s.first?1-s.door:s.roof?1:1-s.friend;
 open(519,485,0,max(.01,door),1);rect(-47,0,47,75,'#194354');rect(-44,4,40,71,'#28727b');
 for(let j=0;j<3;j++)rect(-42,33+12*j,36,10,'#195767');
 oval(-23,18,11,11,ink);oval(-23,18,9,9,'#ffdb70');rect(-24,7,2,22,ink);rect(-34,17,22,2,ink);oval(-38,41,3,3,'#ffd63f');close();
 open();g.globalAlpha=.6*(1-warm);rect(425,468,115,91,'#1d1e42');close();
 line('M409 432L546 424V476L395 473Z','#3d2335');
 for(let j=0;j<4;j++){
   let a=411-j*4,b=430+j*9;
   rect(a,b,545-a,9,j%2?'#872a34':'#b33230');
   for(let k=0;k<10;k++)line('M'+(a+k*16)+' '+(b+3)+'q6 6 15 0',null,'#ff9860',1.25)
 }
 line('M398 447L407 432Q410 423 433 428L500 426Q520 420 545 423V456Q530 462 524 454Q511 461 504 453Q497 464 484 457L480 470L476 458Q449 451 436 459Q417 463 419 453Q390 466 398 447Z',sky(428,464,'#fffde8','#dfedff','#6aa3c5'));
 line('M400 471Q473 486 540 472',null,ink,2);
 for(let j=0;j<10;j++){
    let u=404+15*j,v=473+6*sin(j*.34),c=['#ffc939','#ff684b','#72ffe2'][j%3];
    oval(u,v,12,12,orb(u,v,12,c+'83',c+'00'));oval(u,v,2.6,3.2,c)
 }
 if(s.first&&t>6.79){
   // A glimpse through the window, then the first pup pushes up the snow cap.
   if(t<7.63){
     const u=fade(t,6.79,7.62);
     open();g.clip(new Path2D('M435 493H458V524H435Z'));
     pup(455-u*13,546-43*u,0,-.48,0,0,1,true);close();
     rect(445,493,3,33,'#9a4635');rect(432,505,27,3,'#9a4635')
   }
   if(t>8.33&&t<10.14){
     let bump=Math.sin(24*t)*(fade(t,8.35,8.73)*(1-fade(t,8.77,9.53)));
     let push=fade(t,9.21,9.6)*(1-fade(t,9.74,9.94));
     oval(490,377,36,40,orb(490,377,36,'#ffc46194','#ffc46100'));
     for(let j=0;j<2;j++){
       open(477+23*j,377-4*push-2*bump);
       oval(0,0,6*push,5*push,ink);oval(0,0,5*push,4*push,'#ffecbe');close()
     }
     for(let j=0;j<18;j++){
       let v=(t-8.64-(j%5)*.059)*1.3;
       if(v>0&&v<1){
         let a=490+(j%2?1:-1)*(11+v*(j+29));
         oval(a,378-(78+j*3)*v+185*v*v,2.7*(1-v),2.6*(1-v),'#fffde8')
       }
     }
   }
 }
 if(s.friend>0){
   open();g.clip(new Path2D(s.roof?'M462 375V290H538V375Z':'M466 560V482H524V560Z'));
   let a=s.roof?504:507,b=s.roof?374:556, h=s.friend;
   pup(a,b+51*(1-h)+(s.roof?10:0),0,-0.79,0,0,.15,true);close();
   if(s.roof){
     for(const a of [475,501]){oval(a,378,6*h,4*h,ink);oval(a,377,5*h,3.6*h,'#ffdfbb')}
   }
 }
 // Handwritten stave, then ice keys with brass trim.
 let points=[[100,560],...nodes.filter((b,i)=>i+1<=s.progress).map(b=>[b.x,b.y]),s.tip];
 let q='M'+points.map(v=>v.join(' ')).join('L');
 if(s.progress>0){
   line(q,null,'#112340cd',9);line(q,null,'#ffbd38',4.4);line(q,null,'#fffbc6',2.1)
 }
 for(let j=0;j<nodes.length;j++){
   let b=nodes[j],w=fade(s.progress,j+.72,j+1),dt=t-b.f/30;
   if(!w)continue;
   let a=b.x,v=b.y,pulse=dt<0?0:exp(-dt*5);
   open(a,v,0,w);
   oval(0,0,21+28*pulse,22+22*pulse,orb(0,0,20+28*pulse,dt<0?'#ffac46bb':'#fff47ed3','#ffa00600'));
   oval(0,4,11,6,'#19263c');oval(0,3,10,5,dt<0?'#bd5720':'#0f8084');
   oval(0,0,11,5,b.second?'#ff5672':dt<0?'#ffe05a':'#7bffff');oval(0,-1,9,3,'#fffedf');
   if(dt>=0 && dt<.75){
     open();g.globalAlpha=1-fade(dt,.28,.74);
     let r=17+dt*32;
     g.beginPath();g.ellipse(0,5+dt*14,r,r*.42,0,0,tau);g.strokeStyle='#ffed76';g.lineWidth=1.7;g.stroke();
     for(let k=0;k<8;k++)star(cos(k*5)*r*1.2,13+sin(k*5)*r,3+k%4,'#fff6a8',k);
     open(-14-24*dt,19+85*dt,-.2,1.08);
     line('M0 0V-20Q11 -14 9 -10L4 -12V3C1 12 -13 10 -11 4Q-8 -2 0 0Z','#ffe36c','#3b2844',1.2);close();close()
   }close()
 }
 if(s.first&&t>=7.16&&t<8.7){
   let a=fade(t,7.16,7.51)*(1-fade(t,8.28,8.7));
   open(380,540);g.globalAlpha=a;
   for(let j=-7;j>-100*s.h;j-=10)oval(0,j,1.9,2.2,'#ffdf7c');
   line('M-10 0a10 5 0 1 0 20 0a10 5 0 1 0 -20 0','#14255852','#ffefd2',1.6);
   star(0,-100*s.h,15,'#ffffff',1.3*t);close()
 }
 if(s.pen>.01){
   let [a,b]=s.tip;open(a+25*(1-s.pen),b-123*(1-s.pen),.6+.12*sin(t*7));g.globalAlpha=s.pen;
   line('M0 0L-9 -25V-126Q-9 -131 0 -131Q9 -131 9 -126V-25Z','#ffd69e',ink,2);
   rect(-9,-116,18,91,'#f2542c');rect(-6,-116,5,92,'#ffc157');rect(4,-116,5,91,'#a72b36');
   rect(-10,-120,20,11,'#795951');rect(-10,-118,20,6,'#fff4bc');
   line('M-3 -8L0 0L3 -8Z',ink);oval(0,0,27,27,orb(0,0,25,'#ffe165b2','#ff9d1900'));star(0,0,9,'#ffffcc');close()
 }
 if(s.first){
   let a=s.first;
   if(s.into<1){
     open();
     if(s.into>0)g.clip(new Path2D('M0 0H520V960H0Z'));
     g.globalAlpha=1-fade(s.into,.53,1);
     if(t<1.4||t>=a.end)oval(a.x,a.y+1,18,3.2,'#38183b59');
     pup(a.x,a.y,a.tilt,.88*(1-.28*s.into),a.air,a.squash,0,true);close()
   }
 }
 if(!s.first||s.enter>0){
   if((s.first?t<4.6:t<3.4)||t>=s.end)oval(x,y+1,21,3.2,'#38183b59');
   pup(x,y,s.tilt,1,s.air,s.squash,s.look)
 }
 if(s.friend>.32){
   let h=fade(s.friend,.32,.99),b=s.roof?308:459;
   open(469,b+4*sin(t*7),.08,h);
   line('M0 11C-28 -6 -6 -19 0 -8C9 -21 27 -4 0 11Z','#f72b4b','#fff9ce',1.9);star(-6,-6,4,'#fff4db');close()
 }
 if(t>.14&&t<.65){
   open(99,507,-.15);g.globalAlpha=1-fade(t,.39,.65);
   line('M2 0L14 -8M4 5L18 5M4 10L14 17',null,'#ffed99',3);close()
 }
 seed=927;
 for(let j=0;j<164;j++){
   let u=rand()*540+9*sin(j+t*.7),r=.42+rand()**2*1.92,b=(rand()*993+t*(12+r*13))%993-13;
   oval(u,b,r,r,j<100?'#ffffff69':'#fffbdb9e')
 }
}
