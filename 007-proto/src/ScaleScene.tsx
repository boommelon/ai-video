import React, {useMemo} from 'react';
import * as THREE from 'three';
import {useThree} from '@react-three/fiber';
import {ShaderBackdrop, easeOutExpo, easeInOutCubic, clamp01} from '../../_lib/src';

const ATOM_CLOUD_VERT = /* glsl */ `
  varying vec3 vNormal;
  varying vec3 vViewPos;
  varying vec3 vPos;
  void main() {
    vPos = position;
    vNormal = normalize(normalMatrix * normal);
    vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
    vViewPos = -mvPos.xyz;
    gl_Position = projectionMatrix * mvPos;
  }
`;

const ATOM_CLOUD_FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uPulse;
  uniform vec3 uColorInner;
  uniform vec3 uColorOuter;
  varying vec3 vNormal;
  varying vec3 vViewPos;
  varying vec3 vPos;

  void main() {
    vec3 n = normalize(vNormal);
    vec3 v = normalize(vViewPos);
    float fresnel = pow(1.0 - abs(dot(n, v)), 2.2);
    float wave = 0.5 + 0.5 * sin(vPos.x * 5.0 + uTime * 3.5) * cos(vPos.y * 5.0 - uTime * 2.7);
    vec3 col = mix(uColorInner, uColorOuter, fresnel * 0.8 + wave * 0.25);
    float alpha = clamp(0.35 + fresnel * 0.62 + uPulse * 0.18, 0.0, 0.95);
    gl_FragColor = vec4(col * (1.1 + uPulse * 0.4), alpha);
  }
`;

export interface ScaleSceneProps {
  t: number;
  scene: string;
  sceneT: number;
  segDur: number;
  pulse: number;
  colorA: string;
  colorB: string;
  accent: string;
}

export const ScaleScene: React.FC<ScaleSceneProps> = ({
  t,
  scene,
  sceneT,
  segDur,
  pulse,
  colorA,
  colorB,
  accent,
}) => {
  const {camera} = useThree();

  const localSec = sceneT * segDur;
  const remSec = (1 - sceneT) * segDur;

  // Optical Match-Cut Zoom Envelope (unhurried 0.45s entry & 0.42s dive-in exit)
  const enterEase = easeOutExpo(clamp01(localSec / 0.48));
  const exitDive = easeInOutCubic(clamp01(1 - remSec / 0.42));

  // Camera flies smoothly forward toward center on exit, and settles smoothly on entry
  const baseZ = scene === 'tunnel' ? 6.5 : 6.1;
  const camZ = baseZ - sceneT * 0.65 - exitDive * 2.75 + (1 - enterEase) * 1.15 - pulse * 0.15;
  const camX = Math.sin(t * 0.85) * 0.28;
  const camY = Math.cos(t * 0.65) * 0.22;
  camera.position.set(camX, camY, camZ);
  camera.lookAt(0, 0, 0);

  // Incoming core emerges smoothly from center of previous cut (0.45 -> 1.0), outgoing expands cleanly
  const heroScale = (0.45 + 0.55 * enterEase) * (1 + exitDive * 0.85);

  // Calipers expand slightly wider during match cut so they feel like they sweep past and re-frame next scale
  const jawGap = 2.45 - 0.45 * sceneT + exitDive * 1.45 - (1 - enterEase) * 0.55 - pulse * 0.08;

  const cloudUniforms = useMemo(
    () => ({
      uTime: {value: t},
      uPulse: {value: pulse},
      uColorInner: {value: new THREE.Color('#F59E0B')},
      uColorOuter: {value: new THREE.Color('#38BDF8')},
    }),
    [],
  );
  cloudUniforms.uTime.value = t;
  cloudUniforms.uPulse.value = pulse;

  // In tunnel scene, reveal golden core & hint of next micro-world after t=6.245s ("其实只要二十六次")
  const truthReveal = scene === 'tunnel' ? clamp01((t - 6.245) / 0.65) : 0;

  return (
    <>
      <ShaderBackdrop
        time={t}
        pulse={pulse}
        gridScale={scene === 'tunnel' ? 6.2 : scene === 'atom' ? 7.6 : 4.2}
        colorA={colorA}
        colorB={colorB}
        accent={accent}
        z={-12}
      />

      <ambientLight intensity={0.88} />
      <directionalLight position={[4, 6, 7]} intensity={2.2} color="#FFFBEB" />
      <directionalLight position={[-5, -4, 4]} intensity={1.15} color={accent} />

      {/* Consistent Precision Caliper Jaws across all scenes */}
      <group position={[-0.22, 0, 0]} rotation={[0, 0, Math.sin(t * 0.55) * 0.04]}>
        <mesh position={[0, jawGap, 0]}>
          <boxGeometry args={[4.1, 0.19, 0.6]} />
          <meshStandardMaterial color="#E2E8F0" metalness={0.72} roughness={0.2} emissive={accent} emissiveIntensity={0.2 + pulse * 0.3} />
        </mesh>
        <mesh position={[0, -jawGap, 0]}>
          <boxGeometry args={[4.1, 0.19, 0.6]} />
          <meshStandardMaterial color="#E2E8F0" metalness={0.72} roughness={0.2} emissive={accent} emissiveIntensity={0.2 + pulse * 0.3} />
        </mesh>
        <mesh position={[-1.65, 0, 0]}>
          <cylinderGeometry args={[0.025, 0.025, jawGap * 2, 12]} />
          <meshBasicMaterial color={accent} />
        </mesh>
        <mesh position={[1.65, 0, 0]}>
          <cylinderGeometry args={[0.025, 0.025, jawGap * 2, 12]} />
          <meshBasicMaterial color={accent} />
        </mesh>
      </group>

      {scene === 'macro' && (
        <group scale={heroScale}>
          {/* Translucent optical lens sphere with nested golden core preview */}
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
          {/* Nested glowing scale core inside macro sphere (bridges into Tunnel) */}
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
          {/* Nested concentric halving rings flying past camera */}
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
          {/* Emerging nested fiber core inside center ring during 6.25s..8.33s (bridges into Hair!) */}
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
              <cylinderGeometry args={[0.92, 0.92, 6.4, 40]} />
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
            {[-2.4, -1.6, -0.8, 0, 0.8, 1.6, 2.4].map((y, idx) => (
              <mesh key={idx} position={[0, y, 0]} rotation={[Math.PI / 2, 0, 0]}>
                <torusGeometry args={[0.94, 0.038, 12, 48]} />
                <meshStandardMaterial color="#A7F3D0" emissive="#10B981" emissiveIntensity={0.55} />
              </mesh>
            ))}
          </group>
          {/* Emerging coral RBC preview inside the center as camera dives toward N=11 */}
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
            <group key={idx} position={c.pos as [number, number, number]} rotation={c.rot as [number, number, number]} scale={c.s}>
              <mesh>
                <torusGeometry args={[0.78, 0.33, 24, 48]} />
                <meshStandardMaterial color="#FB7185" metalness={0.18} roughness={0.24} emissive="#BE123C" emissiveIntensity={0.55} />
              </mesh>
              <mesh scale={[0.78, 0.78, 0.24]}>
                <sphereGeometry args={[1.0, 28, 28]} />
                <meshStandardMaterial color="#E11D48" roughness={0.32} emissive="#881337" emissiveIntensity={0.45} />
              </mesh>
            </group>
          ))}
          {/* Glowing Golden Atom Seed growing inside hero RBC center (bridges into Gold Atom!) */}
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
            <meshStandardMaterial color="#FDE047" metalness={0.85} roughness={0.12} emissive="#F59E0B" emissiveIntensity={0.95} />
          </mesh>
          <mesh scale={1.12 + pulse * 0.08}>
            <sphereGeometry args={[1.2, 48, 48]} />
            <shaderMaterial
              vertexShader={ATOM_CLOUD_VERT}
              fragmentShader={ATOM_CLOUD_FRAG}
              uniforms={cloudUniforms}
              transparent
              depthWrite={false}
              blending={THREE.AdditiveBlending}
            />
          </mesh>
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
    </>
  );
};
