import React, {useMemo} from 'react';
import * as THREE from 'three';

const VERT = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uPulse;
  uniform float uGridScale;
  uniform float uSafeVignette;
  uniform vec3 uColorA;
  uniform vec3 uColorB;
  uniform vec3 uAccent;
  varying vec2 vUv;

  float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
  }

  float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(
      mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
      mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
      u.y
    );
  }

  float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 4; i++) {
      v += a * noise(p);
      p = p * 2.03 + vec2(1.7, 9.2);
      a *= 0.5;
    }
    return v;
  }

  void main() {
    vec2 uv = vUv;
    vec2 p = (uv - 0.5) * vec2(1.0, 1.777);
    float r = length(p);

    float n1 = fbm(p * 2.6 + vec2(uTime * 0.22, -uTime * 0.16));
    float n2 = fbm(p * 5.2 - vec2(uTime * 0.14, uTime * 0.25) + n1 * 0.8);

    // Crisp animated logarithmic rings + sharp optical grid + subtle micro-particle glints
    float ring = sin((r * uGridScale * 1.35 - uTime * 2.2) * 6.28318);
    float ringLine = smoothstep(0.82, 0.98, ring) * 0.34;

    vec2 g = abs(fract(p * uGridScale * 0.95 - 0.5) - 0.5) / 0.055;
    float gridLine = (1.0 - min(min(g.x, g.y), 1.0)) * 0.30;

    vec2 sg = abs(fract(p * uGridScale * 2.85 - 0.5) - 0.5) / 0.06;
    float subGrid = (1.0 - min(min(sg.x, sg.y), 1.0)) * 0.14;
    vec2 cell = floor(p * 18.0);
    float dotMask = smoothstep(0.26, 0.06, length(fract(p * 18.0) - 0.5));
    float glint = dotMask * smoothstep(0.84, 0.99, hash(cell)) * 0.55;
    gridLine += subGrid + glint;

    vec3 base = mix(uColorA, uColorB, clamp(n1 * 0.85 + 0.25 * (1.0 - uv.y), 0.0, 1.0));
    base += uAccent * (n2 * 0.34 + ringLine + gridLine) * (1.0 + uPulse * 0.65);

    // Bright soft spotlight halo in upper-center so frame luminance stays healthy
    float centerGlow = exp(-r * r * 2.2) * (0.28 + 0.12 * uPulse);
    base += mix(uColorB, uAccent, 0.5) * centerGlow;

    if (uSafeVignette > 0.5) {
      // Dim vertical UI occlusion zones (bottom 20%, right 15%, top 8%) while keeping center radiant
      float safeX = 1.0 - smoothstep(0.76, 0.88, uv.x);
      float safeY = smoothstep(0.12, 0.28, uv.y) * (1.0 - smoothstep(0.90, 0.99, uv.y));
      float mask = mix(0.28, 1.0, safeX * safeY);
      base *= mask;
    }

    gl_FragColor = vec4(clamp(base, 0.0, 1.0), 1.0);
  }
`;

export interface ShaderBackdropProps {
  time: number;
  pulse?: number;
  gridScale?: number;
  safeVignette?: boolean;
  colorA: string;
  colorB: string;
  accent: string;
  z?: number;
}

export const ShaderBackdrop: React.FC<ShaderBackdropProps> = ({
  time,
  pulse = 0,
  gridScale = 4.0,
  safeVignette = false,
  colorA,
  colorB,
  accent,
  z = -12,
}) => {
  const uniforms = useMemo(
    () => ({
      uTime: {value: time},
      uPulse: {value: pulse},
      uGridScale: {value: gridScale},
      uSafeVignette: {value: safeVignette ? 1.0 : 0.0},
      uColorA: {value: new THREE.Color(colorA)},
      uColorB: {value: new THREE.Color(colorB)},
      uAccent: {value: new THREE.Color(accent)},
    }),
    [],
  );

  uniforms.uTime.value = time;
  uniforms.uPulse.value = pulse;
  uniforms.uGridScale.value = gridScale;
  uniforms.uSafeVignette.value = safeVignette ? 1.0 : 0.0;
  uniforms.uColorA.value.set(colorA);
  uniforms.uColorB.value.set(colorB);
  uniforms.uAccent.value.set(accent);

  return (
    <mesh position={[0, 0, z]} renderOrder={-10}>
      <planeGeometry args={[28, 50]} />
      <shaderMaterial
        vertexShader={VERT}
        fragmentShader={FRAG}
        uniforms={uniforms}
        depthWrite={false}
      />
    </mesh>
  );
};
