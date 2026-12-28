/**
 * comic_pop_kit.tsx — Standalone, Parameterized Pop Manga / Zine Component Kit.
 *
 * V2.0 fixes (2026-12-19):
 *  - Fixed broken `import ... from './theme'` (now 100% standalone & zero external episode deps).
 *  - Parameterized canvas size (`width`/`height` props — works for BOTH 16:9 and 9:16!).
 *  - Parameterized palette (`DEFAULT_COMIC_PALETTE`, override with any StyleSkin).
 *  - Fixed SVG filter ID collision (`React.useId()` instead of hardcoded `comic-grain-filter`).
 *  - Generalized `SlicedValue` (supports any string/number, keeps `SlicedScore83` alias).
 */
import React, {useId} from 'react';

export interface ComicPalette {
  INK: string;
  CREAM: string;
  PAPER: string;
  TANGERINE: string;
  RED_STAMP: string;
  YELLOW: string;
  YELLOW_SOFT: string;
  COBALT: string;
  COBALT_DEEP: string;
  CYAN: string;
  CORAL: string;
  WHITE: string;
}

export const DEFAULT_COMIC_PALETTE: ComicPalette = {
  INK: '#141114',
  CREAM: '#F6EFE2',
  PAPER: '#FFF8EA',
  TANGERINE: '#EE4123',
  RED_STAMP: '#D9261C',
  YELLOW: '#FFD426',
  YELLOW_SOFT: '#FFE875',
  COBALT: '#1454C9',
  COBALT_DEEP: '#0D3891',
  CYAN: '#1CC8EE',
  CORAL: '#FF3864',
  WHITE: '#FFFFFF',
};

const FONT_CJK =
  '"Noto Sans CJK SC", "Microsoft YaHei", "PingFang SC", "SimHei", sans-serif';
const FONT_NUM =
  '"Impact", "Arial Black", "DejaVu Sans", "Noto Sans CJK SC", sans-serif';

const clamp = (v: number, lo = 0, hi = 1): number => Math.max(lo, Math.min(hi, v));
const hash01 = (seed: number): number => {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
};
const popScale = (dt: number, dur = 0.28): number => {
  if (dt <= 0) return 0;
  if (dt >= dur) return 1;
  const u = dt / dur;
  return 1 - Math.exp(-u * 10) * Math.cos(u * Math.PI * 2.7);
};

/** SVG Ben-Day Halftone overlay pattern filling any parent box (collision-safe ID) */
export const HalftoneLayer: React.FC<{
  id?: string;
  dotColor: string;
  spacing?: number;
  radius?: number;
  angle?: number;
  opacity?: number;
  style?: React.CSSProperties;
}> = ({
  id,
  dotColor,
  spacing = 20,
  radius = 4.2,
  angle = 24,
  opacity = 0.35,
  style,
}) => {
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const patId = id ? `${id}-${uid}` : `ht-${uid}`;
  return (
    <svg
      style={{
        position: 'absolute',
        inset: 0,
        width: '100%',
        height: '100%',
        pointerEvents: 'none',
        opacity,
        ...style,
      }}
    >
      <defs>
        <pattern
          id={patId}
          width={spacing}
          height={spacing}
          patternUnits="userSpaceOnUse"
          patternTransform={`rotate(${angle})`}
        >
          <circle cx={spacing / 2} cy={spacing / 2} r={radius} fill={dotColor} />
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill={`url(#${patId})`} />
    </svg>
  );
};

/** Radiating manga speedlines burst centered at (cx, cy) — works in any aspect ratio */
export const SpeedLinesBurst: React.FC<{
  cx: number;
  cy: number;
  width?: number;
  height?: number;
  count?: number;
  color?: string;
  innerR?: number;
  outerR?: number;
  seed?: number;
  wobble?: number;
  opacity?: number;
}> = ({
  cx,
  cy,
  width = 1080,
  height = 1920,
  count = 42,
  color = DEFAULT_COMIC_PALETTE.INK,
  innerR = 260,
  outerR,
  seed = 1,
  wobble = 0,
  opacity = 0.85,
}) => {
  const rOut = outerR ?? Math.hypot(width, height) * 0.9;
  const polys: React.ReactNode[] = [];
  for (let i = 0; i < count; i++) {
    const a = (i / count) * Math.PI * 2 + wobble * 0.03 + (hash01(seed + i * 3.1) - 0.5) * 0.06;
    const spread = 0.012 + hash01(seed + i * 7.3) * 0.034;
    const r0 = innerR + hash01(seed + i * 11.7) * (innerR * 0.6);
    const x1 = cx + Math.cos(a) * r0;
    const y1 = cy + Math.sin(a) * r0;
    const x2 = cx + Math.cos(a - spread) * rOut;
    const y2 = cy + Math.sin(a - spread) * rOut;
    const x3 = cx + Math.cos(a + spread) * rOut;
    const y3 = cy + Math.sin(a + spread) * rOut;
    polys.push(
      <polygon
        key={i}
        points={`${x1.toFixed(1)},${y1.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)} ${x3.toFixed(1)},${y3.toFixed(1)}`}
        fill={color}
      />,
    );
  }
  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      style={{position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none', opacity}}
    >
      {polys}
    </svg>
  );
};

/** Ransom-note torn-paper individual character tiles (circular low-slung decimal dot) */
export const RansomTiles: React.FC<{
  text: string;
  size: number;
  seed?: number;
  palette?: Array<{bg: string; fg: string; border?: string}>;
  inkColor?: string;
  gap?: number;
  tiltRange?: number;
  shadowOffset?: number;
  fontFamily?: string;
  enterProgress?: number;
  jitter?: number;
  style?: React.CSSProperties;
}> = ({
  text,
  size,
  seed = 10,
  inkColor = DEFAULT_COMIC_PALETTE.INK,
  palette = [
    {bg: DEFAULT_COMIC_PALETTE.PAPER, fg: DEFAULT_COMIC_PALETTE.INK},
    {bg: DEFAULT_COMIC_PALETTE.INK, fg: DEFAULT_COMIC_PALETTE.YELLOW},
    {bg: DEFAULT_COMIC_PALETTE.YELLOW, fg: DEFAULT_COMIC_PALETTE.INK},
    {bg: DEFAULT_COMIC_PALETTE.TANGERINE, fg: DEFAULT_COMIC_PALETTE.PAPER},
  ],
  gap = 6,
  tiltRange = 8,
  shadowOffset = 9,
  fontFamily = FONT_CJK,
  enterProgress = 1,
  jitter = 0,
  style,
}) => {
  const chars = Array.from(text);
  return (
    <div style={{display: 'inline-flex', alignItems: 'center', gap, flexWrap: 'nowrap', ...style}}>
      {chars.map((ch, i) => {
        if (ch === ' ') {
          return <span key={i} style={{width: size * 0.28, display: 'inline-block'}} />;
        }
        const pal = palette[(i + seed) % palette.length];
        const rot = (hash01(seed * 13 + i * 5.7) - 0.5) * 2 * tiltRange;
        const skew = (hash01(seed * 29 + i * 3.3) - 0.5) * 10;
        const dy = (hash01(seed * 41 + i * 9.1) - 0.5) * size * 0.14;
        const jx = jitter ? (hash01(seed + i * 17 + Math.floor(jitter * 60)) - 0.5) * jitter : 0;
        const jy = jitter ? (hash01(seed + i * 23 + Math.floor(jitter * 60)) - 0.5) * jitter : 0;
        const sc = clamp(enterProgress * 1.4 - i * 0.08, 0, 1.3);
        const pop = sc <= 0 ? 0 : popScale(sc * 0.28, 0.28);

        if (ch === '.') {
          const ds = Math.max(16, Math.round(size * 0.28));
          return (
            <span
              key={i}
              style={{
                display: 'inline-block',
                alignSelf: 'flex-end',
                marginBottom: size * 0.06,
                width: ds,
                height: ds,
                borderRadius: '50%',
                backgroundColor: pal.bg === DEFAULT_COMIC_PALETTE.PAPER ? inkColor : pal.bg,
                border: `${Math.max(3, Math.round(size * 0.048))}px solid ${inkColor}`,
                boxShadow: `${Math.max(3, Math.round(shadowOffset * 0.65))}px ${Math.max(3, Math.round(shadowOffset * 0.65))}px 0 ${inkColor}`,
                transform: `translate(${jx.toFixed(1)}px, ${jy.toFixed(1)}px) scale(${pop.toFixed(3)})`,
                transformOrigin: 'center center',
              }}
            />
          );
        }

        const padX = /[0-9A-Za-z×!%]/.test(ch) ? size * 0.15 : size * 0.11;
        const padY = size * 0.06;
        const p1 = (hash01(seed + i * 2.1) * 5).toFixed(1);
        const p2 = (95 + hash01(seed + i * 4.3) * 5).toFixed(1);
        const p3 = (hash01(seed + i * 6.5) * 5).toFixed(1);
        const p4 = (95 + hash01(seed + i * 8.7) * 5).toFixed(1);
        return (
          <span
            key={i}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              backgroundColor: pal.bg,
              color: pal.fg,
              fontFamily,
              fontWeight: 900,
              fontSize: size,
              lineHeight: 1.0,
              padding: `${padY}px ${padX}px`,
              border: `${Math.max(3, Math.round(size * 0.058))}px solid ${pal.border ?? inkColor}`,
              boxShadow: `${shadowOffset}px ${shadowOffset}px 0 ${inkColor}`,
              transform: `translate(${jx.toFixed(1)}px, ${(dy + jy).toFixed(1)}px) rotate(${rot.toFixed(1)}deg) skewX(${skew.toFixed(1)}deg) scale(${pop.toFixed(3)})`,
              clipPath: `polygon(${p1}% 0%, 100% ${p3}%, ${p2}% 100%, 0% ${p4}%)`,
              transformOrigin: 'center center',
              whiteSpace: 'nowrap',
            }}
          >
            {ch}
          </span>
        );
      })}
    </div>
  );
};

/** Jagged comic starburst sticker with thick ink outline & offset shadow */
export const ComicBurst: React.FC<{
  text: string;
  subText?: string;
  cx: number;
  cy: number;
  radius?: number;
  fill?: string;
  textColor?: string;
  inkColor?: string;
  points?: number;
  rotDeg?: number;
  fontSize?: number;
  scale?: number;
  seed?: number;
  fontFamily?: string;
  strokeWidth?: number;
}> = ({
  text,
  subText,
  cx,
  cy,
  radius = 120,
  fill = DEFAULT_COMIC_PALETTE.YELLOW,
  textColor = DEFAULT_COMIC_PALETTE.INK,
  inkColor = DEFAULT_COMIC_PALETTE.INK,
  points = 12,
  rotDeg = -8,
  fontSize = 54,
  scale = 1,
  seed = 7,
  fontFamily = FONT_CJK,
  strokeWidth = 7,
}) => {
  if (scale <= 0.01) return null;
  const rx = radius * 1.28;
  const ry = radius * 0.88;
  const pad = 28;
  const bw = Math.ceil((rx + pad) * 2);
  const bh = Math.ceil((ry + pad) * 2);
  const mx = bw / 2;
  const my = bh / 2;

  const verts: string[] = [];
  const total = points * 2;
  for (let i = 0; i < total; i++) {
    const a = (i / total) * Math.PI * 2 - Math.PI / 2;
    const jit = 0.86 + hash01(seed * 19 + i * 3.7) * 0.28;
    const mult = (i % 2 === 0 ? 1.0 : 0.62) * jit;
    verts.push(`${(mx + Math.cos(a) * rx * mult).toFixed(1)},${(my + Math.sin(a) * ry * mult).toFixed(1)}`);
  }
  const pts = verts.join(' ');
  return (
    <div
      style={{
        position: 'absolute',
        left: cx - mx,
        top: cy - my,
        width: bw,
        height: bh,
        transform: `rotate(${rotDeg}deg) scale(${scale})`,
        transformOrigin: 'center center',
        pointerEvents: 'none',
      }}
    >
      <svg width={bw} height={bh} style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
        <polygon points={pts} fill={inkColor} transform="translate(8, 9)" />
        <polygon points={pts} fill={fill} stroke={inkColor} strokeWidth={strokeWidth} strokeLinejoin="miter" />
      </svg>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          color: textColor,
          fontFamily,
          fontWeight: 900,
          fontSize,
          lineHeight: 0.96,
          letterSpacing: -1,
          textAlign: 'center',
          whiteSpace: 'nowrap',
          textShadow: fill !== inkColor && textColor === '#FFFFFF' ? `3px 3px 0 ${inkColor}` : 'none',
        }}
      >
        <span>{text}</span>
        {subText && <span style={{fontSize: fontSize * 0.48, marginTop: 2}}>{subText}</span>}
      </div>
    </div>
  );
};

/** Manga jagged speech/thought Telop tag hugging action */
export const TelopTag: React.FC<{
  text: string;
  x: number;
  y: number;
  bg?: string;
  fg?: string;
  inkColor?: string;
  rotDeg?: number;
  fontSize?: number;
  scale?: number;
  tailSide?: 'left' | 'right' | 'down' | 'none';
}> = ({
  text,
  x,
  y,
  bg = DEFAULT_COMIC_PALETTE.PAPER,
  fg = DEFAULT_COMIC_PALETTE.INK,
  inkColor = DEFAULT_COMIC_PALETTE.INK,
  rotDeg = -4,
  fontSize = 44,
  scale = 1,
  tailSide = 'down',
}) => {
  if (scale <= 0.01) return null;
  return (
    <div
      style={{
        position: 'absolute',
        left: x,
        top: y,
        transform: `translate(-50%, -50%) rotate(${rotDeg}deg) skewX(-8deg) scale(${scale})`,
        transformOrigin: 'center center',
        backgroundColor: bg,
        color: fg,
        fontFamily: FONT_CJK,
        fontWeight: 900,
        fontSize,
        lineHeight: 1.05,
        padding: '12px 24px',
        border: `6px solid ${inkColor}`,
        boxShadow: `8px 8px 0 ${inkColor}`,
        whiteSpace: 'nowrap',
        pointerEvents: 'none',
      }}
    >
      {text}
      {tailSide !== 'none' && (
        <div
          style={{
            position: 'absolute',
            width: 24,
            height: 24,
            backgroundColor: bg,
            borderRight: `6px solid ${inkColor}`,
            borderBottom: `6px solid ${inkColor}`,
            left: tailSide === 'left' ? 18 : tailSide === 'right' ? undefined : '44%',
            right: tailSide === 'right' ? 18 : undefined,
            bottom: -15,
            transform: 'rotate(45deg)',
          }}
        />
      )}
    </div>
  );
};

/** Glossy anime sweat drop */
export const MangaSweatDrop: React.FC<{
  x: number;
  y: number;
  size?: number;
  rotDeg?: number;
  scale?: number;
  fill?: string;
  inkColor?: string;
}> = ({
  x,
  y,
  size = 58,
  rotDeg = 18,
  scale = 1,
  fill = DEFAULT_COMIC_PALETTE.CYAN,
  inkColor = DEFAULT_COMIC_PALETTE.INK,
}) => {
  if (scale <= 0.01) return null;
  return (
    <svg
      width={size}
      height={size * 1.45}
      viewBox="0 0 60 88"
      style={{
        position: 'absolute',
        left: x - size / 2,
        top: y - (size * 1.45) / 2,
        transform: `rotate(${rotDeg}deg) scale(${scale})`,
        transformOrigin: 'center center',
        overflow: 'visible',
        pointerEvents: 'none',
      }}
    >
      <path d="M30 4 C30 4 6 38 6 58 C6 73 17 84 30 84 C43 84 54 73 54 58 C54 38 30 4 30 4 Z" fill={inkColor} transform="translate(4, 5)" />
      <path d="M30 4 C30 4 6 38 6 58 C6 73 17 84 30 84 C43 84 54 73 54 58 C54 38 30 4 30 4 Z" fill={fill} stroke={inkColor} strokeWidth={6} strokeLinejoin="round" />
      <ellipse cx="22" cy="54" rx="5.5" ry="11" fill="#FFFFFF" transform="rotate(-14 22 54)" />
    </svg>
  );
};

/** Flying comic triangle shards + ink splatter confetti — works in any aspect ratio */
export const ComicShardsField: React.FC<{
  cx: number;
  cy: number;
  width?: number;
  height?: number;
  progress: number;
  count?: number;
  seed?: number;
  colors?: string[];
  inkColor?: string;
  spread?: number;
}> = ({
  cx,
  cy,
  width = 1080,
  height = 1920,
  progress,
  count = 24,
  seed = 101,
  colors = [
    DEFAULT_COMIC_PALETTE.TANGERINE,
    DEFAULT_COMIC_PALETTE.COBALT,
    DEFAULT_COMIC_PALETTE.YELLOW,
    DEFAULT_COMIC_PALETTE.PAPER,
    DEFAULT_COMIC_PALETTE.CORAL,
  ],
  inkColor = DEFAULT_COMIC_PALETTE.INK,
  spread = 560,
}) => {
  const items: React.ReactNode[] = [];
  const p = clamp(progress, 0, 1.4);
  for (let i = 0; i < count; i++) {
    const a = hash01(seed + i * 3.7) * Math.PI * 2;
    const dist = (0.28 + hash01(seed + i * 9.3) * 0.88) * spread * Math.pow(p, 0.72);
    const px = cx + Math.cos(a) * dist;
    const py = cy + Math.sin(a) * dist + p * p * 120 * (hash01(seed + i * 1.9) - 0.35);
    const sz = 20 + hash01(seed + i * 11.1) * 42;
    const rot = (hash01(seed + i * 5.3) * 360 + p * 240 * (i % 2 ? 1 : -1)) % 360;
    const col = colors[i % colors.length];
    const kind = i % 3;
    items.push(
      <g key={i} transform={`translate(${px.toFixed(1)}, ${py.toFixed(1)}) rotate(${rot.toFixed(1)})`}>
        {kind === 0 && (
          <polygon points={`0,${-sz * 0.65} ${sz * 0.6},${sz * 0.5} ${-sz * 0.55},${sz * 0.35}`} fill={col} stroke={inkColor} strokeWidth={5} />
        )}
        {kind === 1 && (
          <rect x={-sz * 0.55} y={-sz * 0.28} width={sz * 1.1} height={sz * 0.56} fill={col} stroke={inkColor} strokeWidth={5} />
        )}
        {kind === 2 && (
          <polygon
            points={`0,${-sz * 0.6} ${sz * 0.2},${-sz * 0.2} ${sz * 0.6},0 ${sz * 0.2},${sz * 0.2} 0,${sz * 0.6} ${-sz * 0.2},${sz * 0.2} ${-sz * 0.6},0 ${-sz * 0.2},${-sz * 0.2}`}
            fill={col}
            stroke={inkColor}
            strokeWidth={4}
          />
        )}
      </g>,
    );
  }
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none'}}>
      {items}
    </svg>
  );
};

/** Physical masking tape strip */
export const TapeStrip: React.FC<{
  x: number;
  y: number;
  w?: number;
  h?: number;
  rotDeg?: number;
  color?: string;
}> = ({x, y, w = 138, h = 42, rotDeg = -28, color = 'rgba(255, 224, 118, 0.84)'}) => (
  <div
    style={{
      position: 'absolute',
      left: x - w / 2,
      top: y - h / 2,
      width: w,
      height: h,
      backgroundColor: color,
      borderTop: '2px solid rgba(20,17,20,0.18)',
      borderBottom: '2px solid rgba(20,17,20,0.18)',
      transform: `rotate(${rotDeg}deg)`,
      clipPath: 'polygon(0% 8%, 3% 0%, 97% 3%, 100% 10%, 98% 92%, 95% 100%, 2% 97%, 0% 88%)',
      boxShadow: '2px 3px 0 rgba(20,17,20,0.16)',
      pointerEvents: 'none',
    }}
  />
);

/** Subtle print paper grain overlay across any frame size (collision-safe filter ID) */
export const PrintGrainOverlay: React.FC<{
  width?: number;
  height?: number;
  opacity?: number;
  seed?: number;
}> = ({width = 1080, height = 1920, opacity = 0.08, seed = 1}) => {
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const fid = `comic-grain-${uid}`;
  return (
    <svg
      width={width}
      height={height}
      style={{position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none', opacity, mixBlendMode: 'multiply'}}
    >
      <filter id={fid}>
        <feTurbulence type="fractalNoise" baseFrequency="0.72" numOctaves="2" seed={seed} stitchTiles="stitch" />
        <feColorMatrix type="saturate" values="0" />
      </filter>
      <rect width="100%" height="100%" filter={`url(#${fid})`} />
    </svg>
  );
};

/** Generalized giant Ransom-note value physically sliced diagonally in two! */
export const SlicedValue: React.FC<{
  text: string;
  cx: number;
  cy: number;
  splitProgress: number;
  size?: number;
  inkColor?: string;
  palette?: Array<{bg: string; fg: string; border?: string}>;
  seed?: number;
}> = ({
  text,
  cx,
  cy,
  splitProgress,
  size = 240,
  inkColor = DEFAULT_COMIC_PALETTE.INK,
  palette = [
    {bg: DEFAULT_COMIC_PALETTE.PAPER, fg: DEFAULT_COMIC_PALETTE.INK},
    {bg: DEFAULT_COMIC_PALETTE.YELLOW, fg: DEFAULT_COMIC_PALETTE.INK},
    {bg: DEFAULT_COMIC_PALETTE.TANGERINE, fg: DEFAULT_COMIC_PALETTE.PAPER},
  ],
  seed = 83,
}) => {
  const sp = clamp(splitProgress, 0, 1.3);
  const dx = sp * size * 0.4;
  const dy = sp * size * 0.24;
  const rot = sp * 13;
  const bw = Math.max(420, text.length * size * 0.92 + 120);
  const bh = size * 1.6;
  const inner = (
    <div style={{width: bw, height: bh, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
      <RansomTiles
        text={text}
        size={size}
        seed={seed}
        inkColor={inkColor}
        fontFamily={FONT_NUM}
        gap={14}
        tiltRange={9}
        shadowOffset={Math.max(8, Math.round(size * 0.05))}
        palette={palette}
      />
    </div>
  );
  return (
    <div style={{position: 'absolute', left: cx - bw / 2, top: cy - bh / 2, width: bw, height: bh, pointerEvents: 'none'}}>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          clipPath: 'polygon(0% 0%, 100% 0%, 100% 34%, 64% 48%, 38% 58%, 0% 72%)',
          transform: `translate(${-dx}px, ${-dy}px) rotate(${-rot}deg)`,
          transformOrigin: 'center center',
        }}
      >
        {inner}
      </div>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          clipPath: 'polygon(0% 72%, 38% 58%, 64% 48%, 100% 34%, 100% 100%, 0% 100%)',
          transform: `translate(${dx}px, ${dy}px) rotate(${rot}deg)`,
          transformOrigin: 'center center',
        }}
      >
        {inner}
      </div>
    </div>
  );
};

/** Backwards-compatible alias for legacy imports */
export const SlicedScore83: React.FC<{
  cx: number;
  cy: number;
  splitProgress: number;
  size?: number;
}> = ({cx, cy, splitProgress, size = 290}) => (
  <SlicedValue text="8.3" cx={cx} cy={cy} splitProgress={splitProgress} size={size} />
);
