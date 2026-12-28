import React, {useEffect, useLayoutEffect, useMemo, useRef} from 'react';
import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

// ============================================================================
// 1. ContourTerrain: 4-Octave FBM + Gaussian Envelope + Finite-Diff Normal
//    + fwidth() Screen-Space Anti-Aliased Major/Minor Contours + Radar Scan
//    + FogExp2 Seamless Darkroom Blend
// ============================================================================

const TERRAIN_VERT = /* glsl */ `
  uniform float uTime;
  uniform float uAmplitude;
  uniform float uFreq;
  varying float vHeight;
  varying vec3 vNormalWorld;
  varying vec3 vWorldPos;

  float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
  }

  float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(
      mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
      mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
      u.y
    );
  }

  float evalHeight(vec2 xz) {
    vec2 p = xz * uFreq + vec2(uTime * 0.14, -uTime * 0.09);
    float h = 0.0;
    float a = 0.55;
    for (int i = 0; i < 4; i++) {
      h += a * noise(p);
      p = p * 2.04 + vec2(3.1, 7.4);
      a *= 0.48;
    }
    // Central Gaussian ridge envelope so edges sink cleanly into darkroom fog
    float r2 = dot(xz, xz);
    float envelope = exp(-r2 * 0.018);
    return (h - 0.25) * uAmplitude * (0.35 + 0.85 * envelope);
  }

  void main() {
    vec3 pos = position;
    float h = evalHeight(pos.xz);
    pos.y += h;
    vHeight = h;

    // Finite-difference analytical normal for physical slope shading
    float eps = 0.08;
    float hx = evalHeight(pos.xz + vec2(eps, 0.0));
    float hz = evalHeight(pos.xz + vec2(0.0, eps));
    vec3 localNormal = normalize(vec3(h - hx, eps, h - hz));
    vNormalWorld = normalize(mat3(modelMatrix) * localNormal);

    vec4 wp = modelMatrix * vec4(pos, 1.0);
    vWorldPos = wp.xyz;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

const TERRAIN_FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uScanRadius;
  uniform vec3 uBaseColor;
  uniform vec3 uPeakColor;
  uniform vec3 uLineColor;
  uniform vec3 uFogColor;
  uniform float uFogDensity;

  varying float vHeight;
  varying vec3 vNormalWorld;
  varying vec3 vWorldPos;

  float contourLine(float val, float interval, float widthPx) {
    float v = val / interval;
    float fw = max(fwidth(v), 1e-4);
    float dist = abs(fract(v - 0.5) - 0.5) / fw;
    return 1.0 - smoothstep(0.0, widthPx, dist);
  }

  void main() {
    // 1. Cinematic directional diffuse + subtle slope rim highlight
    vec3 N = normalize(vNormalWorld);
    vec3 L = normalize(vec3(0.55, 0.82, 0.45));
    vec3 V = normalize(cameraPosition - vWorldPos);
    float diff = max(dot(N, L), 0.0);
    float rim = pow(1.0 - max(dot(N, V), 0.0), 3.0);

    float hNorm = clamp((vHeight + 0.4) / 2.6, 0.0, 1.0);
    vec3 surface = mix(uBaseColor, uPeakColor, smoothstep(0.15, 0.9, hNorm));
    surface *= (0.32 + 0.88 * diff);
    surface += uLineColor * rim * 0.22;

    // 2. Screen-space constant-width anti-aliased major & minor contours
    float major = contourLine(vHeight, 0.35, 1.35);
    float minor = contourLine(vHeight, 0.07, 0.85) * 0.28;
    float lineMask = clamp(major + minor, 0.0, 1.0);

    // 3. Deterministic radial radar scan wave
    float distFromCenter = length(vWorldPos.xz);
    float scanBand = exp(-pow(distFromCenter - uScanRadius, 2.0) * 1.8);

    vec3 col = mix(
      surface,
      uLineColor * (1.35 + scanBand * 1.2),
      lineMask * (0.78 + 0.22 * hNorm)
    );
    col += uLineColor * scanBand * 0.16;

    // 4. Manual FogExp2 integration to match stage darkroom seamlessly
    float camDist = length(cameraPosition - vWorldPos);
    float fogFactor = 1.0 - exp(-pow(camDist * uFogDensity, 2.0));
    col = mix(col, uFogColor, clamp(fogFactor, 0.0, 1.0));

    gl_FragColor = vec4(col, 1.0);
  }
`;

export interface ContourTerrainProps {
  time: number;
  position?: [number, number, number];
  size?: number;
  segments?: number;
  amplitude?: number;
  freq?: number;
  scanRadius?: number;
  baseColor?: string;
  peakColor?: string;
  lineColor?: string;
  fogColor?: string;
  fogDensity?: number;
}

export const ContourTerrain: React.FC<ContourTerrainProps> = ({
  time,
  position = [0, -1.6, 0],
  size = 28,
  segments = 160,
  amplitude = 2.4,
  freq = 0.22,
  scanRadius = 0,
  baseColor = '#0A1322',
  peakColor = '#1E3A5F',
  lineColor = '#38BDF8',
  fogColor = '#05080F',
  fogDensity = 0.038,
}) => {
  // Pre-rotate PlaneGeometry into horizontal XZ plane so vertex shader pos.xz & pos.y align
  const terrainGeo = useMemo(() => {
    const geo = new THREE.PlaneGeometry(size, size, segments, segments);
    geo.rotateX(-Math.PI / 2);
    return geo;
  }, [size, segments]);

  useEffect(() => {
    return () => {
      terrainGeo.dispose();
    };
  }, [terrainGeo]);

  const uniforms = useMemo(
    () => ({
      uTime: {value: time},
      uAmplitude: {value: amplitude},
      uFreq: {value: freq},
      uScanRadius: {value: scanRadius},
      uBaseColor: {value: new THREE.Color(baseColor)},
      uPeakColor: {value: new THREE.Color(peakColor)},
      uLineColor: {value: new THREE.Color(lineColor)},
      uFogColor: {value: new THREE.Color(fogColor)},
      uFogDensity: {value: fogDensity},
    }),
    [],
  );

  uniforms.uTime.value = time;
  uniforms.uAmplitude.value = amplitude;
  uniforms.uFreq.value = freq;
  uniforms.uScanRadius.value = scanRadius;
  uniforms.uBaseColor.value.set(baseColor);
  uniforms.uPeakColor.value.set(peakColor);
  uniforms.uLineColor.value.set(lineColor);
  uniforms.uFogColor.value.set(fogColor);
  uniforms.uFogDensity.value = fogDensity;

  return (
    <mesh position={position} geometry={terrainGeo}>
      <shaderMaterial
        vertexShader={TERRAIN_VERT}
        fragmentShader={TERRAIN_FRAG}
        uniforms={uniforms}
      />
    </mesh>
  );
};

// ============================================================================
// 2. VolumetricSpotlightCone: Open Frustum + AdditiveBlending + Triple
//    Physical Attenuation (Fresnel Silhouette + Axial Falloff + Tyndall Dust)
// ============================================================================

const VOL_CONE_VERT = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vNormalView;
  varying vec3 vViewDir;

  void main() {
    vUv = uv;
    vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
    vNormalView = normalize(normalMatrix * normal);
    vViewDir = normalize(-mvPos.xyz);
    gl_Position = projectionMatrix * mvPos;
  }
`;

const VOL_CONE_FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uIntensity;
  uniform float uSoftness;
  uniform vec3 uColor;

  varying vec2 vUv;
  varying vec3 vNormalView;
  varying vec3 vViewDir;

  float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
  }

  float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(
      mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
      mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
      u.y
    );
  }

  void main() {
    vec3 N = normalize(vNormalView);
    vec3 V = normalize(vViewDir);

    // 1. Fresnel silhouette feathering: completely dissolves geometric cone edges
    float fresnelEdge = pow(abs(dot(N, V)), uSoftness);

    // 2. Axial attenuation: vUv.y = 1 at emitter, 0 at wide bottom
    float topFade = smoothstep(1.0, 0.86, vUv.y);
    float bottomFade = pow(clamp(vUv.y, 0.0, 1.0), 1.85);

    // 3. Procedural Tyndall dust rays & floating micro-motes
    float rays = 0.68 + 0.32 * noise(vec2(vUv.x * 16.0, vUv.y * 2.4 - uTime * 0.12));
    float dust = 0.82 + 0.18 * noise(vec2(vUv.x * 28.0 + uTime * 0.06, vUv.y * 12.0 - uTime * 0.18));

    // Dual-stage volumetric core + soft atmospheric halo (zero geometric hard edge)
    float core = pow(abs(dot(N, V)), uSoftness * 1.45) * 0.65;
    float scatter = fresnelEdge * 0.85;
    float alpha = (scatter + core) * topFade * bottomFade * rays * dust * uIntensity;
    gl_FragColor = vec4(uColor * 1.55, clamp(alpha, 0.0, 0.92));
  }
`;

export interface VolumetricSpotlightConeProps {
  time: number;
  position?: [number, number, number];
  rotation?: [number, number, number];
  topRadius?: number;
  bottomRadius?: number;
  height?: number;
  color?: string;
  intensity?: number;
  softness?: number;
}

export const VolumetricSpotlightCone: React.FC<
  VolumetricSpotlightConeProps
> = ({
  time,
  position = [0, 3.2, -1.5],
  rotation = [0, 0, -0.22],
  topRadius = 0.45,
  bottomRadius = 4.2,
  height = 11.5,
  color = '#7CC6FF',
  intensity = 0.26,
  softness = 2.4,
}) => {
  const uniforms = useMemo(
    () => ({
      uTime: {value: time},
      uIntensity: {value: intensity},
      uSoftness: {value: softness},
      uColor: {value: new THREE.Color(color)},
    }),
    [],
  );

  uniforms.uTime.value = time;
  uniforms.uIntensity.value = intensity;
  uniforms.uSoftness.value = softness;
  uniforms.uColor.value.set(color);

  return (
    <mesh position={position} rotation={rotation} renderOrder={5}>
      {/* openEnded = true removes top & bottom caps */}
      <cylinderGeometry args={[topRadius, bottomRadius, height, 48, 1, true]} />
      <shaderMaterial
        vertexShader={VOL_CONE_VERT}
        fragmentShader={VOL_CONE_FRAG}
        uniforms={uniforms}
        transparent
        depthWrite={false}
        side={THREE.DoubleSide}
        blending={THREE.AdditiveBlending}
      />
    </mesh>
  );
};

// ============================================================================
// 3. CinemaHardwareModule: RoundedBoxGeometry Bevel + Deterministic 256x256
//    Brushed Metal DataTexture (roughnessMap/bumpMap) + Holographic Glass
//    Shell + Additive Fresnel Rim Shader
// ============================================================================

const FRESNEL_RIM_VERT = /* glsl */ `
  varying vec3 vN;
  varying vec3 vV;
  void main() {
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    vN = normalize(normalMatrix * normal);
    vV = normalize(-mv.xyz);
    gl_Position = projectionMatrix * mv;
  }
`;

const FRESNEL_RIM_FRAG = /* glsl */ `
  uniform vec3 uColor;
  uniform float uPower;
  uniform float uOpacity;
  varying vec3 vN;
  varying vec3 vV;
  void main() {
    float rim = pow(1.0 - max(dot(normalize(vN), normalize(vV)), 0.0), uPower);
    gl_FragColor = vec4(uColor * (1.2 + rim * 1.4), rim * uOpacity);
  }
`;

/**
 * Deterministic in-memory 256x256 horizontal brushed metal DataTexture.
 * Zero external image dependencies, zero Math.random().
 */
export function createBrushedMetalTexture(size = 256): THREE.DataTexture {
  const data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    const rowSeed = Math.sin(y * 12.9898 + 78.233) * 43758.5453;
    const rowBase = rowSeed - Math.floor(rowSeed);
    for (let x = 0; x < size; x++) {
      const grain =
        Math.sin(x * 0.08 + y * 1.7) * 0.15 +
        Math.sin(x * 0.21 + y * 4.3) * 0.1;
      // Maps roughness to [0.20, 0.42] -> grayscale [51, 107]
      const val = Math.floor(
        THREE.MathUtils.clamp(
          0.22 + rowBase * 0.16 + grain * 0.06,
          0.15,
          0.48,
        ) * 255,
      );
      const idx = (y * size + x) * 4;
      data[idx] = val;
      data[idx + 1] = val;
      data[idx + 2] = val;
      data[idx + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(2, 2);
  tex.needsUpdate = true;
  return tex;
}

/**
 * Deterministic in-memory 512x512 lithographic silicon wafer / micro-circuit Die DataTexture.
 * Renders a 4x4 compute tile matrix, fine metallic bus traces, and subtle core luminescence.
 */
export function createSiliconDieTexture(size = 512): THREE.DataTexture {
  const data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const u = x / size;
      const v = y / size;

      // Outer silicon carrier margin
      const inMargin = u < 0.06 || u > 0.94 || v < 0.06 || v > 0.94;

      // 4x4 compute tile grid with clean dark channels
      const gx = (u - 0.06) / 0.88;
      const gy = (v - 0.06) / 0.88;
      const cellX = (gx * 4) % 1;
      const cellY = (gy * 4) % 1;
      const isChannel =
        !inMargin && (cellX < 0.08 || cellX > 0.92 || cellY < 0.08 || cellY > 0.92);

      // Sub-block lithographic micro-traces inside each compute tile
      const subX = (cellX * 8) % 1;
      const subY = (cellY * 8) % 1;
      const isTrace =
        !inMargin &&
        !isChannel &&
        (subX < 0.12 || subY < 0.12) &&
        ((Math.floor(gx * 32) + Math.floor(gy * 32)) % 3 === 0);

      // Center bus crosshair glow
      const isMainBus =
        !inMargin && (Math.abs(gx - 0.5) < 0.012 || Math.abs(gy - 0.5) < 0.012);

      // Deterministic subtle tile variation
      const tileId = Math.floor(gx * 4) * 7 + Math.floor(gy * 4) * 13;
      const tileHash = Math.abs(Math.sin(tileId * 19.31 + 4.7));

      let r = 12;
      let g = 20;
      let b = 34;

      if (inMargin) {
        // Metallic gold/copper contact pad dots along perimeter
        const pad = ((x + y) % 16 < 5) && (u < 0.04 || u > 0.96 || v < 0.04 || v > 0.96);
        r = pad ? 110 : 18;
        g = pad ? 86 : 24;
        b = pad ? 48 : 36;
      } else if (isMainBus) {
        r = 52;
        g = 158;
        b = 225;
      } else if (isChannel) {
        r = 8;
        g = 14;
        b = 24;
      } else {
        // Silicon compute tile base with subtle cyan-slate sheen
        const lum = 0.75 + 0.35 * tileHash;
        r = Math.floor(18 * lum);
        g = Math.floor(42 * lum);
        b = Math.floor(68 * lum);
        if (isTrace) {
          r += 22;
          g += 62;
          b += 92;
        }
      }

      const idx = (y * size + x) * 4;
      data[idx] = Math.min(255, r);
      data[idx + 1] = Math.min(255, g);
      data[idx + 2] = Math.min(255, b);
      data[idx + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  tex.needsUpdate = true;
  return tex;
}

export interface CinemaHardwareModuleProps {
  position?: [number, number, number];
  rotation?: [number, number, number];
  size?: [number, number, number];
  accentColor?: string;
  pulse?: number;
  showFins?: boolean;
  showBolts?: boolean;
}

export const CinemaHardwareModule: React.FC<CinemaHardwareModuleProps> = ({
  position = [0, 0, 0],
  rotation = [0, 0, 0],
  size = [2.6, 0.42, 1.8],
  accentColor = '#38BDF8',
  pulse = 0,
  showFins = true,
  showBolts = true,
}) => {
  const [w, h, d] = size;
  const finCount = showFins ? Math.max(6, Math.round(d * 6.5)) : 0;

  const {
    bodyGeo,
    bezelGeo,
    glassPlateGeo,
    finGeo,
    boltGeo,
    brushedTex,
    dieTex,
  } = useMemo(() => {
    const bGeo = new RoundedBoxGeometry(w, h, d, 5, Math.min(0.055, h * 0.24));
    // Milled upper recessed collar framing the silicon die
    const bzGeo = new RoundedBoxGeometry(
      w * 0.62,
      Math.max(0.028, h * 0.14),
      d * 0.58,
      4,
      0.014,
    );
    // Ultra-thin high-clarity optical glass cover plate over the die window
    const gpGeo = new RoundedBoxGeometry(
      w * 0.66,
      Math.max(0.022, h * 0.12),
      d * 0.62,
      4,
      0.014,
    );
    // Precision machined lateral heatsink fin
    const fGeo = new RoundedBoxGeometry(
      0.09,
      Math.max(0.06, h * 0.62),
      0.026,
      2,
      0.006,
    );
    // Countersunk hex socket bolt head
    const btGeo = new THREE.CylinderGeometry(0.042, 0.042, 0.024, 6);
    const tex = createBrushedMetalTexture(256);
    const dTex = createSiliconDieTexture(512);
    return {
      bodyGeo: bGeo,
      bezelGeo: bzGeo,
      glassPlateGeo: gpGeo,
      finGeo: fGeo,
      boltGeo: btGeo,
      brushedTex: tex,
      dieTex: dTex,
    };
  }, [w, h, d]);

  useEffect(() => {
    return () => {
      bodyGeo.dispose();
      bezelGeo.dispose();
      glassPlateGeo.dispose();
      finGeo.dispose();
      boltGeo.dispose();
      brushedTex.dispose();
      dieTex.dispose();
    };
  }, [bodyGeo, bezelGeo, glassPlateGeo, finGeo, boltGeo, brushedTex, dieTex]);

  const rimUniforms = useMemo(
    () => ({
      uColor: {value: new THREE.Color(accentColor)},
      uPower: {value: 3.4},
      uOpacity: {value: 0.32 + pulse * 0.22},
    }),
    [],
  );
  rimUniforms.uColor.value.set(accentColor);
  rimUniforms.uOpacity.value = 0.32 + pulse * 0.22;

  const finZs = useMemo(() => {
    if (finCount <= 0) return [];
    const span = d * 0.78;
    return Array.from({length: finCount}, (_, i) =>
      finCount === 1 ? 0 : -span / 2 + (i / (finCount - 1)) * span,
    );
  }, [finCount, d]);

  const boltOffsets: [number, number][] = useMemo(() => {
    const bx = w * 0.5 - Math.min(0.18, w * 0.12);
    const bz = d * 0.5 - Math.min(0.18, d * 0.14);
    return [
      [-bx, -bz],
      [bx, -bz],
      [-bx, bz],
      [bx, bz],
    ];
  }, [w, d]);

  return (
    <group position={position} rotation={rotation}>
      {/* Core anodized brushed aluminum chassis */}
      <mesh geometry={bodyGeo}>
        <meshPhysicalMaterial
          color="#384456"
          metalness={0.9}
          roughness={1.0}
          roughnessMap={brushedTex}
          bumpMap={brushedTex}
          bumpScale={0.01}
          clearcoat={0.4}
          clearcoatRoughness={0.14}
          envMapIntensity={1.55}
        />
      </mesh>

      {/* Precision milled die collar bezel */}
      <mesh geometry={bezelGeo} position={[0, h * 0.5 + 0.004, 0]}>
        <meshPhysicalMaterial
          color="#111722"
          metalness={0.95}
          roughness={0.22}
          envMapIntensity={1.4}
        />
      </mesh>

      {/* Lithographic silicon wafer micro-circuit die (zero blown-out white slab) */}
      <mesh
        position={[0, h * 0.5 + Math.max(0.019, h * 0.075), 0]}
        rotation={[-Math.PI / 2, 0, 0]}
      >
        <planeGeometry args={[w * 0.56, d * 0.52]} />
        <meshStandardMaterial
          map={dieTex}
          emissive={accentColor}
          emissiveMap={dieTex}
          emissiveIntensity={0.65 + pulse * 0.48}
          roughness={0.16}
          metalness={0.68}
          envMapIntensity={1.5}
        />
      </mesh>

      {/* Ultra-thin optical glass cover plate over the die window */}
      <mesh
        geometry={glassPlateGeo}
        position={[0, h * 0.5 + Math.max(0.03, h * 0.11), 0]}
      >
        <meshPhysicalMaterial
          color="#D8EEFF"
          metalness={0.05}
          roughness={0.05}
          transparent
          opacity={0.14}
          envMapIntensity={2.1}
          depthWrite={false}
        />
      </mesh>

      {/* Crisp Fresnel rim highlight strictly on the optical glass bevel */}
      <mesh
        geometry={glassPlateGeo}
        position={[0, h * 0.5 + Math.max(0.03, h * 0.11), 0]}
        scale={1.006}
      >
        <shaderMaterial
          vertexShader={FRESNEL_RIM_VERT}
          fragmentShader={FRESNEL_RIM_FRAG}
          uniforms={rimUniforms}
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </mesh>

      {/* Lateral machined cooling heatsink fins (left & right arrays) */}
      {showFins &&
        finZs.map((fz, i) => (
          <React.Fragment key={i}>
            <mesh geometry={finGeo} position={[-w * 0.5 - 0.035, 0, fz]}>
              <meshPhysicalMaterial
                color="#2E3847"
                metalness={0.94}
                roughness={0.26}
                envMapIntensity={1.45}
              />
            </mesh>
            <mesh geometry={finGeo} position={[w * 0.5 + 0.035, 0, fz]}>
              <meshPhysicalMaterial
                color="#2E3847"
                metalness={0.94}
                roughness={0.26}
                envMapIntensity={1.45}
              />
            </mesh>
          </React.Fragment>
        ))}

      {/* 4 corner countersunk hex socket bolts */}
      {showBolts &&
        boltOffsets.map(([bx, bz], i) => (
          <mesh
            key={i}
            geometry={boltGeo}
            position={[bx, h * 0.5 + 0.005, bz]}
          >
            <meshPhysicalMaterial
              color="#64748B"
              metalness={0.96}
              roughness={0.2}
              envMapIntensity={1.6}
            />
          </mesh>
        ))}
    </group>
  );
};

// ============================================================================
// 4. FiberDataStream: Single-DrawCall InstancedMesh (900+ Capsule Pulses)
//    Along Multi-Track CatmullRomCurve3 Cables, Golden-Ratio Phase, Zero GC
// ============================================================================

export interface FiberDataStreamProps {
  time: number;
  /** 3D control point arrays for each fiber optic track */
  paths: [number, number, number][][];
  count?: number;
  colorHead?: string;
  colorTail?: string;
  /** Optional warm secondary accent color for priority packets */
  colorAccent?: string;
  speed?: number;
  pulse?: number;
}

const UP = new THREE.Vector3(0, 1, 0);

export const FiberDataStream: React.FC<FiberDataStreamProps> = ({
  time,
  paths,
  count = 900,
  colorHead = '#7DD3FC',
  colorTail = '#0284C7',
  colorAccent = '#F59E0B',
  speed = 0.28,
  pulse = 0,
}) => {
  const meshRef = useRef<THREE.InstancedMesh>(null);

  const {curves, tubeGeos, seeds} = useMemo(() => {
    const validPaths = paths.filter((pts) => pts.length >= 2);
    const cList = validPaths.map(
      (pts) =>
        new THREE.CatmullRomCurve3(
          pts.map((p) => new THREE.Vector3(...p)),
          false,
          'centripetal',
          0.5,
        ),
    );
    // Ultra-slim dark-cyan glass optical conduits (68% thinner, zero thick noodle look)
    const tGeos = cList.map(
      (c) => new THREE.TubeGeometry(c, 72, 0.0045, 6, false),
    );

    // Deterministic golden-ratio quasi-random sequence (zero Math.random)
    const sArr = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const phi1 = (i * 0.6180339887) % 1;
      const phi2 = (i * 0.7548776662) % 1;
      const phi3 = (i * 0.5698402909) % 1;
      sArr[i * 3] = phi1; // initial phase
      sArr[i * 3 + 1] = 0.72 + phi2 * 0.65; // individual speed multiplier
      sArr[i * 3 + 2] = phi3; // burst / accent weight
    }
    return {curves: cList, tubeGeos: tGeos, seeds: sArr};
  }, [paths, count]);

  useEffect(() => {
    return () => {
      tubeGeos.forEach((geo) => geo.dispose());
    };
  }, [tubeGeos]);

  // Pre-allocated scratch math objects for zero per-frame GC churn
  const scratch = useMemo(
    () => ({
      pos: new THREE.Vector3(),
      tangent: new THREE.Vector3(),
      quat: new THREE.Quaternion(),
      scale: new THREE.Vector3(),
      mat: new THREE.Matrix4(),
      cHead: new THREE.Color(),
      cTail: new THREE.Color(),
      cAccent: new THREE.Color(),
      cOut: new THREE.Color(),
    }),
    [],
  );

  useLayoutEffect(() => {
    const inst = meshRef.current;
    if (!inst || curves.length === 0) return;

    scratch.cHead.set(colorHead);
    scratch.cTail.set(colorTail);
    scratch.cAccent.set(colorAccent);

    for (let i = 0; i < count; i++) {
      const curve = curves[i % curves.length];
      const basePhase = seeds[i * 3];
      const vMult = seeds[i * 3 + 1];
      const weight = seeds[i * 3 + 2];

      const u = (((basePhase + time * speed * vMult) % 1) + 1) % 1;
      curve.getPointAt(u, scratch.pos);
      curve.getTangentAt(u, scratch.tangent).normalize();

      // Smooth fade-in/out at cable endpoints to prevent pop-in artifacts
      const edgeFade = Math.min(1, u * 12) * Math.min(1, (1 - u) * 12);

      // Discrete micro-pulses: compact radius & separated length so pulses never fuse into solid white bands
      const isBurst = weight > 0.84 ? 1.0 : 0.0;
      const isGold = weight > 0.88;
      const len = (0.036 + isBurst * 0.088) * (1 + pulse * 0.22) * edgeFade;
      const rad = (0.0046 + isBurst * 0.0052) * edgeFade;

      scratch.quat.setFromUnitVectors(UP, scratch.tangent);
      scratch.scale.set(rad, len, rad);
      scratch.mat.compose(scratch.pos, scratch.quat, scratch.scale);
      inst.setMatrixAt(i, scratch.mat);

      if (isGold) {
        scratch.cOut.copy(scratch.cAccent).multiplyScalar(1.35);
      } else {
        scratch.cOut
          .copy(scratch.cTail)
          .lerp(scratch.cHead, isBurst * 0.72 + pulse * 0.14);
      }
      inst.setColorAt(i, scratch.cOut);
    }

    inst.instanceMatrix.needsUpdate = true;
    if (inst.instanceColor) inst.instanceColor.needsUpdate = true;
  }, [
    time,
    curves,
    seeds,
    count,
    colorHead,
    colorTail,
    colorAccent,
    speed,
    pulse,
    scratch,
  ]);

  return (
    <group>
      {/* Ultra-slim translucent dark-cyan optical fiber conduits */}
      {tubeGeos.map((geo, idx) => (
        <mesh key={idx} geometry={geo}>
          <meshBasicMaterial
            color={colorTail}
            transparent
            opacity={0.22}
            depthWrite={false}
            blending={THREE.AdditiveBlending}
          />
        </mesh>
      ))}

      {/* Single-DrawCall discrete dual-tone micro light-pulse capsules */}
      <instancedMesh
        ref={meshRef}
        args={[undefined, undefined, count]}
        frustumCulled={false}
      >
        <capsuleGeometry args={[1, 1, 4, 6]} />
        <meshBasicMaterial
          toneMapped
          transparent
          opacity={0.82}
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </instancedMesh>
    </group>
  );
};
