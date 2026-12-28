// 可复用的画面零件：缓动、星空、地球、月亮、太阳、HUD 读数、字幕、大字金句、场景转场
import React from 'react';
import {Easing, interpolate} from 'remotion';
import {Line} from './tl';
import {LAND_POLYS} from './land';

export const SERIF = '"Noto Serif CJK SC", serif';
export const SANS = '"Noto Sans CJK SC", sans-serif';
export const MONO = '"Noto Sans Mono CJK SC", monospace';
export const C = {
  bg: '#040914', ink: '#eef3fb', dim: '#8796ad', gold: '#f3c56b', cyan: '#7fd6ff',
  ocean: '#1f6fa8', land: '#4f9b78', moon: '#d9dee6', warm: '#ffb45c',
};

const E = Easing.bezier(0.45, 0, 0.2, 1);
// 把 t 从 [a,b] 映射到 [from,to]，两端夹住，默认缓入缓出
export const ramp = (t: number, a: number, b: number, from = 0, to = 1, ease = E) =>
  interpolate(t, [a, b], [from, to], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: ease});

export const rng = (seed: number) => () => {
  seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
  let x = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x;
  return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
};

// ---------- 星空：固定随机星点 + 闪烁，par 控制随镜头的视差 ----------
const STARS = (() => { const r = rng(7); return Array.from({length: 260}, () => ({x: r() * 1600 - 260, y: r() * 2600 - 340, s: r() ** 3 * 2.6 + 0.6, p: r() * 6.28, f: 0.6 + r() * 1.8})); })();
export const Stars: React.FC<{t: number; opacity?: number; dx?: number; dy?: number}> = ({t, opacity = 1, dx = 0, dy = 0}) => (
  <g opacity={opacity}>
    {STARS.map((s, i) => (
      <circle key={i} cx={s.x + dx * s.s * 0.3} cy={s.y + dy * s.s * 0.3} r={s.s}
        fill="#cfe0ff" opacity={0.35 + 0.45 * (0.5 + 0.5 * Math.sin(t * s.f + s.p))} />
    ))}
  </g>
);

// ---------- 球面上的斑块：按经纬度投影，转动时自然地从边缘进出 ----------
type Blob = {lon: number; lat: number; size: number};
const mkBlobs = (seed: number, groups: number, per: number, spread: number, size: number): Blob[] => {
  const r = rng(seed); const out: Blob[] = [];
  for (let g = 0; g < groups; g++) {
    const lon0 = r() * 6.28, lat0 = (r() - 0.5) * 2.2;
    for (let k = 0; k < per; k++) out.push({lon: lon0 + (r() - 0.5) * spread, lat: Math.max(-1.3, Math.min(1.3, lat0 + (r() - 0.5) * spread * 0.8)), size: size * (0.5 + r())});
  }
  return out;
};
const LAND = mkBlobs(11, 7, 9, 0.9, 0.16);
const CRATER = mkBlobs(23, 14, 2, 0.3, 0.09);

const SphereBlobs: React.FC<{r: number; spin: number; blobs: Blob[]; fill: string; op: number}> = ({r, spin, blobs, fill, op}) => (
  <g>
    {blobs.map((b, i) => {
      const lam = b.lon + spin; const z = Math.cos(lam) * Math.cos(b.lat);
      if (z <= 0) return null;
      const x = r * Math.cos(b.lat) * Math.sin(lam), y = -r * Math.sin(b.lat);
      const rr = r * b.size;
      return <ellipse key={i} cx={x} cy={y} rx={rr * Math.max(0.15, Math.cos(lam))} ry={rr * Math.max(0.3, Math.cos(b.lat))} fill={fill} opacity={op * Math.min(1, z * 3)} />;
    })}
  </g>
);


// 真实大陆轮廓：正射投影（略向北倾，能看到北半球），转到背面的点压到球的边缘
const TILT = 0.38;
export const SphereLand: React.FC<{r: number; spin: number; fill: string; op: number}> = ({r, spin, fill, op}) => {
  const sp = Math.sin(TILT), cp = Math.cos(TILT);
  const ds: string[] = [];
  for (const poly of LAND_POLYS) {
    let vis = false; const pts: string[] = [];
    for (const [lon, lat] of poly) {
      const l = lon + spin, cl = Math.cos(lat);
      let x = cl * Math.sin(l), y = cp * Math.sin(lat) - sp * cl * Math.cos(l);
      const z = sp * Math.sin(lat) + cp * cl * Math.cos(l);
      if (z > 0) vis = true; else { const k = 1 / (Math.hypot(x, y) || 1); x *= k; y *= k; }
      pts.push(`${(x * r).toFixed(1)},${(-y * r).toFixed(1)}`);
    }
    if (vis) ds.push('M' + pts.join('L') + 'Z');
  }
  return <path d={ds.join('')} fill={fill} opacity={op} stroke="#bfe8c8" strokeOpacity={0.35} strokeWidth={Math.max(1, r / 220)} strokeLinejoin="round" />;
};

// 光从左上来；light 是受光方向（弧度）
const Shade: React.FC<{id: string; r: number; light?: number; dark?: number}> = ({id, r, light = -2.3, dark = 0.82}) => (
  <>
    <defs>
      <radialGradient id={id} cx={0.5 + 0.38 * Math.cos(light)} cy={0.5 + 0.38 * Math.sin(light)} r="0.85">
        <stop offset="0.35" stopColor="#000" stopOpacity="0" />
        <stop offset="1" stopColor="#000" stopOpacity={dark} />
      </radialGradient>
    </defs>
    <circle r={r} fill={`url(#${id})`} />
  </>
);

export const Earth: React.FC<{id: string; r: number; spin: number; glow?: number}> = ({id, r, spin, glow = 1}) => (
  <g>
    <defs>
      <radialGradient id={id + 'o'} cx="0.4" cy="0.35" r="0.75">
        <stop offset="0" stopColor="#3b97d4" /><stop offset="1" stopColor="#0b2f57" />
      </radialGradient>
      <filter id={id + 'b'} x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation={r * 0.06} /></filter>
    </defs>
    <circle r={r * 1.04} fill="none" stroke={C.cyan} strokeWidth={r * 0.06} opacity={0.45 * glow} filter={`url(#${id}b)`} />
    <circle r={r} fill={`url(#${id}o)`} />
    <SphereLand r={r} spin={spin} fill={C.land} op={0.9} />
    <SphereBlobs r={r} spin={spin * 1.3 + 1} blobs={LAND.slice(0, 30)} fill="#ffffff" op={0.12} />
    <Shade id={id + 's'} r={r} />
    <circle r={r} fill="none" stroke="#9fe3ff" strokeWidth={2} opacity={0.35} />
  </g>
);

export const MoonBody: React.FC<{id: string; r: number; spin?: number; glow?: number}> = ({id, r, spin = 0, glow = 1}) => (
  <g>
    <defs>
      <radialGradient id={id + 'm'} cx="0.4" cy="0.35" r="0.8">
        <stop offset="0" stopColor="#f2f4f7" /><stop offset="1" stopColor="#8d949f" />
      </radialGradient>
      <filter id={id + 'b'} x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation={r * 0.25} /></filter>
    </defs>
    <circle r={r * 1.15} fill="#dfe8ff" opacity={0.25 * glow} filter={`url(#${id}b)`} />
    <circle r={r} fill={`url(#${id}m)`} />
    <SphereBlobs r={r} spin={spin + 0.6} blobs={CRATER} fill="#6f7782" op={0.55} />
    <Shade id={id + 's'} r={r} dark={0.7} />
  </g>
);

export const Sun: React.FC<{id: string; r: number; t: number}> = ({id, r, t}) => (
  <g>
    <defs>
      <radialGradient id={id + 'g'}><stop offset="0.3" stopColor="#ffd18a" stopOpacity="0.9" /><stop offset="1" stopColor="#ff8a2a" stopOpacity="0" /></radialGradient>
      <radialGradient id={id + 'c'} cx="0.45" cy="0.42"><stop offset="0" stopColor="#fff6dc" /><stop offset="0.7" stopColor="#ffc764" /><stop offset="1" stopColor="#ff9a3c" /></radialGradient>
    </defs>
    <circle r={r * (2.6 + 0.08 * Math.sin(t * 1.3))} fill={`url(#${id}g)`} opacity={0.55} />
    <circle r={r} fill={`url(#${id}c)`} />
  </g>
);

// 日冕：月亮挡住太阳时露出来的一圈光
export const Corona: React.FC<{id: string; r: number; t: number; op: number}> = ({id, r, t, op}) => (
  <g opacity={op}>
    <defs>
      <radialGradient id={id}><stop offset="0.48" stopColor="#fff3d6" stopOpacity="0" /><stop offset="0.52" stopColor="#fff3d6" stopOpacity="0.95" /><stop offset="0.7" stopColor="#ffcf8a" stopOpacity="0.35" /><stop offset="1" stopColor="#ff9a3c" stopOpacity="0" /></radialGradient>
    </defs>
    <circle r={r * 2.1} fill={`url(#${id})`} />
    {Array.from({length: 18}, (_, i) => {
      const a = (i / 18) * 6.283 + 0.1 * Math.sin(t * 0.7 + i);
      const L = r * (1.5 + 0.35 * Math.sin(i * 2.3 + t * 0.9));
      return <line key={i} x1={Math.cos(a) * r * 1.02} y1={Math.sin(a) * r * 1.02} x2={Math.cos(a) * L} y2={Math.sin(a) * L}
        stroke="#ffe7b8" strokeWidth={3} opacity={0.25} strokeLinecap="round" />;
    })}
  </g>
);

// ---------- HUD：小标签 + 等宽数字 ----------
export const Readout: React.FC<{x: number; y: number; label: string; value: string; op?: number; align?: 'left' | 'right' | 'center'; color?: string; size?: number}> =
  ({x, y, label, value, op = 1, align = 'left', color = C.ink, size = 46}) => (
    <div style={{position: 'absolute', left: align === 'left' ? x : undefined, right: align === 'right' ? 1080 - x : undefined,
      top: y, opacity: op, textAlign: align, transform: align === 'center' ? 'translateX(-50%)' : undefined, ...(align === 'center' ? {left: x} : {})}}>
      <div style={{fontFamily: SANS, fontSize: 26, color: C.dim, letterSpacing: 4, fontWeight: 500}}>{label}</div>
      <div style={{fontFamily: MONO, fontSize: size, color, fontWeight: 700, letterSpacing: 1, textShadow: `0 0 18px ${color}55`, whiteSpace: 'nowrap'}}>{value}</div>
    </div>
  );

export const Tag: React.FC<{x: number; y: number; text: string; op?: number; color?: string; size?: number; center?: boolean}> =
  ({x, y, text, op = 1, color = C.dim, size = 28, center}) => (
    <div style={{position: 'absolute', left: x, top: y, opacity: op, fontFamily: SANS, fontSize: size, color, letterSpacing: 3, whiteSpace: 'nowrap',
      transform: center ? 'translateX(-50%)' : undefined, textShadow: '0 2px 10px #000'}}>{text}</div>
  );

// 屏幕四角的取景框线，统一“仪器界面”的感觉
export const Frame: React.FC<{op: number; color?: string}> = ({op, color = C.cyan}) => {
  const L = 46, m = 54;
  const c = (x: number, y: number, sx: number, sy: number) => <path d={`M${x + sx * L} ${y} L${x} ${y} L${x} ${y + sy * L}`} stroke={color} strokeWidth={3} fill="none" />;
  return <g opacity={op * 0.5}>{c(m, 150, 1, 1)}{c(1080 - m, 150, -1, 1)}{c(m, 1920 - 330, 1, -1)}{c(1080 - m, 1920 - 330, -1, -1)}</g>;
};

// ---------- 字幕：底部两行、衬线体、关键词着色；big=金句大字放上方 ----------
const colorize = (text: string, key: string | undefined, color: string, scale = 1) => {
  if (!key || !text.includes(key)) return text;
  const i = text.indexOf(key);
  return <>{text.slice(0, i)}<span style={{color, textShadow: `0 0 24px ${color}88`, display: 'inline-block', transform: `scale(${scale})`}}>{key}</span>{text.slice(i + key.length)}</>;
};

export const Subtitles: React.FC<{t: number; lines: Line[]; y?: number; keyColor?: string}> = ({t, lines, y = 1330, keyColor = C.gold}) => {
  const L = lines.find((l) => !l.big && !l.small && t >= l.s && t < l.e);
  if (!L) return null;
  // 第 0 秒那句不淡入：首帧就要完整信息
  const fi = L.cut ? 0.1 : 0.35, fo = L.cut ? 0.1 : 0.3;
  const op = Math.min(L.s <= 0 ? 1 : ramp(t, L.s, L.s + fi), ramp(t, L.e - fo, L.e, 1, 0));
  const rise = L.s <= 0 || L.cut ? 0 : ramp(t, L.s, L.s + 0.5, 18, 0);
  const pop = L.s <= 0 ? ramp(t, 0, 0.45, 1.3, 1, Easing.out(Easing.back(2))) : 1; // 首句关键词弹出
  return (
    <div style={{position: 'absolute', left: 0, width: 1080, top: y + rise, opacity: op, textAlign: 'center', fontFamily: SERIF, fontWeight: 700,
      fontSize: 56, lineHeight: 1.5, color: C.ink, letterSpacing: 4, textShadow: '0 3px 16px #000, 0 0 40px #000a', whiteSpace: 'pre-line'}}>
      {L.text.split('\n').map((s, i) => <div key={i}>{colorize(s, L.key, keyColor, pop)}</div>)}
    </div>
  );
};
// 金句下方的小字副标题（和大字金句同屏）
export const SmallLine: React.FC<{t: number; line: Line; y: number; keyColor?: string}> = ({t, line, y, keyColor = C.gold}) => {
  if (t < line.s || t > line.e) return null;
  const op = Math.min(ramp(t, line.s, line.s + 0.6), ramp(t, line.e - 0.5, line.e, 1, 0));
  return (
    <div style={{position: 'absolute', left: 0, width: 1080, top: y + ramp(t, line.s, line.s + 0.8, 14, 0), opacity: op, textAlign: 'center', fontFamily: SERIF,
      fontSize: 42, letterSpacing: 6, color: '#d8dfeb', textShadow: '0 3px 16px #000'}}>{colorize(line.text, line.key, keyColor)}</div>
  );
};

// 金句：逐字浮现（每字 0.07 秒），两行大字
export const BigQuote: React.FC<{t: number; line: Line; y?: number; keyColor?: string; size?: number}> = ({t, line, y = 560, keyColor = C.gold, size = 104}) => {
  if (t < line.s - 0.1 || t > line.e + 0.6) return null;
  const out = ramp(t, line.e, line.e + 0.5, 1, 0);
  let n = 0;
  return (
    <div style={{position: 'absolute', left: 0, width: 1080, top: y, textAlign: 'center', fontFamily: SERIF, fontWeight: 700, fontSize: size,
      lineHeight: 1.45, color: C.ink, letterSpacing: 10, opacity: out}}>
      {line.text.split('\n').map((row, ri) => (
        <div key={ri}>
          {[...row].map((ch, ci) => {
            const k = n++; const a = line.s + k * 0.07;
            const inKey = line.key && row.includes(line.key) && ci >= row.indexOf(line.key) && ci < row.indexOf(line.key) + line.key.length;
            return <span key={ci} style={{display: 'inline-block', opacity: ramp(t, a, a + 0.45), transform: `translateY(${ramp(t, a, a + 0.6, 26, 0)}px)`,
              filter: `blur(${ramp(t, a, a + 0.45, 10, 0)}px)`, color: inKey ? keyColor : C.ink, textShadow: inKey ? `0 0 36px ${keyColor}` : '0 4px 24px #000'}}>{ch}</span>;
          })}
        </div>
      ))}
    </div>
  );
};

// ---------- 场景包装：进场放大→1 并去模糊，出场缩小并模糊（镜头推拉式转场） ----------
export const Scene: React.FC<{t: number; s: number; e: number; inScale?: number; outScale?: number; dur?: number; children: (lt: number) => React.ReactNode}> =
  ({t, s, e, inScale = 1.18, outScale = 0.88, dur = 0.6, children}) => {
    if (t < s - 0.01 || t > e + dur) return null;
    const pin = s <= 0 ? 1 : ramp(t, s, s + dur), pout = ramp(t, e, e + dur); // 第 0 秒的场景不淡入
    const scale = interpolate(pin, [0, 1], [inScale, 1]) * interpolate(pout, [0, 1], [1, outScale]);
    const blur = (1 - pin) * 14 + pout * 14;
    return (
      <div style={{position: 'absolute', inset: 0, opacity: Math.min(pin, 1 - pout), transform: `scale(${scale})`, filter: blur > 0.2 ? `blur(${blur}px)` : undefined}}>
        {children(t - s)}
      </div>
    );
  };

export const fmt = (v: number, d = 0) => v.toLocaleString('en-US', {minimumFractionDigits: d, maximumFractionDigits: d});
