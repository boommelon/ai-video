import React, {useMemo} from 'react';
import * as THREE from 'three';
import {useThree} from '@react-three/fiber';
import {ShaderBackdrop, SceneSegment, clamp01} from '../../_lib/src';

const EARTH_VERT = /* glsl */ `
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

const EARTH_FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uAtmo;
  uniform float uBoil;
  uniform float uPulse;
  varying vec3 vNormal;
  varying vec3 vViewPos;
  varying vec3 vPos;

  float hash(vec3 p) {
    p = fract(p * 0.3183099 + 0.1);
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
  }

  float noise3(vec3 x) {
    vec3 i = floor(x);
    vec3 f = fract(x);
    f = f * f * (3.0 - 2.0 * f);
    return mix(
      mix(mix(hash(i + vec3(0,0,0)), hash(i + vec3(1,0,0)), f.x),
          mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
      mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x),
          mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y),
      f.z
    );
  }

  void main() {
    vec3 n = normalize(vNormal);
    vec3 v = normalize(vViewPos);
    vec3 sunDir = normalize(vec3(0.75, 0.45, 0.55));
    float ndl = max(dot(n, sunDir), 0.0);
    float fresnel = pow(1.0 - max(dot(n, v), 0.0), 2.4);

    vec3 p = vPos * 2.1 + vec3(uTime * 0.18, 0.0, 0.0);
    float cont = noise3(p) * 0.65 + noise3(p * 2.4) * 0.35;
    float isLand = smoothstep(0.50, 0.56, cont);

    vec3 oceanCol = mix(vec3(0.03, 0.20, 0.48), vec3(0.08, 0.65, 0.85), uBoil * 0.7 + ndl * 0.4);
    vec3 landCol = mix(vec3(0.12, 0.36, 0.22), vec3(0.72, 0.58, 0.34), smoothstep(0.56, 0.75, cont));
    vec3 surf = mix(oceanCol, landCol, isLand);

    // Harsh vs atmospheric lighting
    vec3 lit = surf * (0.14 + (0.95 + uPulse * 0.18) * ndl);

    // Boiling foam pattern on oceans when uBoil > 0
    float foam = smoothstep(0.62, 0.88, noise3(vPos * 9.0 + vec3(0.0, uTime * 3.5, 0.0)));
    lit += (1.0 - isLand) * uBoil * foam * vec3(0.55, 0.92, 1.0) * (0.7 + uPulse * 0.3);

    // Rayleigh blue atmosphere shell
    vec3 atmoCol = vec3(0.25, 0.72, 1.0) * fresnel * uAtmo * (1.25 + uPulse * 0.35);
    vec3 finalCol = lit + atmoCol;

    gl_FragColor = vec4(clamp(finalCol, 0.0, 1.0), 1.0);
  }
`;

const STAR_COORDS = Array.from({length: 90}, (_, i) => {
  const phi = Math.acos(1 - (2 * (i + 0.5)) / 90);
  const theta = Math.PI * (1 + Math.sqrt(5)) * i;
  const r = 3.6 + (i % 6) * 0.55;
  return [
    r * Math.sin(phi) * Math.cos(theta),
    r * Math.sin(phi) * Math.sin(theta),
    r * Math.cos(phi) - 1.5,
  ] as [number, number, number];
});

const BUBBLES = Array.from({length: 28}, (_, i) => {
  const a = (i / 28) * Math.PI * 2;
  const rad = 1.1 + (i % 4) * 0.32;
  return {a, rad, speed: 1.4 + (i % 5) * 0.35, phase: i * 0.61, size: 0.06 + (i % 3) * 0.035};
});

export interface AirSceneProps {
  t: number;
  seg: SceneSegment;
  sceneT: number;
  segDur: number;
  enterEase: number;
  exitDive: number;
  pressureKpa: number;
  pulse: number;
}

export const AirScene: React.FC<AirSceneProps> = ({
  t,
  seg,
  sceneT,
  enterEase,
  exitDive,
  pressureKpa,
  pulse,
}) => {
  const {camera} = useThree();
  const {scene, palette} = seg;

  const camZ =
    scene === 'ocean_boil'
      ? 4.6 - sceneT * 0.55 - exitDive * 1.4
      : scene === 'air_lift'
        ? 5.8 + sceneT * 0.75
        : 5.9 - sceneT * 0.65 - exitDive * 1.5 + (1 - enterEase) * 0.9;
  const camX = Math.sin(t * 0.9) * 0.24;
  const camY = Math.cos(t * 0.7) * 0.18 + (scene === 'ocean_boil' ? -0.35 : 0);
  camera.position.set(camX, camY, camZ);
  camera.lookAt(0, scene === 'ocean_boil' ? -0.2 : 0, 0);

  const atmoLevel =
    scene === 'blue_sky'
      ? 1.0
      : scene === 'snap_shock'
        ? 1.0 - sceneT * 0.85
        : scene === 'air_lift'
          ? clamp01(sceneT * 1.6)
          : 0.02;

  const boilLevel = scene === 'ocean_boil' ? 1.0 : scene === 'black_sky' ? sceneT * 0.4 : 0.0;

  const uniforms = useMemo(
    () => ({
      uTime: {value: t},
      uAtmo: {value: atmoLevel},
      uBoil: {value: boilLevel},
      uPulse: {value: pulse},
    }),
    [],
  );
  uniforms.uTime.value = t;
  uniforms.uAtmo.value = atmoLevel;
  uniforms.uBoil.value = boilLevel;
  uniforms.uPulse.value = pulse;

  const earthScale =
    (scene === 'ocean_boil' ? 1.38 : 1.06) *
    (0.85 + 0.15 * enterEase) *
    (1 + pulse * 0.035);

  const showStars = scene === 'black_sky' || scene === 'ocean_boil' || scene === 'snap_shock';

  return (
    <>
      <ShaderBackdrop
        time={t}
        pulse={pulse}
        gridScale={palette.gridScale ?? 4.2}
        safeVignette={true}
        colorA={scene === 'black_sky' ? '#01030A' : palette.colorA}
        colorB={scene === 'black_sky' ? '#070E24' : palette.colorB}
        accent={scene === 'black_sky' ? '#1D4ED8' : palette.accent}
      />

      <ambientLight intensity={0.45} />
      <directionalLight position={[4, 3, 5]} intensity={1.9} color="#FFFFFF" />
      <pointLight position={[-3, -2, 3]} intensity={1.1} color={palette.accent} />

      {/* Center hero Earth + Rayleigh atmosphere shell */}
      <group position={[-0.18, -0.05, 0]} scale={earthScale} rotation={[0.18, t * 0.42, 0.1]}>
        <mesh>
          <sphereGeometry args={[1.25, 48, 48]} />
          <shaderMaterial vertexShader={EARTH_VERT} fragmentShader={EARTH_FRAG} uniforms={uniforms} />
        </mesh>

        {/* Outer Rayleigh blue halo that snaps off in vacuum */}
        {atmoLevel > 0.08 && (
          <mesh scale={1.10 + pulse * 0.02}>
            <sphereGeometry args={[1.25, 40, 40]} />
            <meshBasicMaterial
              color={scene === 'air_lift' ? '#FDE047' : '#38BDF8'}
              transparent
              opacity={0.28 * atmoLevel}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
            />
          </mesh>
        )}

        {/* Pressure shock ring / recovery ring */}
        <mesh rotation={[Math.PI / 2.2, 0.25, t * 0.8]}>
          <torusGeometry args={[1.65, 0.024, 14, 72]} />
          <meshBasicMaterial
            color={palette.accent}
            transparent
            opacity={0.42 + pulse * 0.35}
            blending={THREE.AdditiveBlending}
          />
        </mesh>
        <mesh rotation={[-Math.PI / 2.6, -0.35, -t * 0.65]}>
          <torusGeometry args={[1.88, 0.018, 12, 72]} />
          <meshBasicMaterial
            color={pressureKpa > 10 ? '#38BDF8' : '#F43F5E'}
            transparent
            opacity={0.32 + pulse * 0.28}
            blending={THREE.AdditiveBlending}
          />
        </mesh>
      </group>

      {/* Harsh exposed stars when Rayleigh scattering vanishes */}
      {showStars &&
        STAR_COORDS.map((pos, idx) => (
          <mesh key={idx} position={pos}>
            <sphereGeometry args={[0.032 + (idx % 3) * 0.012, 8, 8]} />
            <meshBasicMaterial
              color={idx % 4 === 0 ? '#FDE047' : '#FFFFFF'}
              transparent
              opacity={scene === 'snap_shock' ? sceneT * 0.85 : 0.85}
            />
          </mesh>
        ))}

      {/* Boiling ocean vapor bubbles */}
      {boilLevel > 0.1 &&
        BUBBLES.map((b, idx) => {
          const cycle = (t * b.speed + b.phase) % 1.0;
          const y = -1.1 + cycle * 2.5;
          const x = Math.cos(b.a + t * 0.5) * b.rad - 0.18;
          const z = Math.sin(b.a + t * 0.5) * b.rad;
          return (
            <mesh key={idx} position={[x, y, z]} scale={1 + cycle * 0.6}>
              <sphereGeometry args={[b.size, 14, 14]} />
              <meshStandardMaterial
                color="#67E8F9"
                emissive="#22D3EE"
                emissiveIntensity={0.65}
                transparent
                opacity={0.78 * (1 - cycle * 0.5) * boilLevel}
              />
            </mesh>
          );
        })}
    </>
  );
};
