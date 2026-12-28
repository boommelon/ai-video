import React, {useMemo} from 'react';
import * as THREE from 'three';

const VOLUME_CLOUD_VERT = /* glsl */ `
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

const VOLUME_CLOUD_FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uPulse;
  uniform float uFreq;
  uniform float uBaseAlpha;
  uniform vec3 uColorInner;
  uniform vec3 uColorOuter;
  varying vec3 vNormal;
  varying vec3 vViewPos;
  varying vec3 vPos;

  void main() {
    vec3 n = normalize(vNormal);
    vec3 v = normalize(vViewPos);
    float fresnel = pow(1.0 - abs(dot(n, v)), 2.2);
    float wave = 0.5 + 0.5 * sin(vPos.x * uFreq + uTime * 3.5) * cos(vPos.y * uFreq - uTime * 2.7);
    vec3 col = mix(uColorInner, uColorOuter, fresnel * 0.8 + wave * 0.25);
    float alpha = clamp(uBaseAlpha + fresnel * 0.62 + uPulse * 0.18, 0.0, 0.95);
    gl_FragColor = vec4(col * (1.1 + uPulse * 0.4), alpha);
  }
`;

export interface VolumeCloudSphereProps {
  time: number;
  pulse?: number;
  radius?: number;
  scale?: number;
  freq?: number;
  baseAlpha?: number;
  innerColor: string;
  outerColor: string;
}

export const VolumeCloudSphere: React.FC<VolumeCloudSphereProps> = ({
  time,
  pulse = 0,
  radius = 1.2,
  scale = 1,
  freq = 5.0,
  baseAlpha = 0.35,
  innerColor,
  outerColor,
}) => {
  const uniforms = useMemo(
    () => ({
      uTime: {value: time},
      uPulse: {value: pulse},
      uFreq: {value: freq},
      uBaseAlpha: {value: baseAlpha},
      uColorInner: {value: new THREE.Color(innerColor)},
      uColorOuter: {value: new THREE.Color(outerColor)},
    }),
    [],
  );
  uniforms.uTime.value = time;
  uniforms.uPulse.value = pulse;
  uniforms.uFreq.value = freq;
  uniforms.uBaseAlpha.value = baseAlpha;
  uniforms.uColorInner.value.set(innerColor);
  uniforms.uColorOuter.value.set(outerColor);

  return (
    <mesh scale={scale}>
      <sphereGeometry args={[radius, 48, 48]} />
      <shaderMaterial
        vertexShader={VOLUME_CLOUD_VERT}
        fragmentShader={VOLUME_CLOUD_FRAG}
        uniforms={uniforms}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </mesh>
  );
};

export interface CaliperRigProps {
  t: number;
  jawGap: number;
  accent: string;
  pulse?: number;
  opacity?: number;
}

export const CaliperRig: React.FC<CaliperRigProps> = ({
  t,
  jawGap,
  accent,
  pulse = 0,
  opacity = 1,
}) => {
  if (opacity <= 0.02) return null;
  const transparent = opacity < 0.99;
  return (
    <group position={[-0.22, 0, 0]} rotation={[0, 0, Math.sin(t * 0.55) * 0.04]}>
      <mesh position={[0, jawGap, 0]}>
        <boxGeometry args={[3.55, 0.18, 0.56]} />
        <meshStandardMaterial
          color="#E2E8F0"
          metalness={0.72}
          roughness={0.2}
          emissive={accent}
          emissiveIntensity={0.2 + pulse * 0.3}
          transparent={transparent}
          opacity={opacity}
        />
      </mesh>
      <mesh position={[0, -jawGap, 0]}>
        <boxGeometry args={[3.55, 0.18, 0.56]} />
        <meshStandardMaterial
          color="#E2E8F0"
          metalness={0.72}
          roughness={0.2}
          emissive={accent}
          emissiveIntensity={0.2 + pulse * 0.3}
          transparent={transparent}
          opacity={opacity}
        />
      </mesh>
      <mesh position={[-1.42, 0, 0]}>
        <cylinderGeometry args={[0.025, 0.025, jawGap * 2, 12]} />
        <meshBasicMaterial color={accent} transparent={transparent} opacity={opacity} />
      </mesh>
      <mesh position={[1.42, 0, 0]}>
        <cylinderGeometry args={[0.025, 0.025, jawGap * 2, 12]} />
        <meshBasicMaterial color={accent} transparent={transparent} opacity={opacity} />
      </mesh>
    </group>
  );
};
