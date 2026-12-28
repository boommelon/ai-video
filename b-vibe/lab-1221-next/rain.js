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
