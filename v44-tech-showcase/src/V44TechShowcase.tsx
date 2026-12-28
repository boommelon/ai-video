import React, {useEffect, useLayoutEffect, useMemo, useRef} from 'react';
import * as THREE from 'three';
import {
  AbsoluteFill,
  Audio,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {
  CameraImpactRig,
  CameraRigMode,
  CalloutAnchor,
  CinemaHardwareModule,
  CinemaThreeStage,
  ContourTerrain,
  DeterministicCameraRig,
  FiberDataStream,
  FilmAtmosphereOverlay,
  PaperRipWipe,
  PathFollower,
  TrackedCalloutOverlay,
  VolumetricSpotlightCone,
  WhipPanLayer,
  buildLiquidWavePath,
  circlePath,
  createBrushedMetalTexture,
  dampedSettle,
  evalMorphSmoothPath,
  morphEase,
  octagonRadarPath,
  prepareBranchMorph,
  prepareMorphPair,
  progressBarSlices,
  threeLaneRibbons,
} from '../../_lib/src';

// ============================================================================
// Pure Math & Geometry Helpers
// ============================================================================
function lerpHexColor(hexA: string, hexB: string, t: number): string {
  const u = Math.max(0, Math.min(1, t));
  const a = parseInt(hexA.slice(1), 16);
  const b = parseInt(hexB.slice(1), 16);
  const ar = (a >> 16) & 255;
  const ag = (a >> 8) & 255;
  const ab = a & 255;
  const br = (b >> 16) & 255;
  const bg = (b >> 8) & 255;
  const bb = b & 255;
  const rr = Math.round(ar + (br - ar) * u);
  const rg = Math.round(ag + (bg - ag) * u);
  const rb = Math.round(ab + (bb - ab) * u);
  return `#${((1 << 24) | (rr << 16) | (rg << 8) | rb).toString(16).slice(1)}`;
}

/** Open top-surface meniscus wave matching buildLiquidWavePath physics */
function buildMeniscusTopPath(params: {
  x: number;
  yBottom: number;
  width: number;
  fillHeight: number;
  frame: number;
  impactFrame: number;
  fps?: number;
  ampPx?: number;
  segments?: number;
}): string {
  const {
    x,
    yBottom,
    width,
    fillHeight,
    frame,
    impactFrame,
    fps = 30,
    ampPx = 22,
    segments = 32,
  } = params;
  const t = Math.max(0, (frame - impactFrame) / Math.max(1, fps));
  const env1 = dampedSettle(t, 2.8, 4.2);
  const env2 = dampedSettle(t, 5.4, 6.8) * 0.35;
  const yBase = yBottom - fillHeight;

  const pts: string[] = [];
  for (let i = 0; i <= segments; i++) {
    const u = i / segments;
    const px = x + u * width;
    const dy =
      ampPx * env1 * Math.cos(Math.PI * u) +
      ampPx * env2 * Math.sin(3 * Math.PI * u - 14 * t);
    pts.push(`${i === 0 ? 'M' : 'L'}${px.toFixed(1)},${(yBase + dy).toFixed(1)}`);
  }
  return pts.join(' ');
}

// ============================================================================
// Darkroom 3D Stage Accessories (Brushed Deck + Contact Shadow + Air Dust Motes)
// ============================================================================
const CONTACT_SHADOW_VERT = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const CONTACT_SHADOW_FRAG = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vec2 p = (vUv - 0.5) * 2.0;
    // Soft rounded-rect / elliptical ambient occlusion shadow directly beneath chassis
    float d = length(vec2(p.x * 0.86, p.y * 1.05));
    float shadow = exp(-d * d * 2.8) * 0.88;
    gl_FragColor = vec4(0.01, 0.015, 0.025, shadow);
  }
`;

const DarkroomBrushedDeck: React.FC = () => {
  const brushedTex = useMemo(() => {
    const tex = createBrushedMetalTexture(256);
    tex.repeat.set(6, 6);
    return tex;
  }, []);

  useEffect(() => {
    return () => {
      brushedTex.dispose();
    };
  }, [brushedTex]);

  return (
    <group>
      {/* Brushed darkroom studio metal table (zero contour leak) */}
      <mesh position={[0, -0.46, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[32, 32]} />
        <meshPhysicalMaterial
          color="#0A0F18"
          metalness={0.82}
          roughness={0.55}
          roughnessMap={brushedTex}
          bumpMap={brushedTex}
          bumpScale={0.004}
          envMapIntensity={0.62}
        />
      </mesh>
      {/* Physical soft ambient-occlusion contact shadow underneath hardware plinth */}
      <mesh position={[0, -0.452, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[5.4, 4.0]} />
        <shaderMaterial
          vertexShader={CONTACT_SHADOW_VERT}
          fragmentShader={CONTACT_SHADOW_FRAG}
          transparent
          depthWrite={false}
        />
      </mesh>
    </group>
  );
};

/** 56 deterministic floating dust motes catching the Tyndall spotlight beams */
const TyndallDustMotes: React.FC<{time: number; count?: number}> = ({
  time,
  count = 56,
}) => {
  const meshRef = useRef<THREE.InstancedMesh>(null);
  const seeds = useMemo(() => {
    const arr = new Float32Array(count * 4);
    for (let i = 0; i < count; i++) {
      const h1 = ((i * 0.6180339887) % 1) * 2 - 1;
      const h2 = ((i * 0.7548776662) % 1) * 2 - 1;
      const h3 = ((i * 0.5698402909) % 1) * 2 - 1;
      const h4 = (i * 0.4317281911) % 1;
      arr[i * 4] = h1 * 4.2; // x
      arr[i * 4 + 1] = 0.2 + (h2 * 0.5 + 0.5) * 3.4; // y
      arr[i * 4 + 2] = -2.4 + h3 * 2.2; // z
      arr[i * 4 + 3] = h4; // phase/size
    }
    return arr;
  }, [count]);

  const scratch = useMemo(
    () => ({
      pos: new THREE.Vector3(),
      quat: new THREE.Quaternion(),
      scale: new THREE.Vector3(),
      mat: new THREE.Matrix4(),
    }),
    [],
  );

  useLayoutEffect(() => {
    const inst = meshRef.current;
    if (!inst) return;
    for (let i = 0; i < count; i++) {
      const bx = seeds[i * 4];
      const by = seeds[i * 4 + 1];
      const bz = seeds[i * 4 + 2];
      const ph = seeds[i * 4 + 3];
      const dx = Math.sin(time * 0.45 + ph * 6.28) * 0.22;
      const dy = Math.cos(time * 0.35 + ph * 12.56) * 0.16 + time * 0.04;
      const r = 0.009 + (ph > 0.7 ? 0.009 : 0.004);
      scratch.pos.set(bx + dx, by + (dy % 2.4), bz);
      scratch.scale.set(r, r, r);
      scratch.mat.compose(scratch.pos, scratch.quat, scratch.scale);
      inst.setMatrixAt(i, scratch.mat);
    }
    inst.instanceMatrix.needsUpdate = true;
  }, [time, count, seeds, scratch]);

  return (
    <instancedMesh
      ref={meshRef}
      args={[undefined, undefined, count]}
      frustumCulled={false}
    >
      <sphereGeometry args={[1, 6, 6]} />
      <meshBasicMaterial
        color="#BCE3FF"
        transparent
        opacity={0.34}
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </instancedMesh>
  );
};

// ============================================================================
// Shared Minimal Editorial Masthead (with Top Scrim on Dark Scenes)
// ============================================================================
const EditorialHeader: React.FC<{
  actCode: string;
  title: string;
  subtitle: string;
  surface: 'dark' | 'paper';
  frame: number;
}> = ({actCode, title, subtitle, surface, frame}) => {
  const isDark = surface === 'dark';
  const ink = isDark ? '#F1F5F9' : '#141923';
  const muted = isDark ? '#94A3B8' : '#526071';
  const accent = isDark ? '#38BDF8' : '#B91C1C';
  const rule = isDark ? 'rgba(148, 163, 184, 0.24)' : 'rgba(20, 25, 35, 0.22)';
  const sec = (frame / 30).toFixed(2).padStart(5, '0');

  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      {/* Protective dark top scrim so 3D elements never occlude header or timecode */}
      {isDark && (
        <div
          style={{
            position: 'absolute',
            top: 0,
            left: 0,
            right: 0,
            height: 118,
            background:
              'linear-gradient(to bottom, rgba(4, 7, 13, 0.90) 0%, rgba(4, 7, 13, 0.55) 62%, rgba(4, 7, 13, 0) 100%)',
          }}
        />
      )}
      <div style={{position: 'relative', padding: '34px 64px 0 64px'}}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            borderBottom: `1.5px solid ${rule}`,
            paddingBottom: 13,
            fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
          }}
        >
          <div style={{display: 'flex', alignItems: 'center', gap: 16}}>
            <span
              style={{
                backgroundColor: accent,
                color: isDark ? '#04070D' : '#FFFDF8',
                fontSize: 12,
                fontWeight: 800,
                letterSpacing: 1.8,
                padding: '4px 10px',
                borderRadius: 2,
              }}
            >
              {actCode}
            </span>
            <span
              style={{
                color: ink,
                fontSize: 15,
                fontWeight: 800,
                letterSpacing: 2.2,
              }}
            >
              {title}
            </span>
            <span style={{color: muted, fontSize: 13, letterSpacing: 1.1}}>
              // {subtitle}
            </span>
          </div>

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 18,
              color: muted,
              fontSize: 12,
              letterSpacing: 1.5,
            }}
          >
            <span>V4.4 CINEMA ENGINE</span>
            <span style={{color: ink, fontWeight: 700}}>
              TC 00:{sec} · F{String(frame).padStart(3, '0')}
            </span>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ============================================================================
// ACT 1 (f0-f144): Precision CNC Hardware + True Tyndall Beams + 0.0px Lock
// ============================================================================
const ACT1_CAMERA: CameraRigMode = {
  type: 'orbital-arc',
  center: [0, 0.06, 0],
  radius: 6.25,
  startAngleRad: -0.58,
  endAngleRad: 8.15,
  startElevation: 1.72,
  endElevation: 2.18,
  focalMm: 45,
};

const ACT1_ANCHORS: CalloutAnchor[] = [
  {
    id: 'core-die',
    worldPos: [0.0, 0.41, 0.0],
    label: 'SILICON DIE // 4x4 MATRIX',
    metric: '98.4°C PEAK',
    offsetPx: [-200, -145],
    accent: '#38BDF8',
    enterFrame: 14,
  },
  {
    id: 'vram-bus',
    worldPos: [1.44, 0.14, 0.72],
    label: 'HEATSINK ARRAY // CNC',
    metric: '192-BIT GDDR7',
    offsetPx: [120, -82],
    accent: '#F59E0B',
    enterFrame: 24,
  },
  {
    id: 'cooling-shroud',
    worldPos: [-1.22, 0.36, 0.78],
    label: 'HEX FASTENER // TORQUE',
    metric: 'ACTIVE // 42dB',
    offsetPx: [-130, 108],
    accent: '#34D399',
    enterFrame: 34,
  },
];

const Act1Hardware3D: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const pulse = 0.35 + 0.28 * Math.sin(t * 2.8);

  return (
    <AbsoluteFill style={{backgroundColor: '#05080F'}}>
        <CinemaThreeStage
          bgColor="#05080F"
          fogDensity={0.032}
          exposure={1.12}
          envPreset="cinema-dark"
          envIntensity={1.1}
          envRotationY={t * 0.16}
          fov={45}
        >
        <DeterministicCameraRig
          mode={ACT1_CAMERA}
          handheldAmount={0.85}
          seed={1.7}
        />

        {/* Hero precision CNC anodized aluminum hardware with fins, hex bolts & lithographic silicon die */}
        <CinemaHardwareModule
          position={[0, 0.14, 0]}
          rotation={[0, 0, 0]}
          size={[2.8, 0.48, 1.9]}
          accentColor="#38BDF8"
          pulse={pulse}
          showFins
          showBolts
        />

        {/* Machined dark architectural sub-plinth (clean bolts, no extra fins) */}
        <CinemaHardwareModule
          position={[0, -0.34, 0]}
          rotation={[0, 0, 0]}
          size={[3.55, 0.18, 2.45]}
          accentColor="#F59E0B"
          pulse={0.12}
          showFins={false}
          showBolts
        />

        {/* Darkroom brushed metal stage table + physical contact shadow (ZERO terrain leak!) */}
        <DarkroomBrushedDeck />

        {/* Two unmistakable diagonal cinematic Tyndall volumetric light beams */}
        <VolumetricSpotlightCone
          time={t}
          position={[-1.2, 2.8, -1.2]}
          rotation={[0.14, 0, -0.44]}
          topRadius={0.34}
          bottomRadius={2.9}
          height={10.8}
          color="#67C2FF"
          intensity={0.76}
          softness={1.95}
        />
        <VolumetricSpotlightCone
          time={t + 2.4}
          position={[1.9, 3.0, -2.0]}
          rotation={[-0.08, 0, 0.4]}
          topRadius={0.32}
          bottomRadius={2.7}
          height={10.2}
          color="#FFA352"
          intensity={0.48}
          softness={2.15}
        />

        {/* 56 deterministic floating air dust motes inside the volumetric cones */}
        <TyndallDustMotes time={t} count={56} />
      </CinemaThreeStage>

      {/* 0.0px Synchronized 3D-to-2D Spatial Callout Overlay */}
      <TrackedCalloutOverlay
        anchors={ACT1_ANCHORS}
        cameraMode={ACT1_CAMERA}
        handheldAmount={0.85}
        seed={1.7}
      />

      <EditorialHeader
        actCode="ACT 01"
        title="PRECISION ANODIZED HARDWARE"
        subtitle="CNC FINS & SILICON DIE · VOLUMETRIC TYNDALL · 0.0PX LOCK"
        surface="dark"
        frame={frame}
      />

      <FilmAtmosphereOverlay
        surface="dark"
        grainOpacity={0.045}
        vignetteStrength={0.48}
      />
    </AbsoluteFill>
  );
};

// ============================================================================
// ACT 2 (f135-f297): fwidth Contour Terrain + Sleek Dual-Layer Fiber + Crane
// ============================================================================
const ACT2_CAMERA: CameraRigMode = {
  type: 'crane-curve',
  posPoints: [
    [-6.6, 5.8, 11.4],
    [-2.0, 3.8, 7.6],
    [1.8, 2.75, 5.4],
    [4.4, 2.35, 4.1],
  ],
  lookPoints: [
    [0.0, -0.35, 0.0],
    [0.12, -0.2, -0.35],
    [0.2, -0.1, -0.6],
    [0.1, -0.15, -0.8],
  ],
  startFocalMm: 34,
  endFocalMm: 48,
};

// Lowered graceful arcs so near-camera fibers never cross into top editorial header
const FIBER_PATHS: [number, number, number][][] = [
  [
    [-8.5, -0.9, 3.2],
    [-3.8, 0.72, 1.4],
    [0.0, 0.46, -0.5],
    [3.6, 0.78, -2.4],
    [8.5, -0.6, -4.5],
  ],
  [
    [-8.2, -1.0, 2.4],
    [-3.5, 0.56, 0.9],
    [0.0, 0.46, -0.5],
    [3.4, 0.62, -1.9],
    [8.2, -0.7, -3.8],
  ],
  [
    [-6.2, -0.7, 5.8],
    [-2.1, 0.58, 2.4],
    [0.0, 0.46, -0.5],
    [2.4, 0.68, -3.5],
    [6.4, -0.6, -7.2],
  ],
  [
    [-5.4, -0.8, 6.4],
    [-1.6, 0.42, 2.9],
    [0.0, 0.46, -0.5],
    [1.9, 0.54, -4.0],
    [5.8, -0.7, -7.8],
  ],
  [
    [7.8, -0.8, 4.0],
    [3.2, 0.74, 1.2],
    [0.0, 0.46, -0.5],
    [-3.4, 0.76, -2.8],
    [-7.8, -0.6, -6.2],
  ],
  [
    [7.2, -0.95, 4.8],
    [2.8, 0.54, 1.8],
    [0.0, 0.46, -0.5],
    [-2.9, 0.58, -3.4],
    [-7.2, -0.75, -6.8],
  ],
];

// Mathematically lock OPTICAL TRUNK anchor directly onto FIBER_PATHS[2] curve!
const OPTICAL_TRUNK_ANCHOR_POS: [number, number, number] = (() => {
  const c = new THREE.CatmullRomCurve3(
    FIBER_PATHS[2].map((p) => new THREE.Vector3(...p)),
    false,
    'centripetal',
    0.5,
  );
  const pt = c.getPointAt(0.38);
  return [pt.x, pt.y, pt.z];
})();

const ACT2_ANCHORS: CalloutAnchor[] = [
  {
    id: 'fiber-hub',
    worldPos: [0.0, 0.56, -0.5],
    label: 'FIBER HUB // INSTANCED',
    metric: '960 PULSES',
    offsetPx: [-180, -120],
    accent: '#F59E0B',
    enterFrame: 12,
  },
  {
    id: 'compute-ridge',
    worldPos: [1.75, 0.35, 0.85],
    label: 'COMPUTE RIDGE // FWIDTH',
    metric: '4-OCT FBM',
    offsetPx: [95, -75],
    accent: '#38BDF8',
    enterFrame: 22,
  },
  {
    id: 'optical-trunk',
    worldPos: OPTICAL_TRUNK_ANCHOR_POS,
    label: 'OPTICAL TRUNK',
    metric: '400 GBPS BUS',
    offsetPx: [110, 74],
    accent: '#34D399',
    enterFrame: 32,
  },
];

const Act2TerrainFiber3D: React.FC<{globalStartFrame: number}> = ({
  globalStartFrame,
}) => {
  const localFrame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = localFrame / fps;
  const globalFrame = globalStartFrame + localFrame;
  const pulse = 0.42 + 0.32 * Math.sin(t * 3.4);

  return (
    <WhipPanLayer
      direction="left"
      inDurationFrames={9}
      maxBlurPx={22}
      rgbSplitPx={2.0}
      settleOvershootPx={14}
    >
      <AbsoluteFill style={{backgroundColor: '#05080F'}}>
        <CinemaThreeStage
          bgColor="#05080F"
          fogDensity={0.036}
          exposure={1.08}
          envPreset="cinema-dark"
          envIntensity={0.82}
          envRotationY={t * 0.12}
          fov={38}
        >
          <DeterministicCameraRig
            mode={ACT2_CAMERA}
            handheldAmount={0.8}
            seed={3.1}
          />

          <ContourTerrain
            time={t}
            position={[0, -1.5, 0]}
            size={28}
            segments={160}
            amplitude={2.5}
            freq={0.22}
            scanRadius={(t * 2.6) % 11.5}
            baseColor="#0A1322"
            peakColor="#1E3A5F"
            lineColor="#38BDF8"
            fogColor="#05080F"
            fogDensity={0.036}
          />

          {/* Upgraded dual-layer ultra-slim conduits + 960 discrete cyan/gold micro-pulses */}
          <FiberDataStream
            time={t}
            paths={FIBER_PATHS}
            count={960}
            colorHead="#7DD3FC"
            colorTail="#0284C7"
            colorAccent="#F59E0B"
            speed={0.32}
            pulse={pulse}
          />

          {/* Central precision silicon compute hub */}
          <CinemaHardwareModule
            position={[0, 0.36, -0.5]}
            size={[0.96, 0.24, 0.96]}
            accentColor="#F59E0B"
            pulse={0.45}
            showFins
            showBolts
          />

          <VolumetricSpotlightCone
            time={t}
            position={[0.0, 4.2, -1.4]}
            rotation={[0, 0, -0.18]}
            topRadius={0.42}
            bottomRadius={4.3}
            height={11.5}
            color="#38BDF8"
            intensity={0.28}
            softness={2.4}
          />
        </CinemaThreeStage>

        <TrackedCalloutOverlay
          anchors={ACT2_ANCHORS}
          cameraMode={ACT2_CAMERA}
          handheldAmount={0.8}
          seed={3.1}
        />

        <EditorialHeader
          actCode="ACT 02"
          title="COMPUTE TOPOLOGY & FIBER BUS"
          subtitle="FWIDTH CONTOURS · DUAL-LAYER FIBER OPTICS · CRANE REVEAL"
          surface="dark"
          frame={globalFrame}
        />

        <FilmAtmosphereOverlay
          surface="dark"
          grainOpacity={0.045}
          vignetteStrength={0.48}
        />
      </AbsoluteFill>
    </WhipPanLayer>
  );
};

// ============================================================================
// ACT 3 (f285-f450): Vox / Wired Editorial Print Layout
//                    12fps PaperRipWipe + 1->3 Morph + Gradient Comet Follower
//                    + Precision Telemetry Radar + Lab Glass Liquid Tank
// ============================================================================
const LANE_TARGET_COLORS = ['#0369A1', '#0F766E', '#B45309'] as const;
const LANE_LABELS = [
  {name: 'NODE A // INFERENCE', share: '34%'},
  {name: 'NODE B // ROUTING', share: '33%'},
  {name: 'NODE C // MEMORY', share: '33%'},
] as const;
const LANE_YS = [345, 555, 765] as const;
const RADAR_AXES = [
  'LAT',
  'MEM',
  'IO',
  'PWR',
  'TPS',
  'CACHE',
  'SYNC',
  'THERM',
] as const;
const RADAR_VALUES = [0.84, 0.72, 0.91, 0.66, 0.88, 0.76, 0.82, 0.69] as const;

const Act3PaperMorphStage: React.FC<{globalStartFrame: number}> = ({
  globalStartFrame,
}) => {
  const localFrame = useCurrentFrame();
  const globalFrame = globalStartFrame + localFrame;

  const {branchMorphs, followerPathD, radarMorph} = useMemo(() => {
    const slices = progressBarSlices(144, 566, 420, 66, 3);
    const ribbons = threeLaneRibbons(144, 566, 876, LANE_YS, 22);
    const bMorphs = prepareBranchMorph(slices, ribbons, {samples: 72});

    const dx = 876 - 144;
    const c1x = 144 + dx * 0.28;
    const c2x = 144 + dx * 0.38;
    const fPath = LANE_YS.map(
      (yEnd) =>
        `M144,577 C${c1x.toFixed(1)},577 ${c2x.toFixed(1)},${(yEnd + 11).toFixed(1)} 876,${(yEnd + 11).toFixed(1)}`,
    ).join(' ');

    const rMorph = prepareMorphPair(
      circlePath(1498, 372, 102),
      octagonRadarPath(1498, 372, 108),
      {samples: 72},
    );

    return {branchMorphs: bMorphs, followerPathD: fPath, radarMorph: rMorph};
  }, []);

  // 1->3 Branch Morph timing: global f310..f355 -> local 25..70
  const morphRawU = Math.max(0, Math.min(1, (localFrame - 25) / 45));
  const morphP = morphEase(morphRawU);

  // Knob -> Octa-Radar Morph timing: global f320..f375 -> local 35..90
  const radarRawU = Math.max(0, Math.min(1, (localFrame - 35) / 55));
  const radarP = morphEase(radarRawU);
  const radarPathD = evalMorphSmoothPath(radarMorph, radarP, 0.16);
  const radarAngleDeg = ((localFrame * 2.4) % 360) - 90;
  const radarRad = (radarAngleDeg * Math.PI) / 180;

  // Radar data polygon vertices (expands as octagon unlocks)
  const radarCx = 1498;
  const radarCy = 372;
  const radarMaxR = 104;
  const dataScale = 0.25 + 0.75 * radarP;
  const radarDataPts = RADAR_VALUES.map((val, i) => {
    const a = -Math.PI / 2 + (i * Math.PI) / 4;
    const r = radarMaxR * val * dataScale;
    return {x: radarCx + Math.cos(a) * r, y: radarCy + Math.sin(a) * r};
  });
  const radarDataD =
    radarDataPts
      .map((pt, i) => `${i === 0 ? 'M' : 'L'}${pt.x.toFixed(1)},${pt.y.toFixed(1)}`)
      .join(' ') + ' Z';

  // Damped Liquid Load Tank timing: rises 28..86, slams at local 86 (f371), secondary jolt at local 110 (f395)
  const tankX = 1236;
  const tankYTop = 678;
  const tankW = 576;
  const tankH = 248;
  const tankYBottom = tankYTop + tankH;

  const fillRise = morphEase(Math.max(0, Math.min(1, (localFrame - 28) / 58)));
  const baseFillH = 48 + fillRise * 148;
  const secondarySlosh =
    localFrame >= 110
      ? 11 * dampedSettle((localFrame - 110) / 30, 3.1, 4.6)
      : 0;
  const waveAmp = localFrame >= 110 ? 12 : 24;
  const waveParams = {
    x: tankX,
    yBottom: tankYBottom,
    width: tankW,
    fillHeight: baseFillH + secondarySlosh * 0.35,
    frame: localFrame,
    impactFrame: 86,
    fps: 30,
    ampPx: waveAmp,
    segments: 32,
  };
  const liquidPathD = buildLiquidWavePath(waveParams);
  const meniscusTopD = buildMeniscusTopPath(waveParams);

  const loadPct = (20 + fillRise * 58.4).toFixed(1);
  const badgeOpacity = interpolate(localFrame, [58, 74], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const lockBadgeOpacity = interpolate(localFrame, [110, 122], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <PaperRipWipe
      direction="left-to-right"
      durationFrames={12}
      seed={4403}
      deckleWidthPx={20}
      edgeColor="#F7F3E8"
      shadowOpacity={0.58}
      jaggedSteps={120}
    >
      <CameraImpactRig
        impactFrames={[110]}
        intensity={1.1}
        durationFrames={7}
        flashOpacity={0.1}
        chromaticPulsePx={1.6}
      >
        <AbsoluteFill style={{backgroundColor: '#F4EFE4'}}>
          <svg
            width={1920}
            height={1080}
            style={{position: 'absolute', inset: 0}}
          >
            <defs>
              <pattern
                id="paper-grid-v44-r2"
                width="48"
                height="48"
                patternUnits="userSpaceOnUse"
              >
                <path
                  d="M 48 0 L 0 0 0 48"
                  fill="none"
                  stroke="rgba(20, 25, 35, 0.045)"
                  strokeWidth="1"
                />
              </pattern>
              <linearGradient
                id="liquid-grad-v44-r2"
                x1="0"
                y1="0"
                x2="0"
                y2="1"
              >
                <stop offset="0%" stopColor="#0284C7" stopOpacity="0.90" />
                <stop offset="55%" stopColor="#0369A1" stopOpacity="0.94" />
                <stop offset="100%" stopColor="#082F49" stopOpacity="0.98" />
              </linearGradient>
              <linearGradient
                id="tank-glass-glare"
                x1="0"
                y1="0"
                x2="1"
                y2="1"
              >
                <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.46" />
                <stop offset="35%" stopColor="#FFFFFF" stopOpacity="0.06" />
                <stop offset="100%" stopColor="#0F172A" stopOpacity="0.08" />
              </linearGradient>
              <clipPath id="tank-clip-v44-r2">
                <rect
                  x={tankX + 3}
                  y={tankYTop + 3}
                  width={tankW - 6}
                  height={tankH - 6}
                  rx={4}
                />
              </clipPath>
            </defs>

            {/* Full-bleed warm archival cotton paper drafting backdrop */}
            <rect width={1920} height={1080} fill="url(#paper-grid-v44-r2)" />

            {/* ================= VOX / WIRED EDITORIAL HAIRLINE ARCHITECTURE ================= */}
            {/* Vertical editorial column divider between left & right columns */}
            <line
              x1={1132}
              y1={146}
              x2={1132}
              y2={988}
              stroke="rgba(20, 25, 35, 0.22)"
              strokeWidth={1.2}
            />
            {/* Horizontal hairline divider between FIG 02 and FIG 03 */}
            <line
              x1={1160}
              y1={586}
              x2={1856}
              y2={586}
              stroke="rgba(20, 25, 35, 0.22)"
              strokeWidth={1.2}
            />
            {/* Editorial registration crosshairs (+) */}
            {[
              [64, 146],
              [1132, 146],
              [1856, 146],
              [1132, 586],
              [64, 988],
              [1132, 988],
              [1856, 988],
            ].map(([cx, cy], idx) => (
              <g key={idx} stroke="#141923" strokeWidth={1.2} opacity={0.45}>
                <line x1={cx - 6} y1={cy} x2={cx + 6} y2={cy} />
                <line x1={cx} y1={cy - 6} x2={cx} y2={cy + 6} />
              </g>
            ))}

            {/* ================= FIG. 01: 1->3 TOPOLOGY BRANCH MORPH + COMET FOLLOWER ================= */}
            <g>
              <line
                x1={64}
                y1={154}
                x2={1098}
                y2={154}
                stroke="#141923"
                strokeWidth={2.4}
              />
              <text
                x={64}
                y={186}
                fill="#B91C1C"
                fontSize={12}
                fontWeight={800}
                fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                letterSpacing={1.8}
              >
                FIG. 01
              </text>
              <text
                x={134}
                y={186}
                fill="#141923"
                fontSize={17}
                fontWeight={800}
                fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                letterSpacing={1.6}
              >
                1→3 TOPOLOGY BRANCH MORPH + GRADIENT COMET
              </text>
              <text
                x={64}
                y={212}
                fill="#526071"
                fontSize={13}
                fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                letterSpacing={0.6}
              >
                {morphP < 0.98
                  ? `CLEAVING 100% SATURATED SOURCE BAR → 3 BALANCED LANES (${Math.round(morphP * 100)}%)`
                  : 'CLOSED→CLOSED TOPOLOGY LOCKED · LUMINOUS COMET BEAMS ACTIVE'}
              </text>

              {/* Source annotation cleanly ABOVE bar with vertical pointer tick (ZERO overlap!) */}
              <g opacity={1 - morphP * 0.35}>
                <text
                  x={144}
                  y={476}
                  fill="#B91C1C"
                  fontSize={12}
                  fontWeight={800}
                  fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                  letterSpacing={1.4}
                >
                  100% OVERLOAD SOURCE
                </text>
                <line
                  x1={152}
                  y1={484}
                  x2={152}
                  y2={514}
                  stroke="#B91C1C"
                  strokeWidth={1.4}
                  strokeDasharray="3 3"
                />
              </g>

              {/* Dashed editorial blueprint ghost of original source bar once split begins */}
              {morphP > 0.01 && (
                <rect
                  x={144}
                  y={533}
                  width={420}
                  height={66}
                  rx={2}
                  fill="none"
                  stroke="rgba(185, 28, 28, 0.24)"
                  strokeWidth={1.2}
                  strokeDasharray="6 5"
                />
              )}

              {/* Pre-split: 100% seamless solid crimson bar (ZERO horizontal seams at f291!) */}
              {morphP <= 0.002 ? (
                <rect
                  x={144}
                  y={533}
                  width={420}
                  height={66}
                  rx={3}
                  fill="#C81E1E"
                  stroke="#7F1D1D"
                  strokeWidth={1.2}
                />
              ) : (
                /* True 1->3 Closed->Closed SVG Topology Morph Ribbons */
                branchMorphs.map((m, idx) => {
                  const d = evalMorphSmoothPath(m, morphP, 0.18);
                  const fillCol = lerpHexColor(
                    '#C81E1E',
                    LANE_TARGET_COLORS[idx],
                    morphP,
                  );
                  return (
                    <path
                      key={idx}
                      d={d}
                      fill={fillCol}
                      fillOpacity={0.92}
                      stroke="#141923"
                      strokeOpacity={0.18}
                      strokeWidth={0.9}
                    />
                  );
                })
              )}

              {/* Industrial Splitter Manifold Hub at x=144 origin */}
              <g>
                <rect
                  x={124}
                  y={522}
                  width={26}
                  height={88}
                  rx={3}
                  fill="#141923"
                  stroke="#475569"
                  strokeWidth={1.4}
                />
                {[544, 566, 588].map((py, idx) => (
                  <circle
                    key={idx}
                    cx={137}
                    cy={py}
                    r={3.2}
                    fill={
                      morphP > 0.15 ? LANE_TARGET_COLORS[idx] : '#EF4444'
                    }
                  />
                ))}
              </g>

              {/* True Gradient-Fading Luminous Comet PathFollower */}
              <PathFollower
                d={followerPathD}
                frame={localFrame}
                startFrame={76}
                durationFrames={34}
                strokeColor="#E0F7FF"
                glowColor="#38BDF8"
                strokeWidth={4.2}
                subpathStaggerFrames={4}
                showEnergyHead
                trailMode="comet"
                cometTailFraction={0.38}
              />

              {/* Right-side lane destination telemetry badges */}
              {LANE_YS.map((yLane, idx) => (
                <g key={idx} opacity={badgeOpacity}>
                  <rect
                    x={892}
                    y={yLane - 14}
                    width={204}
                    height={52}
                    rx={3}
                    fill="#141923"
                    stroke={LANE_TARGET_COLORS[idx]}
                    strokeWidth={1.8}
                  />
                  <rect
                    x={892}
                    y={yLane - 14}
                    width={6}
                    height={52}
                    fill={LANE_TARGET_COLORS[idx]}
                  />
                  <text
                    x={910}
                    y={yLane + 7}
                    fill="#94A3B8"
                    fontSize={11}
                    fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                    letterSpacing={1}
                  >
                    {LANE_LABELS[idx].name}
                  </text>
                  <text
                    x={910}
                    y={yLane + 29}
                    fill="#F8FAFC"
                    fontSize={17}
                    fontWeight={800}
                    fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                  >
                    {LANE_LABELS[idx].share} LOAD
                  </text>
                </g>
              ))}
            </g>

            {/* ================= FIG. 02: PRECISION KNOB -> OCTA-RADAR MORPH ================= */}
            <g>
              <line
                x1={1160}
                y1={154}
                x2={1856}
                y2={154}
                stroke="#141923"
                strokeWidth={2.4}
              />
              <text
                x={1160}
                y={186}
                fill="#0369A1"
                fontSize={12}
                fontWeight={800}
                fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                letterSpacing={1.8}
              >
                FIG. 02
              </text>
              <text
                x={1230}
                y={186}
                fill="#141923"
                fontSize={17}
                fontWeight={800}
                fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                letterSpacing={1.6}
              >
                KNOB → OCTA-RADAR TELEMETRY
              </text>

              {/* Outer 36-tick precision calibration compass ring */}
              {Array.from({length: 36}, (_, i) => {
                const a = (i * Math.PI * 2) / 36;
                const isMajor = i % 9 === 0;
                const r0 = isMajor ? 115 : 118;
                const r1 = 125;
                return (
                  <line
                    key={i}
                    x1={radarCx + Math.cos(a) * r0}
                    y1={radarCy + Math.sin(a) * r0}
                    x2={radarCx + Math.cos(a) * r1}
                    y2={radarCy + Math.sin(a) * r1}
                    stroke="#141923"
                    strokeWidth={isMajor ? 1.8 : 0.9}
                    opacity={isMajor ? 0.65 : 0.32}
                  />
                );
              })}

              {/* Concentric polar measurement rings */}
              {[34, 68, 102].map((r) => (
                <circle
                  key={r}
                  cx={radarCx}
                  cy={radarCy}
                  r={r}
                  fill="none"
                  stroke="rgba(20, 25, 35, 0.14)"
                  strokeWidth={1}
                  strokeDasharray="3 4"
                />
              ))}

              {/* 8 radial spokes + real engineering metric axis labels */}
              {RADAR_AXES.map((lbl, i) => {
                const a = -Math.PI / 2 + (i * Math.PI) / 4;
                const lx = radarCx + Math.cos(a) * 142;
                const ly = radarCy + Math.sin(a) * 140;
                return (
                  <g key={lbl}>
                    <line
                      x1={radarCx}
                      y1={radarCy}
                      x2={radarCx + Math.cos(a) * 110}
                      y2={radarCy + Math.sin(a) * 110}
                      stroke="rgba(20, 25, 35, 0.15)"
                      strokeWidth={1}
                    />
                    <text
                      x={lx}
                      y={ly + 4}
                      textAnchor="middle"
                      fill="#334155"
                      fontSize={11}
                      fontWeight={700}
                      fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                      letterSpacing={0.8}
                    >
                      {lbl}
                    </text>
                  </g>
                );
              })}

              {/* Morphing outer Circle -> Octagon Radar Frame */}
              <path
                d={radarPathD}
                fill="rgba(3, 105, 161, 0.06)"
                stroke="#141923"
                strokeWidth={2.6}
                strokeLinejoin="round"
              />

              {/* Real multi-axis telemetry data polygon + 8 crisp vertex nodes */}
              <path
                d={radarDataD}
                fill="rgba(2, 132, 199, 0.26)"
                stroke="#0284C7"
                strokeWidth={2.2}
                strokeLinejoin="round"
              />
              {radarDataPts.map((pt, i) => (
                <circle
                  key={i}
                  cx={pt.x}
                  cy={pt.y}
                  r={3.6}
                  fill="#FFFDF8"
                  stroke="#0369A1"
                  strokeWidth={1.8}
                />
              ))}

              {/* Faint trailing sweep wedge + crisp crimson radar pointer */}
              <path
                d={`M ${radarCx} ${radarCy} L ${(radarCx + Math.cos(radarRad - 0.38) * 104).toFixed(1)} ${(radarCy + Math.sin(radarRad - 0.38) * 104).toFixed(1)} A 104 104 0 0 1 ${(radarCx + Math.cos(radarRad) * 104).toFixed(1)} ${(radarCy + Math.sin(radarRad) * 104).toFixed(1)} Z`}
                fill="rgba(185, 28, 28, 0.12)"
              />
              <line
                x1={radarCx}
                y1={radarCy}
                x2={radarCx + Math.cos(radarRad) * 104}
                y2={radarCy + Math.sin(radarRad) * 104}
                stroke="#B91C1C"
                strokeWidth={2.2}
                strokeLinecap="round"
              />

              {/* Precision metallic bearing center knob */}
              <circle
                cx={radarCx}
                cy={radarCy}
                r={12}
                fill="#1E293B"
                stroke="#94A3B8"
                strokeWidth={1.6}
              />
              <circle cx={radarCx} cy={radarCy} r={4.5} fill="#E2E8F0" />

              <text
                x={1160}
                y={566}
                fill="#526071"
                fontSize={12}
                fontWeight={700}
                fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                letterSpacing={1.1}
              >
                {radarP > 0.95
                  ? 'STATE: OCTA-RADAR LOCKED · 8-AXIS TELEMETRY ACTIVE'
                  : `TOPOLOGY MORPH: ${Math.round(radarP * 100)}%`}
              </text>
            </g>

            {/* ================= FIG. 03: LAB GLASS DAMPED LIQUID TANK ================= */}
            <g>
              <text
                x={1160}
                y={624}
                fill="#0369A1"
                fontSize={12}
                fontWeight={800}
                fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                letterSpacing={1.8}
              >
                FIG. 03
              </text>
              <text
                x={1230}
                y={624}
                fill="#141923"
                fontSize={17}
                fontWeight={800}
                fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                letterSpacing={1.6}
              >
                DAMPED LIQUID LOAD TANK
              </text>
              <text
                x={1812}
                y={624}
                textAnchor="end"
                fill="#0369A1"
                fontSize={19}
                fontWeight={800}
                fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
              >
                {loadPct}% NOMINAL
              </text>

              {/* External left precision calibrated ruler (NEVER swallowed by dark liquid!) */}
              {[0, 0.25, 0.5, 0.75, 1].map((lvl) => {
                const ty = tankYBottom - lvl * tankH;
                return (
                  <g key={lvl}>
                    <line
                      x1={tankX - 18}
                      y1={ty}
                      x2={tankX - 4}
                      y2={ty}
                      stroke="#141923"
                      strokeWidth={1.6}
                    />
                    <text
                      x={tankX - 24}
                      y={ty + 4}
                      textAnchor="end"
                      fill="#334155"
                      fontSize={11}
                      fontWeight={700}
                      fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                    >
                      {Math.round(lvl * 100)}%
                    </text>
                  </g>
                );
              })}
              {/* Fine 5% sub-ticks along left external scale */}
              {Array.from({length: 20}, (_, i) => {
                if (i % 5 === 0) return null;
                const ty = tankYBottom - (i / 20) * tankH;
                return (
                  <line
                    key={i}
                    x1={tankX - 10}
                    y1={ty}
                    x2={tankX - 4}
                    y2={ty}
                    stroke="#64748B"
                    strokeWidth={0.9}
                  />
                );
              })}

              {/* Thick-walled borosilicate lab glass chamber */}
              <rect
                x={tankX}
                y={tankYTop}
                width={tankW}
                height={tankH}
                rx={6}
                fill="#EAE4D5"
                stroke="rgba(15, 23, 42, 0.36)"
                strokeWidth={3.5}
              />
              {/* Inner glass cavity wall */}
              <rect
                x={tankX + 4}
                y={tankYTop + 4}
                width={tankW - 8}
                height={tankH - 8}
                rx={3}
                fill="none"
                stroke="rgba(255, 255, 255, 0.65)"
                strokeWidth={1.4}
              />

              {/* Subtle interior horizontal reference hairlines */}
              {[0.25, 0.5, 0.75].map((lvl) => {
                const ty = tankYBottom - lvl * tankH;
                return (
                  <line
                    key={lvl}
                    x1={tankX + 6}
                    y1={ty}
                    x2={tankX + tankW - 6}
                    y2={ty}
                    stroke="rgba(15, 23, 42, 0.12)"
                    strokeWidth={1}
                    strokeDasharray="4 6"
                  />
                );
              })}

              {/* Damped fluid body + 2.5px luminous cyan-white surface-tension Meniscus Highlight */}
              <g clipPath="url(#tank-clip-v44-r2)">
                <path d={liquidPathD} fill="url(#liquid-grad-v44-r2)" />
                {/* Top meniscus glow & crisp surface tension highlight */}
                <path
                  d={meniscusTopD}
                  fill="none"
                  stroke="#BAE6FD"
                  strokeWidth={5.5}
                  strokeOpacity={0.32}
                  strokeLinecap="round"
                />
                <path
                  d={meniscusTopD}
                  fill="none"
                  stroke="#E0F7FF"
                  strokeWidth={2.5}
                  strokeLinecap="round"
                />
                {/* Diagonal borosilicate glass specular glare band */}
                <polygon
                  points={`${tankX},${tankYTop} ${tankX + 165},${tankYTop} ${tankX + 60},${tankYBottom} ${tankX},${tankYBottom}`}
                  fill="url(#tank-glass-glare)"
                />
              </g>

              {/* Final Impact Lock-in Stamp at f395+ */}
              <g opacity={lockBadgeOpacity}>
                <rect
                  x={1606}
                  y={878}
                  width={194}
                  height={34}
                  rx={3}
                  fill="#0F172A"
                  stroke="#34D399"
                  strokeWidth={1.2}
                />
                <text
                  x={1703}
                  y={900}
                  textAnchor="middle"
                  fill="#34D399"
                  fontSize={12}
                  fontWeight={800}
                  fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                  letterSpacing={1.5}
                >
                  ● SYSTEM LOCKED
                </text>
              </g>
            </g>
          </svg>

          <EditorialHeader
            actCode="ACT 03"
            title="TOPOLOGY MORPH & FLUID PHYSICS"
            subtitle="12FPS PAPER RIP · 1→3 BRANCH MORPH · LAB GLASS SLOSH"
            surface="paper"
            frame={globalFrame}
          />

          <FilmAtmosphereOverlay
            surface="paper"
            grainOpacity={0.04}
            vignetteStrength={0.18}
          />
        </AbsoluteFill>
      </CameraImpactRig>
    </PaperRipWipe>
  );
};

// ============================================================================
// MAIN COMPOSITION: 15.0s (450f @ 30fps, 1920x1080)
// ============================================================================
export const V44TechShowcase: React.FC = () => {
  return (
    <AbsoluteFill style={{backgroundColor: '#05080F'}}>
      <Audio src={staticFile('showcase_v44.wav')} />

      {/* Act 1: f0-f144 (9f overlap under Act 2 WhipPan) */}
      <Sequence from={0} durationInFrames={144}>
        <Act1Hardware3D />
      </Sequence>

      {/* Act 2: f135-f297 (12f overlap under Act 3 PaperRipWipe) */}
      <Sequence from={135} durationInFrames={162}>
        <Act2TerrainFiber3D globalStartFrame={135} />
      </Sequence>

      {/* Act 3: f285-f450 */}
      <Sequence from={285} durationInFrames={165}>
        <Act3PaperMorphStage globalStartFrame={285} />
      </Sequence>
    </AbsoluteFill>
  );
};
