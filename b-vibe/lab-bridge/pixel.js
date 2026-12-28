// 晚霞邮局。所有笔触都在同一张 270 × 480 像素网格上。
function pixel(ctx, s) {
  const T = s.t, frame = Math.floor(T * 30 + .0001), {sin, cos, round: R, floor: F, abs} = Math;
  const clip = a => Math.max(0, Math.min(1,a));
  const canvas = (w,h) => {
    const a = typeof OffscreenCanvas === 'function' ? new OffscreenCanvas(w,h) : document.createElement('canvas');
    a.width=w; a.height=h; return a;
  };
  const cache = pixel.layers || (pixel.layers = {
    sky: canvas(270,480), world: canvas(270,480), sprite: canvas(70,56)
  });
  let g = cache.world.getContext('2d');
  g.imageSmoothingEnabled=false;
  function box(x,y,w,h,c) {
    g.fillStyle=c; g.fillRect(R(x),R(y),R(w),R(h));
  }
  function dot(x,y,c){box(x,y,1,1,c)}
  function tile(x,y,w,h,r,c){
    x=R(x);y=R(y);r=R(r);
    box(x+r,y,w-2*r,h,c);
    for(let n=1;n<=r;n++) box(x+r-n,y+n,w-2*r+2*n,h-2*n,c);
  }
  function line(x,y,b,d,c,w=1){
    const steps = Math.max(1,Math.ceil(Math.max(abs(b-x),abs(d-y))));
    for(let j=0;j<=steps;j++)box(x+(b-x)*j/steps-F(w/2),y+(d-y)*j/steps-F(w/2),w,w,c);
  }
  function sparkle(x,y,n,c){
    box(x-n,y,n*2+1,1,c);box(x,y-n,1,n*2+1,c);
    if(n>2)box(x-1,y-1,3,3,c);
  }
  function disk(x,y,r,c){
    for(let j=-r;j<=r;j++){
      const w=R(Math.sqrt(r*r-j*j));
      box(x-w,y+j,w*2+1,1,c);
    }
  }
  let seed=519;
  function rand(k){seed=seed*16807%2147483647;return F(k*seed/2147483647)}
  function fir(x,y,h,c) {
    box(x-1,y-h,2,h,c);
    for(let j=2;j<h-1;j+=2){
      const r=F(j*.23)+rand(2);
      box(x-r,y-h+j,r*2+1,2,c);
      if(j%6===0)box(x-r-1,y-h+j,2*r+3,1,c);
    }
  }
  const ink='#30203e', pale='#fff6cc', plum='#492953', gold='#ffcc59';
  // 远山与霞光是静景。镜头由调用方统一移动。
  if(!cache.ready){
    g=cache.sky.getContext('2d');
    const stops=[[0,'#493990'],[.14,'#ad6ab3'],[.26,'#fa9189'],[.37,'#ffcb87'],[.47,'#ffe1a6'],[.62,'#947bbe'],[1,'#453e82']];
    const grad=g.createLinearGradient(0,0,0,480);
    for(const [n,c] of stops) grad.addColorStop(n,c);
    g.fillStyle=grad;g.fillRect(0,0,270,480);
    for(let j=0;j<65;j++)box(rand(270),rand(145),rand(18)+1,1,'#ffe4aa1c');
    for(const [r,c] of [[67,'#ffcc7219'],[52,'#ffdd8929'],[41,'#ffd87954'],[34,'#ffeca882'],[31,'#fff7c5']])disk(111,151,r,c);
    for(const y of [159,165,170,174,177])box(80,y,62,y>169?2:1,'#ffbb7e');
    function bank(x,y,scale,c,lit) {
      const shape=[[0,3,90],[12,6,68],[20,9,51],[27,14,38],[30,17,27],[36,19,16],[65,10,11],[66,12,7],[14,8,9]];
      for(const [a,b,w] of shape)box(x+a*scale,y-b*scale,w*scale,b*scale,c);
      box(x,y,87*scale,1,lit);box(x+10*scale,y+3,12*scale,1,lit);box(x+30*scale,y-3,39*scale,1,lit);
    }
    bank(-37,123,1.65,'#ec8798','#ffbc93');bank(187,111,1.6,'#cd78a2','#f9929a');
    bank(-7,151,.8,'#ffbc8c','#ffdc97');bank(136,142,1.15,'#ffad88','#ffe393');
    bank(44,164,.6,'#ffd094','#fff4bd');bank(105,178,1.3,'#ffcf8e','#ffe7ad');
    for(let n=0;n<4;n++){
      const fill=['#e18b98','#b57ba5','#8065a0','#534d8a'][n],
            light=['#ffb593','#ec939a','#b474a6','#80619d'][n];
      let horizon=[];
      for(let x=-2;x<=271;x++){
        const d=abs(x-120)/140;
        const y=R(204+n*23 - (21+n*7)*d
          +10*sin(x*.044+n*4)+4*sin(x*.13+n)+2*sin(x*.29)+rand(2));
        horizon.push(y);box(x,y,1,480-y,fill);
        if(x<110 && cos(x*.044+n*4)>.35)box(x,y,1,1+rand(3),light);
        if(x>110 && cos(x*.044+n*4)<-.55)box(x,y,1,1+rand(3),light);
      }
      if(n>0)for(let x=0;x<270;x+=2+rand(4)){
        const h=4+rand(3+n*3);
        fir(x,horizon[x+2]+3,h,fill);
      }
    }
    // 水面，倒映山谷与天空
    const water=g.createLinearGradient(0,280,0,480);
    water.addColorStop(0,'#b584b5');water.addColorStop(.34,'#63589d');water.addColorStop(1,'#242452');
    g.fillStyle=water;g.fillRect(0,283,270,200);
    for(let j=0;j<500;j++){
      const y=283+rand(190),x=rand(270);
      box(x,y,1+rand(10),1,x>85&&x<143?'#ffcca237':'#342b6b38');
    }
    for(let n=0;n<3;n++){
      const c=['#504986','#393968','#272753'][n];
      for(let j=0;j<100;j++){
        const x=rand(270),y=F(329+50*n+sin(x*.05+n)*10-(x-130)**2*.0018);
        fir(x,y,5+rand(13+n*9),c);box(x-5,y,11,480-y,c);
      }
    }
    cache.ready=true; g=cache.world.getContext('2d');
  }
  g.drawImage(cache.sky,0,0);
  seed=567;
  for(let j=0;j<84;j++){
    const x=rand(270),y=rand(114);
    const v=sin(3*T+j*3.7);
    if(v>.85&&j%2===0)sparkle(x,y,1,'#fff5bd');
    else if(v>-.7)dot(x,y,'#ffd9af');
  }
  for(let j=0;j<17;j++){
    const x=(rand(350)+T*(1+j%3))%350-70;
    box(x,rand(68)+97,8+rand(53),1,'#ffe3a973');
  }
  for(let i=0;i<5;i++){
    const x=F(168-T*4)+[0,10,22,12,25][i],y=115+[0,-6,-9,3,6][i]+sin(T*3+i)*1.3;
    const flap=R(sin(T*6+i*4)*1.2)-1;
    line(x,y,x+3,y+flap,'#884463');line(x+3,y+flap,x+6,y,'#884463');
  }
  for(let i=0;i<53;i++){
    const x=86+rand(48)+sin(T*3+i)*3, y=283+rand(51), w=1+rand(6);
    if(sin(T*2+i*3)>.2)box(x,y,w,1,'#ffc398');
  }
  seed=2311;
  // 从下往上画出悬空石岛、地表及下垂的藤蔓。
  function cliff(edge,sign){
    g.save();g.translate(edge,280);g.scale(sign,1);
    const stone=['#433057','#573555','#754154','#974c53','#b8644c'];
    for(let i=0;i<8;i++){
      const x=-(i+1)*8, h=17+i*5+rand(25);
      tile(x,0,10,h+2,2,ink);tile(x+1,3,8,h-5,1,stone[rand(2)]);
      box(x+2,h-10,2,3,'#754154');
      for(let j=0;j<4;j++){
        const y=j*8+rand(5);
        tile(x-1,y,10,6,1,stone[Math.max(0,3-j)+rand(2)]);
        box(x+1,y,5,1,stone[Math.max(1,4-j)]);
      }
    }
    for(let j=0;j<6;j++){
      const x=-rand(57),y=38+rand(42);
      tile(x,y+sin(T*2+j)*1.4,3+rand(4),3+rand(5),1,plum);
    }
    box(-72,0,72,10,ink);box(-72,1,72,6,'#326451');
    for(let x=-69;x<0;x+=3){
      const l=rand(6);
      tile(x,3,5,7+l,1,'#2d4445');tile(x,2,5,5+l,1,'#5a9a4f');
      box(x,1,3,3+l/2,'#b8d945');box(x,0,3,1,pale);
      if(l===5 || x===-6){
        const n=10+rand(35);
        for(let k=7;k<n;k++){
          const dx=x+sin(k*.3+T*1.6)*k/18;
          dot(dx,k,'#30544c');
          if(k%4===0)tile(dx+(k%8?-3:0),k,4,4,1,k%8?'#488751':'#77b742');
        }
      }
    }
    for(let i=0;i<14;i++){
      const x=-5-rand(58),l=rand(4);
      line(x,-1,x-1,-l-1,'#90b944');
      if(i%3===0)sparkle(x-1,-l-2,1,i%2?'#fff6b3':'#ff9471');
    }
    g.restore();
  }
  for(let i=0;i<24;i++){
    const x=rand(270),y=338+rand(135);
    if(sin(T*3+i)>.5)sparkle(x+3*sin(T+i),y-4*sin(.5*T+i*2),i%3?0:1,'#e8bd73');
  }
  // 出发点的果树和栅栏
  box(3,224,9,56,'#502745');box(9,230,2,50,'#9b514b');
  line(9,251,21,232,'#502745',4);
  for(const [x,y,r] of [[2,220,22],[19,226,13],[3,202,18],[20,210,11]]){
    disk(x,y,r,plum);disk(x,y-2,r-1,'#ac4155');disk(x-1,y-5,r-3,'#ee6044');
    for(let j=0;j<11;j++)box(x-r/2+rand(r),y-r+rand(r),3,2,'#ff9c4b');
  }
  for(const x of [1,15,29]){tile(x,263,5,17,1,ink);box(x+1,264,3,15,'#a2564b')}
  box(0,268,39,5,ink);box(0,269,38,2,'#d57c54');
  cliff(50,1);cliff(205,-1);

  const flame=clip((T-.18)*4), friend=clip(s.friend);
  function cottage(){
    const lit=flame>.65;
    for(let i=0;i<4;i++){
      const p=(T*.31+i*.25)%1;
      if(!s.roof || friend<.1)tile(242+16*p+sin(p*9)*4,191-31*p,6+p*5,6+p*3,2,'#fff1c160');
    }
    box(235,197,20,19,ink);box(237,197,16,18,'#9a4a51');
    for(let i=0;i<3;i++){
      box(237,201+i*4,16,1,'#68374b');box(237+i%2*5,198+i*4,7,3,'#e67b54');
    }
    box(232,192,26,7,ink);box(233,193,24,3,'#fb9d5f');
    box(213,225,54,55,ink);box(215,228,50,50,'#da8855');
    for(let i=0;i<9;i++)box(215,231+5*i,50,1,'#bc6351');
    box(215,229,50,8,'#834447');box(215,229,50,4,'#5f3549');
    for(const x of [215,262])box(x,228,3,51,'#713649');
    tile(231,242,29,38,4,ink);tile(233,244,25,35,3,lit?'#fc9d46':'#683447');
    if(lit)tile(235,246,21,32,2,'#ffed8b');
    if(s.roof||friend<1){
      const w=R(23*(s.roof?1:1-friend));
      if(w>2){
        box(257-w,247,w,31,'#763343');
        for(let i=0;i<w-3;i+=5)box(256-i,248,1,28,'#ad5541');
        if(w>14){
          tile(248-F(w/2),250,11,11,2,ink);
          tile(249-F(w/2),251,9,9,2,lit?'#ffeb89':'#455277');
          box(244,251,1,9,'#a84b39');box(249-F(w/2),255,9,1,'#a84b39');
          box(260-w,266,3,3,gold);
        }
      }
    }
    tile(217,245,13,16,1,plum);box(219,247,9,11,lit?'#ffe997':'#584c72');
    box(223,247,1,11,'#9e4f48');box(219,252,9,1,'#9e4f48');box(216,260,15,2,'#67364b');
    if(lit){
      disk(223,252,15,'#ffb63d22');disk(223,252,10,'#ffde622e');
    }
    // 屋瓦顶边是实际落脚面
    for(let i=0;i<4;i++){
      const x=206-i*2,y=214+i*4;
      box(x,y,270-x,6,ink);box(x+1,y+1,270-x,3,i===3?'#8e3048':'#df443c');
      for(let j=x+2;j<270;j+=7)box(j,y+1,3,3,i===3?'#d04e3e':'#ff7543');
    }
    box(206,214,64,1,'#ffde7d');
    if(s.roof){box(232,192,26,7,ink);box(233,193,24,3,'#fb9d5f');box(234,196,22,1,'#ae504c')}
  }
  cottage();
  // 旋律小径，所有发光和音符都取自落脚帧。
  const n=Math.min(s.nodes.length,F(s.progress+.00001));
  const route=[[50,280],...s.nodes.slice(0,n).map(q=>[q.x/2,q.y/2])];
  if(s.progress>0 && n<s.nodes.length)route.push([s.tip[0]/2,s.tip[1]/2]);
  for(const [w,c] of [[4,plum],[2,'#ffbb51'],[1,pale]]){
    for(let j=1;j<route.length;j++)line(...route[j-1],...route[j],c,w);
  }
  for(let i=0;i<n;i++){
    const q=s.nodes[i],x=q.x/2,y=q.y/2,age=frame-q.f;
    const hot=age>=0&&age<11;
    if(hot){disk(x,y+3,10,'#ffcf6244');disk(x,y+3,7,'#ffdf8855')}
    tile(x-5,y,11,7,2,ink);tile(x-4,y,9,5,2,age<0?'#fff7c6':'#ff992e');
    box(x-2,y,5,1,pale);box(x-2,y+4,5,1,age<0?'#f5b457':'#ed5944');
    if(age>=0 && age<25){
      const u=age/25,a=R(x-u*14),b=R(y-7-36*u);
      if(age<14){
        for(let j=0;j<5;j++)sparkle(x+sin(j*1.5)*u*26,y+1-cos(j*1.5)*u*25,age<8?1:0,pale);
      }
      g.globalAlpha=clip(4*(1-u));
      tile(a-3,b,7,6,2,plum);box(a+1,b-8,3,11,plum);box(a+2,b-8,6,4,plum);box(a+6,b-6,3,4,plum);
      tile(a-2,b+1,5,4,1,gold);box(a+2,b-7,1,10,pale);box(a+2,b-7,5,2,pale);box(a+7,b-5,1,2,gold);
      g.globalAlpha=1;
    }
  }

  function puppy(other){
    const world=g;
    g=cache.sprite.getContext('2d');
    g.clearRect(0,0,70,56);g.save();g.translate(35,45);
    const a=other?0:s.air, up=other?0:s.look, squish=other?0:s.squash;
    const fur=other?'#ffdda1':'#ff982c', shade=other?'#e48a5a':'#ca5420', cream='#fff6dc',
          ear=other?'#945138':'#ad3d25', red=other?'#1085cc':'#f62434', redShade=other?'#29458b':'#a81638';
    const walk=other?0:sin(T*21)*a, bodyY=R(-11-2*a+sin(T*4)*.48);
    function leg(x,l,y,col){
      line(x,bodyY+2,x+l,y-2,ink,6);line(x,bodyY+2,x+l,y-2,col,4);
      tile(x+l-3,y-5,8,5,1,ink);tile(x+l-2,y-4,6,3,1,cream);
      dot(x+l+2,y-2,'#e9a361');
    }
    leg(-8,1+a*3,-2-a*4,shade);
    leg(6,2-a*2,-2-a*5,shade);
    // 尾尖朝上，停步时也轻摇
    const tx=-18-a*4,ty=bodyY-7+sin(T*14)*3+a*5;
    line(-10,bodyY+2,tx,ty,ink,7);line(-10,bodyY+2,tx,ty,fur,5);
    tile(tx-4,ty-4,8,9,2,ink);tile(tx-3,ty-3,6,7,2,cream);box(tx-2,ty+1,4,3,fur);
    tile(-14,bodyY-7,26,15,4,ink);tile(-12,bodyY-6,23,13,3,fur);
    tile(-9,bodyY+1,19,6,2,cream);box(-9,bodyY-5,7,1,'#ffce68');
    leg(-8,-2-a*4+walk*2,-a*3,fur);
    const reach=!other && T<3.4?clip((sin(Math.min(T*3.4,Math.PI))+0.4)*.9):0;
    leg(7,1+reach*6+a*5-walk*2,-reach*3-a*2,cream);
    box(-10,bodyY,5,4,fur);box(5,bodyY,5,4,cream);
    // 飘带
    for(const [w,c] of [[6,ink],[4,red]]){
      let px=3,py=bodyY-5;
      for(let i=0;i<=18;i++){
        const x=3-i,y=bodyY-5-i*(.24+.14*a)+sin(i*.48+T*13)*i*.10;
        line(px,py,x,y,c,w); px=x;py=y;
      }
    }
    box(-15,bodyY-10-a*2,2,2,red);
    tile(-1,bodyY-6,14,7,2,ink);tile(0,bodyY-5,12,5,1,red);
    box(1,bodyY-1,9,1,redShade);box(2,bodyY-4,9,1,'#ff814f');
    // 眼神随朋友上移，垂耳随起跳向后扬
    g.save();g.translate(8,bodyY-10-R(up*2));
    tile(3,-11,7,9,2,ink);tile(4,-10,5,6,1,ear);
    tile(-10,-9,21,18,5,ink);tile(-9,-8,19,16,4,fur);
    box(-5,-8,8,1,'#ffd261');box(-4,-7,3,1,'#ffd261');
    box(4,-7,2,6,cream);box(5,-5,2,5,cream);
    tile(-6,0,16,8,3,cream);
    const muzzle=1-R(up*3);
    tile(5,muzzle-1,10,8,2,ink);tile(3,muzzle,11,6,2,cream);
    tile(10,muzzle-1,6,5,1,ink);box(12,muzzle,2,1,'#a67581');
    box(6,muzzle+4,4,1,ink);
    if(a>.3||s.friend>.2){box(6,muzzle+4,4,3,ink);box(7,muzzle+5,2,2,'#fc6768')}
    box(-2,1,3,1,'#ff9166');
    if((frame+(other?19:0))%86<4)box(0,-1,5,1,ink);
    else{tile(0,-4-R(up),5,6,1,ink);box(2,-4-R(up),2,2,'#fff');}
    const e=R(4*a),h=R(2*a+sin(T*9)*.65);
    line(-7,-5,-10-e,4-h,ink,9);line(-7,-5,-10-e,4-h,ear,7);
    tile(-15-e,1-h,10,8,3,ink);tile(-14-e,1-h,8,6,2,ear);
    box(-11,-6,4,2,shade);box(-13-e,3-h,2,2,'#de612a');
    g.restore();g.restore();
    g=world;g.save();
    if(other){
      const x=s.roof?251:257,y=s.roof?192:276;
      g.beginPath();g.rect(230,y-40,s.roof?36:29,40);g.clip();
      g.translate(x,R(y+26-(s.roof?22:26)*friend));g.scale(-.66,.66);
    }else{
      g.translate(R(s.x/2),R(s.y/2));g.rotate(s.tilt);
      g.scale(.92+squish*.12,.93-squish*.24);
    }
    g.drawImage(cache.sprite,-35,-45);
    g.restore();
  }
  if(friend>0){
    puppy(true);
    if(s.roof&&friend>.66){
      for(let i=0;i<2;i++){
        const x=242+i*11,y=192+R(5*(1-friend));
        tile(x-3,y-2,7,5,1,ink);tile(x-2,y-1,5,3,1,pale);
      }
    }
  }
  if(s.air<.05)tile(s.x/2-12,s.y/2-1,23,3,1,'#49234969');
  puppy(false);
  if(friend>.65){
    const x=234,y=R((s.roof?169:244)-sin((T-s.end)*4)*2);
    for(let i=0;i<2;i++)tile(x-6+5*i,y-3,7,7,2,ink);
    for(let j=0;j<7;j++)box(x-6+j,y+j,13-2*j,1,ink);
    for(let i=0;i<2;i++)tile(x-5+5*i,y-2,6,6,1,'#ff3752');
    for(let j=0;j<5;j++)box(x-4+j,y+j,9-2*j,1,'#ff3752');
    box(x-4,y-1,2,1,pale);
  }
  if(s.pen>.01){
    g.save();g.globalAlpha=clip(s.pen);
    g.translate(R(s.tip[0]/2),R(s.tip[1]/2));
    const d=sin(T*7)*.075+.62;
    for(let i=0;i<48;i++){
      const r=Math.min(5,F(i*.55)+1), x=R(i*d);
      box(x-r,-i,2*r+1,1,ink);
      if(i>2&&i<46){
        box(x-r+1,-i,2*r-1,1,i<10?'#ffe5b4':i>39?'#ee5b73':i>34?'#56a6ac':'#f59b18');
        box(x-r+2,-i,2,1,i>39?'#ffabb2':i>34?'#e1f8db':'#fff679');
        if(i>=10&&i<34)box(x+1,-i,2,1,'#ffce36');
      }
    }
    sparkle(-3,5,2,pale);sparkle(6,-1,1,gold);g.restore();
  }
  ctx.save();ctx.imageSmoothingEnabled=false;ctx.drawImage(cache.world,0,0,540,960);ctx.restore();
}
