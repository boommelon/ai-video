import React, {useMemo, useRef, useLayoutEffect} from 'react';
import * as THREE from 'three';
import {useThree} from '@react-three/fiber';
import {ShaderBackdrop, SceneSegment} from '../../_lib/src';

const N_OSC = 320;

interface OscInit {
  x: number;
  y: number;
  z: number;
  omega: number;
  theta0: number;
}

function hash01(i: number, salt: number): number {
  const s = Math.sin(i * 12.9898 + salt * 78.233) * 43758.5453;
  return s - Math.floor(s);
}

const OSC_INIT: OscInit[] = Array.from({length: N_OSC}, (_, i) => {
  const phi = Math.acos(1 - (2 * (i + 0.5)) / N_OSC);
  const theta = Math.PI * (1 + Math.sqrt(5)) * i;
  const r = 0.65 + 0.80 * Math.pow(hash01(i, 1), 0.55);
  return {
    x: r * Math.sin(phi) * Math.cos(theta),
    y: r * Math.sin(phi) * Math.sin(theta),
    z: r * Math.cos(phi),
    omega: 3.6 + (hash01(i, 2) - 0.5) * 3.6,
    theta0: hash01(i, 3) * Math.PI * 2,
  };
});

export interface KuramotoSceneProps {
  t: number;
  seg: SceneSegment;
  sceneT: number;
  segDur: number;
  enterEase: number;
  exitDive: number;
  syncR: number;
  couplingK: number;
  pulse: number;
}

export const KuramotoScene: React.FC<KuramotoSceneProps> = ({
  t,
  seg,
  sceneT,
  enterEase,
  exitDive,
  syncR,
  couplingK,
  pulse,
}) => {
  const {camera} = useThree();
  const {scene, palette} = seg;
  const meshRef = useRef<THREE.InstancedMesh>(null);

  const camZ =
    scene === 'chaos_zoom'
      ? 5.1 - sceneT * 0.55 - exitDive * 1.3
      : scene === 'emergence'
        ? 5.8 + sceneT * 0.8
        : 5.9 - sceneT * 0.55 - exitDive * 1.4 + (1 - enterEase) * 0.8;
  const camX = Math.sin(t * 0.78) * 0.28;
  const camY = Math.cos(t * 0.58) * 0.20;
  camera.position.set(camX, camY, camZ);
  camera.lookAt(0, 0.08, 0);

  const dummy = useMemo(() => new THREE.Object3D(), []);
  const tmpCol = useMemo(() => new THREE.Color(), []);

  // Mean-field synchronized collective phase psi(t)
  const psi = t * 4.2;
  const lockBlend = Math.pow(Math.max(0, Math.min(1, (syncR - 0.05) / 0.92)), 1.3);

  useLayoutEffect(() => {
    const mesh = meshRef.current;
    if (!mesh) return;
    for (let i = 0; i < N_OSC; i++) {
      const o = OSC_INIT[i];
      const freePhase = o.theta0 + o.omega * t;
      const diff = Math.atan2(Math.sin(psi - freePhase), Math.cos(psi - freePhase));
      const phase = freePhase + diff * lockBlend;
      const normPhase = (((phase % (Math.PI * 2)) + Math.PI * 2) % (Math.PI * 2)) / (Math.PI * 2);
      const glow = 0.5 + 0.5 * Math.sin(phase);

      const radialBreath = 1.0 + 0.14 * syncR * Math.sin(psi) + 0.05 * pulse;
      dummy.position.set(o.x * radialBreath - 0.14, o.y * radialBreath + 0.16, o.z * radialBreath);
      const s = 0.028 + 0.044 * glow + 0.018 * pulse;
      dummy.scale.setScalar(s);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);

      // Chaotic distinct hues per oscillator phase -> converge to unified blazing gold (hue ~0.12)
      const targetHue = 0.12;
      const dHue = ((targetHue - normPhase + 1.5) % 1.0) - 0.5;
      const hue = (normPhase + dHue * lockBlend + 1.0) % 1.0;
      const light = 0.34 + 0.36 * glow + 0.12 * syncR;
      tmpCol.setHSL(hue, 0.92, light);
      mesh.setColorAt(i, tmpCol);
    }
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [t, syncR, pulse, lockBlend, psi, dummy, tmpCol]);

  const collectiveFlash = 0.5 + 0.5 * Math.sin(psi);

  return (
    <>
      <ShaderBackdrop
        time={t}
        pulse={pulse}
        gridScale={palette.gridScale ?? 4.5}
        safeVignette={true}
        colorA={palette.colorA}
        colorB={palette.colorB}
        accent={palette.accent}
      />

      <ambientLight intensity={0.75} />
      <directionalLight position={[3, 4, 5]} intensity={1.1} />
      <pointLight position={[0, 0.2, 3]} intensity={1.8 + syncR * 1.4} color={palette.accent} />

      <group rotation={[t * 0.24, t * 0.36, Math.sin(t * 0.4) * 0.12]}>
        <instancedMesh ref={meshRef} args={[undefined, undefined, N_OSC]}>
          <sphereGeometry args={[1, 10, 10]} />
          <meshStandardMaterial roughness={0.25} metalness={0.1} toneMapped={false} />
        </instancedMesh>

        {/* Central resonance core & phase-coupling wave rings */}
        <mesh position={[-0.14, 0.16, 0]} scale={0.28 + syncR * 0.44 + collectiveFlash * syncR * 0.16 + pulse * 0.07}>
          <sphereGeometry args={[1, 32, 32]} />
          <meshBasicMaterial
            color={palette.accent}
            transparent
            opacity={0.22 + syncR * 0.46}
            blending={THREE.AdditiveBlending}
            depthWrite={false}
          />
        </mesh>

        <mesh position={[-0.14, 0.16, 0]} rotation={[Math.PI / 2.2, 0.3, t * 0.7]}>
          <torusGeometry args={[1.45 + (1 - syncR) * 0.16, 0.02 + syncR * 0.024, 14, 72]} />
          <meshBasicMaterial
            color={palette.accent}
            transparent
            opacity={0.35 + syncR * 0.5 + pulse * 0.2}
            blending={THREE.AdditiveBlending}
          />
        </mesh>
        <mesh position={[-0.14, 0.16, 0]} rotation={[-Math.PI / 2.5, -0.4, -t * 0.55]}>
          <torusGeometry args={[1.68, 0.016, 12, 72]} />
          <meshBasicMaterial
            color={couplingK > 1.5 ? '#FDE047' : '#38BDF8'}
            transparent
            opacity={0.28 + syncR * 0.4}
            blending={THREE.AdditiveBlending}
          />
        </mesh>
      </group>
    </>
  );
};
