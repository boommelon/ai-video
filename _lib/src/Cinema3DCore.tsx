import React, {useEffect, useLayoutEffect} from 'react';
import * as THREE from 'three';
import {useThree} from '@react-three/fiber';
import {ThreeCanvas} from '@remotion/three';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';

// ============================================================================
// 1. Pure Math Camera Engine (Zero React Dependency, 100% Frame-Deterministic)
// ============================================================================

const clampUnit = (v: number): number => Math.max(0, Math.min(1, v));

export const easeQuintOut = (t: number): number =>
  1 - Math.pow(1 - clampUnit(t), 5);

export const easeQuartOut = (t: number): number =>
  1 - Math.pow(1 - clampUnit(t), 4);

export const easeExpoOut = (t: number): number =>
  t >= 1 ? 1 : 1 - Math.pow(2, -10 * clampUnit(t));

export const easeCubicInOut = (t: number): number => {
  const u = clampUnit(t);
  return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
};

/** 35mm full-frame focal length (mm) -> vertical FOV (degrees) */
export function focalLengthToFov(focalMm: number, sensorHeightMm = 24): number {
  const safeFocal = Math.max(1, focalMm);
  return (2 * Math.atan(sensorHeightMm / (2 * safeFocal)) * 180) / Math.PI;
}

export type CameraRigMode =
  | {
      type: 'dolly-push';
      startPos: [number, number, number];
      endPos: [number, number, number];
      target: [number, number, number];
      startFocalMm?: number;
      endFocalMm?: number;
      /** Subtle continuous drift after settle (m/s) to prevent dead-stop feel */
      driftZ?: number;
    }
  | {
      type: 'orbital-arc';
      center: [number, number, number];
      radius: number;
      startAngleRad: number;
      endAngleRad: number;
      startElevation: number;
      endElevation: number;
      focalMm?: number;
    }
  | {
      type: 'crane-curve';
      posPoints: [number, number, number][];
      lookPoints: [number, number, number][];
      startFocalMm?: number;
      endFocalMm?: number;
    }
  | {
      type: 'dolly-zoom';
      target: [number, number, number];
      baseDistance: number;
      elevationY: number;
      startFocalMm: number;
      endFocalMm: number;
    };

export interface EvaluatedCameraState {
  position: THREE.Vector3;
  lookAt: THREE.Vector3;
  fov: number;
  rollRad: number;
}

/**
 * Pure frame-deterministic camera evaluator.
 * Shared by <DeterministicCameraRig> (3D) and project3DTo2D / projectWorldPointsToScreen (2D)
 * to guarantee 0.0px tracking alignment with zero frame lag.
 */
export function evaluateCameraState(
  frame: number,
  fps: number,
  durationInFrames: number,
  mode: CameraRigMode,
  handheldAmount = 1.0,
  seed = 1.0,
): EvaluatedCameraState {
  const safeFps = Math.max(1, fps);
  const t = frame / safeFps;
  const uRaw = clampUnit(frame / Math.max(1, durationInFrames - 1));
  const pos = new THREE.Vector3();
  const target = new THREE.Vector3();
  let focalMm = 42;

  if (mode.type === 'dolly-push') {
    const e = easeQuintOut(uRaw);
    pos.set(
      THREE.MathUtils.lerp(mode.startPos[0], mode.endPos[0], e),
      THREE.MathUtils.lerp(mode.startPos[1], mode.endPos[1], e),
      THREE.MathUtils.lerp(mode.startPos[2], mode.endPos[2], e) -
        (mode.driftZ ?? 0.04) * t,
    );
    target.set(...mode.target);
    focalMm = THREE.MathUtils.lerp(
      mode.startFocalMm ?? 38,
      mode.endFocalMm ?? 48,
      e,
    );
  } else if (mode.type === 'orbital-arc') {
    const e = easeCubicInOut(uRaw);
    const angle =
      THREE.MathUtils.lerp(mode.startAngleRad, mode.endAngleRad, e) + 0.04 * t;
    const elev = THREE.MathUtils.lerp(
      mode.startElevation,
      mode.endElevation,
      e,
    );
    target.set(...mode.center);
    pos.set(
      target.x + Math.sin(angle) * mode.radius,
      target.y + elev,
      target.z + Math.cos(angle) * mode.radius,
    );
    focalMm = mode.focalMm ?? 45;
  } else if (mode.type === 'crane-curve') {
    const e = easeQuintOut(uRaw);
    if (mode.posPoints.length >= 2) {
      const posCurve = new THREE.CatmullRomCurve3(
        mode.posPoints.map((p) => new THREE.Vector3(...p)),
        false,
        'centripetal',
        0.5,
      );
      posCurve.getPointAt(e, pos);
    } else if (mode.posPoints.length === 1) {
      pos.set(...mode.posPoints[0]);
    }
    if (mode.lookPoints.length >= 2) {
      const lookCurve = new THREE.CatmullRomCurve3(
        mode.lookPoints.map((p) => new THREE.Vector3(...p)),
        false,
        'centripetal',
        0.5,
      );
      lookCurve.getPointAt(e, target);
    } else if (mode.lookPoints.length === 1) {
      target.set(...mode.lookPoints[0]);
    }
    focalMm = THREE.MathUtils.lerp(
      mode.startFocalMm ?? 35,
      mode.endFocalMm ?? 55,
      e,
    );
  } else if (mode.type === 'dolly-zoom') {
    const e = easeCubicInOut(uRaw);
    const startF = Math.max(1, mode.startFocalMm);
    focalMm = THREE.MathUtils.lerp(startF, mode.endFocalMm, e);
    const dist = mode.baseDistance * (focalMm / startF);
    target.set(...mode.target);
    pos.set(target.x, target.y + mode.elevationY, target.z + dist);
  }

  // Deterministic multi-frequency handheld breathing (zero Math.random)
  const s = seed * 1.6180339;
  const hx =
    0.022 *
    handheldAmount *
    (0.55 * Math.sin(2 * Math.PI * 0.37 * t + s) +
      0.3 * Math.sin(2 * Math.PI * 0.89 * t + s * 2.1) +
      0.15 * Math.sin(2 * Math.PI * 1.73 * t + s * 3.7));
  const hy =
    0.016 *
    handheldAmount *
    (0.6 * Math.sin(2 * Math.PI * 0.29 * t + s * 1.3) +
      0.28 * Math.sin(2 * Math.PI * 0.71 * t + s * 2.9) +
      0.12 * Math.sin(2 * Math.PI * 1.49 * t + s * 4.3));
  const rollRad =
    0.0045 *
    handheldAmount *
    (0.65 * Math.sin(2 * Math.PI * 0.23 * t + s * 0.7) +
      0.35 * Math.sin(2 * Math.PI * 0.61 * t + s * 1.9));

  pos.x += hx;
  pos.y += hy;

  return {
    position: pos,
    lookAt: target,
    fov: focalLengthToFov(focalMm),
    rollRad,
  };
}

// ============================================================================
// 2. Procedural Studio HDRI / PMREM Environment (Zero External .hdr Files)
// ============================================================================

export type StudioEnvPreset = 'cinema-dark' | 'neutral-room';

export interface CinemaEnvironmentProps {
  preset?: StudioEnvPreset;
  /** Three.js 0.187 native IBL intensity, recommended 0.55 ~ 0.85 */
  intensity?: number;
  /** Environment Y-axis rotation in radians for subtle metallic highlight sweep */
  rotationY?: number;
}

function buildCinemaDarkStudioScene(): THREE.Scene {
  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color('#04070D');

  // 1. Overhead softbox (cool neutral white, linear HDR > 1.0)
  const topPanel = new THREE.Mesh(
    new THREE.PlaneGeometry(14, 6),
    new THREE.MeshBasicMaterial({
      color: new THREE.Color().setRGB(5.2, 5.6, 6.2),
      side: THREE.DoubleSide,
    }),
  );
  topPanel.position.set(0, 7.5, 1.0);
  topPanel.rotation.x = Math.PI / 2;
  envScene.add(topPanel);

  // 2. Front-left narrow cyan rim strip (HDR intensity ~7.0)
  const leftStrip = new THREE.Mesh(
    new THREE.PlaneGeometry(1.6, 10),
    new THREE.MeshBasicMaterial({
      color: new THREE.Color().setRGB(1.8, 5.4, 7.8),
      side: THREE.DoubleSide,
    }),
  );
  leftStrip.position.set(-7.5, 2.2, 4.5);
  leftStrip.lookAt(0, 0, 0);
  envScene.add(leftStrip);

  // 3. Back-right warm amber rim strip (Teal & Orange cinematic separation)
  const rightRim = new THREE.Mesh(
    new THREE.PlaneGeometry(2.2, 9),
    new THREE.MeshBasicMaterial({
      color: new THREE.Color().setRGB(7.2, 4.1, 1.6),
      side: THREE.DoubleSide,
    }),
  );
  rightRim.position.set(7.2, 3.0, -5.0);
  rightRim.lookAt(0, 0, 0);
  envScene.add(rightRim);

  // 4. Subtle floor bounce (prevents crushed black underside on metals)
  const floorBounce = new THREE.Mesh(
    new THREE.PlaneGeometry(20, 20),
    new THREE.MeshBasicMaterial({
      color: new THREE.Color().setRGB(0.28, 0.34, 0.44),
      side: THREE.DoubleSide,
    }),
  );
  floorBounce.position.set(0, -5.5, 0);
  floorBounce.rotation.x = -Math.PI / 2;
  envScene.add(floorBounce);

  return envScene;
}

export const CinemaEnvironment: React.FC<CinemaEnvironmentProps> = ({
  preset = 'cinema-dark',
  intensity = 0.72,
  rotationY = 0,
}) => {
  const {gl, scene} = useThree();

  useEffect(() => {
    const pmrem = new THREE.PMREMGenerator(gl);
    pmrem.compileEquirectangularShader();

    const sourceScene =
      preset === 'neutral-room'
        ? new RoomEnvironment()
        : buildCinemaDarkStudioScene();

    // sigma = 0.04 softens softbox edges to eliminate jagged specular aliasing
    const renderTarget = pmrem.fromScene(sourceScene, 0.04);
    scene.environment = renderTarget.texture;
    scene.environmentIntensity = intensity;
    if (scene.environmentRotation) {
      scene.environmentRotation.set(0, rotationY, 0);
    }

    return () => {
      scene.environment = null;
      renderTarget.dispose();
      pmrem.dispose();
      if (sourceScene instanceof RoomEnvironment) {
        sourceScene.dispose();
      } else {
        sourceScene.traverse((obj) => {
          if ((obj as THREE.Mesh).isMesh) {
            const m = obj as THREE.Mesh;
            m.geometry?.dispose();
            if (Array.isArray(m.material)) {
              m.material.forEach((mat) => mat.dispose());
            } else {
              m.material?.dispose();
            }
          }
        });
      }
    };
  }, [gl, scene, preset]);

  // Synchronous per-frame update without rebuilding PMREM
  scene.environmentIntensity = intensity;
  if (scene.environmentRotation) {
    scene.environmentRotation.set(0, rotationY, 0);
  }

  return null;
};

// ============================================================================
// 3. CinemaThreeStage (ACES Filmic + 3-Point Physical Lighting + FogExp2)
// ============================================================================

interface CinemaStageSyncProps {
  bgColor: string;
  fogDensity: number;
  exposure: number;
}

const CinemaStageSync: React.FC<CinemaStageSyncProps> = ({
  bgColor,
  fogDensity,
  exposure,
}) => {
  const {gl, scene} = useThree();

  useLayoutEffect(() => {
    gl.toneMapping = THREE.ACESFilmicToneMapping;
    gl.toneMappingExposure = exposure;
    gl.outputColorSpace = THREE.SRGBColorSpace;
    if (scene.background instanceof THREE.Color) {
      scene.background.set(bgColor);
    } else {
      scene.background = new THREE.Color(bgColor);
    }
    if (scene.fog instanceof THREE.FogExp2) {
      scene.fog.color.set(bgColor);
      scene.fog.density = fogDensity;
    } else {
      scene.fog = new THREE.FogExp2(bgColor, fogDensity);
    }
  }, [gl, scene, bgColor, fogDensity, exposure]);

  return null;
};

export interface CinemaThreeStageProps {
  children: React.ReactNode;
  bgColor?: string;
  fogDensity?: number;
  exposure?: number;
  envPreset?: StudioEnvPreset;
  envIntensity?: number;
  envRotationY?: number;
  /** Initial camera vertical FOV; per-frame pose is driven by DeterministicCameraRig */
  fov?: number;
  near?: number;
  far?: number;
}

export const CinemaThreeStage: React.FC<CinemaThreeStageProps> = ({
  children,
  bgColor = '#05080F',
  fogDensity = 0.038,
  exposure = 1.08,
  envPreset = 'cinema-dark',
  envIntensity = 0.72,
  envRotationY = 0,
  fov = 38,
  near = 0.1,
  far = 120,
}) => {
  const {width, height} = useVideoConfig();

  return (
    <ThreeCanvas
      width={width}
      height={height}
      dpr={[1, 1]}
      camera={{fov, near, far, position: [0, 2.2, 8.5]}}
      gl={{
        antialias: true,
        alpha: false,
        powerPreference: 'high-performance',
        toneMapping: THREE.ACESFilmicToneMapping,
        toneMappingExposure: exposure,
        outputColorSpace: THREE.SRGBColorSpace,
      }}
      onCreated={({gl, scene}) => {
        gl.toneMapping = THREE.ACESFilmicToneMapping;
        gl.toneMappingExposure = exposure;
        gl.outputColorSpace = THREE.SRGBColorSpace;
        scene.background = new THREE.Color(bgColor);
        scene.fog = new THREE.FogExp2(bgColor, fogDensity);
      }}
    >
      <CinemaStageSync
        bgColor={bgColor}
        fogDensity={fogDensity}
        exposure={exposure}
      />

      {/* 1. Procedural darkroom IBL reflection */}
      <CinemaEnvironment
        preset={envPreset}
        intensity={envIntensity}
        rotationY={envRotationY}
      />

      {/* 2. Restrained ambient base (prevents dead black without washing contrast) */}
      <hemisphereLight args={['#1E293B', '#03050A', 0.28]} />

      {/* 3. Three-point cinematic physical lighting (Key / Fill / Rim) */}
      {/* Key Light: 5200K warm-neutral front-left 45deg */}
      <directionalLight
        position={[6.5, 8.5, 6.0]}
        intensity={2.4}
        color="#FFF5E6"
      />

      {/* Fill Light: 7800K cool cyan-blue low-right */}
      <directionalLight
        position={[-7.0, 2.5, 4.5]}
        intensity={0.85}
        color="#67B8FF"
      />

      {/* Rim Light: Three.js 0.187 physical candela intensity (160 cd, decay=2) */}
      <spotLight
        position={[-4.5, 6.5, -7.5]}
        angle={0.55}
        penumbra={0.85}
        intensity={160}
        decay={2}
        distance={30}
        color="#FF9E4F"
      />

      {children}
    </ThreeCanvas>
  );
};

// ============================================================================
// 4. DeterministicCameraRig (Drives R3F Camera via Pure evaluateCameraState)
// ============================================================================

export interface DeterministicCameraRigProps {
  mode: CameraRigMode;
  handheldAmount?: number;
  seed?: number;
}

export const DeterministicCameraRig: React.FC<DeterministicCameraRigProps> = ({
  mode,
  handheldAmount = 1.0,
  seed = 1.0,
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const {camera} = useThree();

  useLayoutEffect(() => {
    const cam = camera as THREE.PerspectiveCamera;
    const state = evaluateCameraState(
      frame,
      fps,
      durationInFrames,
      mode,
      handheldAmount,
      seed,
    );

    cam.position.copy(state.position);
    cam.up.set(Math.sin(state.rollRad), Math.cos(state.rollRad), 0);
    cam.lookAt(state.lookAt);

    if (Math.abs(cam.fov - state.fov) > 1e-4) {
      cam.fov = state.fov;
      cam.updateProjectionMatrix();
    }
    cam.updateMatrixWorld(true);
  }, [frame, fps, durationInFrames, mode, handheldAmount, seed, camera]);

  return null;
};

// ============================================================================
// 5. 3D-to-2D Zero-Lag Spatial Projection & TrackedCalloutOverlay
// ============================================================================

export interface ProjectedPoint2D {
  x: number;
  y: number;
  visible: boolean;
  distance: number;
  ndcZ: number;
}

// Reused virtual camera & scratch vectors (zero per-frame allocations)
const virtualCam = new THREE.PerspectiveCamera(45, 16 / 9, 0.1, 120);
const tempWorldVec = new THREE.Vector3();
const tempViewVec = new THREE.Vector3();

function configureVirtualCamera(
  frame: number,
  fps: number,
  durationInFrames: number,
  width: number,
  height: number,
  cameraMode: CameraRigMode,
  handheldAmount: number,
  seed: number,
): EvaluatedCameraState {
  const camState = evaluateCameraState(
    frame,
    fps,
    durationInFrames,
    cameraMode,
    handheldAmount,
    seed,
  );

  virtualCam.aspect = width / Math.max(1, height);
  virtualCam.fov = camState.fov;
  virtualCam.position.copy(camState.position);
  virtualCam.up.set(Math.sin(camState.rollRad), Math.cos(camState.rollRad), 0);
  virtualCam.lookAt(camState.lookAt);
  virtualCam.updateProjectionMatrix();
  virtualCam.updateMatrixWorld(true);
  virtualCam.matrixWorldInverse.copy(virtualCam.matrixWorld).invert();

  return camState;
}

function projectSingleWithConfiguredCam(
  wx: number,
  wy: number,
  wz: number,
  camPos: THREE.Vector3,
  width: number,
  height: number,
): ProjectedPoint2D {
  tempWorldVec.set(wx, wy, wz);
  const distance = tempWorldVec.distanceTo(camPos);

  // View-space Z check strictly culls points behind camera or outside near/far planes
  tempViewVec.copy(tempWorldVec).applyMatrix4(virtualCam.matrixWorldInverse);
  const inFrontOfCamera =
    tempViewVec.z < -virtualCam.near && tempViewVec.z > -virtualCam.far;

  // Project into NDC [-1, 1]
  tempWorldVec.project(virtualCam);

  const visible =
    inFrontOfCamera &&
    tempWorldVec.z >= -1 &&
    tempWorldVec.z <= 1 &&
    tempWorldVec.x >= -1.25 &&
    tempWorldVec.x <= 1.25 &&
    tempWorldVec.y >= -1.25 &&
    tempWorldVec.y <= 1.25;

  return {
    x: (tempWorldVec.x * 0.5 + 0.5) * width,
    y: (-tempWorldVec.y * 0.5 + 0.5) * height,
    visible,
    distance,
    ndcZ: tempWorldVec.z,
  };
}

/**
 * Pure frame function: projects multiple 3D world coordinates into exact 2D screen pixels.
 * Zero React state, zero 1-frame lag, 0.0px error against <DeterministicCameraRig>.
 */
export function projectWorldPointsToScreen(
  worldPoints: [number, number, number][],
  frame: number,
  fps: number,
  durationInFrames: number,
  width: number,
  height: number,
  cameraMode: CameraRigMode,
  handheldAmount = 1.0,
  seed = 1.0,
): ProjectedPoint2D[] {
  const camState = configureVirtualCamera(
    frame,
    fps,
    durationInFrames,
    width,
    height,
    cameraMode,
    handheldAmount,
    seed,
  );

  return worldPoints.map(([wx, wy, wz]) =>
    projectSingleWithConfiguredCam(
      wx,
      wy,
      wz,
      camState.position,
      width,
      height,
    ),
  );
}

/**
 * Convenience single-point wrapper for 3D-to-2D projection.
 */
export function project3DTo2D(
  worldPoint: [number, number, number],
  frame: number,
  fps: number,
  durationInFrames: number,
  width: number,
  height: number,
  cameraMode: CameraRigMode,
  handheldAmount = 1.0,
  seed = 1.0,
): ProjectedPoint2D {
  const camState = configureVirtualCamera(
    frame,
    fps,
    durationInFrames,
    width,
    height,
    cameraMode,
    handheldAmount,
    seed,
  );
  return projectSingleWithConfiguredCam(
    worldPoint[0],
    worldPoint[1],
    worldPoint[2],
    camState.position,
    width,
    height,
  );
}

export interface CalloutAnchor {
  id: string;
  worldPos: [number, number, number];
  label: string;
  metric: string;
  /** 45-degree leader line offset in px */
  offsetPx?: [number, number];
  accent?: string;
  enterFrame?: number;
}

export interface TrackedCalloutOverlayProps {
  anchors: CalloutAnchor[];
  cameraMode: CameraRigMode;
  handheldAmount?: number;
  seed?: number;
}

export const TrackedCalloutOverlay: React.FC<TrackedCalloutOverlayProps> = ({
  anchors,
  cameraMode,
  handheldAmount = 1.0,
  seed = 1.0,
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames, width, height} = useVideoConfig();

  const projected = projectWorldPointsToScreen(
    anchors.map((a) => a.worldPos),
    frame,
    fps,
    durationInFrames,
    width,
    height,
    cameraMode,
    handheldAmount,
    seed,
  );

  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <svg width={width} height={height} style={{overflow: 'visible'}}>
        {anchors.map((a, idx) => {
          const p = projected[idx];
          const localFrame = frame - (a.enterFrame ?? 0);
          if (!p.visible || localFrame < 0) return null;

          const accent = a.accent ?? '#38BDF8';
          const [ox, oy] = a.offsetPx ?? [130, -90];
          const elbowX =
            p.x + Math.sign(ox || 1) * Math.min(Math.abs(ox), Math.abs(oy));
          const elbowY = p.y + oy;
          const endX = p.x + ox;
          const endY = elbowY;

          // 30fps precision target-lock choreography
          const lockP = easeExpoOut(clampUnit(localFrame / 6));
          const lineP = easeExpoOut(clampUnit((localFrame - 2) / 9));
          const boxOpacity =
            localFrame < 6
              ? 0
              : localFrame === 7
                ? 0.35
                : clampUnit((localFrame - 6) / 5);

          const pathD = `M ${p.x.toFixed(2)} ${p.y.toFixed(2)} L ${elbowX.toFixed(2)} ${elbowY.toFixed(2)} L ${endX.toFixed(2)} ${endY.toFixed(2)}`;
          const totalLen =
            Math.hypot(elbowX - p.x, elbowY - p.y) + Math.abs(endX - elbowX);

          const reticleR = 14 + (1 - lockP) * 26;
          const alignRight = ox < 0;

          // Dynamic auto-width panel sizing so monospace text never clips the right border
          const estLabelW = a.label.length * 8.6;
          const estMetricW = a.metric.length * 13.2;
          const boxW = Math.max(220, Math.ceil(Math.max(estLabelW, estMetricW)) + 36);
          const boxH = 54;
          const boxX = alignRight ? endX - boxW - 8 : endX + 8;

          return (
            <g key={a.id}>
              {/* 3D anchor reticle ring & solid core */}
              <circle
                cx={p.x}
                cy={p.y}
                r={reticleR}
                fill="none"
                stroke={accent}
                strokeWidth={1.6}
                opacity={0.85 * lockP}
              />
              <circle cx={p.x} cy={p.y} r={3.2} fill="#FFFFFF" />

              {/* 45-degree documentary elbow leader line */}
              <path
                d={pathD}
                fill="none"
                stroke={accent}
                strokeWidth={1.8}
                strokeDasharray={totalLen}
                strokeDashoffset={totalLen * (1 - lineP)}
              />

              {/* Telemetry readout panel */}
              <g
                transform={`translate(${boxX.toFixed(1)}, ${(endY - boxH / 2).toFixed(1)})`}
                opacity={boxOpacity}
              >
                <rect
                  width={boxW}
                  height={boxH}
                  rx={4}
                  fill="rgba(5, 10, 20, 0.86)"
                  stroke={accent}
                  strokeWidth={1.2}
                />
                <text
                  x={16}
                  y={21}
                  fill="#94A3B8"
                  fontSize={12}
                  fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                  letterSpacing={1.1}
                >
                  {a.label}
                </text>
                <text
                  x={16}
                  y={44}
                  fill="#F8FAFC"
                  fontSize={19}
                  fontWeight={700}
                  fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                >
                  {a.metric}
                </text>
              </g>
            </g>
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};
