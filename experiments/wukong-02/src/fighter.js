// Local +X is the line of attack. Both wrists are solved from the same solid staff.
// All transforms are beneath the pelvis. The caller owns the pelvis trajectory.
(() => {
  const T=THREE, V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z), UP=V(0,1,0);
  const {sin,cos,PI,exp,min,max}=Math, rad=PI/180;
  const clamp=x=>max(0,min(1,x)), ease=x=>clamp(x)**2*(3-2*clamp(x));
  const mix=(a,b,x)=>a+(b-a)*x;
  // Hermite interpolation with monotonic tangents through nonuniform pose keys.
  function keys(k,t){
    let i=0;
    while(i+2<k.length && k[i+1][0]<t) i++;
    const a=k[i],b=k[i+1],dt=b[0]-a[0],u=clamp((t-a[0])/dt);
    function tangent(i,j){
      if(i===0||i===k.length-1)return 0;
      const a=k[i-1],b=k[i],c=k[i+1],l=(b[j]-a[j])/(b[0]-a[0]),r=(c[j]-b[j])/(c[0]-b[0]);
      return l*r<=0?0:2*l*r/(l+r);
    }
    return a.slice(1).map((x,j)=>mix(x,b[j+1],ease(u))+dt*u*(1-u)*((1-u)*tangent(i,j+1)-u*tangent(i+1,j+1)));
  }
  const geo={},mats={};
  function mat(c){
    return mats[c] ||= new T.MeshLambertMaterial({color:c,flatShading:true,
      emissive:c===0xfff797?0xffc853:c===0xf91523?0x450306:c===0xffce4e?0x482200:0});
  }
  const black=0x131320,night=0x232034,blue=0x393457,brown=0x703124,fur=0xa23e1d,hair=0xca5420,
        sand=0xf5b071,red=0xf91523,wine=0x8e0718,gold=0xffce4e,bronze=0xbc6021,bright=0xffee9d,eye=0xfff797;
  window.fighter=function(lite=false){
    const root=new T.Group();root.name=lite?'band':'vanguard';
    function put(p,m,x=0,y=0,z=0){p.add(m);m.position.set(x,y,z);return m}
    const group=(p,x,y,z)=>put(p,new T.Group(),x,y,z);
    function shape(p,g,c,x,y,z,w,h,d,rot=0){
      const m=put(p,new T.Mesh(g,mat(c)),x,y,z);
      m.scale.set(w,h,d);m.rotation.z=rot;return m;
    }
    const orb=(p,c,x,y,z,w,h,d,rot)=>shape(p,geo[lite?'lo':'hi'] ||=new T.IcosahedronGeometry(1,lite?0:1),c,x,y,z,w,h,d,rot);
    const box=(p,c,x,y,z,w,h,d,rot)=>shape(p,geo.b ||=new T.BoxGeometry(),c,x,y,z,w,h,d,rot);
    const cone=(p,c,x,y,z,w,h,d,rot=0,f=.64,n=lite?5:9)=>shape(p,
      geo[f+'_'+n] ||= new T.CylinderGeometry(f,1,1,n),c,x,y,z,w,h,d,rot);
    // Positive Y of each bone follows the parent-to-child vector. Unit height at rest.
    function link(m,a,b){
      const dir=b.clone().sub(a);m.scale.y=dir.length();
      m.position.copy(a).lerp(b,.5);m.quaternion.setFromUnitVectors(UP,dir.normalize());
    }
    function bend(a,b,pole,len){
      const dir=b.clone().sub(a),d=dir.length();dir.normalize();
      const mid=a.clone().lerp(b,.5);
      pole.addScaledVector(dir,-pole.dot(dir)).normalize();
      return mid.addScaledVector(pole,Math.sqrt(max(.0005,len*len-.25*d*d)));
    }

    // Waist, breastplate and three-piece skirt.
    const chest=group(root),head=group(chest,.025,.78,0);
    orb(chest,night,0,.24,0,.179,.304,.205);
    cone(chest,gold,0,.385,0,.196,.265,.227,0,1.19);
    cone(root,wine,0,.014,0,.202,.135,.222,0,.95);
    if(!lite){
      for(let i=0;i<4;i++){
        cone(chest,i===0?bronze:gold,0,.126+i*.074,0,.19+i*.006,.074,.217+i*.006,0,.91);
        cone(chest,night,0,.087+i*.074,0,.193+i*.006,.016,.219+i*.006,0,.99);
      }
      cone(root,gold,0,.065,0,.205,.023,.227,0,.97);
      orb(root,gold,.197,.002,0,.035,.078,.073);
      orb(root,red,.222,.002,0,.02,.045,.045);
      for(const s of [-1,1]){
        orb(chest,bronze,.164,.41,.092*s,.105,.127,.135,-.18);
        orb(chest,gold,.183,.421,.092*s,.096,.121,.135,-.18);
        for(let i=0;i<3;i++){
          box(root,i===2?gold:blue,-.07-.055*i,-.051-.074*i,s*(.185+.01*i),.287,.094,.043,-.37);
          box(root,bronze,-.07-.055*i,-.092-.074*i,s*(.185+.01*i),.282,.015,.045,-.37);
        }
      }
    }
    // Bare brow. The brow line and pale muzzle remain separate when seen in profile.
    orb(head,brown,0,.012,0,.244,.261,.223);
    orb(head,sand,.17,-.069,0,.145,.126,.165);
    cone(head,fur,-.147,.136,0,.19,.432,.19,1.02,.01);
    if(!lite){
      orb(head,brown,.102,.011,0,.167,.178,.201);
      orb(head,sand,.204,-.078,0,.134,.087,.15);
      orb(head,black,.302,-.016,0,.036,.029,.071);
      orb(head,black,.292,-.108,0,.04,.023,.105);
      orb(head,bright,.307,-.102,0,.024,.015,.097);
      for(const s of [-1,1]){
        orb(head,hair,-.067,.017,.215*s,.094,.107,.056);
        orb(head,sand,-.058,.014,.255*s,.067,.076,.026);
        orb(head,sand,.179,.034,.117*s,.097,.093,.078);
        orb(head,black,.203,.032,.147*s,.094,.048,.051,-.39);
        orb(head,eye,.21,.032,.156*s,.073,.029,.049,-.39);
        orb(head,black,.255,.02,.183*s,.016,.025,.016);
        orb(head,fur,.175,.088,.158*s,.134,.033,.049,-.42);
        cone(head,fur,.006,-.076,.166*s,.085,.229,.068,2.21,.015);
        for(let i=0;i<4;i++){
          const a=.24+i*.452;
          const m=cone(head,i===1?hair:fur,-.21*sin(a)+.058,.23*cos(a),s*.116,.096,.309,.1,a+.52,.022);
          m.rotation.x=s*.28;
        }
      }
      for(let i=0;i<5;i++){
        const a=i*.423;
        cone(head,i%2?fur:hair,-.257*sin(a)+.092,.239*cos(a),0,.109,.387,.101,a+.48,.01);
      }
    }
    cone(chest,red,.016,.568,0,.247,.124,.256,.12,.91);
    if(!lite){
      orb(chest,wine,0,.517,0,.254,.071,.263);
      orb(chest,red,-.212,.563,.022,.134,.103,.125);
    }
    const scarf=Array.from({length:lite?1:2},(_,j)=>Array.from({length:lite?4:15},(_,i)=>{
      const b=group(root),d=j?.097:.167;
      box(b,j?wine:red,0,0,0,.029,1.018,d);
      if(!lite)box(b,j?red:0xff7131,0,0,d*.465,.032,1.016,.009);
      return b;
    }));
    const tail=Array.from({length:lite?0:14},(_,i)=>cone(root,i>10?hair:brown,0,0,0,.049-.0014*i,1,.049-.0014*i,0,.98,6));

    // The real end cap, not the shaft centre, is the contact marker.
    const staff=group(root),tip=put(staff,new T.Object3D(),0,1.93,0);tip.name='contact';
    cone(staff,black,0,.45,0,.049,2.96,.049,0,1);
    for(const s of [-1,1]){
      const y=s>0?1.93:-1.03;
      cone(staff,gold,0,y-s*.186,0,.066,.372,.066,0,1);
      if(!lite)for(const [dist,c,r,h] of [[.022,bright,.073,.044],[.081,bronze,.067,.022],[.131,bright,.068,.021],[.303,bronze,.071,.033],[.36,bright,.076,.031],[.448,gold,.056,.025]]){
        cone(staff,c,0,y-s*dist,0,r,h,r,0,1);
      }
    }
    const limbs=[-1,1].map(s=>{
      const hand=group(root),foot=group(root),arm=group(root),fore=group(root),thigh=group(root),shin=group(root);
      cone(arm,night,0,0,0,.097,1,.097,0,.77);
      cone(fore,gold,0,0,0,.101,1,.101,0,.68);
      cone(thigh,night,0,0,0,.133,1,.125,0,.87);
      cone(shin,bronze,0,0,0,.113,1,.107,0,.72);
      orb(foot,black,.062,-.044,0,.169,.075,.085);
      orb(hand,brown,0,0,0,.094,.106,.099);
      const shoulder=group(root);
      orb(shoulder,gold,0,0,s*.025,.163,.143,.137);
      if(!lite){
        cone(arm,bronze,0,-.245,0,.16,.43,.152,0,.97);
        cone(arm,gold,0,-.162,0,.169,.175,.163,0,1);
        orb(shoulder,bronze,0,.022,s*.079,.16,.104,.125);
        orb(shoulder,bright,0,.032,s*.141,.112,.082,.068);
        cone(shoulder,gold,-.115,.076,.083*s,.068,.225,.1,.95,.035);
        for(let j=0;j<3;j++){
          cone(fore,j===0?red:bronze,0,-.357+j*.254,0,.102-j*.008,.09,.102-j*.008,0,1);
          cone(shin,j===0?gold:night,0,-.226+j*.239,0,.113-j*.008,.091,.111-j*.008,0,.99);
        }
        orb(arm,blue,0,.485,0,.091,.232,.091);
        orb(shin,gold,0,-.47,0,.131,.236,.129);
        orb(foot,gold,.174,-.047,0,.081,.064,.087);
        for(let j=0;j<4;j++)orb(hand,sand,.054,-.058+j*.039,s*.017,.047,.023,.069);
      }
      return {s,hand,foot,shoulder,arm,fore,thigh,shin};
    });
    // seconds, spine lean, axial twist, grip x/y, grip z, staff elevation, gaze
    const poses=[
      [0,-14,-16,.43,.33,.13,39,7],
      [.86,-23,-24,.49,.265,.18,26,12],
      [1.28,-52,-30,.482,.013,.25,11,14],
      [1.50,-39,-25,.56,.169,.23,21,18],
      [1.83,-66,-20,.57,.109,.21,18,10],
      [2.46,-61,-31,.535,.154,.235,14,13],
      [3.20,-69,-33,.488,.091,.231,8,16],
      [3.54,-63,-26,.535,.161,.204,25,13],
      [3.88,-25,4,.573,.665,.061,78,12],
      [4.17,13,24,.177,.984,.044,141,5],
      [4.27,17,29,.119,1.017,.052,149,4],
      [4.37,7,15,.332,1.011,.041,119,5],
      [4.46,-23,-19,.721,.834,.015,48,8],
      [4.5,-36,-29,.775,.64,0,14,10],
      [109/24,-39,-32,.775,.64,0,14,9],
      [111/24,-58,-43,.775,.64,0,19,13],
      [114/24,-28,-19,.775,.64,0,11,6],
      [118/24,-49,-37,.775,.64,0,16,5],
      [120/24,-44,-25,.775,.64,0,15,3],
      [122/24,-26,-14,.775,.64,0,13,2],
      [123/24,-21,-8,.786,.681,.0,14,-4],
      [126/24,19,17,.525,.79,.06,43,-8],
      [130/24,53,41,.303,.626,.163,98,13],
      [5.68,46,36,.252,.665,.207,112,22],
      [6.35,22,44,.247,.229,.22,54,3],
      [8,-14,4,.516,.196,.051,5,9]
    ];
    // Ankles relative to pelvis. Rear leg straightens before the leading leg folds.
    const legs=[
      [0,.323,-.814,-.332,-.814],
      [.86,.323,-.712,-.332,-.712],
      [1.28,.323,-.429,-.332,-.429],
      [1.42,.263,-.535,-.382,-.626],
      [1.5,.157,-.496,-.475,-.795],
      [1.75,-.284,-.482,-.922,-.107],
      [2.45,-.477,-.389,-.827,.229],
      [3.23,-.405,-.452,-.923,.041],
      [3.78,.063,-.465,-.754,-.389],
      [4.24,.257,-.504,-.612,-.668],
      [108/24,-.394,-.654,-.905,-.227],
      [112/24,-.01,-.444,-.764,.093],
      [115/24,-.347,-.38,-.794,.214],
      [119/24,-.61,-.42,-.92,-.06],
      [122/24,-.301,-.669,-.871,-.165],
      [125/24,.558,-.379,-.331,-.699],
      [129/24,.765,-.402,.339,-.43],
      [5.92,.774,-.435,.415,-.513],
      [6.5,.332,-.744,-.377,-.459],
      [8,-.283,-.627,-.685,-.576]
    ];
    function pose(t,phase=0){
      const seed=phase*PI*2;
      const [lean,twist,gx,gy,gz,angle,gaze]=keys(poses,t);
      const [fx,fy,bx,by]=keys(legs,t);
      const hit=max(0,t-4.5);
      const shake=sin(81*hit)*exp(-9.5*hit)*(1-ease((hit-.46)/.16));
      const flight=ease((t-1.41)/.39)*(1-ease((t-3.5)/.5));
      const a=angle*rad+.031*shake+flight*phase*.184;
      // Keep the shaft on the off side of the muzzle when crossing the face.
      const side=ease((t-1.48)/.24)*(1-ease((t-3.94)/.16));
      const bearing=.197*ease((t-4.35)/.09)*(1-ease((t-5.17)/.16));
      const holding=V(gx+1.93*cos(a)*(1-cos(bearing)),gy,mix(gz,.381,side)+1.93*cos(a)*sin(bearing));
      if(t*beats.fps>=beats.contact && t*beats.fps<beats.release)holding.set(2.65-1.93*cos(a)*cos(bearing),1.10-1.93*sin(a),1.93*cos(a)*sin(bearing));
      staff.position.copy(holding);
      staff.rotation.set(0,bearing,a-PI/2,'YXZ');
      chest.rotation.set(0,twist*rad+.89*bearing,lean*rad+.053*shake,'ZYX');
      head.rotation.set(0,(-twist*.9-6)*rad-.89*bearing,(gaze-lean)*rad-.043*shake,'YZX');
      chest.updateMatrix();
      for(const {s,hand,foot,shoulder,arm,fore,thigh,shin} of limbs){
        const from=V(.009,.432,.208*s).applyMatrix4(chest.matrix);
        // Choke up as the shaft passes over the head; reach from the scapula
        // instead of lengthening either forearm during the hit and recoil.
        const slip=ease((t-4.15)/.23)*(1-ease((t-5.30)/.22));
        const palm=V(0,s*(.222-(s>0?.152:.035)*slip),0).applyQuaternion(staff.quaternion).add(holding);
        const reach=palm.clone().sub(from),extra=max(0,reach.length()-.791);
        from.addScaledVector(reach.normalize(),extra);
        shoulder.position.copy(from);
        hand.position.copy(palm);hand.quaternion.copy(staff.quaternion);
        const elbow=bend(from,palm,V(-.45,-1,.89*s),.397);
        link(arm,from,elbow);link(fore,elbow,palm);
        const hip=V(0,0,s*.126),ankle=V(s>0?fx:bx,s>0?fy:by,s*.196);
        ankle.y+=flight*.075*sin(t*6+seed+s*1.66);
        const knee=bend(hip,ankle,V(.921,-.666,.389*s),.47);
        foot.position.copy(ankle);
        foot.rotation.z=-ease((t-(s>0?1.3:1.42))/.32)*(s>0?1.213:1.789)+.84*ease((t-5.14)/.321);
        link(thigh,hip,knee);link(shin,knee,ankle);
      }
      // Propagating wave: the loose ends catch up during the brace.
      scarf.forEach((parts,j)=>{
        let p=V(-.174,.565,.026).applyMatrix4(chest.matrix);
        parts.forEach((segment,i)=>{
          const u=(i+.5)/parts.length,d=t-.22*u;
          const rush=ease((d-1.24)/.557),whip=ease((d-4.48)/.26)*(1-ease((d-4.795)/.314));
          const reverse=ease((d-5.11)/.427);
          const pitch=.264+.414*(1-rush)+.453*sin(u*7-d*(rush?9:5)+j*1.6+seed)+.22*j+whip*(1.3+u*.85)+reverse*2.66;
          const dir=V(-cos(pitch),sin(pitch),.241*sin(j+u*4.032-d*7+seed)+.177*(j?1:-1)).normalize();
          const q=p.clone().addScaledVector(dir,(j?1.457:2.066)/parts.length);
          link(segment,p,q);segment.rotateY(.539*sin(u*8.8-7*t+j)+1.014);
          segment.scale.z=(1.162-.711*u)*(1-.42*ease((u-.844)/.156));
          p=q;
        });
      });
      let p=V(-.145,-.044,-.122);
      tail.forEach((segment,i)=>{
        const u=i/tail.length,q=.347*sin(t*4.8-4*u)+.557*u+3.75*u**5-.48;
        const next=p.clone().add(V(-.117*cos(q),.117*sin(q),-.031*sin(u*4+1.1)));
        link(segment,p,next);p=next;
      });
    }
    pose(0);return {root,pose,tip,head,limbs};
  };
})();
