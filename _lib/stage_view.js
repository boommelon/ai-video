// Offline rehearsal stage. All distances are metres, local +Z faces forward.
(function () {
  "use strict";

  window.makeStage = function makeStage(canvas, bundle) {
    const T = window.THREE, V = T.Vector3;
    const renderer = new T.WebGLRenderer({ canvas, preserveDrawingBuffer: true, antialias: false });
    const world = new T.Scene(), camera = new T.PerspectiveCamera(35, 1, .01, 200);
    const resources = new Set();
    function keep(resource) { resources.add(resource); return resource; }
    const pass = { value: 0 }, distance = { value: 0 };
    const up = new V(0, 1, 0), forward = new V(0, 0, 1);
    const ball = keep(new T.SphereGeometry(1, 32, 20));

    // Shared surface shader, including the control passes. Keep the same geometry
    // and z-buffer in every pass, even for black occluders.
    function paint(owner, hex, finish = 0, pattern = "") {
      const rgb = new T.Vector3(...[16, 8, 0].map(b => ((hex >> b) & 255) / 255));
      return keep(new T.ShaderMaterial({
        uniforms: { pass, distanceToTarget: distance, owner: { value: owner },
          dye: { value: rgb }, gloss: { value: finish } },
        vertexShader: `
          varying vec3 n, v, local;
          void main(){
            vec4 p = modelViewMatrix * vec4(position, 1.);
            v = -p.xyz;
            n = normalMatrix * normal;
            local = position;
            gl_Position = projectionMatrix * p;
          }`,
        fragmentShader: `
          varying vec3 n, v, local;
          uniform vec3 dye;
          uniform float gloss, pass, owner, distanceToTarget;
          float band(float x,float width){
            float aa = max(.0001,fwidth(x))*.55;
            return 1.-smoothstep(width-aa,width+aa,abs(x));
          }
          void main(){
            if(pass != 0.){
              // Signed camera-space distance, anchored to the shot rather than
              // per-frame extrema to keep held poses stable.
              float delta = distanceToTarget-v.z;
              float g = pass < 0. ? .52+.48*delta/(.64+abs(delta)) : float(pass == owner);
              gl_FragColor = vec4(vec3(g),1.);
              return;
            }
            vec3 albedo = dye;
            ${pattern}
            vec3 N = normalize(n), E = normalize(v);
            vec3 L = normalize(mat3(viewMatrix)*vec3(-.68,1.,-.42));
            vec3 F = normalize(mat3(viewMatrix)*vec3(.6,.7,.8));
            float key = dot(N,L), fill = dot(N,F);
            float sun = smoothstep(-.08,.14,key)*.24 + max(key,0.)*.43;
            float edge = pow(1.-clamp(dot(N,E),0.,1.),3.);
            float shine = pow(max(0.,dot(N,normalize(L+E))),32.);
            float sheen = pow(max(0.,dot(N,normalize(F+E))),20.);
            vec3 color = albedo * (vec3(.49,.51,.65) + vec3(1.,.87,.65)*sun
                       + vec3(.34,.39,.44)*max(fill,0.));
            color += (.09 + .55*gloss)*(shine*vec3(1.,.93,.75) + sheen*vec3(.46,.64,.78));
            color += edge*mix(vec3(.07,.13,.24),vec3(1.,.8,.49),smoothstep(-.1,.7,key));
            if(gloss < 0.) color = dye;
            gl_FragColor = vec4(color,1.);
          }`
      }));
    }

    function group(parent) {
      const g = new T.Group();
      parent.add(g);
      return g;
    }
    function mesh(parent, geo, mat, x = 0, y = 0, z = 0) {
      const m = new T.Mesh(geo, mat);
      m.position.set(x,y,z);
      parent.add(m);
      return m;
    }
    function oval(parent, mat, x,y,z, w,h,d) {
      const m = mesh(parent, ball, mat, x,y,z);
      m.scale.set(w,h,d);
      return m;
    }
    // Sweep a tailored profile in horizontal sections [height, half width,
    // half depth, forward shift, front rise]. Rows run from bottom to top.
    function cut(parent, mat, ...rows) {
      const p = [], idx = [], steps = 24;
      function ring([y,w,d=w,z=0,rise=0], cap) {
        for (let i=0; i<steps; i++) {
          const a = i*Math.PI*2/steps;
          p.push(cap ? 0 : w*Math.sin(a), y+(cap ? 0 : rise*Math.cos(a)), z+(cap ? 0 : d*Math.cos(a)));
        }
      }
      ring(rows[0], true);
      for (const row of rows) ring(row);
      ring(rows[rows.length-1], true);
      for (let j=0; j<=rows.length; j++) {
        for (let i=0; i<steps; i++) {
          const a = j*steps+i, b = j*steps+(i+1)%steps;
          idx.push(a,b,a+steps, b,b+steps,a+steps);
        }
      }
      const geo = keep(new T.BufferGeometry());
      geo.setAttribute("position", new T.Float32BufferAttribute(p,3));
      geo.setIndex(idx);
      geo.computeVertexNormals();
      return mesh(parent, geo, mat);
    }

    function orient(obj, origin, vertical, front) {
      const y = vertical.clone().normalize(), x = new V().crossVectors(y, front);
      if (x.lengthSq() < 1e-8) x.crossVectors(y, Math.abs(y.z)<.9 ? forward : up);
      x.normalize();
      obj.position.copy(origin);
      obj.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(x,y,new V().crossVectors(x,y)));
    }
    function actor(name, spec, id) {
      const size = spec.size || 1, root = group(world);
      root.scale.setScalar(size);
      const tint = parseInt(spec.color.slice(1),16), shell = paint(id, tint, .55);
      const crown = paint(id, tint, .46, `
        float stripe = abs(local.x);
        albedo = mix(dye,vec3(1.,.92,.75),max(band(stripe,.015),band(stripe-.024,.002)));
      `);
      const glove = paint(id,tint,.38,`
        float h = local.y-.15*abs(local.z);
        albedo *= 1.-.57*smoothstep(.38,.45,h);
        albedo = mix(albedo,vec3(1.,.89,.65),band(h-.35,.055));
        albedo *= 1.-.4*band(local.y+.24-.13*abs(local.z),.026);
      `);
      const pants = paint(id,0x393f63,.04,`
        float stripe = abs(local.z+.09*local.y+.013);
        albedo *= 1.-.33*band(stripe,.034)+.43*band(stripe-.032,.003);
      `);
      const plate = paint(id,tint,.43,`
        float arc = local.y-.37*abs(local.x)+.11*local.z;
        albedo *= 1.-.26*smoothstep(.315,.32,arc);
        albedo = mix(albedo,vec3(1.,.84,.57),band(arc-.338,.005));
      `);
      const cloth = paint(id, 0x303555), ink = paint(id, 0x13172c, .15);
      const trim = paint(id, 0xffca72, .65), white = paint(id, 0xfff2d7, .35);
      const light = paint(id, 0xffecab, -1);
      const torso = group(root), head = group(root), hips = group(root);

      // Soft tunic, breastplate, folded collar and wide sash.
      cut(torso, cloth, [-.04,.16,.11],[.13,.126,.092],[.29,.154,.109],[.45,.186,.115],[.494,.086]);
      cut(torso, plate, [.22,.126,.102,0,-.041],[.235,.152,.117,0,-.043],
          [.389,.204,.144,.009,-.012],[.456,.188,.125],[.493,.105,.094]);
      cut(torso, trim, [.253,.164,.13,.003,-.043],[.265,.168,.133,.003,-.043]);
      cut(torso, ink, [.443,.155,.154,0,-.04],[.49,.118,.099],[.527,.087,.081]);
      cut(torso, shell, [.459,.159,.163,0,-.036],[.504,.143,.141,-.009,-.023],[.544,.099,.092,-.008]);
      oval(torso, ink, 0,.343,.15, .039,.039,.013);
      oval(torso, trim, 0,.343,.158, .029,.029,.012);
      cut(torso, ink, [.045,.157,.114],[.118,.146,.11],[.13,.133,.101]);
      cut(torso, trim, [.065,.157,.115],[.077,.155,.115]);
      oval(torso, trim, 0,.09,.112, .04,.036,.012);
      oval(hips, cloth, 0,.002,0, .17,.114,.116);
      oval(head, ink, 0,-.108,-.016, .066,.088,.064);

      // Visored sparring helmet. The luminous slit and jaw follow the nose.
      cut(head, ink, [-.105,.045,.055,.019],[-.064,.088,.099,.01],
          [.004,.111,.124,.003],[.064,.103,.107],[.104,.062,.068]);
      cut(head, white, [-.116,.054,.066,.025],[-.084,.089,.1,.023],
          [-.046,.105,.115,.014,.012],[-.038,.105,.115,.014,.012]);
      cut(head, crown, [-.008,.116,.133,-.01,.034],[.025,.119,.136,-.008,.021],
          [.077,.102,.112,-.013],[.115,.064,.078,-.012],[.129,.029,.041,-.01]);
      for (const s of [-1,1]) {
        const eye = oval(head, light, s*.046,.001,.113, .034,.009,.009);
        eye.rotation.y = s*.48;
        eye.rotation.z = s*.17;
        oval(head, ink, s*.102,-.01,-.022, .023,.056,.056);
        oval(head, trim, s*.116,-.01,-.022, .014,.038,.038);
        oval(head, shell, s*.123,-.01,-.022, .01,.025,.025);
      }

      const limbs = ["R","L"].map(side => {
        const arm = group(root), fore = group(root), thigh = group(root);
        const shin = group(root), foot = group(root);
        oval(arm, ink, 0,-.155,0, .069,.207,.071);
        cut(arm, shell, [-.124,.083],[-.107,.099],[-.026,.104],[.046,.083],[.076,.042]);
        cut(arm, white, [-.097,.101],[-.081,.104]);
        oval(fore, ink, 0,0,0, .063,.064,.063);
        cut(fore, cloth, [-.265,.048],[-.085,.071],[-.024,.053]);
        cut(fore, shell, [-.211,.058],[-.183,.065],[-.083,.078],[-.049,.061]);
        cut(fore, trim, [-.22,.059],[-.202,.061]);
        cut(fore, ink, [-.266,.069],[-.226,.067]);
        const fist = oval(root, glove, 0,0,0, .08,.08,.08);

        // Loose training trousers taper into rigid knee and shin guards.
        cut(thigh, pants, [-.463,.063],[-.391,.092],[-.32,.102,.108,.008],
            [-.299,.096],[-.154,.112,.118],[-.032,.098],[.037,.066]);
        cut(thigh, ink, [-.426,.089],[-.372,.098]);
        cut(thigh, shell, [-.402,.096],[-.379,.099]);
        oval(shin, ink, 0,0,0, .081,.086,.085);
        oval(shin, shell, 0,-.003,.051, .078,.086,.05);
        cut(shin, cloth, [-.45,.045],[-.217,.074,.076,-.006],[-.083,.071],[-.018,.064]);
        cut(shin, shell, [-.39,.058,.06],[-.341,.065,.067],
            [-.185,.086,.094,.002,.022],[-.134,.081,.085,.002,.019]);
        cut(shin, trim, [-.366,.064,.066],[-.352,.066,.068]);
        cut(foot, ink, [-.075,.064,.132,.054],[-.056,.072,.137,.054],[-.036,.069,.13,.054]);
        cut(foot, white, [-.056,.073,.137,.054],[-.04,.074,.138,.054],
            [-.004,.069,.122,.046,-.018],[.042,.06,.073,0,-.017],[.066,.056,.058]);
        cut(foot, shell, [.011,.068,.085,.012,-.019],[.053,.07,.076,0,-.014],[.072,.063]);
        return { side, arm, fore, fist, thigh, shin, foot };
      });
      return row => {
        const joint = k => new V().fromArray(row[name+"."+k]).divideScalar(size);
        const hip = joint("Hip"), spine = joint("Neck").sub(hip);
        const face = joint("Nose").sub(joint("Head"));
        const lateral = joint("LShoulder").sub(joint("RShoulder"));
        const front = lateral.cross(spine).normalize();
        orient(torso,hip,spine,front);
        orient(head,joint("Head"),joint("Head").sub(joint("Neck")).addScaledVector(face,-.16),face);
        const across = joint("LHip").sub(joint("RHip")).normalize();
        orient(hips,hip,spine,across.clone().cross(spine));
        for (const {side,arm,fore,fist,thigh,shin,foot} of limbs) {
          const p = k => joint(side+k);
          const toe = p("Toe").sub(p("Ankle"));
          const segment = (obj,a,b,len,dir) => {
            const axis = p(a).sub(p(b));
            orient(obj,p(a),axis,dir);
            obj.scale.y = axis.length()/len;
          };
          segment(arm,"Shoulder","Elbow",.318,front);
          segment(fore,"Elbow","Wrist",.303,front);
          fist.position.copy(p("Wrist"));
          fist.quaternion.copy(fore.quaternion);
          segment(thigh,"Hip","Knee",.452,toe);
          segment(shin,"Knee","Ankle",.445,toe);
          // Recover the stance rotation from the rig's inclined toe vector.
          const soleUp = toe.clone().cross(across).addScaledVector(toe,-.035/.144);
          orient(foot,p("Ankle"),soleUp,toe);
        }
      };
    }

    const names = bundle.actor_order ?? Object.keys(bundle.actors);
    const update = names.map((name,i) => actor(name,bundle.actors[name],i+1));
    for (const e of bundle.events) {
      if (e.kind !== "handoff") continue;
      const prop = group(world);
      prop.scale.setScalar(e.width/2);
      mesh(prop, ball, paint(0,0xffbe29,.7,`
        float h = local.y;
        albedo = mix(dye,vec3(.17,.1,.27),band(h,.27));
        albedo = mix(albedo,vec3(1.,.98,.82),band(h,.081));
      `));
      update.push(row => {
        const p = row["prop."+e.id];
        prop.visible = !!p;
        if (p) prop.position.fromArray(p);
      });
    }

    // A physical reference for off-target actions. Resume this motion from
    // the same drawing as the hands, including when scrubbing across a cut.
    if (bundle.witness) {
      const sheet = bundle.witness, top = sheet.frames[0].top;
      const flag = group(world);
      flag.position.fromArray(top);
      const length = new V().fromArray(sheet.frames[0].bottom).distanceTo(flag.position);
      const paper = paint(0,0xfff9df,.12,`
        if (abs(local.y+.36)<.038 || local.y<-.46) albedo=vec3(.91,.21,.09);
        if (abs(local.x)>.44) albedo=vec3(.80,.68,.47);
      `);
      mesh(flag,keep(new T.BoxGeometry(1,1,1)),paper,0,-length/2,0).scale.set(sheet.width,length,.006);
      oval(flag,paint(0,0xefab3b,.6),0,0,0,.04,.014,.015);
      const baseline = mesh(world,keep(new T.BoxGeometry(.014,.006,2.9)),paper,top[0],.002,top[2]);
      baseline.renderOrder = 1;
      update.push((row,index) => { flag.rotation.z = sheet.frames[index].angle; });
    }
    // A small projected silhouette softens over the mat. Keep it separate from
    // the actors so it never contaminates depth or segmentation.
    const shadow = keep(new T.WebGLRenderTarget(512,512,{ depthBuffer:false }));
    const center = { value: new T.Vector2() };
    const caster = keep(new T.ShaderMaterial({
      uniforms: { center },
      vertexShader: `
        uniform vec2 center;
        void main(){
          vec3 p = (modelMatrix * vec4(position,1.)).xyz;
          gl_Position = vec4((p.xz + p.y*vec2(.68,.42) - center)/3.,0.,1.);
        }`,
      fragmentShader: 'void main(){gl_FragColor=vec4(1.);}',
      side: T.DoubleSide
    }));
    const quad = keep(new T.PlaneGeometry(2,2));
    function screen(uniforms, fragmentShader) {
      const scene = new T.Scene();
      const m = mesh(scene,quad,keep(new T.ShaderMaterial({
        uniforms, depthTest:false, depthWrite:false,
        vertexShader: `
          varying vec2 st;
          void main(){
            st = position.xy;
            gl_Position = vec4(st,0.,1.);
          }`, fragmentShader
      })));
      m.frustumCulled = false;
      return scene;
    }
    const feet = names.flatMap(() => [new V(),new V()]);
    const hall = screen({ center, shade:{value:shadow.texture}, feet:{value:feet} },`
      varying vec2 st;
      uniform mat4 projectionMatrix;
      uniform sampler2D shade;
      uniform vec2 center;
      uniform vec3 feet[${feet.length}];
      float line(float x,float w){
        float aa = max(.0001,fwidth(x));
        return 1.-smoothstep(w-aa*.5,w+aa*.5,abs(x));
      }
      void main(){
        vec3 ray = normalize(vec3(st.x/projectionMatrix[0][0],st.y/projectionMatrix[1][1],-1.)*mat3(viewMatrix));
        vec2 origin = cameraPosition.xz;
        float a = max(.0001,dot(ray.xz,ray.xz)), b = dot(origin,ray.xz);
        float wall = (-b+sqrt(max(0.,b*b+a*(49.-dot(origin,origin)))))/a;
        float t = -cameraPosition.y/min(-.0001,ray.y);
        vec3 p = cameraPosition + ray*t;
        float r = length(p.xz);
        vec3 gold = vec3(1.,.76,.45);
        vec3 col;
        if(ray.y < 0. && t>0. && (t < wall || wall<=0.)){
          vec2 q = p.xz;
          float angle = atan(q.y,q.x);
          float seam = min(abs(fract(q.x+.5)-.5),abs(fract(q.y+.5)-.5));
          col = mix(vec3(.255,.323,.478),vec3(.097,.122,.24),smoothstep(.3,5.,r));
          col -= .027*line(seam,.002);
          col += .11*line(r-1.55,.012)+.07*line(r-1.61,.004)+.055*line(r-.45,.007);
          col += .32*gold*line(sin(32.*angle),.064)*line(r-1.52,.028);
          col += .14*gold*line(r-1.57,.01)*line(sin(4.*angle),.29);
          float strip = q.x-1.62*q.y;
          col += vec3(.31,.18,.075)*smoothstep(-2.7,-1.8,strip)*(1.-smoothstep(.1,.6,strip));
          vec2 uv = .5+(q-center)/6.;
          float s = 0.;
          if(abs(uv.x-.5)<.49 && abs(uv.y-.5)<.49){
            for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++)
              s += texture2D(shade,uv+vec2(float(x),float(y))*.0019).r;
          }
          col *= 1.-s*.055;
          for(int i=0;i<${feet.length};i++){
            vec2 d = (q-feet[i].xz);
            col *= 1.-.76*exp(-dot(d,d)*48.-max(0.,feet[i].y-.05)*13.);
          }
        }else{
          vec3 hit = cameraPosition + ray*wall;
          float az = atan(hit.x,-hit.z), h = hit.y;
          float panel = fract(az*8./3.141593);
          float paper = smoothstep(.1,.13,panel)*(1.-smoothstep(.93,.96,panel));
          float slats = smoothstep(.04,.16,abs(fract(panel*6.)-.5));
          float base = smoothstep(.31,.37,h);
          col = mix(vec3(.097,.122,.24),vec3(.045,.049,.138),smoothstep(.2,5.,h));
          col += vec3(.092,.125,.19)*paper*base*mix(.74,1.,slats);
          col += vec3(.41,.22,.08)*exp(-abs(h-.21)*10.)*.6;
          col += gold*.26*line(h-.21,.014);
          float sun = exp(-pow(abs(az+.61)*2.46,2.)-pow(abs(h-2.5)*.32,2.));
          col += vec3(.84,.52,.25)*sun*(.65+.35*paper*slats*base);
          col += vec3(.081,.087,.157)*exp(-abs(h-.52));
        }
        col *= 1.-.17*dot(st,st);
        gl_FragColor = vec4(col,1.);
      }`);

    // Resolve multisampling only for shaded images. Masks must stay binary.
    const target = keep(new T.WebGLRenderTarget(1,1));
    target.samples = renderer.capabilities.isWebGL2 ? 4 : 0;
    const copy = screen({ source:{value:target.texture} },`
      varying vec2 st;
      uniform sampler2D source;
      void main(){gl_FragColor = texture2D(source,st*.5+.5);}
    `);
    renderer.autoClear = false;
    function draw(frame, mode = "beauty") {
      const w = canvas.width, h = canvas.height;
      const shot = bundle.shots.find(s => s.start<=frame && frame<s.end);
      const row = (mode==="before" ? bundle.before : bundle.frames)[bundle.exposure[frame]];
      if (!shot || !row) throw new RangeError("Invalid output frame");
      const cam = shot.camera, look = new V().fromArray(cam.look);
      camera.position.fromArray(cam.eye);
      const aim = look.clone().sub(camera.position);
      camera.up.set(0,1,0);
      if (!aim.x && !aim.z) camera.up.set(0,0,Math.sign(aim.y));
      camera.lookAt(look);
      camera.aspect = w/h;
      camera.fov = cam.fov;
      camera.updateProjectionMatrix();
      distance.value = aim.length();
      for (const move of update) move(row,bundle.exposure[frame]);
      renderer.setViewport(0,0,w,h);
      renderer.setRenderTarget(null);
      renderer.clear();
      if (mode==="depth" || mode.startsWith("mask:")) {
        const index = names.indexOf(mode.slice(5));
        pass.value = mode==="depth" ? -1 : index<0 ? names.length+1 : index+1;
        renderer.render(world,camera);
        return;
      }
      pass.value = 0;
      center.value.set(look.x,look.z);
      names.forEach((name,i) => ["R","L"].forEach((side,j) => {
        feet[2*i+j].fromArray(row[name+"."+side+"Ankle"])
          .lerp(new V().fromArray(row[name+"."+side+"Toe"]),.4);
      }));
      renderer.setRenderTarget(shadow);
      renderer.clear();
      world.overrideMaterial = caster;
      renderer.render(world,camera);
      world.overrideMaterial = null;
      target.setSize(w,h);
      renderer.setRenderTarget(target);
      renderer.clear();
      renderer.render(hall,camera);
      renderer.render(world,camera);
      renderer.setRenderTarget(null);
      renderer.render(copy,camera);
    }
    function dispose() {
      for (const r of resources) r.dispose();
      renderer.dispose();
    }
    return { draw, dispose };
  };
})();
