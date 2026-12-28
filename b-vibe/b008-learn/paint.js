// Illustration in local portrait coordinates. All moving landmarks come from score.js.
let g, crt, C, G;
const warm={edge:'#401e30',dark:'#2d1830',coat:'#ff972d',stripe:'#ce4727',milk:'#fff2cf',
  paper:'#fff0c8',red:'#ec4142',accent:'#ffe047',spark:'#fff6bd',pool:'#116984'};
const cold={edge:'#47edd8',dark:'#050c23',coat:'#0d3250',stripe:'#1589a2',milk:'#abfff2',
  paper:'#112543',red:'#ff5881',accent:'#c5ff66',spark:'#b1fffc',pool:'#003643'};
function push(x=0,y=0,s=1,r=0,sy=s){g.save();g.translate(x,y);g.rotate(r);g.scale(s,sy)}
function pop(){g.restore()}
function shape(p,c,l,w=1){
  if(c){g.fillStyle=c;g.fill(p)}
  if(l){g.lineWidth=w;g.strokeStyle=l;g.stroke(p)}
  return p;
}
function path(d,...args){return shape(new Path2D(d),...args)}
function box(x,y,w,h,c,r=0,l,n){let p=new Path2D();p.roundRect(x,y,w,h,r);return shape(p,c,l,n)}
function dot(x,y,a,b,c,l,w,r=0){let p=new Path2D();p.ellipse(x,y,a,b,r,0,2*PI);return shape(p,c,l,w)}
function star(x,y,d,c,angle=0){
  push(x,y,d/20,angle);
  path('M0 -23 Q3 -3 18 0 Q3 3 0 23 Q-3 3 -18 0 Q-3 -3 0 -23',c);pop();
}
function grad(r,cs){cs.forEach((c,i)=>r.addColorStop(i/(cs.length-1),c));return r}
function line(x,y,a,b,...cs){return grad(g.createLinearGradient(x,y,a,b),cs)}
function sun(x,y,r,...cs){return grad(g.createRadialGradient(x,y,0,x,y,r),cs)}
function bloom(n,c){g.shadowBlur=n*g.canvas.width/540;g.shadowColor=c}
function label(word,x,y,size,color,stroke,w=3){
  g.textAlign='center';g.textBaseline='middle';
  g.font='900 '+size+'px "Microsoft YaHei UI","Microsoft YaHei",sans-serif';
  if(stroke){g.lineWidth=w;g.strokeStyle=stroke;g.strokeText(word,x,y)}
  g.fillStyle=color;g.fillText(word,x,y);
}
function badge(x,y,s,c){
  push(x,y,s);
  dot(0,3,8,6,c);
  for(let i=0;i<4;i++)dot(i*6-9,abs(i-1.5)*3-8,2.4,3.5,c,null,0,(i-1.5)*.28);
  pop();
}
function face(f){
  const {edge,coat,stripe,milk,red,dark}=C;
  const {look,cross=0,blink=0,wink=0,t}=f;
  // Ear tufts, outer rim, inset cartilage.
  for(const d of [-1,1]){
    push(0,0,d,0,1);
    path('M38 -61 Q76 -101 103 -105 Q116 -105 110 -18 L65 -14Z',coat,edge,6);
    path('M65 -58 Q90 -90 98 -88 Q103 -77 99 -33Z',crt?'#296b95':'#ff7165');
    path('M82 -57 l8 -13 l2 13 l8 -6 l-6 15',milk);pop();
  }
  const cheek='M-108 -22 C-93 -89 86 -99 108 -22 Q121 -1 116 15 L128 21 L118 27 L125 39 L111 40 C94 103 -94 103 -111 40 L-125 39 L-118 27 L-128 21 L-116 15 Q-121 -1 -108 -22Z';
  push();g.clip(path(cheek,crt?line(0,-70,0,80,'#0b253f','#1a546b','#09233b'):line(0,-80,0,94,'#ffb942','#ff9623','#f97927')));
  path('M-49 -82 Q-31 -9 -25 -80 L-12 -80 Q0 6 12 -80 L25 -80 Q31 -9 49 -82Z',stripe);
  for(const d of [-1,1]){
    push(0,0,d,0,1);
    path('M130 -21 Q60 -11 129 -2 M127 4 Q79 12 130 20',stripe);
    pop();
  }
  if(crt){
    path('M-92 -11 C-92 -64 92 -64 92 -11 Q99 34 50 41 L34 65 L-34 65 L-50 41 Q-99 34 -92 -11Z','#56c7c9',milk,3);
    for(let i=-2;i<=2;i++)box(i*11-4,51,8,10,milk,3);
  }else{
    path('M-105 62 C-91 18 -41 41 -21 18 Q0 -4 21 18 C41 41 91 18 105 62 L78 91 L-78 91Z',milk);
    path('M-93 -28 Q-72 -55 -54 -51',null,'#ffda78',5);
  }
  pop();path(cheek,null,edge,6);
  for(const d of [-1,1]){
    push(d*50,-2);
    const shut=max(blink,d===1?wink:0);
    if(shut>.78) path('M-30 5 Q0 -19 30 5',null,crt?dark:edge,9);
    else {
      push(0,0,1,0,1-.94*shut);
      g.clip(dot(0,0,34,36,crt?'#041829':'#fffde9',crt?milk:edge,4.5));
      let u=mix(look*14,-d*15,cross), v=2+7*cross;
      dot(u,v,22,30,crt?'#8affdf':dark);
      if(crt)dot(u,v,7,22,dark);
      dot(u-8,v-13,7,8,'white');dot(u+8,v+8,3,3,crt?'#fff':'#ffc55e');
      pop();
    }
    pop();
    push(0,0,d,0,1);
    if(!crt){
      dot(86,34,16,7,'#fb6057');
      for(let i=0;i<3;i++) dot(80+6*i,33,1.5,3,'#ffc094',null,0,.25);
      path('M38 -48 Q52 -55 63 -49',null,edge,4);
    }
    path('M82 39 L138 30 M80 48 L134 55',null,edge,3.6);
    pop();
  }
  path('M-12 16 Q0 10 12 16 Q12 22 0 28 Q-12 22 -12 16Z',crt?dark:'#f56962',crt?dark:edge,3);
  if(f.smile)path('M-11 41 Q-6 75 10 41Z',red,dark,3);
  else if(f.meow)dot(0,42,10,12,dark);
  path('M0 28 Q-5 45 -20 35 M0 28 Q5 45 20 35',null,dark,4.6);
}
function paw(x,y,r=0,k=1){
  push(x,y,k,r);
  if(crt){
    dot(0,0,33,24,C.coat,C.edge,4);
    for(let d=-1;d<=1;d++)path('M'+d*7+' -8 l'+d*10+' 19',null,C.milk,7);
  }else{
    box(-33,-24,66,48,C.milk,21,C.edge,5);
    path('M-10 21 q-3 -9 0 -14 M10 21 q3 -9 0 -14',null,C.edge,3.5);
  }
  pop();
}
function kitten(s,photo){
  const {edge,coat,stripe,milk,dark}=C;
  const a=photo?s.pose.photo:s.pose.body;
  const x=y=>a[Math.round(y/2)], t=photo?min(s.t,3.95):s.t;
  const h=photo?{x:0,y:110,r:0}:s.head;
  const lift=photo?0:s.lift;
  const band=(start,stop,fn)=>{
    const p=new Path2D();
    for(let y=start;y<=stop;y+=2)p.lineTo(x(y)+fn(y),y);
    return p;
  };
  function ribbon(start,stop,fn,c,l,w){
    const p=band(start,stop,y=>-fn(y));
    for(let y=stop;y>=start;y-=2)p.lineTo(x(y)+fn(y),y);
    p.closePath();shape(p,c,l,w);
  }
  // Striped hooked tail behind the torso.
  const tail=11*sin(4*t), tx=x(398);
  const d='M'+(tx+28)+' 424 C133 451 157 401 145 367 S111 302 '+(142+tail)+' 281';
  path(d,null,edge,42);path(d,null,coat,32);
  if(!crt)path('M131 318 l17 -3 M134 342 l19 -5 M141 362 l15 -6',null,stripe,10);
  else path(d,null,milk,8);
  const widths=[[140,51],[219,55],[322,64],[360,72],[402,90],[423,88],[444,57]];
  ribbon(148,444,y=>ramp(y,widths),crt?'#113d55':line(0,188,0,436,'#e7681c','#ffaf37','#ff8b28'),edge,5.5);
  if(crt){
    shape(band(155,438,()=>0),null,'#2c978d',14);
    for(let y=169;y<430;y+=17){
      box(x(y)-12,y-6,24,12,milk,4);
      if(y>=212&&y<=312)
        for(let sign of [-1,1])
          path('M'+x(y)+' '+y+' q'+sign*60+' -2 '+sign*37+' 17',null,'#3da4be',5);
    }
    path('M'+(tx-50)+' 400 Q'+tx+' 429 '+(tx+50)+' 400',null,milk,12);
  }else{
    ribbon(170,438,y=>23+18*ease(y,220,323),milk);
    for(let sign of [-1,1])for(let y of [241,264,344,365]){
      const w=ramp(y,widths);
      const p=band(y,y+14,j=>sign*(ramp(j,widths)-3));
      p.lineTo(x(y+6)+sign*(w-27),y+6);p.closePath();shape(p,stripe);
    }
  }
  // Far leg and the foreleg that reaches across to the photo.
  for(let sign of [1,-1]){
    let q=sign<0?lift:0;
    const px=x(438)+sign*39, py=439;
    if(q<.01){
      const p=band(372,438,y=>sign*39);
      shape(p,null,edge,43);shape(p,null,coat,34);
      if(crt)shape(p,null,milk,8);
      paw(px,py);
    }else{
      let ax=(s.pawX-s.cat.x)/s.cat.s,ay=(s.pawY-s.cat.y)/s.cat.s;
      let sx=x(362)-27,sy=362;
      const arm='M'+sx+' '+sy+' Q'+(mix(sx,ax,.63)-17)+' '+mix(sy,ay,.1)+' '+ax+' '+ay;
      path(arm,null,edge,46);path(arm,null,coat,35);
      if(crt)path(arm,null,milk,10);
      paw(ax,ay,-2.2*q,1+q*.17);
    }
  }
  const collar=x(196);
  box(collar-62,173,124,29,crt?'#136988':'#e5273e',14,edge,4);
  dot(collar,206,16,16,C.accent,crt?milk:edge,4);
  dot(collar-3,201,5,4,'#fffacf');dot(collar,211,4,4,dark);
  push(h.x,h.y,1,h.r);
  face(photo?s.face:{look:s.gaze,cross:s.crossing,blink:s.blink,wink:s.wink,t,
    meow:s.frame>150&&s.frame<164,smile:s.frame>245&&s.frame<301||s.frame>417});pop();
}
function backdrop(s){
  const t=s.t;
  if(crt){
    box(-5,-5,550,970,sun(226,411,440,'#13405b','#061a32','#070c20','#040713'));
    for(let x=8;x<540;x+=24)box(x,0,1,960,'#60def611');
    for(let y=0;y<960;y+=24)box(0,y,540,1,'#60def611');
    for(let [x,y,flip,v] of [[27,101,1,1],[440,101,-1,1],[27,710,1,-1],[440,710,-1,-1]]){
      push(x,y,flip,0,v);path('M0 32 V0 H34',null,'#3cbdae',2);pop();
    }
    for(let j=0;j<12;j++)box(54+j*32,684,23,3,j%3?'#155671':'#48e2cd');
    return;
  }
  box(-8,-8,560,980,line(0,0,0,960,'#45132f','#ce4230','#ff8347','#651a30','#36182b'));
  for(let j=0;j<11;j++)box(j*55,0,55,960,line(j*55,0,j*55+55,0,'#320e32a6','#ff6b2910','#54123566'));
  box(18,68,420,657,sun(240,360,365,'#ffdfa2','#f89b50','#be3b31'),212,'#4f1531',9);
  push();g.clip(box(26,76,404,641,null,202));
  push(228,417);
  for(let j=0;j<24;j++){g.rotate(PI/12);path('M0 0 L-18 -450 L38 -450Z','#fff3b438')}
  pop();
  box(0,553,454,160,line(0,554,0,716,'#bf432d','#f68439','#7c2131'));
  for(let j=-6;j<=6;j++)path('M'+(222+j*38)+' 553 L'+(222+j*93)+' 710',null,'#9a293563',2);
  box(10,552,450,7,'#ffcb75');pop();
  for(let i=0;i<19;i++){
    let a=PI*(i/18-1);
    dot(228+205*cos(a),278+205*sin(a),6.3,6.3,'#802737');
    dot(228+205*cos(a),278+205*sin(a)-1,4,4,(i+Math.floor(t*4))%4?'#ffca65':'#fff4c1');
  }
  for(let j of [18,438])for(let k=0;k<5;k++)
    dot(j,305+k*50,3,3,'#fbb050');
  box(0,731,540,229,line(0,731,0,931,'#47142e00','#35122cc5','#2d1129ee'));
}
function paper(s){
  const {x,y,s:z}=s.card;
  push(x,y,z);
  push();bloom(19,crt?'#3ce6f352':'#310c2aba');
  box(-198,-83,396,627,C.paper,crt?5:23,C.edge,5);pop();
  if(!crt)box(-189,-74,378,609,null,16,'#d8854d',2);
  const screen=box(-181,-11,362,494,crt?sun(0,210,340,'#0b4354','#041426'):
    line(0,-11,0,480,'#0b8b9c','#66d4c0','#ffdb88'),crt?1:8,C.edge,4);
  push();g.clip(screen);
  if(crt){
    for(let j=-180;j<181;j+=30)box(j,-10,1,500,'#58fcef24');
    for(let j=0;j<480;j+=30)box(-181,j,362,1,'#58fcef24');
  }else{
    for(let i=0;i<34;i++){
      const x=-167+i*83%337, y=8+i*101%452;
      if(abs(x)>70)star(x,y,5+i%6,'#fff8caad',i*.5);
    }
  }
  dot(0,448,145,22,crt?'#63fcf422':'#b5623d75');
  kitten(s,true);
  if(s.scanning){
    box(-182,-10,364,10+s.cut,crt?'#40ffff15':'#0022430d');
    box(-182,s.cut-22,364,22,line(0,s.cut-22,0,s.cut,'#ffffff00','#fffdef83'));
  }
  pop();
  for(let sign of [-1,1]){
    if(crt)path('M'+(sign*168)+' -57 l'+(-sign*25)+' 0',null,C.accent,5);
    else star(sign*155,-47,15,C.red);
  }
  if(s.out<1){
    push();g.globalAlpha=1-s.out;
    label('坐好，别动',0,-46,33,C.edge,C.edge,1);pop();
  }
  if(s.out>0){
    push();g.globalAlpha=1;
    for(let k=-2;k<=2;k++)star(k*35,-46,12-abs(k)*2,crt?C.accent:C.red);
    pop();
  }
  for(let j=-1;j<=1;j++)badge(j*47,511,1.16,crt?C.edge:C.red);
  if(s.scanning){
    let c=crt?'#45fff0':'#ff2836';
    push(0,s.cut);bloom(9,c);
    box(-190,-3,380,6,c);box(-184,-1,368,2,'#fff6dd');
    for(let d of [-1,1]){push(0,0,d,0,1);path('M200 -13 L173 0 L200 13Z',c,C.edge,2);pop()}
    pop();
  }
  pop();
}
function insect(s){
  const {x,y}=s.fly;
  const flutter=s.perched?.08:.9+.22*sin(94*s.t);
  if(!s.perched){
    push();g.setLineDash([3,6]);
    if(s.frame<125){
      const p=new Path2D();
      for(let i=9;i>=0;i--){let pt=flight(s.t-i*.021);p.lineTo(pt.x,pt.y)}
      shape(p,null,crt?'#d7ff9a99':'#49213c99',2);
    }
    pop();
  }
  push(x,y,mix(1.12,.95,s.out),sin(33*s.t)*(s.perched?.04:.22));
  const ink='#1c1634';
  dot(0,3,11,10,'#f2b93a',ink,2);
  for(let d of [-1,1]){
    push(0,0,d,0,1);
    dot(10,-10-2*flutter,7,10+4*flutter,crt?'#ffa8ef':'#eeffff',ink,2.2,.58);
    path('M4 1 l9 4 M5 4 l4 8',null,ink,2.4);pop();
  }
  dot(0,-2,11,9,crt?'#fb3979':ink,crt?'#ffb7fb':'#fff6d3',1.3);
  for(let d of [-1,1])dot(4*d,-2,2.7,3.8,'white');
  pop();
}
let texture;
function finish(s){
  if(!texture){
    texture=document.createElement('canvas');texture.width=540;texture.height=960;
    const tc=texture.getContext('2d'), pix=tc.createImageData(540,960);
    let val=77;
    for(let i=0;i<pix.data.length;i+=4){
      val=(Math.imul(1664525,val)+1013904223)>>>0;
      pix.data[i]=pix.data[i+1]=pix.data[i+2]=val>>>24;pix.data[i+3]=23;
    }tc.putImageData(pix,0,0);
  }
  if(crt){
    for(let y=0;y<960;y+=3)box(0,y,540,.7,'#00102c4f');
    box(32,98+(s.t*124)%600,401,1,'#76ffff35');
  }else g.drawImage(texture,0,0);
  if(s.flash>.01){
    push();g.globalAlpha=.78*s.flash;
    box(0,0,540,900,sun(232,401,349,'#fff','#ffffef','#fffcee00'));pop();
  }
  box(427,0,113,960,line(427,0,519,0,'#0c071800',crt?'#03091d6b':'#2c10266b',crt?'#05071bad':'#300e22ba'));
}
function paint(context,s,xray){
  g=context;crt=xray;C=xray?cold:warm;
  g.lineJoin='round';g.lineCap='round';
  backdrop(s);
  if(s.out>0){
    push();g.globalAlpha=1;
    dot(339,560,93,15,crt?'#50fffe25':'#6b163865');
    push(s.cat.x,s.cat.y,s.cat.s);kitten(s,false);pop();
    pop();
  }
  paper(s);
  // Let the reaching paw pass in front of the paper's edge.
  if(s.lift>0){
    push();g.clip(box(0,0,239,700,'#00000000'));
    push(s.cat.x,s.cat.y,s.cat.s);kitten(s,false);pop();pop();
  }
  if(s.wing)insect(s);
  if(s.out>.99){
    if(s.frame>143&&s.frame<171){
      push(399,298,1,-.13);
      label('?',0,0,51,C.accent,C.dark,6);pop();
    }
    const spark=max(1-abs(s.frame-256)/15,1-abs(s.frame-430)/15,0);
    if(spark>0)for(let [x,y] of [[276,313],[409,437],[224,295],[55,612]])
      star(x,y,18*spark,C.spark,s.t*.85);
    if(s.frame>=329&&s.frame<350||s.frame>=411&&s.frame<433){
      let k=1-(s.frame>=411?s.frame-411:s.frame-329)/22;
      push(s.fly.x,s.fly.y);
      for(let d of [-1,1]){
        push(0,-3,d*k,0,k);path('M16 -15 L27 -28 M19 -8 L32 -10',null,crt?C.accent:'#ffef78',3.5);pop();
      }pop();
    }
  }
  if(s.title>0){
    push(233,212,.76+.24*s.title+.04*sin(PI*s.title),-.05);g.globalAlpha=s.title;
    if(crt)bloom(12,'#01efda');
    else label('学得像吗？',0,7,49,'#90252c','#802233',10);
    label('学得像吗？',0,0,49,C.milk,crt?'#197d93':C.edge,7);
    for(let sign of [-1,1])star(sign*148,-4,16,C.accent);
    pop();
  }
  finish(s);
}
