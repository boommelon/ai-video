import React, {useMemo} from 'react';
import * as THREE from 'three';
import {useThree} from '@react-three/fiber';
import {
  ShaderBackdrop,
  CaliperRig,
  VolumeCloudSphere,
  SceneSegment,
  clamp01,
} from '../../_lib/src';

const QUANTUM_VERT = /* glsl */ `
  uniform float uTime;
  uniform float uPulse;
  varying float vAmp;
  varying vec2 vUv;
  void main() {
    vUv = uv;
    vec3 p = position;
    float w1 = sin(p.x * 2.8 + uTime * 3.2) * cos(p.y * 2.8 - uTime * 2.6);
    float w2 = sin((p.x + p.y) * 5.2 - uTime * 4.4);
    float disp = (w1 * 0.28 + w2 * 0.14) * (1.0 + uPulse * 0.55);
    p.z += disp;
    vAmp = disp;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
  }
`;

const QUANTUM_FRAG = /* glsl */ `
  uniform vec3 uAccent;
  varying float vAmp;
  varying vec2 vUv;
  void main() {
    float r = length(vUv - 0.5) * 2.0;
    float fade = smoothstep(1.05, 0.25, r);
    float crest = smoothstep(0.05, 0.35, abs(vAmp));
    vec3 col = mix(vec3(0.08, 0.72, 0.65), uAccent, crest);
    gl_FragColor = vec4(col * 1.15, fade * (0.35 + crest * 0.55));
  }
`;

export interface FullScaleSceneProps {
  t: number;
  seg: SceneSegment;
  sceneT: number;
  segDur: number;
  enterEase: number;
  exitDive: number;
  stepFloat: number;
  pulse: number;
}

const STAR_COORDS = Array.from({length: 72}, (_, i) => {
  const phi = Math.acos(1 - (2 * (i + 0.5)) / 72);
  const theta = Math.PI * (1 + Math.sqrt(5)) * i;
  const r = 1.65 + (i % 5) * 0.35;
  return [
    r * Math.sin(phi) * Math.cos(theta),
    r * Math.sin(phi) * Math.sin(theta),
    r * Math.cos(phi),
  ] as [number, number, number];
});

const FOAM_BUBBLES = Array.from({length: 16}, (_, i) => {
  const a = (i / 16) * Math.PI * 2;
  const r = 0.75 + (i % 3) * 0.42;
  return {
    a,
    r,
    yOff: ((i % 4) - 1.5) * 0.55,
    phase: i * 0.9,
    size: 0.12 + (i % 3) * 0.055,
  };
});

export const FullScaleScene: React.FC<FullScaleSceneProps> = ({
  t,
  seg,
  sceneT,
  enterEase,
  exitDive,
  stepFloat,
  pulse,
}) => {
  const {camera} = useThree();
  const {scene, palette} = seg;
  const isFold = seg.rulerKey === 'fold';

  const baseZ = scene === 'tunnel' ? 6.5 : scene === 'outro' ? 7.2 : 6.1;
  const camZ =
    scene === 'outro'
      ? baseZ + sceneT * 1.4 - pulse * 0.12
      : baseZ - sceneT * 0.65 - exitDive * 2.75 + (1 - enterEase) * 1.15 - pulse * 0.15;
  const camX = Math.sin(t * 0.85) * 0.28;
  const camY = Math.cos(t * 0.65) * 0.22;
  camera.position.set(camX, camY, camZ);
  camera.lookAt(0, 0, 0);

  const heroScale =
    scene === 'outro'
      ? 0.85 + 0.15 * enterEase
      : (0.45 + 0.55 * enterEase) * (1 + exitDive * 0.85);

  const jawGap = 2.45 - 0.45 * sceneT + exitDive * 1.45 - (1 - enterEase) * 0.55 - pulse * 0.08;
  const caliperOpacity = isFold ? 0 : scene === 'planck' ? clamp01(1 - exitDive * 1.2) : 1;

  const qUniforms = useMemo(
    () => ({
      uTime: {value: t},
      uPulse: {value: pulse},
      uAccent: {value: new THREE.Color(palette.accent)},
    }),
    [],
  );
  qUniforms.uTime.value = t;
  qUniforms.uPulse.value = pulse;
  qUniforms.uAccent.value.set(palette.accent);

  const altAt = seg.altLabel?.at ?? 9999;
  const truthReveal = scene === 'tunnel' ? clamp01((t - altAt) / 0.65) : 0;

  return (
    <>
      <ShaderBackdrop
        time={t}
        pulse={pulse}
        gridScale={palette.gridScale ?? 4.6}
        colorA={palette.colorA}
        colorB={palette.colorB}
        accent={palette.accent}
        z={-12}
      />

      <ambientLight intensity={0.9} />
      <directionalLight position={[4, 6, 7]} intensity={2.2} color="#FFFBEB" />
      <directionalLight position={[-5, -4, 4]} intensity={1.2} color={palette.accent} />

      <CaliperRig t={t} jawGap={jawGap} accent={palette.accent} pulse={pulse} opacity={caliperOpacity} />

      {scene === 'macro' && (
        <group scale={heroScale}>
          <mesh rotation={[t * 0.3, t * 0.45, 0]}>
            <sphereGeometry args={[1.05, 40, 40]} />
            <meshStandardMaterial
              color="#7DD3FC"
              metalness={0.2}
              roughness={0.12}
              transparent
              opacity={0.42}
              emissive="#0284C7"
              emissiveIntensity={0.35}
            />
          </mesh>
          <mesh rotation={[0, 0, t * 0.8]} scale={0.35 + exitDive * 0.65}>
            <torusGeometry args={[0.92, 0.07, 16, 48]} />
            <meshStandardMaterial color="#FBBF24" emissive="#F59E0B" emissiveIntensity={0.85} />
          </mesh>
          <mesh scale={0.26 + exitDive * 0.3}>
            <sphereGeometry args={[1.0, 24, 24]} />
            <meshStandardMaterial color="#FDE047" emissive="#F59E0B" emissiveIntensity={0.95} />
          </mesh>
        </group>
      )}

      {scene === 'tunnel' && (
        <group scale={heroScale}>
          {Array.from({length: 12}).map((_, i) => {
            const z = ((i * 1.55 - t * 3.8) % 18.6) - 10.5;
            const s = Math.max(0.28, 1.85 - (z + 10.5) * 0.07);
            const active = truthReveal > 0.2 && i % 2 === 0;
            return (
              <mesh key={i} position={[0, 0, z]} rotation={[0, 0, t * 0.35 + i * 0.3]} scale={[s, s, 1]}>
                <torusGeometry args={[1.08, active ? 0.06 : 0.035, 16, 48]} />
                <meshStandardMaterial
                  color={active ? '#FBBF24' : '#93C5FD'}
                  emissive={active ? '#F59E0B' : '#4F46E5'}
                  emissiveIntensity={active ? 0.85 : 0.45}
                />
              </mesh>
            );
          })}
          <group rotation={[0.25, t * 0.4, 1.38]} scale={0.28 + truthReveal * 0.45 + exitDive * 0.5}>
            <mesh>
              <cylinderGeometry args={[0.55, 0.55, 3.6, 32]} />
              <meshStandardMaterial
                color={truthReveal > 0.3 ? '#34D399' : '#FDE047'}
                emissive={truthReveal > 0.3 ? '#059669' : '#F59E0B'}
                emissiveIntensity={0.75}
              />
            </mesh>
          </group>
        </group>
      )}

      {scene === 'hair' && (
        <group scale={heroScale}>
          <group rotation={[0.25, t * 0.42, 1.38 + Math.sin(t) * 0.06]}>
            <mesh>
              <cylinderGeometry args={[0.88, 0.88, 4.4, 40]} />
              <meshStandardMaterial
                color="#34D399"
                metalness={0.2}
                roughness={0.3}
                transparent
                opacity={0.78}
                emissive="#065F46"
                emissiveIntensity={0.45}
              />
            </mesh>
            {[-1.8, -1.2, -0.6, 0, 0.6, 1.2, 1.8].map((y, idx) => (
              <mesh key={idx} position={[0, y, 0]} rotation={[Math.PI / 2, 0, 0]}>
                <torusGeometry args={[0.94, 0.038, 12, 48]} />
                <meshStandardMaterial color="#A7F3D0" emissive="#10B981" emissiveIntensity={0.55} />
              </mesh>
            ))}
          </group>
          <group scale={0.2 + exitDive * 0.65} rotation={[0.5 + t * 0.6, t * 0.5, 0.2]}>
            <mesh>
              <torusGeometry args={[0.72, 0.32, 20, 40]} />
              <meshStandardMaterial color="#FB7185" emissive="#BE123C" emissiveIntensity={0.85} />
            </mesh>
          </group>
        </group>
      )}

      {scene === 'rbc' && (
        <group scale={heroScale}>
          {[
            {pos: [0, 0, 0], rot: [0.6 + t * 0.7, t * 0.5, 0.2], s: 1.02},
            {pos: [-1.45, 1.05, -1.6], rot: [1.1 + t * 0.5, -t * 0.4, 0.8], s: 0.68},
            {pos: [1.4, -0.95, -1.3], rot: [0.3 - t * 0.6, t * 0.5, 1.2], s: 0.74},
          ].map((c, idx) => (
            <group
              key={idx}
              position={c.pos as [number, number, number]}
              rotation={c.rot as [number, number, number]}
              scale={c.s}
            >
              <mesh>
                <torusGeometry args={[0.78, 0.33, 24, 48]} />
                <meshStandardMaterial
                  color="#FB7185"
                  metalness={0.18}
                  roughness={0.24}
                  emissive="#BE123C"
                  emissiveIntensity={0.55}
                />
              </mesh>
              <mesh scale={[0.78, 0.78, 0.24]}>
                <sphereGeometry args={[1.0, 28, 28]} />
                <meshStandardMaterial color="#E11D48" roughness={0.32} emissive="#881337" emissiveIntensity={0.45} />
              </mesh>
            </group>
          ))}
          <mesh scale={0.22 + exitDive * 0.55 + pulse * 0.08}>
            <icosahedronGeometry args={[0.55, 2]} />
            <meshStandardMaterial color="#FDE047" emissive="#F59E0B" emissiveIntensity={1.0} />
          </mesh>
        </group>
      )}

      {scene === 'atom' && (
        <group scale={heroScale * 0.94}>
          <mesh scale={1 + pulse * 0.14}>
            <icosahedronGeometry args={[0.4, 2]} />
            <meshStandardMaterial
              color="#FDE047"
              metalness={0.85}
              roughness={0.12}
              emissive="#F59E0B"
              emissiveIntensity={0.95}
            />
          </mesh>
          <VolumeCloudSphere
            time={t}
            pulse={pulse}
            radius={1.2}
            scale={1.12 + pulse * 0.08}
            innerColor="#F59E0B"
            outerColor="#38BDF8"
          />
          {[
            [0.8, 0.4, 0],
            [-0.7, 1.1, 0.5],
            [0.2, -0.9, 1.2],
          ].map((rot, i) => (
            <group key={i} rotation={[rot[0] + t * (0.9 + i * 0.25), rot[1] + t * 0.7, rot[2]]}>
              <mesh>
                <torusGeometry args={[1.45, 0.03, 14, 64]} />
                <meshBasicMaterial color="#FDE68A" />
              </mesh>
              <mesh position={[1.45, 0, 0]}>
                <sphereGeometry args={[0.1, 16, 16]} />
                <meshBasicMaterial color="#38BDF8" />
              </mesh>
            </group>
          ))}
        </group>
      )}

      {scene === 'proton' && (
        <group scale={heroScale}>
          <VolumeCloudSphere
            time={t}
            pulse={pulse}
            radius={1.32}
            scale={1.04 + pulse * 0.08}
            freq={7.5}
            baseAlpha={0.3}
            innerColor="#F472B6"
            outerColor="#FDE047"
          />
          {[0, 1, 2].map((qi) => {
            const ang = t * 2.1 + (qi * Math.PI * 2) / 3;
            const x = Math.cos(ang) * 0.72;
            const y = Math.sin(ang) * 0.72;
            const z = Math.sin(t * 2.8 + qi * 2.1) * 0.34;
            const qColors = ['#FB7185', '#38BDF8', '#FDE047'];
            return (
              <group key={qi} position={[x, y, z]}>
                <mesh scale={1 + pulse * 0.12}>
                  <sphereGeometry args={[0.3, 28, 28]} />
                  <meshStandardMaterial
                    color={qColors[qi]}
                    metalness={0.35}
                    roughness={0.2}
                    emissive={qColors[qi]}
                    emissiveIntensity={0.85}
                  />
                </mesh>
              </group>
            );
          })}
          <group rotation={[t * 0.7, t * 0.9, 0]}>
            <mesh>
              <torusGeometry args={[0.74, 0.045, 16, 48]} />
              <meshStandardMaterial color="#F9A8D4" emissive="#EC4899" emissiveIntensity={0.8} />
            </mesh>
            <mesh rotation={[Math.PI / 2, 0.6, 0]}>
              <torusGeometry args={[0.74, 0.035, 14, 48]} />
              <meshStandardMaterial color="#67E8F9" emissive="#06B6D4" emissiveIntensity={0.7} />
            </mesh>
          </group>
          <mesh scale={0.18 + exitDive * 0.55} rotation={[t, t * 1.2, 0]}>
            <icosahedronGeometry args={[0.5, 1]} />
            <meshBasicMaterial color="#22D3EE" wireframe />
          </mesh>
        </group>
      )}

      {scene === 'planck' && (
        <group scale={heroScale}>
          <mesh rotation={[-0.65 + Math.sin(t * 0.5) * 0.12, 0, t * 0.18]} position={[0, -0.25, -0.4]}>
            <planeGeometry args={[4.6, 4.6, 28, 28]} />
            <shaderMaterial
              vertexShader={QUANTUM_VERT}
              fragmentShader={QUANTUM_FRAG}
              uniforms={qUniforms}
              transparent
              wireframe
              depthWrite={false}
            />
          </mesh>
          <mesh rotation={[t * 0.65, t * 0.85, 0]} scale={0.95 + pulse * 0.1}>
            <icosahedronGeometry args={[0.88, 1]} />
            <meshStandardMaterial color="#67E8F9" emissive="#06B6D4" emissiveIntensity={0.85} wireframe />
          </mesh>
          {FOAM_BUBBLES.map((b, idx) => {
            const ang = b.a + t * (0.55 + (idx % 3) * 0.15);
            const osc = 1 + 0.35 * Math.sin(t * 4.2 + b.phase);
            return (
              <mesh
                key={idx}
                position={[Math.cos(ang) * b.r, b.yOff + Math.sin(t * 2.5 + b.phase) * 0.18, Math.sin(ang) * b.r]}
                scale={b.size * osc}
              >
                <sphereGeometry args={[1, 16, 16]} />
                <meshStandardMaterial
                  color={idx % 2 === 0 ? '#22D3EE' : '#FDE047'}
                  emissive={idx % 2 === 0 ? '#0891B2' : '#F59E0B'}
                  emissiveIntensity={0.9}
                  transparent
                  opacity={0.85}
                />
              </mesh>
            );
          })}
          <mesh rotation={[0.35, t * 0.6, 0]} scale={0.05 + exitDive * 0.95}>
            <boxGeometry args={[1.6, 0.08, 1.2]} />
            <meshStandardMaterial color="#FEF3C7" emissive="#F59E0B" emissiveIntensity={0.9} />
          </mesh>
        </group>
      )}

      {scene === 'paper_fold' && (
        <group scale={heroScale}>
          {(() => {
            const layers = Math.max(2, Math.min(20, Math.round(2 + (stepFloat / 24) * 18)));
            return Array.from({length: layers}).map((_, i) => {
              const frac = i / Math.max(1, layers - 1);
              const y = (frac - 0.5) * (1.2 + sceneT * 1.8);
              const w = 2.6 - frac * 0.45;
              const hinge = i === layers - 1 ? Math.sin(t * 4.5) * 0.25 : 0;
              return (
                <mesh
                  key={i}
                  position={[0, y, 0]}
                  rotation={[0.25 + hinge, t * 0.35 + i * 0.04, 0.08]}
                >
                  <boxGeometry args={[w, 0.065, 1.75]} />
                  <meshStandardMaterial
                    color={i % 2 === 0 ? '#FEF3C7' : '#FDE68A'}
                    metalness={0.18}
                    roughness={0.35}
                    emissive="#D97706"
                    emissiveIntensity={0.25 + frac * 0.45 + pulse * 0.15}
                  />
                </mesh>
              );
            });
          })()}
          <mesh rotation={[Math.PI / 2, 0, 0]} scale={1 + pulse * 0.08}>
            <torusGeometry args={[1.65, 0.025, 12, 64]} />
            <meshBasicMaterial color="#FBBF24" />
          </mesh>
        </group>
      )}

      {scene === 'moon_bridge' && (
        <group scale={heroScale}>
          <group position={[-1.05, -1.05, 0.2]} rotation={[0.2, t * 0.35, 0.25]}>
            <mesh>
              <sphereGeometry args={[0.72, 36, 36]} />
              <meshStandardMaterial color="#2563EB" roughness={0.35} metalness={0.15} emissive="#1D4ED8" emissiveIntensity={0.45} />
            </mesh>
            <mesh scale={1.12}>
              <sphereGeometry args={[0.72, 24, 24]} />
              <meshBasicMaterial color="#38BDF8" transparent opacity={0.25} wireframe />
            </mesh>
          </group>
          <group position={[1.08, 1.15, -0.3]} rotation={[0, -t * 0.25, 0]}>
            <mesh>
              <sphereGeometry args={[0.36, 32, 32]} />
              <meshStandardMaterial color="#E2E8F0" roughness={0.75} emissive="#94A3B8" emissiveIntensity={0.35} />
            </mesh>
          </group>
          <group rotation={[0, 0, -0.77]}>
            <mesh position={[0, 0.15, 0]} scale={[1, 0.3 + 0.7 * enterEase + exitDive * 0.4, 1]}>
              <boxGeometry args={[0.26, 3.6, 0.26]} />
              <meshStandardMaterial color="#FDE047" emissive="#F59E0B" emissiveIntensity={0.85 + pulse * 0.25} />
            </mesh>
            {[-1.2, -0.6, 0, 0.6, 1.2].map((y, idx) => (
              <mesh key={idx} position={[0, y, 0]} rotation={[Math.PI / 2, 0, 0]}>
                <torusGeometry args={[0.34, 0.025, 12, 32]} />
                <meshBasicMaterial color="#FEF08A" />
              </mesh>
            ))}
          </group>
        </group>
      )}

      {scene === 'universe' && (
        <group scale={heroScale}>
          <mesh rotation={[t * 0.18, t * 0.28, 0]} scale={1 + pulse * 0.05}>
            <icosahedronGeometry args={[1.62, 2]} />
            <meshStandardMaterial color="#A78BFA" emissive="#7C3AED" emissiveIntensity={0.75} wireframe />
          </mesh>
          <VolumeCloudSphere
            time={t}
            pulse={pulse}
            radius={1.45}
            scale={1.0}
            freq={4.2}
            baseAlpha={0.22}
            innerColor="#6366F1"
            outerColor="#FDE047"
          />
          {STAR_COORDS.slice(0, 48).map((pos, idx) => (
            <mesh
              key={idx}
              position={[pos[0] * 0.78, pos[1] * 0.78, pos[2] * 0.78]}
              scale={0.045 + (idx % 3) * 0.02}
            >
              <sphereGeometry args={[1, 8, 8]} />
              <meshBasicMaterial color={idx % 3 === 0 ? '#FDE047' : '#BAE6FD'} />
            </mesh>
          ))}
          <mesh rotation={[0.42, 0.2, -0.68]} scale={[1, 0.35 + 0.65 * sceneT + exitDive * 0.45, 1]}>
            <cylinderGeometry args={[0.09, 0.16, 5.1, 24]} />
            <meshStandardMaterial color="#FDE047" emissive="#F59E0B" emissiveIntensity={1.0} />
          </mesh>
        </group>
      )}

      {scene === 'outro' && (
        <group scale={heroScale} position={[0, -0.62, 0]}>
          {STAR_COORDS.map((pos, idx) => (
            <mesh
              key={idx}
              position={pos}
              rotation={[t * 0.1, t * 0.15, 0]}
              scale={0.04 + (idx % 4) * 0.015 + pulse * 0.01}
            >
              <sphereGeometry args={[1, 8, 8]} />
              <meshBasicMaterial color={idx % 2 === 0 ? '#FDE68A' : '#93C5FD'} />
            </mesh>
          ))}
          <group rotation={[0.55, t * 0.22, 0.2]}>
            <mesh>
              <torusGeometry args={[1.4, 0.03, 14, 64]} />
              <meshStandardMaterial color="#FBBF24" emissive="#F59E0B" emissiveIntensity={0.75} />
            </mesh>
            <mesh rotation={[1.1, 0.4, 0]}>
              <torusGeometry args={[1.05, 0.025, 14, 64]} />
              <meshStandardMaterial color="#60A5FA" emissive="#3B82F6" emissiveIntensity={0.65} />
            </mesh>
          </group>
        </group>
      )}
    </>
  );
};
