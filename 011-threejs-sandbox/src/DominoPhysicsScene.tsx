import React, {useMemo} from 'react';
import * as THREE from 'three';
import {useThree} from '@react-three/fiber';
import {SandboxStudioLights, clamp01, easeInOutCubic} from '../../_lib/src';

const N_DOM = 18;
const T_LAUNCH = 0.35;
const T_BALL_HIT = 2.35;
const T_TOWER_HIT = 10.65;

function dominoHitTime(i: number): number {
  return T_BALL_HIT + i * 0.485;
}

interface DominoSpec {
  x: number;
  z: number;
  yaw: number;
  hitT: number;
}

interface TowerBlockSpec {
  id: number;
  x0: number;
  y0: number;
  z0: number;
  w: number;
  h: number;
  d: number;
  vx: number;
  vy: number;
  vz: number;
  wx: number;
  wy: number;
  wz: number;
  isCore?: boolean;
}

interface SparkSpec {
  x0: number;
  y0: number;
  z0: number;
  vx: number;
  vy: number;
  vz: number;
  size: number;
}

function hash01(i: number, salt: number): number {
  const s = Math.sin(i * 19.31 + salt * 73.17) * 43758.5453;
  return s - Math.floor(s);
}

function dominoPos(i: number): {x: number; z: number} {
  const u = i / (N_DOM - 1);
  const x = -5.2 + u * 10.4;
  const z = 2.4 * Math.sin(u * Math.PI * 1.35);
  return {x, z};
}

const DOMINOES: DominoSpec[] = Array.from({length: N_DOM}, (_, i) => {
  const p = dominoPos(i);
  const pNext = i < N_DOM - 1 ? dominoPos(i + 1) : {x: 6.5, z: -0.25};
  const yaw = Math.atan2(-(pNext.z - p.z), pNext.x - p.x);
  return {x: p.x, z: p.z, yaw, hitT: dominoHitTime(i)};
});

const TOWER_BLOCKS: TowerBlockSpec[] = (() => {
  const cx = 6.7;
  const cz = -0.35;
  const blocks: TowerBlockSpec[] = [];
  let id = 0;
  for (let tier = 0; tier < 4; tier++) {
    const baseY = tier * 1.15;
    const spread = 1.08 - tier * 0.14;
    const pts: [number, number, number, number, number][] = [
      [-spread, -spread * 0.85, 0.44, 0.95, 0.44],
      [spread, -spread * 0.85, 0.44, 0.95, 0.44],
      [-spread, spread * 0.85, 0.44, 0.95, 0.44],
      [spread, spread * 0.85, 0.44, 0.95, 0.44],
      [0, 0, spread * 2.4, 0.22, spread * 2.1],
    ];
    for (const [dx, dz, w, h, d] of pts) {
      const y0 = h < 0.3 ? baseY + 0.95 + h / 2 : baseY + h / 2;
      const isCore = tier === 3 && h < 0.3;
      const dirX = dx === 0 ? 0.9 + hash01(id, 1) * 2.2 : Math.sign(dx) * (2.6 + hash01(id, 2) * 3.0) + 1.4;
      const dirZ = dz === 0 ? (hash01(id, 3) - 0.5) * 3.0 : Math.sign(dz) * (2.4 + hash01(id, 4) * 3.0);
      blocks.push({
        id,
        x0: cx + dx,
        y0,
        z0: cz + dz,
        w,
        h,
        d,
        vx: dirX,
        vy: 3.6 + tier * 1.55 + hash01(id, 5) * 2.4,
        vz: dirZ,
        wx: (hash01(id, 6) - 0.5) * 8.5,
        wy: (hash01(id, 7) - 0.5) * 8.5,
        wz: (hash01(id, 8) - 0.5) * 8.5,
        isCore,
      });
      id++;
    }
  }
  return blocks;
})();

const SPARKS: SparkSpec[] = Array.from({length: 34}, (_, i) => ({
  x0: 6.5 + (hash01(i, 11) - 0.5) * 1.5,
  y0: 1.2 + hash01(i, 12) * 3.2,
  z0: -0.35 + (hash01(i, 13) - 0.5) * 1.5,
  vx: (hash01(i, 14) - 0.3) * 9.5,
  vy: 3.5 + hash01(i, 15) * 8.5,
  vz: (hash01(i, 16) - 0.5) * 9.5,
  size: 0.09 + hash01(i, 17) * 0.11,
}));

// Textured architectural floor tiles & studio horizon pillars (eliminates flat black void)
const FLOOR_TILES: {x: number; z: number; light: boolean}[] = (() => {
  const arr: {x: number; z: number; light: boolean}[] = [];
  for (let gx = -6; gx <= 6; gx++) {
    for (let gz = -4; gz <= 4; gz++) {
      arr.push({x: gx * 2.6, z: gz * 2.6, light: (gx + gz) % 2 === 0});
    }
  }
  return arr;
})();

const PILLARS: {x: number; z: number; h: number}[] = [
  {x: -11, z: -7.5, h: 4.5},
  {x: -5, z: -8.5, h: 6.2},
  {x: 1, z: -8.0, h: 5.0},
  {x: 7, z: -8.5, h: 7.0},
  {x: 13, z: -7.0, h: 5.4},
];

function evalBallistic(p0: number, v0: number, g: number, dt: number, halfH: number, bounce = 0.38): {pos: number; bounced: boolean} {
  if (dt <= 0) return {pos: p0, bounced: false};
  const a = -0.5 * g;
  const b = v0;
  const c = p0 - halfH;
  const disc = b * b - 4 * a * c;
  if (disc < 0) return {pos: Math.max(halfH, p0 + v0 * dt + a * dt * dt), bounced: false};
  const tHit = (-b - Math.sqrt(disc)) / (2 * a);
  if (dt < tHit) {
    return {pos: p0 + v0 * dt + a * dt * dt, bounced: false};
  }
  const vHit = Math.abs(v0 - g * tHit);
  const v1 = vHit * bounce;
  const dt1 = dt - tHit;
  const tApex2 = (2 * v1) / g;
  if (dt1 < tApex2) {
    return {pos: halfH + v1 * dt1 + a * dt1 * dt1, bounced: true};
  }
  const v2 = v1 * bounce;
  const dt2 = dt1 - tApex2;
  const y2 = halfH + v2 * dt2 + a * dt2 * dt2;
  return {pos: Math.max(halfH, y2), bounced: true};
}

export const DominoPhysicsScene: React.FC<{t: number; pulse: number}> = ({t, pulse}) => {
  const {camera} = useThree();

  const ballState = useMemo(() => {
    if (t < T_LAUNCH) {
      return {x: -11.2, y: 3.7, z: 0.0, rotZ: 0};
    }
    if (t < 1.65) {
      const u = clamp01((t - T_LAUNCH) / (1.65 - T_LAUNCH));
      const u2 = u * u;
      return {x: -11.2 + u2 * 4.0, y: 3.7 - u2 * 2.1, z: 0.0, rotZ: -u2 * 8};
    }
    if (t <= T_BALL_HIT) {
      const u = clamp01((t - 1.65) / (T_BALL_HIT - 1.65));
      const x = -7.2 + u * (DOMINOES[0].x - -7.2);
      const y = 1.6 + 0.55 * u - 1.35 * u * u;
      const z = u * DOMINOES[0].z;
      return {x, y: Math.max(0.45, y), z, rotZ: -8 - u * 6};
    }
    const dt = t - T_BALL_HIT;
    const x = DOMINOES[0].x - 0.6 * Math.min(dt, 1.5);
    const z = DOMINOES[0].z + 1.8 * Math.min(dt, 2.5);
    const y = evalBallistic(0.85, 1.5, 14.0, dt, 0.45, 0.42).pos;
    return {x, y, z, rotZ: -14 - dt * 2};
  }, [t]);

  let activeDomX = DOMINOES[0].x;
  let activeDomZ = DOMINOES[0].z;
  for (let i = 0; i < N_DOM; i++) {
    if (t >= DOMINOES[i].hitT) {
      activeDomX = DOMINOES[i].x;
      activeDomZ = DOMINOES[i].z;
    }
  }

  let camX: number, camY: number, camZ: number, lookX: number, lookY: number, lookZ: number;
  if (t < T_BALL_HIT + 0.3) {
    const u = easeInOutCubic(clamp01(t / (T_BALL_HIT + 0.3)));
    camX = -12.6 + u * 5.8;
    camY = 4.6 - u * 0.5;
    camZ = 6.4 - u * 0.5;
    lookX = ballState.x * (1 - u * 0.35) + DOMINOES[0].x * (u * 0.35);
    lookY = ballState.y * 0.7 + 0.9;
    lookZ = ballState.z;
  } else if (t < T_TOWER_HIT - 0.3) {
    const u = clamp01((t - (T_BALL_HIT + 0.3)) / (T_TOWER_HIT - 0.3 - (T_BALL_HIT + 0.3)));
    camX = -6.8 + u * 10.6;
    camY = 4.1 + Math.sin(u * Math.PI) * 1.4;
    camZ = 5.9 + Math.cos(u * Math.PI) * 1.8;
    lookX = activeDomX + 1.1;
    lookY = 1.1;
    lookZ = activeDomZ * 0.6;
  } else {
    const u = clamp01((t - (T_TOWER_HIT - 0.3)) / 5.8);
    const ang = -0.35 + u * 1.15;
    camX = 6.7 + Math.sin(ang) * (8.4 + u * 2.6);
    camY = 4.3 + u * 2.2;
    camZ = -0.35 + Math.cos(ang) * (8.4 + u * 2.6);
    lookX = 6.7 - u * 0.8;
    lookY = 1.9 - u * 0.7;
    lookZ = -0.35;
  }
  camera.position.set(camX, camY, camZ);
  camera.lookAt(lookX, lookY, lookZ);

  const dtTower = Math.max(0, t - T_TOWER_HIT);

  return (
    <>
      <SandboxStudioLights bgColor="#101827" fogColor="#101827" fogNear={18} fogFar={58} keyIntensity={3.0} accentColor="#F59E0B" />

      {/* Base Floor + Lit Architectural Slate Tiles */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]} receiveShadow>
        <planeGeometry args={[100, 100]} />
        <meshStandardMaterial color="#162030" roughness={0.72} metalness={0.2} />
      </mesh>
      {FLOOR_TILES.map((tile, idx) => (
        <mesh key={idx} position={[tile.x, 0, tile.z]} receiveShadow>
          <boxGeometry args={[2.46, 0.04, 2.46]} />
          <meshStandardMaterial
            color={tile.light ? '#2E3C54' : '#172030'}
            roughness={0.58}
            metalness={0.28}
          />
        </mesh>
      ))}
      {PILLARS.map((pl, idx) => (
        <mesh key={idx} position={[pl.x, pl.h / 2, pl.z]} castShadow receiveShadow>
          <boxGeometry args={[1.4, pl.h, 1.4]} />
          <meshStandardMaterial color="#2D3E58" roughness={0.65} metalness={0.3} />
        </mesh>
      ))}

      {/* Launch Ramp */}
      <group position={[-9.2, 2.3, 0]} rotation={[0, 0, -0.46]}>
        <mesh castShadow receiveShadow>
          <boxGeometry args={[5.4, 0.24, 1.35]} />
          <meshStandardMaterial color="#475569" metalness={0.75} roughness={0.25} />
        </mesh>
        <mesh position={[0, 0.14, 0.56]}>
          <boxGeometry args={[5.3, 0.06, 0.08]} />
          <meshStandardMaterial color="#F59E0B" emissive="#F59E0B" emissiveIntensity={t < 2.1 ? 1.5 : 0.3} />
        </mesh>
        <mesh position={[0, 0.14, -0.56]}>
          <boxGeometry args={[5.3, 0.06, 0.08]} />
          <meshStandardMaterial color="#F59E0B" emissive="#F59E0B" emissiveIntensity={t < 2.1 ? 1.5 : 0.3} />
        </mesh>
      </group>

      {/* Steel Sphere */}
      <mesh position={[ballState.x, ballState.y, ballState.z]} rotation={[0, 0, ballState.rotZ]} castShadow>
        <sphereGeometry args={[0.45, 32, 32]} />
        <meshStandardMaterial color="#F1F5F9" metalness={0.92} roughness={0.14} emissive="#F59E0B" emissiveIntensity={t < T_BALL_HIT ? 0.25 : 0.05} />
      </mesh>

      {/* 18 Rigid-Body Domino Slabs */}
      {DOMINOES.map((d, i) => {
        const dt = Math.max(0, t - d.hitT);
        const tilt = dt > 0 ? Math.min(1.27, dt * 3.8 + dt * dt * 5.2) : 0;
        const flash = dt > 0 && dt < 0.55 ? Math.exp(-dt * 4.5) : 0;
        const h = 1.8;
        return (
          <group key={i} position={[d.x, 0.02, d.z]} rotation={[0, d.yaw, 0]}>
            <group rotation={[0, 0, -tilt]}>
              <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
                <boxGeometry args={[0.32, h, 1.0]} />
                <meshStandardMaterial
                  color={dt > 0 ? '#FDBA74' : '#CBD5E1'}
                  metalness={0.5}
                  roughness={0.28}
                  emissive={dt > 0 ? '#F59E0B' : '#38BDF8'}
                  emissiveIntensity={dt > 0 ? 0.3 + flash * 1.3 : 0.12}
                />
              </mesh>
            </group>
          </group>
        );
      })}

      {/* 20-Block 3D Monument Tower */}
      {TOWER_BLOCKS.map((b) => {
        if (dtTower <= 0) {
          return (
            <mesh key={b.id} position={[b.x0, b.y0 + 0.02, b.z0]} castShadow receiveShadow>
              <boxGeometry args={[b.w, b.h, b.d]} />
              <meshStandardMaterial
                color={b.isCore ? '#38BDF8' : '#E2E8F0'}
                metalness={0.65}
                roughness={0.22}
                emissive={b.isCore ? '#38BDF8' : '#F59E0B'}
                emissiveIntensity={b.isCore ? 1.3 + pulse * 0.4 : 0.08}
              />
            </mesh>
          );
        }
        const damp = Math.min(dtTower, 2.8);
        const x = b.x0 + b.vx * damp;
        const z = b.z0 + b.vz * damp;
        const {pos: y, bounced} = evalBallistic(b.y0, b.vy, 14.5, dtTower, b.h * 0.5 + 0.02, 0.42);
        const rotScale = bounced ? 0.55 : 1.0;
        return (
          <mesh
            key={b.id}
            position={[x, y, z]}
            rotation={[b.wx * dtTower * rotScale, b.wy * dtTower * rotScale, b.wz * dtTower * rotScale]}
            castShadow
            receiveShadow
          >
            <boxGeometry args={[b.w, b.h, b.d]} />
            <meshStandardMaterial
              color={b.isCore ? '#38BDF8' : '#FBBF24'}
              metalness={0.72}
              roughness={0.22}
              emissive={b.isCore ? '#38BDF8' : '#F59E0B'}
              emissiveIntensity={b.isCore ? 1.5 : 0.22}
            />
          </mesh>
        );
      })}

      {/* Shatter Embers */}
      {dtTower > 0 &&
        SPARKS.map((sp, idx) => {
          const dt = Math.min(dtTower, 3.8);
          const x = sp.x0 + sp.vx * dt;
          const z = sp.z0 + sp.vz * dt;
          const y = evalBallistic(sp.y0, sp.vy, 13.0, dt, sp.size + 0.02, 0.48).pos;
          const fade = Math.max(0, 1 - dtTower / 5.5);
          if (fade <= 0.02) return null;
          return (
            <mesh key={idx} position={[x, y, z]} scale={fade}>
              <octahedronGeometry args={[sp.size, 0]} />
              <meshStandardMaterial color="#FDE047" emissive="#F59E0B" emissiveIntensity={1.6 * fade} />
            </mesh>
          );
        })}
    </>
  );
};
