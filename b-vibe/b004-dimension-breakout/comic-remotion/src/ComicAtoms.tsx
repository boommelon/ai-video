import React from 'react';
import { C, FONT_CJK, FONT_NUM, clamp, hash01, popScale } from './theme';

/** SVG Ben-Day Halftone overlay pattern filling any parent box */
export const HalftoneLayer: React.FC<{
  id: string;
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
}) => (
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
        id={id}
        width={spacing}
        height={spacing}
        patternUnits="userSpaceOnUse"
        patternTransform={`rotate(${angle})`}
      >
        <circle cx={spacing / 2} cy={spacing / 2} r={radius} fill={dotColor} />
      </pattern>
    </defs>
    <rect width="100%" height="100%" fill={`url(#${id})`} />
  </svg>
);

/** Radiating manga speedlines burst centered at (cx, cy) */
export const SpeedLinesBurst: React.FC<{
  cx: number;
  cy: number;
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
  count = 42,
  color = C.INK,
  innerR = 260,
  outerR = 1450,
  seed = 1,
  wobble = 0,
  opacity = 0.85,
}) => {
  const polys: React.ReactNode[] = [];
  for (let i = 0; i < count; i++) {
    const a = (i / count) * Math.PI * 2 + wobble * 0.03 + (hash01(seed + i * 3.1) - 0.5) * 0.06;
    const spread = 0.012 + hash01(seed + i * 7.3) * 0.034;
    const r0 = innerR + hash01(seed + i * 11.7) * 190;
    const x1 = cx + Math.cos(a) * r0;
    const y1 = cy + Math.sin(a) * r0;
    const x2 = cx + Math.cos(a - spread) * outerR;
    const y2 = cy + Math.sin(a - spread) * outerR;
    const x3 = cx + Math.cos(a + spread) * outerR;
    const y3 = cy + Math.sin(a + spread) * outerR;
    polys.push(
      <polygon
        key={i}
        points={`${x1.toFixed(1)},${y1.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)} ${x3.toFixed(1)},${y3.toFixed(1)}`}
        fill={color}
      />
    );
  }
  return (
    <svg
      width={1080}
      height={1920}
      viewBox="0 0 1080 1920"
      style={{ position: 'absolute', inset: 0, pointerEvents: 'none', opacity }}
    >
      {polys}
    </svg>
  );
};

/** Ransom-note torn-paper individual character tiles (Persona 5 / Zine vibe) */
export const RansomTiles: React.FC<{
  text: string;
  size: number;
  seed?: number;
  palette?: Array<{ bg: string; fg: string; border?: string }>;
  gap?: number;
  tiltRange?: number;
  shadowOffset?: number;
  fontFamily?: string;
  enterProgress?: number; // 0..1+ pop
  jitter?: number; // subtle energy vibration px
  style?: React.CSSProperties;
}> = ({
  text,
  size,
  seed = 10,
  palette = [
    { bg: C.PAPER, fg: C.INK },
    { bg: C.INK, fg: C.YELLOW },
    { bg: C.YELLOW, fg: C.INK },
    { bg: C.TANGERINE, fg: C.PAPER },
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
    <div
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap,
        flexWrap: 'nowrap',
        ...style,
      }}
    >
      {chars.map((ch, i) => {
        if (ch === ' ') {
          return <span key={i} style={{ width: size * 0.28, display: 'inline-block' }} />;
        }
        const pal = palette[(i + seed) % palette.length];
        const rot = (hash01(seed * 13 + i * 5.7) - 0.5) * 2 * tiltRange;
        const skew = (hash01(seed * 29 + i * 3.3) - 0.5) * 10;
        const dy = (hash01(seed * 41 + i * 9.1) - 0.5) * size * 0.14;
        const jx = jitter ? (hash01(seed + i * 17 + Math.floor(jitter * 60)) - 0.5) * jitter : 0;
        const jy = jitter ? (hash01(seed + i * 23 + Math.floor(jitter * 60)) - 0.5) * jitter : 0;
        const sc = clamp(enterProgress * 1.4 - i * 0.08, 0, 1.3);
        const pop = sc <= 0 ? 0 : popScale(sc * 0.28, 0.28);

        // Make decimal dot a punchy low-slung comic ink disc (never a tall skinny block!)
        if (ch === '.') {
          const ds = Math.max(20, Math.round(size * 0.28));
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
                backgroundColor: pal.bg === C.PAPER ? C.INK : pal.bg,
                border: `${Math.max(4, Math.round(size * 0.048))}px solid ${C.INK}`,
                boxShadow: `${Math.max(4, Math.round(shadowOffset * 0.65))}px ${Math.max(4, Math.round(shadowOffset * 0.65))}px 0 ${C.INK}`,
                transform: `translate(${jx.toFixed(1)}px, ${jy.toFixed(1)}px) scale(${pop.toFixed(3)})`,
                transformOrigin: 'center center',
              }}
            />
          );
        }

        const padX = ch.match(/[0-9A-Za-z×!]/) ? size * 0.15 : size * 0.11;
        const padY = size * 0.06;
        // Slightly irregular cut-paper polygon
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
              border: `${Math.max(4, Math.round(size * 0.058))}px solid ${pal.border ?? C.INK}`,
              boxShadow: `${shadowOffset}px ${shadowOffset}px 0 ${C.INK}`,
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

/** Jagged comic starburst sticker with thick ink outline & offset shadow (Telop / BOOM / !?) */
export const ComicBurst: React.FC<{
  text: string;
  subText?: string;
  cx: number;
  cy: number;
  radius?: number;
  fill?: string;
  textColor?: string;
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
  fill = C.YELLOW,
  textColor = C.INK,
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
    const isOuter = i % 2 === 0;
    const jit = 0.86 + hash01(seed * 19 + i * 3.7) * 0.28;
    const mult = isOuter ? 1.0 * jit : 0.62 * jit;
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
      <svg width={bw} height={bh} style={{ position: 'absolute', inset: 0, overflow: 'visible' }}>
        {/* Hard comic offset shadow */}
        <polygon points={pts} fill={C.INK} transform="translate(8, 9)" />
        <polygon points={pts} fill={fill} stroke={C.INK} strokeWidth={strokeWidth} strokeLinejoin="miter" />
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
          textShadow: fill === C.INK ? 'none' : textColor === C.WHITE ? `3px 3px 0 ${C.INK}` : 'none',
        }}
      >
        <span>{text}</span>
        {subText && <span style={{ fontSize: fontSize * 0.48, marginTop: 2 }}>{subText}</span>}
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
  rotDeg?: number;
  fontSize?: number;
  scale?: number;
  tailSide?: 'left' | 'right' | 'down' | 'none';
}> = ({
  text,
  x,
  y,
  bg = C.PAPER,
  fg = C.INK,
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
        border: `6px solid ${C.INK}`,
        boxShadow: `8px 8px 0 ${C.INK}`,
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
            borderRight: `6px solid ${C.INK}`,
            borderBottom: `6px solid ${C.INK}`,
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
}> = ({ x, y, size = 58, rotDeg = 18, scale = 1 }) => {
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
      {/* Offset hard ink shadow */}
      <path
        d="M30 4 C30 4 6 38 6 58 C6 73 17 84 30 84 C43 84 54 73 54 58 C54 38 30 4 30 4 Z"
        fill={C.INK}
        transform="translate(4, 5)"
      />
      <path
        d="M30 4 C30 4 6 38 6 58 C6 73 17 84 30 84 C43 84 54 73 54 58 C54 38 30 4 30 4 Z"
        fill={C.CYAN}
        stroke={C.INK}
        strokeWidth={6}
        strokeLinejoin="round"
      />
      <ellipse cx="22" cy="54" rx="5.5" ry="11" fill={C.WHITE} transform="rotate(-14 22 54)" />
    </svg>
  );
};

/** Chunky cel-shaded comic brick */
export const ComicBrick: React.FC<{
  x: number;
  y: number;
  w: number;
  h: number;
  color: string;
  cracks?: number; // 0..2
  rotDeg?: number;
  shadowOffset?: number;
}> = ({ x, y, w, h, color, cracks = 0, rotDeg = 0, shadowOffset = 7 }) => (
  <svg
    width={w + shadowOffset + 12}
    height={h + shadowOffset + 12}
    style={{
      position: 'absolute',
      left: x - 6,
      top: y - 6,
      transform: rotDeg ? `rotate(${rotDeg}deg)` : undefined,
      transformOrigin: 'center center',
      overflow: 'visible',
    }}
  >
    {/* Hard shadow */}
    <rect x={6 + shadowOffset} y={6 + shadowOffset} width={w} height={h} fill={C.INK} rx={4} />
    {/* Body */}
    <rect x={6} y={6} width={w} height={h} fill={color} stroke={C.INK} strokeWidth={5.5} rx={4} />
    {/* Cel top highlight */}
    <rect x={12} y={11} width={Math.max(4, w - 12)} height={Math.max(4, h * 0.25)} fill={C.WHITE} opacity={0.42} rx={2} />
    {/* Bottom shadow band */}
    <rect x={9} y={6 + h * 0.68} width={Math.max(4, w - 6)} height={Math.max(4, h * 0.28)} fill={C.INK} opacity={0.18} />
    {/* Cracks */}
    {cracks >= 1 && (
      <path
        d={`M ${6 + w * 0.34} 6 L ${6 + w * 0.42} ${6 + h * 0.48} L ${6 + w * 0.29} ${6 + h * 0.85}`}
        fill="none"
        stroke={C.INK}
        strokeWidth={4.5}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    )}
    {cracks >= 2 && (
      <path
        d={`M ${6 + w * 0.68} 6 L ${6 + w * 0.59} ${6 + h * 0.52} L ${6 + w * 0.74} ${6 + h}`}
        fill="none"
        stroke={C.INK}
        strokeWidth={4}
        strokeLinecap="round"
      />
    )}
  </svg>
);

/** Cel-shaded comic ball with optional squash & stretch along motion */
export const ComicBall: React.FC<{
  cx: number;
  cy: number;
  r: number;
  fill?: string;
  stretchX?: number;
  stretchY?: number;
  rotDeg?: number;
}> = ({ cx, cy, r, fill = C.PAPER, stretchX = 1, stretchY = 1, rotDeg = 0 }) => {
  const s = r * 2 + 24;
  return (
    <svg
      width={s}
      height={s}
      viewBox={`${-s / 2} ${-s / 2} ${s} ${s}`}
      style={{
        position: 'absolute',
        left: cx - s / 2,
        top: cy - s / 2,
        transform: `rotate(${rotDeg}deg) scale(${stretchX}, ${stretchY})`,
        transformOrigin: 'center center',
        overflow: 'visible',
        pointerEvents: 'none',
      }}
    >
      <circle cx={6} cy={7} r={r} fill={C.INK} />
      <circle cx={0} cy={0} r={r} fill={fill} stroke={C.INK} strokeWidth={6} />
      {/* Crescent cel shadow */}
      <path
        d={`M ${-r * 0.7} ${r * 0.55} A ${r} ${r} 0 0 0 ${r * 0.9} ${-r * 0.2} A ${r * 0.95} ${r * 0.95} 0 0 1 ${-r * 0.7} ${r * 0.55} Z`}
        fill={C.INK}
        opacity={0.28}
      />
      {/* Glossy comic highlight */}
      <ellipse cx={-r * 0.32} cy={-r * 0.34} rx={r * 0.26} ry={r * 0.16} fill={C.WHITE} transform={`rotate(-32 ${-r * 0.32} ${-r * 0.34})`} />
    </svg>
  );
};

/** THE HERO: Expressive Character Paddle with 3 distinct comic moods! */
export const CharacterPaddle: React.FC<{
  cx: number;
  cy: number;
  width?: number;
  height?: number;
  mood: 'panicked' | 'shocked' | 'cool';
  bodyColor?: string;
  rotDeg?: number;
  squashX?: number;
  squashY?: number;
  shadesDrop?: number; // 0 = above face, 1 = seated smoothly on eyes
  t?: number;
}> = ({
  cx,
  cy,
  width = 280,
  height = 88,
  mood,
  bodyColor,
  rotDeg = 0,
  squashX = 1,
  squashY = 1,
  shadesDrop = 1,
  t = 0,
}) => {
  const fill =
    bodyColor ?? (mood === 'panicked' ? C.TANGERINE : mood === 'shocked' ? C.YELLOW : C.PAPER);
  const pad = 40;
  const vw = width + pad * 2;
  const vh = height + pad * 2 + 40;
  const bx = pad;
  const by = pad + 20;
  const faceX = vw / 2;
  const faceY = by + height * 0.52;
  const jitterY = mood === 'panicked' ? Math.sin(t * 48) * 3 : 0;
  const shadesY = (1 - clamp(shadesDrop, 0, 1)) * -105;

  return (
    <svg
      width={vw}
      height={vh}
      viewBox={`0 0 ${vw} ${vh}`}
      style={{
        position: 'absolute',
        left: cx - vw / 2,
        top: cy - vh / 2 - 10,
        transform: `rotate(${rotDeg}deg) scale(${squashX}, ${squashY})`,
        transformOrigin: 'center center',
        overflow: 'visible',
        pointerEvents: 'none',
      }}
    >
      {/* Cool chill aura sparkles */}
      {mood === 'cool' && (
        <g>
          <path
            d={`M ${bx - 16} ${by + 10} l 8 -18 l 8 18 l 18 8 l -18 8 l -8 18 l -8 -18 l -18 -8 z`}
            fill={C.YELLOW}
            stroke={C.INK}
            strokeWidth={4}
            transform={`translate(0, ${Math.sin(t * 6) * 6})`}
          />
          <path
            d={`M ${bx + width + 18} ${by - 6} l 6 -12 l 6 12 l 12 6 l -12 6 l -6 12 l -6 -12 l -12 -6 z`}
            fill={C.CYAN}
            stroke={C.INK}
            strokeWidth={3.5}
            transform={`translate(0, ${Math.cos(t * 7) * 5})`}
          />
        </g>
      )}

      {/* Hard comic shadow */}
      <rect x={bx + 9} y={by + 10} width={width} height={height} rx={22} fill={C.INK} />

      {/* Main chunky paddle body */}
      <rect
        x={bx}
        y={by}
        width={width}
        height={height}
        rx={22}
        fill={fill}
        stroke={C.INK}
        strokeWidth={7.5}
      />
      {/* Top cel highlight strip */}
      <rect
        x={bx + 14}
        y={by + 8}
        width={width - 28}
        height={height * 0.22}
        rx={10}
        fill={C.WHITE}
        opacity={mood === 'cool' ? 0.65 : 0.35}
      />
      {/* Side bumper stripes */}
      <rect x={bx + 10} y={by + 10} width={22} height={height - 20} rx={8} fill={C.INK} opacity={0.18} />
      <rect x={bx + width - 32} y={by + 10} width={22} height={height - 20} rx={8} fill={C.INK} opacity={0.18} />

      {/* Face Expressions */}
      {mood === 'panicked' && (
        <g transform={`translate(0, ${jitterY})`}>
          {/* Angry/desperate squinting V-brows */}
          <path
            d={`M ${faceX - 66} ${faceY - 22} L ${faceX - 24} ${faceY - 8} L ${faceX - 60} ${faceY + 4}`}
            fill="none"
            stroke={C.INK}
            strokeWidth={7}
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d={`M ${faceX + 66} ${faceY - 22} L ${faceX + 24} ${faceY - 8} L ${faceX + 60} ${faceY + 4}`}
            fill="none"
            stroke={C.INK}
            strokeWidth={7}
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          {/* Gritting shouting mouth */}
          <rect
            x={faceX - 30}
            y={faceY + 10}
            width={60}
            height={22}
            rx={6}
            fill={C.WHITE}
            stroke={C.INK}
            strokeWidth={5.5}
          />
          <line x1={faceX - 10} y1={faceY + 10} x2={faceX - 10} y2={faceY + 32} stroke={C.INK} strokeWidth={4} />
          <line x1={faceX + 10} y1={faceY + 10} x2={faceX + 10} y2={faceY + 32} stroke={C.INK} strokeWidth={4} />
          {/* Anime panic vein mark on top-right corner */}
          <g transform={`translate(${bx + width - 34}, ${by - 6})`}>
            <path d="M-12,-4 Q-4,-4 -4,-12 M4,-12 Q4,-4 12,-4 M12,4 Q4,4 4,12 M-4,12 Q-4,4 -12,4" fill="none" stroke={C.RED_STAMP} strokeWidth={5.5} strokeLinecap="round" />
          </g>
        </g>
      )}

      {mood === 'shocked' && (
        <g>
          {/* Wide anime shock eyes */}
          <circle cx={faceX - 42} cy={faceY - 6} r={19} fill={C.WHITE} stroke={C.INK} strokeWidth={6} />
          <circle cx={faceX + 42} cy={faceY - 6} r={19} fill={C.WHITE} stroke={C.INK} strokeWidth={6} />
          <circle cx={faceX - 42} cy={faceY - 11} r={5.5} fill={C.INK} />
          <circle cx={faceX + 42} cy={faceY - 11} r={5.5} fill={C.INK} />
          {/* Tiny O mouth */}
          <ellipse cx={faceX} cy={faceY + 20} rx={14} ry={16} fill={C.INK} />
          {/* Shock exclamation spikes above paddle */}
          <line x1={faceX - 40} y1={by - 10} x2={faceX - 65} y2={by - 38} stroke={C.INK} strokeWidth={6} strokeLinecap="round" />
          <line x1={faceX} y1={by - 14} x2={faceX} y2={by - 46} stroke={C.INK} strokeWidth={6} strokeLinecap="round" />
          <line x1={faceX + 40} y1={by - 10} x2={faceX + 65} y2={by - 38} stroke={C.INK} strokeWidth={6} strokeLinecap="round" />
        </g>
      )}

      {mood === 'cool' && (
        <g>
          {/* Smug asymmetric smirk */}
          <path
            d={`M ${faceX - 24} ${faceY + 22} Q ${faceX + 6} ${faceY + 30} ${faceX + 34} ${faceY + 12}`}
            fill="none"
            stroke={C.INK}
            strokeWidth={6.5}
            strokeLinecap="round"
          />
          {/* Iconic Kamina / Retro triangle shades dropping in! */}
          <g transform={`translate(0, ${shadesY.toFixed(1)})`}>
            <rect x={faceX - 90} y={faceY - 26} width={180} height={8} fill={C.INK} />
            <polygon
              points={`${faceX - 88},${faceY - 24} ${faceX - 8},${faceY - 24} ${faceX - 20},${faceY + 10} ${faceX - 72},${faceY + 10}`}
              fill={C.INK}
              stroke={C.INK}
              strokeWidth={4}
            />
            <polygon
              points={`${faceX + 8},${faceY - 24} ${faceX + 88},${faceY - 24} ${faceX + 72},${faceY + 10} ${faceX + 20},${faceY + 10}`}
              fill={C.INK}
              stroke={C.INK}
              strokeWidth={4}
            />
            {/* Crisp white comic sheen slashes on sunglasses */}
            <polygon
              points={`${faceX - 72},${faceY - 20} ${faceX - 54},${faceY - 20} ${faceX - 66},${faceY + 6} ${faceX - 76},${faceY + 6}`}
              fill={C.WHITE}
            />
            <polygon
              points={`${faceX + 24},${faceY - 20} ${faceX + 42},${faceY - 20} ${faceX + 30},${faceY + 6} ${faceX + 20},${faceY + 6}`}
              fill={C.WHITE}
            />
            {/* Tiny glint diamond on right lens */}
            <polygon
              points={`${faceX + 78},${faceY - 28} ${faceX + 83},${faceY - 17} ${faceX + 94},${faceY - 12} ${faceX + 83},${faceY - 7} ${faceX + 78},${faceY + 4} ${faceX + 73},${faceY - 7} ${faceX + 62},${faceY - 12} ${faceX + 73},${faceY - 17}`}
              fill={C.YELLOW}
              stroke={C.INK}
              strokeWidth={2.5}
            />
          </g>
        </g>
      )}
    </svg>
  );
};

/** Flying comic triangle shards + ink splatter confetti */
export const ComicShardsField: React.FC<{
  cx: number;
  cy: number;
  progress: number; // 0..1 explosion progression
  count?: number;
  seed?: number;
  colors?: string[];
  spread?: number;
}> = ({
  cx,
  cy,
  progress,
  count = 24,
  seed = 101,
  colors = [C.TANGERINE, C.COBALT, C.YELLOW, C.PAPER, C.CORAL],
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
          <polygon
            points={`0,${-sz * 0.65} ${sz * 0.6},${sz * 0.5} ${-sz * 0.55},${sz * 0.35}`}
            fill={col}
            stroke={C.INK}
            strokeWidth={5}
            strokeLinejoin="miter"
          />
        )}
        {kind === 1 && (
          <rect
            x={-sz * 0.55}
            y={-sz * 0.28}
            width={sz * 1.1}
            height={sz * 0.56}
            fill={col}
            stroke={C.INK}
            strokeWidth={5}
          />
        )}
        {kind === 2 && (
          <polygon
            points={`0,${-sz * 0.6} ${sz * 0.2},${-sz * 0.2} ${sz * 0.6},0 ${sz * 0.2},${sz * 0.2} 0,${sz * 0.6} ${-sz * 0.2},${sz * 0.2} ${-sz * 0.6},0 ${-sz * 0.2},${-sz * 0.2}`}
            fill={col}
            stroke={C.INK}
            strokeWidth={4}
          />
        )}
      </g>
    );
  }
  return (
    <svg
      width={1080}
      height={1920}
      viewBox="0 0 1080 1920"
      style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}
    >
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
}> = ({ x, y, w = 138, h = 42, rotDeg = -28, color = 'rgba(255, 224, 118, 0.84)' }) => (
  <div
    style={{
      position: 'absolute',
      left: x - w / 2,
      top: y - h / 2,
      width: w,
      height: h,
      backgroundColor: color,
      borderTop: `2px solid rgba(20,17,20,0.18)`,
      borderBottom: `2px solid rgba(20,17,20,0.18)`,
      transform: `rotate(${rotDeg}deg)`,
      clipPath: 'polygon(0% 8%, 3% 0%, 97% 3%, 100% 10%, 98% 92%, 95% 100%, 2% 97%, 0% 88%)',
      boxShadow: '2px 3px 0 rgba(20,17,20,0.16)',
      pointerEvents: 'none',
    }}
  />
);

/** Subtle print paper grain overlay across full 1080x1920 frame */
export const PrintGrainOverlay: React.FC<{ opacity?: number }> = ({ opacity = 0.08 }) => (
  <svg
    width={1080}
    height={1920}
    style={{
      position: 'absolute',
      inset: 0,
      pointerEvents: 'none',
      opacity,
      mixBlendMode: 'multiply',
    }}
  >
    <filter id="comic-grain-filter">
      <feTurbulence type="fractalNoise" baseFrequency="0.72" numOctaves="2" stitchTiles="stitch" />
      <feColorMatrix type="saturate" values="0" />
    </filter>
    <rect width="100%" height="100%" filter="url(#comic-grain-filter)" />
  </svg>
);

/** Giant Ransom-note 8.3 physically sliced diagonally in two! */
export const SlicedScore83: React.FC<{
  cx: number;
  cy: number;
  splitProgress: number; // 0 = intact, 1 = cleaved wide apart!
  size?: number;
}> = ({ cx, cy, splitProgress, size = 290 }) => {
  const sp = clamp(splitProgress, 0, 1.3);
  const dx = sp * 115;
  const dy = sp * 68;
  const rot = sp * 13;
  const bw = 720;
  const bh = 420;
  const inner = (
    <div
      style={{
        width: bw,
        height: bh,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <RansomTiles
        text="8.3"
        size={size}
        seed={83}
        fontFamily={FONT_NUM}
        gap={14}
        tiltRange={9}
        shadowOffset={14}
        palette={[
          { bg: C.PAPER, fg: C.INK },
          { bg: C.YELLOW, fg: C.INK },
          { bg: C.TANGERINE, fg: C.PAPER },
        ]}
      />
    </div>
  );
  return (
    <div
      style={{
        position: 'absolute',
        left: cx - bw / 2,
        top: cy - bh / 2,
        width: bw,
        height: bh,
        pointerEvents: 'none',
      }}
    >
      {/* Top-left cleaved half */}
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
      {/* Bottom-right cleaved half */}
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
