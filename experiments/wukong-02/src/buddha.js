// Celestial figure. World +Z is screen right when looking towards +X.
(() => {
  const T=THREE, {PI,sin,cos,max,min,exp}=Math, V=(...a)=>new T.Vector3(...a);
  const ivory=0xfff0cc, stone=0xc7b091, shade=0x736055, white=0xfffcdf,
    gold=0xffbe42,light=0xffeb86,bronze=0x9d5018,fur=0x8d481e,honey=0xc27a2e,
    sand=0xfac568,pale=0xfdd99a,ink=0x281212,deep=0x4d250e;
  const surface=new T.MeshLambertMaterial({vertexColors:true,side:T.DoubleSide,flatShading:true});
  const glow=new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide});
  // Collapse each rigid part to one draw call with per-vertex colour.
  function bake(p,m=surface){
    const positions=[],rgb=[];
    for(const o of p.children){
      o.updateMatrix();
      const g=o.geometry, a=g.attributes.position, index=g.index, c=o.userData.color;
      const v=V();
      for(let i=0,n=index?index.count:a.count;i<n;i++){
        v.fromBufferAttribute(a,index?index.getX(i):i).applyMatrix4(o.matrix);
        positions.push(v.x,v.y,v.z);rgb.push(c.r,c.g,c.b);
      }
    }
    p.clear();
    let g=new T.BufferGeometry();
    g.setAttribute('position',new T.Float32BufferAttribute(positions,3));
    g.setAttribute('color',new T.Float32BufferAttribute(rgb,3));
    g.computeVertexNormals();p.add(new T.Mesh(g,m));
  }
  const sphere=new T.SphereGeometry(1,18,12),small=new T.SphereGeometry(1,8,6);
  function group(p,x=0,y=0,z=0){const o=new T.Group();o.position.set(x,y,z);p.add(o);return o}
  function form(p,g,c,x=0,y=0,z=0,w=1,h=1,d=1){
    const m=new T.Mesh(g,surface);m.userData.color=new T.Color(c);
    m.position.set(x,y,z);m.scale.set(w,h,d);p.add(m);return m;
  }
  function ball(p,c,x,y,z,w,h=w,d=w){
    return form(p,w+h+d>6?sphere:small,c,x,y,z,w,h,d);
  }
  function line(p,c,a,b,r,R=r,n=9){
    let A=V(...a),B=V(...b),M=A.clone().lerp(B,.5),D=B.clone().sub(A);
    let o=form(p,new T.CylinderGeometry(R,r,D.length(),n),c,M.x,M.y,M.z);
    o.quaternion.setFromUnitVectors(V(0,1,0),D.normalize());return o;
  }
  function curve(p,c,r,points,n=16,s=6){
    const g=new T.TubeGeometry(new T.CatmullRomCurve3(points.map(a=>V(...a))),n,r,s,false);
    return form(p,g,c);
  }
  function ring(p,c,x,y,z,r,t){
    const o=form(p,new T.TorusGeometry(r,t,7,112),c,x,y,z);o.rotation.y=PI/2;return o;
  }
  // A folded surface swept across a series of cross-sections.
  function cloth(p,c,rows){
    const pts=[],idx=[],k=rows[0].length;
    rows.forEach((row,i)=>row.forEach((v,j)=>{
      pts.push(...v);
      if(i&&j){const a=i*k+j;idx.push(a-k-1,a-1,a,a-k-1,a,a-k);}
    }));
    const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pts,3));g.setIndex(idx);form(p,g,c);
  }
  function mask(head){
    ball(head,shade,1,-.4,0,8.9,9.4,9.5);
    ball(head,fur,-1,-.68,0,7.82,8.7,8.72);
    ball(head,honey,-3,-4,0,5.36,6.03,6.91);
    for(const s of [-1,1]){
      // Dark socket, steep swept brows, narrow downward gaze.
      ball(head,deep,-7.22,.21,3.05*s,1.02,1.82,3.65).rotation.x=-s*.237;
      ball(head,ink,-8.107,-.081,2.87*s,.417,.724,2.13).rotation.x=-s*.253;
      ball(head,pale,-8.358,-.106,2.85*s,.217,.315,1.827).rotation.x=-s*.253;
      ball(head,deep,-8.563,-.342,2.28*s,.131,.352,.396);
      ball(head,light,-8.69,-.287,2.17*s,.08,.119,.143);
      curve(head,ink,.184,[[-8.45,-.559,1.19*s],[-8.509,-.009,2.79*s],[-8.133,.484,4.52*s],[-7.728,.833,5.594*s]]);
      for(let j=0;j<5;j++){
        const y=.49+.203*j;
        line(head,j%2?gold:honey,[-8.04+.122*j,y,s*(.95+j*.197)],[-6.82+.39*j,2.41+j*.47,s*(6.28-j*.21)],.782,.018,6);
      }
      // Mane locks break into layered points, with a longer central beard.
      for(let i=0;i<9;i++){
        const y=.91-i*.777,z=5.263-.028*i*i;
        const x=-5.326-.18*i;
        line(head,i%3===1?honey:fur,[x,y,z*s],[x+2.43,y-2.11-.353*i,s*(8.62-.322*i)],1.403,.053,6);
        line(head,i%3===1?gold:honey,[x-.866,y-.259,z*s],[x+.67,y-1.93-.284*i,s*(8.37-.336*i)],.781,.017,6);
      }
      for(let i=0;i<6;i++){
        const z=.277+i*.774;
        line(head,i%2?fur:honey,[-7.188,-6.518+.289*i,z*s],[-4.46,-12.211+.439*i,s*z*1.67],1.304,.031,7);
      }
    }
    ball(head,pale,-7.81,-3.661,0,2.458,3.019,4.765);
    ball(head,sand,-7.143,-5.502,0,2.151,2.071,3.797);
    ball(head,sand,-8.687,-.964,0,1.73,1.19,1.78);
    for(const s of [-1,1]){
      ball(head,deep,-10.142,-1.07,.776*s,.335,.414,.68).rotation.x=-.34*s;
      curve(head,deep,.131,[[-10.251,-3.515,0],[-10.084,-3.608,s*1.637],[-9.636,-3.962,s*2.899],[-9.141,-4.743,s*3.903]]);
    }
    // A heavy arch thrown back over a real inner lining, covering the forehead.
    const section=[[-10.721,5.69,0],[-10.432,5.395,2.63],[-9.979,4.424,4.928],
      [-9.328,2.839,6.62],[-8.232,.402,8.148],[-7.914,-3.478,9.554],
      [-8.209,-7.341,11.67],[-8.056,-10.517,15.261],[-7.17,-13.429,19.891]];
    for(const s of [-1,1]){
      const rows=[];
      for(let i=0;i<=12;i++){
        const q=i/12,w=sin(q*PI);
        rows.push(section.map(([x,y,z],j)=>[
          x+q*18.9, y+6.75*w*(1-j*.019)-q*3+.437*sin(j*2+q*6),
          s*(z*(1+.342*w-.17*q)+sin(j*2.34)*w*.345)]));
      }
      cloth(head,ivory,rows);
      cloth(head,shade,[rows[0],section.map(([x,y,z])=>[x+2.64,y-1.27,z*s*.852])]);
      curve(head,gold,.318,rows[0],36);
      curve(head,white,.223,rows[1],36);
      curve(head,stone,.276,rows[3],36);
    }
    bake(head);
  }
  function robe(p){
    ball(p,stone,1,3,0,12,27,19);
    ball(p,ivory,1,16.17,0,10.62,14.28,22.512);
    for(const s of [-1,1]){
      ball(p,ivory,1,11.56,s*16.127,10.211,17.627,8.351).rotation.x=-s*.274;
      for(let i=0;i<5;i++){
        const k=i*1.832;
        const path=[[-6.76,28.6-i*.72,s*(7.37+k)],[-9.73,22-i*.436,s*(3.265+k)],[-11.651,16-i*.74,s*(-3.561+k)],[-10.832,8.832-i*1.418,s*(-16.27+k*.61)]];
        curve(p,i===0?gold:i%2?stone:ivory,1.31,path);
        curve(p,i===0?light:white,.28,path.map(([x,y,z])=>[x-1.131,y+.682,z]));
      }
      // Folded sleeves and joined hands.
      line(p,ivory,[-3.221,20.091,s*16.48],[-9.423,4.529,s*17.441],7.98,7.271,16);
      for(let i=0;i<4;i++){
        const k=i*1.706;
        curve(p,i%2?stone:ivory,1.74,[[-3.69,23.23-i*.594,s*(14.54+k)],[-10.57,15.93-i*1.113,s*(13.17+k)],[-13.822,8.5-i*1.423,s*(15.864+k*.67)],[-13.121,-2.375-i*1.123,s*(14.112+k)]]);
      }
      line(p,ivory,[-11.778,5.773,s*17.46],[-14.661,13.037,s*6.388],6.84,4.18,18);
      line(p,gold,[-14.47,12.281,s*7.418],[-14.739,13.196,s*6.113],4.561,4.438,18);
      line(p,sand,[-14.71,13.113,s*6.421],[-15.148,15.32,s*1.379],2.427,1.823,14);
      ball(p,sand,-15.548,17.191,s*1.217,2.516,3.909,1.374).rotation.x=-s*.194;
      for(let i=0;i<4;i++){
        const x=-17.367+i*1.181,y=[23.8,24.768,24.264,23.464][i];
        line(p,i%2?sand:pale,[x,18.569,s*.912],[x+.287,y,s*.543],.69,.535);
        ball(p,sand,x+.287,y,s*.543,.547);
      }
      line(p,pale,[-17.239,15.407,s*1.49],[-18.637,19.639,s*.767],.893,.665);
      ball(p,sand,-18.637,19.639,s*.767,.678);
      // Prayer beads hang on the turning of the shoulder and drop across the robe.
      const cord=[[-5.576,29.297,s*8.883],[-11.759,24.068,s*11.716],[-14.351,16.034,s*11.429],[-20.662,7.448,s*9.959],[-18.156,-2.362,s*7.375],[-14.623,-7.156,0]];
      curve(p,bronze,.195,cord);
      new T.CatmullRomCurve3(cord.map(a=>V(...a))).getSpacedPoints(21).slice(0,-1).forEach((v,i)=>ball(p,i%4?gold:bronze,v.x,v.y,v.z,1.013));
    }
    ball(p,gold,-14.688,-7.16,0,1.826);
    bake(p);
  }
  function arm(p,s,i){
    // Local arm points up, s determines mirrored articulation.
    line(p,honey,[1,-1,0],[.8,10,0],3.37,2.284,12);
    line(p,ivory,[1,-1,0],[.8,6,0],4.31,3.76,12);
    line(p,gold,[.8,5.31,0],[.8,6.47,0],3.93,3.97,12);
    ball(p,honey,.8,10,0,2.285);
    line(p,sand,[.8,10,0],[-2.19,19.827,-s*1.32],2.39,1.339,12);
    for(const k of [0,1.279])line(p,gold,[-1.629-.3*k,17.82+k,-s*1.05],[-1.79-.3*k,18.417+k,-s*1.167],2.05,2.061,12);
    ball(p,sand,-2.124,21.792,-s*1.428,1.287,2.712,2.13);
    for(let j=0;j<4;j++){
      const z=-1.576+(j-1.5)*.959;
      const pinched=i%2===0&&j===0;
      const end=pinched?[-3.76,24.31,-s*3.42]:[-2.872,[26.498,26.964,26.51,25.426][j],s*(z+.28*(j-1.5))];
      curve(p,sand,.487,[[-2.19,22.409,z*s],[-2.14,24.311,z*s],end],6);
      ball(p,pale,...end,.482);
    }
    curve(p,pale,.611,[[-2.416,20.751,-2.127*s],[-3.106,22.357,-3.889*s],[-3.76,24.31,-s*3.42]],8);
    bake(p);
  }
  window.buddha=()=>{
    const root=new T.Group(),body=group(root),head=group(root,0,39,0),arms=[],halo=group(root,10,38.55,0);
    robe(body);mask(head);
    for(const s of [-1,1])for(let i=0;i<5;i++){
      const p=group(root,5.224,20.19,12.688*s);arm(p,s,i);arms.push({p,s,i});
    }
    for(const [r,w] of [[14.746,.316],[16.329,.218],[18.348,.42]])ring(halo,light,0,0,0,r,w);
    for(let j=0;j<60;j++){
      const a=j*PI/30, r=j%3?17.711:18.746;
      line(halo,gold,[0,15.28*cos(a),15.28*sin(a)],[0,r*cos(a),r*sin(a)],.352,.016,5);
      if(j%3===0)curve(halo,gold,.255,[[0,18.1*cos(a),18.1*sin(a)],[0,20.196*cos(a+.051),20.196*sin(a+.051)],[0,21.71*cos(a+.032),21.71*sin(a+.032)]],7);
    }
    bake(halo,glow);
    function pose(t){
      const dt=max(0,t-4.561),hit=sin(dt*4.66)*exp(-2.881*dt),push=max(0,t-5.125),
        counter=sin(push*5.721)*exp(-3.528*push);
      head.rotation.z=.137+.018*sin(t*1.39)-.183*hit+.143*counter;
      head.position.x=1.416*hit-.58*counter;
      head.position.y=39+.144*sin(t*1.31);
      halo.rotation.x=t*.097-.14*hit;
      for(const {p,s,i} of arms){
        const k=max(0,min(1,(t-.181*i)/2.12)),u=k*k*(3-2*k);
        p.rotation.x=s*((.218+i*.35)*(.711+.289*u)+.033*sin(t*1.842+i)+.139*hit-.21*counter);
        p.rotation.z=.114+.033*i+.126*counter;
      }
    }
    pose(0);return {root,pose};
  };
})();
