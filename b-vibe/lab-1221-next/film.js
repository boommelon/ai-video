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
