/**
 * StyleSkins.tsx — Unified 8-World Tactile Style Skin System for Remotion.
 *
 * Synced 1:1 with `_lib/visual_atoms/skins.json` and `_lib/visual_atoms/skins_py.py`.
 * Zero generic dark SaaS Bento boxes, zero empty neon particle screensavers.
 * Works identically in 16:9 (A-line) and 9:16 (B-line / Reels / Douyin).
 */
import React, {createContext, useContext, useId} from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import skinsRaw from '../visual_atoms/skins.json';
import {detHash} from './CinemaTransitions';
import {clampVal, easeOutBack, easeOutExpoFast} from './AnimationCraft';
import {quantizeFrame} from './MotionPhysics';

export type StyleSkinId =
  | 'risograph_editorial'
  | 'bauhaus_constructivist'
  | 'braun_hardware_panel'
  | 'sumie_ink_scroll'
  | 'cutpaper_shadowbox'
  | 'analog_film_35mm'
  | 'klein_blueprint_cad'
  | 'pop_manga_zine';

export interface StyleSkin {
  id: StyleSkinId;
  name: string;
  name_en: string;
  line: 'A' | 'B' | 'both';
  family: string;
  bg: string;
  surface: string;
  surfaceAlt: string;
  ink: string;
  inkMuted: string;
  cardInk?: string;
  accent: string;
  accent2: string;
  highlight: string;
  grainOpacity: number;
  borderWidth: number;
  shadowStyle:
    | 'misreg_print'
    | 'hard_ink'
    | 'inset_bezel'
    | 'soft_depth'
    | 'layered_cutout'
    | 'drafting_line'
    | 'none';
  textureMode:
    | 'halftone'
    | 'constructivist_grid'
    | 'brushed_metal'
    | 'paper_fiber'
    | 'cutout_layers'
    | 'film_sprocket'
    | 'blueprint_grid';
  lightDir: string;
  paletteFamily: string;
  fontDisplay: string;
  fontBody: string;
  fontMono: string;
  bestFor: string[];
  vibe: string;
}

export const STYLE_SKINS = (skinsRaw as {skins: Record<StyleSkinId, StyleSkin>}).skins;
export const STYLE_SKIN_IDS = Object.keys(STYLE_SKINS) as StyleSkinId[];

export function getStyleSkin(id: StyleSkinId | string): StyleSkin {
  return (STYLE_SKINS as Record<string, StyleSkin>)[id] ?? STYLE_SKINS.risograph_editorial;
}

/** Platform-aware safe zone calculator (9:16 clears Douyin/XHS right 15% & bottom 20%). */
export function safeZoneFor(width: number, height: number): {
  left: number;
  right: number;
  top: number;
  bottom: number;
  contentW: number;
  contentH: number;
} {
  const isVertical = height > width;
  if (isVertical) {
    const left = Math.round(width * 0.065);
    const right = Math.round(width * 0.15);
    const top = Math.round(height * 0.055);
    const bottom = Math.round(height * 0.2);
    return {left, right, top, bottom, contentW: width - left - right, contentH: height - top - bottom};
  }
  const left = Math.round(width * 0.055);
  const right = Math.round(width * 0.055);
  const top = Math.round(height * 0.065);
  const bottom = Math.round(height * 0.09);
  return {left, right, top, bottom, contentW: width - left - right, contentH: height - top - bottom};
}

/** React Context so child metaphors/stamps automatically adapt to active skin. */
const SkinContext = createContext<StyleSkin>(STYLE_SKINS.risograph_editorial);
export const SkinProvider: React.FC<{skin: StyleSkinId | StyleSkin; children: React.ReactNode}> = ({
  skin,
  children,
}) => {
  const resolved = typeof skin === 'string' ? getStyleSkin(skin) : skin;
  return <SkinContext.Provider value={resolved}>{children}</SkinContext.Provider>;
};
export const useSkin = (): StyleSkin => useContext(SkinContext);

/* -------------------------------------------------------------------------- */
/* SkinBackdrop — High-Craft Tactile Material Backdrop for All 8 Skins        */
/* -------------------------------------------------------------------------- */

export interface SkinBackdropProps {
  skin: StyleSkinId | StyleSkin;
  width?: number;
  height?: number;
  /** Optional subtle animated drift / projector weave (default true). */
  animate?: boolean;
  /** Optional explicit frame override. */
  frameOverride?: number;
  /** Override grain strength (0..0.2). */
  grainOpacity?: number;
  children?: React.ReactNode;
}

export const SkinBackdrop: React.FC<SkinBackdropProps> = ({
  skin,
  width: wProp,
  height: hProp,
  animate = true,
  frameOverride,
  grainOpacity,
  children,
}) => {
  const sk = typeof skin === 'string' ? getStyleSkin(skin) : skin;
  const ctxFrame = useCurrentFrame();
  const cfg = useVideoConfig();
  const w = wProp ?? cfg.width;
  const h = hProp ?? cfg.height;
  const fps = Math.max(1, cfg.fps);
  const frame = frameOverride ?? ctxFrame;
  const t = animate ? frame / fps : 0;
  const qStep = Math.max(1, Math.round(fps / 10));
  const grainSeed = (Math.abs(Math.floor(quantizeFrame(frame, qStep) / qStep)) % 24) + 1;
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const gOp = grainOpacity ?? sk.grainOpacity;

  const isDarkSkin = sk.id === 'analog_film_35mm' || sk.id === 'klein_blueprint_cad' || sk.id === 'cutpaper_shadowbox';
  const grainBlend: React.CSSProperties['mixBlendMode'] = isDarkSkin ? 'screen' : 'multiply';

  // Skin-specific architectural surface geometry & lighting
  const renderMaterial = () => {
    switch (sk.id) {
      case 'risograph_editorial': {
        const off = animate ? Math.sin(t * 0.7) * 1.6 : 0;
        const patA = `riso-a-${uid}`;
        const patB = `riso-b-${uid}`;
        return (
          <>
            <div
              style={{
                position: 'absolute',
                inset: 0,
                background: `radial-gradient(ellipse 90% 75% at 22% 18%, #FFFDF6 0%, ${sk.bg} 55%, #E7DFCC 100%)`,
              }}
            />
            {/* Dual soy-ink halftone multiply ramps with playful misregistration */}
            <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
              <defs>
                <pattern id={patA} width={22} height={22} patternUnits="userSpaceOnUse" patternTransform="rotate(15)">
                  <circle cx={11} cy={11} r={3.6} fill={sk.accent} opacity={0.2} />
                </pattern>
                <pattern id={patB} width={26} height={26} patternUnits="userSpaceOnUse" patternTransform="rotate(75)">
                  <circle cx={13} cy={13} r={3.2} fill={sk.accent2} opacity={0.18} />
                </pattern>
              </defs>
              {/* Overprint accent block — top-right corner bleed */}
              <polygon
                points={`${w * 0.62},0 ${w},0 ${w},${h * 0.36}`}
                fill={sk.accent}
                opacity={0.14}
                style={{mixBlendMode: 'multiply'}}
                transform={`translate(${off.toFixed(1)}, 0)`}
              />
              {/* Overprint cobalt wash arc — bottom-left */}
              <circle
                cx={w * 0.08}
                cy={h * 0.92}
                r={Math.min(w, h) * 0.42}
                fill={sk.accent2}
                opacity={0.11}
                style={{mixBlendMode: 'multiply'}}
                transform={`translate(${(-off).toFixed(1)}, ${off.toFixed(1)})`}
              />
              <rect x={0} y={0} width={w} height={h * 0.34} fill={`url(#${patA})`} />
              <rect x={0} y={h * 0.68} width={w} height={h * 0.32} fill={`url(#${patB})`} />
              {/* Print registration crosshairs tucked cleanly into outer margin */}
              <g stroke={sk.ink} strokeWidth={1.5} opacity={0.32}>
                <circle cx={24} cy={24} r={7} fill="none" />
                <line x1={12} y1={24} x2={36} y2={24} />
                <line x1={24} y1={12} x2={24} y2={36} />
                <circle cx={w - 24} cy={h - 24} r={7} fill="none" />
                <line x1={w - 36} y1={h - 24} x2={w - 12} y2={h - 24} />
                <line x1={w - 24} y1={h - 36} x2={w - 24} y2={h - 12} />
              </g>
            </svg>
          </>
        );
      }

      case 'bauhaus_constructivist': {
        const slide = animate ? Math.sin(t * 0.6) * 8 : 0;
        return (
          <>
            <div style={{position: 'absolute', inset: 0, backgroundColor: sk.bg}} />
            <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
              {/* Bold diagonal structural wedge */}
              <polygon
                points={`${w * 0.72 + slide},0 ${w},0 ${w},${h * 0.58} ${w * 0.44 + slide},0`}
                fill={sk.accent}
                opacity={0.92}
              />
              {/* Heavy charcoal architectural bar */}
              <rect x={0} y={h * 0.87} width={w} height={h * 0.13} fill={sk.ink} />
              {/* Primary blue geometric disc counterweight */}
              <circle cx={w * 0.14} cy={h * 0.87} r={Math.min(w, h) * 0.16} fill={sk.accent2} />
              <circle cx={w * 0.14} cy={h * 0.87} r={Math.min(w, h) * 0.068} fill={sk.highlight} />
              {/* Crisp Swiss rule grid */}
              <g stroke={sk.ink} strokeWidth={1.5} opacity={0.14}>
                {[0.2, 0.4, 0.6, 0.8].map((r) => (
                  <line key={`v-${r}`} x1={w * r} y1={0} x2={w * r} y2={h * 0.87} />
                ))}
                {[0.22, 0.44, 0.66].map((r) => (
                  <line key={`h-${r}`} x1={0} y1={h * r} x2={w} y2={h * r} />
                ))}
              </g>
              {/* Crisp left edge ink rule */}
              <rect x={0} y={0} width={16} height={h * 0.87} fill={sk.ink} />
            </svg>
          </>
        );
      }

      case 'braun_hardware_panel': {
        const ledPulse = animate ? 0.65 + 0.35 * Math.sin(t * 4.2) : 0.9;
        return (
          <>
            {/* Anodized brushed aluminum chassis */}
            <div
              style={{
                position: 'absolute',
                inset: 0,
                background: `linear-gradient(158deg, #ECEAE4 0%, ${sk.bg} 46%, #C5C1B7 100%)`,
              }}
            />
            <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
              {/* Outer chamfered chassis recess */}
              <rect
                x={24}
                y={24}
                width={w - 48}
                height={h - 48}
                rx={24}
                fill="none"
                stroke="#FFFFFF"
                strokeWidth={2}
                opacity={0.75}
              />
              <rect
                x={26}
                y={26}
                width={w - 52}
                height={h - 52}
                rx={22}
                fill="none"
                stroke="#8B877E"
                strokeWidth={2}
                opacity={0.55}
              />
              {/* Precision brushed micro-grooves */}
              {Array.from({length: 14}).map((_, i) => (
                <line
                  key={i}
                  x1={0}
                  y1={(i + 0.5) * (h / 14)}
                  x2={w}
                  y2={(i + 0.5) * (h / 14)}
                  stroke="#FFFFFF"
                  strokeWidth={1}
                  opacity={0.14}
                />
              ))}
              {/* Signature Braun perforated speaker grille cluster (bottom-right / top-right) */}
              {Array.from({length: 5}).map((_, row) =>
                Array.from({length: 8}).map((__, col) => (
                  <circle
                    key={`spk-${row}-${col}`}
                    cx={w - 190 + col * 18}
                    cy={58 + row * 16}
                    r={3.4}
                    fill="#34383F"
                    opacity={0.78}
                  />
                )),
              )}
              {/* Tactile power LED tucked neatly in bottom-left margin (never collides with top headlines!) */}
              <circle cx={w >= 640 ? 68 : 48} cy={w >= 640 ? h - 86 : h - 102} r={w >= 640 ? 8 : 6} fill={sk.accent} opacity={ledPulse} />
              <circle cx={w >= 640 ? 68 : 48} cy={w >= 640 ? h - 86 : h - 102} r={w >= 640 ? 14 : 11} fill={sk.accent} opacity={ledPulse * 0.22} />
              {w >= 640 && (
                <text
                  x={92}
                  y={h - 80}
                  fontFamily={sk.fontMono}
                  fontSize={16}
                  fontWeight={700}
                  fill={sk.inkMuted}
                  letterSpacing={2}
                >
                  REC · CH-01
                </text>
              )}
              {/* Recessed hairline scale ticks along bottom edge */}
              {Array.from({length: 25}).map((_, i) => {
                const tx = 64 + i * ((w - 128) / 24);
                const tall = i % 4 === 0;
                return (
                  <line
                    key={`tk-${i}`}
                    x1={tx}
                    y1={h - 52}
                    x2={tx}
                    y2={h - (tall ? 70 : 60)}
                    stroke={i === 18 ? sk.accent : sk.inkMuted}
                    strokeWidth={tall ? 2.4 : 1.3}
                    opacity={i === 18 ? 0.95 : 0.45}
                  />
                );
              })}
              {/* 4 subtle corner hex screws */}
              {[
                [48, 48],
                [w - 48, 48],
                [48, h - 48],
                [w - 48, h - 48],
              ].map(([sx, sy], i) => (
                <g key={`sc-${i}`} opacity={0.5}>
                  <circle cx={sx} cy={sy} r={7} fill="#B8B3A9" stroke="#7A766E" strokeWidth={1.5} />
                  <line x1={sx - 4} y1={sy - 2} x2={sx + 4} y2={sy + 2} stroke="#5F5B54" strokeWidth={1.8} />
                </g>
              ))}
            </svg>
          </>
        );
      }

      case 'sumie_ink_scroll': {
        const mistShift = animate ? Math.sin(t * 0.4) * 14 : 0;
        const gradId = `sumi-grad-${uid}`;
        return (
          <>
            <div
              style={{
                position: 'absolute',
                inset: 0,
                background: `radial-gradient(ellipse 95% 85% at 50% 35%, #FAF5EB 0%, ${sk.bg} 62%, #DFD2B8 100%)`,
              }}
            />
            <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
              <defs>
                <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={sk.ink} stopOpacity={0.22} />
                  <stop offset="100%" stopColor={sk.ink} stopOpacity={0.02} />
                </linearGradient>
              </defs>
              {/* Distant mineral indigo mist mountain ridge */}
              <path
                d={`M -40 ${h * 0.72} Q ${w * 0.22 + mistShift} ${h * 0.56} ${w * 0.46} ${h * 0.67} T ${w + 40} ${h * 0.58} L ${w + 40} ${h} L -40 ${h} Z`}
                fill={sk.accent2}
                opacity={0.1}
              />
              {/* Closer soft pine-soot ink wash ridge */}
              <path
                d={`M -40 ${h * 0.81} Q ${w * 0.34 - mistShift * 0.7} ${h * 0.68} ${w * 0.62} ${h * 0.78} T ${w + 40} ${h * 0.72} L ${w + 40} ${h} L -40 ${h} Z`}
                fill={`url(#${gradId})`}
              />
              {/* Subtle translucent moon / enso wash behind focal plane */}
              <circle cx={w * 0.76} cy={h * 0.22} r={Math.min(w, h) * 0.14} fill={sk.accent} opacity={0.1} />
              <circle cx={w * 0.76} cy={h * 0.22} r={Math.min(w, h) * 0.17} fill="none" stroke={sk.ink} strokeWidth={2.5} opacity={0.09} strokeDasharray="360 40 120 28" />
              {/* Scroll silk side border hairlines */}
              <line x1={38} y1={32} x2={38} y2={h - 32} stroke={sk.ink} strokeWidth={1.6} opacity={0.28} />
              <line x1={w - 38} y1={32} x2={w - 38} y2={h - 32} stroke={sk.ink} strokeWidth={1.6} opacity={0.28} />
            </svg>
          </>
        );
      }

      case 'cutpaper_shadowbox': {
        const sway = animate ? Math.sin(t * 0.5) * 10 : 0;
        const spotId = `cut-spot-${uid}`;
        const shId = `cut-sh-${uid}`;
        return (
          <>
            <div style={{position: 'absolute', inset: 0, backgroundColor: '#1B2836'}} />
            <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
              <defs>
                <radialGradient id={spotId} cx="50%" cy="22%" r="72%">
                  <stop offset="0%" stopColor="#F5DEB3" stopOpacity={0.34} />
                  <stop offset="55%" stopColor="#2F4A5B" stopOpacity={0.18} />
                  <stop offset="100%" stopColor="#121C26" stopOpacity={0.72} />
                </radialGradient>
                <filter id={shId} x="-15%" y="-15%" width="130%" height="130%">
                  <feDropShadow dx="0" dy="14" stdDeviation="12" floodColor="#0A1018" floodOpacity="0.48" />
                </filter>
              </defs>
              {/* Warm gallery spotlight glow on inner wall */}
              <rect width={w} height={h} fill={`url(#${spotId})`} />
              {/* Back-most sage curved paper hill */}
              <path
                d={`M -40 ${h * 0.72} Q ${w * 0.35 + sway * 0.4} ${h * 0.58} ${w * 0.72} ${h * 0.69} T ${w + 40} ${h * 0.64} L ${w + 40} ${h} L -40 ${h} Z`}
                fill="#4D6F66"
                filter={`url(#${shId})`}
              />
              {/* Mid terracotta cutout dune */}
              <path
                d={`M -40 ${h * 0.82} Q ${w * 0.52 - sway * 0.7} ${h * 0.72} ${w + 40} ${h * 0.8} L ${w + 40} ${h} L -40 ${h} Z`}
                fill={sk.accent}
                opacity={0.9}
                filter={`url(#${shId})`}
              />
              {/* Architectural cardstock frame bezel (creates real museum shadowbox tunnel!) */}
              <path
                d={`M 0 0 H ${w} V ${h} H 0 Z M 46 46 V ${h - 46} H ${w - 46} V 46 Z`}
                fill={sk.surface}
                fillRule="evenodd"
                filter={`url(#${shId})`}
              />
              {/* Subtle warm inner chamfer */}
              <rect x={46} y={46} width={w - 92} height={h - 92} fill="none" stroke="rgba(26,34,42,0.16)" strokeWidth={2} />
            </svg>
          </>
        );
      }

      case 'analog_film_35mm': {
        const leakX = animate ? 12 + Math.sin(t * 0.45) * 6 : 14;
        const railW = Math.max(24, Math.min(72, Math.round(w * (h > w ? 0.056 : 0.048))));
        const holeH = Math.max(14, Math.round(railW * 0.56));
        const spStep = Math.max(38, Math.round(railW * 1.48));
        const sproutCount = Math.max(6, Math.floor(h / spStep));
        return (
          <>
            <div
              style={{
                position: 'absolute',
                inset: 0,
                background: `radial-gradient(ellipse 80% 70% at 50% 48%, #28211B 0%, ${sk.bg} 78%)`,
              }}
            />
            {/* Warm analog halation / light-leak edge sweep */}
            <div
              style={{
                position: 'absolute',
                inset: 0,
                pointerEvents: 'none',
                background: `radial-gradient(ellipse 46% 65% at ${leakX.toFixed(1)}% 26%, rgba(232, 130, 52, 0.22) 0%, rgba(232, 130, 52, 0) 70%), radial-gradient(ellipse 42% 52% at 92% 84%, rgba(92, 160, 168, 0.14) 0%, rgba(92,160,168,0) 70%)`,
              }}
            />
            <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
              {/* Film sprocket border rails */}
              <rect x={0} y={0} width={railW} height={h} fill="#0D0B09" opacity={0.88} />
              <rect x={w - railW} y={0} width={railW} height={h} fill="#0D0B09" opacity={0.88} />
              {Array.from({length: sproutCount}).map((_, i) => {
                const sy = Math.round(spStep * 0.25) + i * (h / sproutCount);
                return (
                  <g key={i}>
                    <rect x={railW * 0.22} y={sy} width={railW * 0.56} height={holeH} rx={Math.max(3, railW / 9)} fill="#251F1A" stroke="#3A3129" strokeWidth={1.5} />
                    <rect x={w - railW * 0.78} y={sy} width={railW * 0.56} height={holeH} rx={Math.max(3, railW / 9)} fill="#251F1A" stroke="#3A3129" strokeWidth={1.5} />
                  </g>
                );
              })}
              {/* Inner gate frame line */}
              <rect x={railW + 8} y={16} width={w - railW * 2 - 16} height={h - 32} rx={10} fill="none" stroke={sk.accent} strokeWidth={1.6} opacity={0.34} />
              {/* Amber Kodak edge exposure stamp safely in bottom-left inside rail (zero top stamp overlap!) */}
              {w >= 640 && (
                <text
                  x={railW + 22}
                  y={h - 34}
                  textAnchor="start"
                  fontFamily={sk.fontMono}
                  fontSize={16}
                  fontWeight={700}
                  fill={sk.accent}
                  opacity={0.78}
                  letterSpacing={2}
                >
                  {`KODAK 400TX · ${String((Math.floor(t * 2) % 36) + 1).padStart(2, '0')}A`}
                </text>
              )}
            </svg>
          </>
        );
      }

      case 'klein_blueprint_cad': {
        const maj = 96;
        const min = 24;
        const patId = `bp-grid-${uid}`;
        return (
          <>
            <div
              style={{
                position: 'absolute',
                inset: 0,
                background: `radial-gradient(ellipse 88% 80% at 50% 42%, #1348C2 0%, ${sk.bg} 66%, #062165 100%)`,
              }}
            />
            <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
              <defs>
                <pattern id={patId} width={maj} height={maj} patternUnits="userSpaceOnUse">
                  {[min, min * 2, min * 3].map((p) => (
                    <React.Fragment key={p}>
                      <line x1={p} y1={0} x2={p} y2={maj} stroke={sk.ink} strokeWidth={0.7} opacity={0.1} />
                      <line x1={0} y1={p} x2={maj} y2={p} stroke={sk.ink} strokeWidth={0.7} opacity={0.1} />
                    </React.Fragment>
                  ))}
                  <line x1={0} y1={0} x2={maj} y2={0} stroke={sk.ink} strokeWidth={1.3} opacity={0.26} />
                  <line x1={0} y1={0} x2={0} y2={maj} stroke={sk.ink} strokeWidth={1.3} opacity={0.26} />
                </pattern>
              </defs>
              <rect width={w} height={h} fill={`url(#${patId})`} />
              {/* Double-ruled drafting sheet border */}
              <rect x={22} y={22} width={w - 44} height={h - 44} fill="none" stroke={sk.ink} strokeWidth={2} opacity={0.62} />
              <rect x={32} y={32} width={w - 64} height={h - 64} fill="none" stroke={sk.ink} strokeWidth={1} opacity={0.32} />
              {/* Corner CAD registration ticks */}
              {[
                [22, 22],
                [w - 22, 22],
                [22, h - 22],
                [w - 22, h - 22],
              ].map(([cx, cy], i) => (
                <g key={i} stroke={sk.accent} strokeWidth={2.5}>
                  <line x1={cx - 10} y1={cy} x2={cx + 10} y2={cy} />
                  <line x1={cx} y1={cy - 10} x2={cx} y2={cy + 10} />
                </g>
              ))}
            </svg>
          </>
        );
      }

      case 'pop_manga_zine':
      default: {
        const patId = `pop-ht-${uid}`;
        const spin = animate ? t * 4 : 0;
        return (
          <>
            <div
              style={{
                position: 'absolute',
                inset: 0,
                background: `radial-gradient(ellipse 95% 85% at 50% 44%, #FFFBF2 0%, ${sk.bg} 70%, #EADEC7 100%)`,
              }}
            />
            <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
              <defs>
                <pattern id={patId} width={22} height={22} patternUnits="userSpaceOnUse" patternTransform="rotate(24)">
                  <circle cx={11} cy={11} r={3.8} fill={sk.highlight} opacity={0.34} />
                </pattern>
              </defs>
              <rect width={w} height={h} fill={`url(#${patId})`} />
              {/* Corner punch diagonal color blocks */}
              <polygon points={`0,0 ${w * 0.24},0 0,${h * 0.16}`} fill={sk.accent} opacity={0.85} />
              <polygon points={`${w},${h} ${w * 0.72},${h} ${w},${h * 0.8}`} fill={sk.accent2} opacity={0.82} />
              {/* Subtle dynamic comic burst rays behind center */}
              <g opacity={0.07} transform={`rotate(${spin.toFixed(2)} ${w / 2} ${h / 2})`}>
                {Array.from({length: 18}).map((_, i) => {
                  const a = (i / 18) * Math.PI * 2;
                  const r = Math.hypot(w, h) * 0.65;
                  return (
                    <polygon
                      key={i}
                      points={`${w / 2},${h / 2} ${(w / 2 + Math.cos(a - 0.06) * r).toFixed(1)},${(h / 2 + Math.sin(a - 0.06) * r).toFixed(1)} ${(w / 2 + Math.cos(a + 0.06) * r).toFixed(1)},${(h / 2 + Math.sin(a + 0.06) * r).toFixed(1)}`}
                      fill={sk.ink}
                    />
                  );
                })}
              </g>
            </svg>
          </>
        );
      }
    }
  };

  const grainId = `skin-grain-${uid}`;
  return (
    <SkinProvider skin={sk}>
      <AbsoluteFill style={{backgroundColor: sk.bg, overflow: 'hidden', fontFamily: sk.fontBody}}>
        {renderMaterial()}
        {children}
        {gOp > 0.005 && (
          <svg
            width={w}
            height={h}
            style={{
              position: 'absolute',
              inset: 0,
              width: '100%',
              height: '100%',
              pointerEvents: 'none',
              opacity: gOp,
              mixBlendMode: grainBlend,
            }}
          >
            <filter id={grainId}>
              <feTurbulence
                type="fractalNoise"
                baseFrequency={sk.id === 'sumie_ink_scroll' ? '0.52' : '0.78'}
                numOctaves="2"
                seed={grainSeed}
                stitchTiles="stitch"
              />
              <feColorMatrix type="saturate" values="0" />
            </filter>
            <rect width="100%" height="100%" filter={`url(#${grainId})`} />
          </svg>
        )}
      </AbsoluteFill>
    </SkinProvider>
  );
};

/* -------------------------------------------------------------------------- */
/* SkinCard — Adaptive Surface Panel (Zero Generic Dark SaaS Chrome!)         */
/* -------------------------------------------------------------------------- */

export const SkinCard: React.FC<{
  skin?: StyleSkin;
  style?: React.CSSProperties;
  darkWell?: boolean;
  children: React.ReactNode;
}> = ({skin, style, darkWell = false, children}) => {
  const ctxSkin = useSkin();
  const sk = skin ?? ctxSkin;

  const isHardwareDark = sk.id === 'braun_hardware_panel' && darkWell;
  const bg = isHardwareDark ? sk.surfaceAlt : sk.surface;
  const fg = isHardwareDark ? '#F5EEE0' : (sk.cardInk ?? sk.ink);

  let shadow = 'none';
  let radius = 8;
  let border = `${sk.borderWidth}px solid ${sk.ink}`;

  switch (sk.shadowStyle) {
    case 'hard_ink':
      shadow = `10px 10px 0 ${sk.ink}`;
      radius = sk.id === 'pop_manga_zine' ? 10 : 0;
      break;
    case 'misreg_print':
      shadow = `7px 7px 0 ${sk.accent2}66, -4px -4px 0 ${sk.accent}33`;
      border = `2px solid ${sk.ink}`;
      radius = 2;
      break;
    case 'inset_bezel':
      shadow = isHardwareDark
        ? 'inset 0 4px 16px rgba(0,0,0,0.62), 0 2px 0 rgba(255,255,255,0.68)'
        : '0 8px 20px rgba(30,28,24,0.14), inset 0 1px 0 rgba(255,255,255,0.8)';
      border = isHardwareDark ? '3px solid #383B42' : '2px solid #A8A39A';
      radius = 16;
      break;
    case 'layered_cutout':
      shadow = '0 18px 34px rgba(10,16,24,0.34), 0 4px 8px rgba(10,16,24,0.22)';
      border = 'none';
      radius = 14;
      break;
    case 'drafting_line':
      shadow = 'none';
      border = `2px solid ${sk.ink}99`;
      radius = 0;
      break;
    case 'soft_depth':
    default:
      shadow = '0 14px 36px rgba(20,16,12,0.16)';
      border = sk.borderWidth > 0 ? `${sk.borderWidth}px solid ${sk.ink}38` : 'none';
      radius = 4;
      break;
  }

  return (
    <div
      style={{
        backgroundColor: bg,
        color: fg,
        border,
        borderRadius: radius,
        boxShadow: shadow,
        fontFamily: sk.fontBody,
        ...style,
      }}
    >
      {children}
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* SkinStamp — Adaptive Seal / Keycap / Film Stamp / Comic Sticker            */
/* -------------------------------------------------------------------------- */

export const SkinStamp: React.FC<{
  text: string;
  subText?: string;
  skin?: StyleSkin;
  enterProgress?: number; // 0..1
  rotDeg?: number;
  style?: React.CSSProperties;
}> = ({text, subText, skin, enterProgress = 1, rotDeg = -6, style}) => {
  const ctxSkin = useSkin();
  const sk = skin ?? ctxSkin;
  const p = clampVal(enterProgress, 0, 1);
  if (p <= 0.01) return null;
  const sc = 1 + (1 - easeOutBack(p, 2.2)) * 0.65;
  const op = Math.min(1, p * 2.2);

  const isSeal = sk.id === 'sumie_ink_scroll';
  const isMono = sk.id === 'analog_film_35mm' || sk.id === 'klein_blueprint_cad' || sk.id === 'braun_hardware_panel';

  return (
    <div
      style={{
        display: 'inline-flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        padding: isSeal ? '10px 14px' : '10px 20px',
        backgroundColor:
          sk.id === 'pop_manga_zine'
            ? sk.highlight
            : sk.id === 'bauhaus_constructivist'
              ? sk.accent
              : isSeal
                ? 'rgba(184, 50, 39, 0.08)'
                : sk.id === 'braun_hardware_panel'
                  ? sk.accent
                  : 'transparent',
        color:
          sk.id === 'pop_manga_zine'
            ? sk.ink
            : sk.id === 'bauhaus_constructivist' || sk.id === 'braun_hardware_panel'
              ? '#FFFDF8'
              : sk.accent,
        border: `${isSeal ? 4 : sk.id === 'pop_manga_zine' ? 5 : 3}px solid ${
          sk.id === 'pop_manga_zine' ? sk.ink : sk.accent
        }`,
        borderRadius: isSeal ? 6 : sk.id === 'braun_hardware_panel' ? 8 : 2,
        boxShadow:
          sk.id === 'pop_manga_zine'
            ? `6px 6px 0 ${sk.ink}`
            : sk.id === 'risograph_editorial'
              ? `4px 4px 0 ${sk.accent2}88`
              : sk.id === 'braun_hardware_panel'
                ? '0 4px 0 #9D3412'
                : 'none',
        fontFamily: isMono ? sk.fontMono : sk.fontDisplay,
        fontWeight: 900,
        letterSpacing: isMono ? '0.08em' : '0.04em',
        lineHeight: 1.05,
        transform: `rotate(${rotDeg}deg) scale(${sc.toFixed(3)})`,
        opacity: op,
        whiteSpace: 'nowrap',
        ...style,
      }}
    >
      <span style={{fontSize: 28}}>{text}</span>
      {subText && (
        <span style={{fontSize: 13, fontFamily: sk.fontMono, opacity: 0.85, marginTop: 3}}>
          {subText}
        </span>
      )}
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* SkinHeadline — Editorial / Poster / Print Headline (Zero Pill Box!)        */
/* -------------------------------------------------------------------------- */

export const SkinHeadline: React.FC<{
  kicker?: string;
  title: string;
  accentWord?: string;
  skin?: StyleSkin;
  size?: number;
  align?: 'left' | 'center';
  progress?: number;
  style?: React.CSSProperties;
}> = ({
  kicker,
  title,
  accentWord,
  skin,
  size = 64,
  align = 'left',
  progress = 1,
  style,
}) => {
  const ctxSkin = useSkin();
  const sk = skin ?? ctxSkin;
  const p = clampVal(progress, 0, 1);
  const rise = (1 - easeOutExpoFast(p)) * 28;

  const renderTitle = () => {
    if (!accentWord || !title.includes(accentWord)) return title;
    const [before, after] = title.split(accentWord);
    return (
      <>
        {before}
        <span
          style={{
            color: sk.id === 'pop_manga_zine' ? sk.ink : sk.id === 'klein_blueprint_cad' ? sk.highlight : '#FFFDF8',
            backgroundColor: sk.id === 'pop_manga_zine' ? sk.highlight : sk.id === 'klein_blueprint_cad' ? 'transparent' : sk.accent,
            padding: sk.id === 'klein_blueprint_cad' ? '0 4px' : '2px 12px',
            borderBottom: sk.id === 'klein_blueprint_cad' ? `5px solid ${sk.accent}` : undefined,
            border: sk.id === 'pop_manga_zine' ? `4px solid ${sk.ink}` : undefined,
            boxShadow: sk.id === 'pop_manga_zine' ? `5px 5px 0 ${sk.ink}` : sk.id === 'risograph_editorial' ? `4px 4px 0 ${sk.accent2}66` : undefined,
            display: 'inline-block',
            transform: sk.id === 'pop_manga_zine' ? 'rotate(-2deg)' : undefined,
            margin: '0 4px',
          }}
        >
          {accentWord}
        </span>
        {after}
      </>
    );
  };

  return (
    <div
      style={{
        textAlign: align,
        opacity: Math.min(1, p * 2),
        transform: `translateY(${rise.toFixed(1)}px)`,
        ...style,
      }}
    >
      {kicker && (
        <div
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 10,
            fontFamily: sk.fontMono,
            fontSize: Math.max(15, Math.round(size * 0.28)),
            fontWeight: 700,
            letterSpacing: '0.14em',
            color: sk.inkMuted,
            marginBottom: 10,
            textTransform: 'uppercase',
          }}
        >
          <span
            style={{
              width: 24,
              height: 4,
              backgroundColor: sk.accent,
              display: 'inline-block',
            }}
          />
          {kicker}
        </div>
      )}
      <div
        style={{
          fontFamily: sk.fontDisplay,
          fontSize: size,
          fontWeight: 900,
          lineHeight: 1.15,
          letterSpacing: '-0.02em',
          color: sk.ink,
          textShadow:
            sk.id === 'risograph_editorial'
              ? `2px 2px 0 ${sk.accent2}33`
              : sk.id === 'pop_manga_zine'
                ? `4px 4px 0 ${sk.surface}`
                : undefined,
        }}
      >
        {renderTitle()}
      </div>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* SkinTransitionWipe — 6 Species-Matched Transitions                         */
/* -------------------------------------------------------------------------- */

export type SkinTransitionKind =
  | 'diagonal_slash'
  | 'iris_aperture'
  | 'riso_misreg'
  | 'paper_fold'
  | 'ruler_sweep'
  | 'film_flash';

export const SkinTransitionWipe: React.FC<{
  kind: SkinTransitionKind;
  progress: number; // 0 (A full) -> 1 (B full)
  skin?: StyleSkin;
  width?: number;
  height?: number;
  sceneA: React.ReactNode;
  sceneB: React.ReactNode;
}> = ({kind, progress, skin, width = 1080, height = 1920, sceneA, sceneB}) => {
  const ctxSkin = useSkin();
  const sk = skin ?? ctxSkin;
  const p = clampVal(progress, 0, 1);

  if (p <= 0.001) return <AbsoluteFill>{sceneA}</AbsoluteFill>;
  if (p >= 0.999) return <AbsoluteFill>{sceneB}</AbsoluteFill>;

  const e = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;

  switch (kind) {
    case 'diagonal_slash': {
      const xTop = -25 + e * 150;
      const xBot = xTop - 22;
      return (
        <AbsoluteFill style={{overflow: 'hidden'}}>
          <AbsoluteFill>{sceneA}</AbsoluteFill>
          <AbsoluteFill
            style={{
              clipPath: `polygon(0% 0%, ${xTop.toFixed(1)}% 0%, ${xBot.toFixed(1)}% 100%, 0% 100%)`,
            }}
          >
            {sceneB}
          </AbsoluteFill>
          <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{position: 'absolute', inset: 0, pointerEvents: 'none'}}>
            <line
              x1={(xTop / 100) * width}
              y1={0}
              x2={(xBot / 100) * width}
              y2={height}
              stroke={sk.accent}
              strokeWidth={14}
            />
          </svg>
        </AbsoluteFill>
      );
    }

    case 'iris_aperture': {
      const rPct = e * 145;
      return (
        <AbsoluteFill style={{overflow: 'hidden'}}>
          <AbsoluteFill>{sceneA}</AbsoluteFill>
          <AbsoluteFill style={{clipPath: `circle(${rPct.toFixed(1)}% at 50% 50%)`}}>
            {sceneB}
          </AbsoluteFill>
        </AbsoluteFill>
      );
    }

    case 'riso_misreg': {
      const shift = Math.sin(p * Math.PI) * 32;
      return (
        <AbsoluteFill style={{overflow: 'hidden'}}>
          <AbsoluteFill style={{opacity: 1 - e, transform: `translateX(${-shift.toFixed(1)}px)`}}>
            {sceneA}
          </AbsoluteFill>
          <AbsoluteFill style={{opacity: e, transform: `translateX(${shift.toFixed(1)}px)`}}>
            {sceneB}
          </AbsoluteFill>
          {Math.sin(p * Math.PI) > 0.2 && (
            <AbsoluteFill
              style={{
                pointerEvents: 'none',
                backgroundColor: sk.accent,
                opacity: Math.sin(p * Math.PI) * 0.22,
                mixBlendMode: 'multiply',
              }}
            />
          )}
        </AbsoluteFill>
      );
    }

    case 'paper_fold': {
      const pct = e * 100;
      return (
        <AbsoluteFill style={{overflow: 'hidden'}}>
          <AbsoluteFill>{sceneA}</AbsoluteFill>
          <AbsoluteFill style={{clipPath: `inset(0 ${(100 - pct).toFixed(1)}% 0 0)`}}>
            {sceneB}
          </AbsoluteFill>
          <div
            style={{
              position: 'absolute',
              top: 0,
              bottom: 0,
              left: `${pct.toFixed(1)}%`,
              width: 28,
              background: 'linear-gradient(90deg, rgba(0,0,0,0.28) 0%, rgba(0,0,0,0) 100%)',
              pointerEvents: 'none',
            }}
          />
        </AbsoluteFill>
      );
    }

    case 'ruler_sweep': {
      const yPct = 100 - e * 100;
      return (
        <AbsoluteFill style={{overflow: 'hidden'}}>
          <AbsoluteFill>{sceneA}</AbsoluteFill>
          <AbsoluteFill style={{clipPath: `inset(${yPct.toFixed(1)}% 0 0 0)`}}>
            {sceneB}
          </AbsoluteFill>
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              top: `${yPct.toFixed(1)}%`,
              height: 6,
              backgroundColor: sk.highlight,
              boxShadow: `0 0 18px ${sk.highlight}`,
              pointerEvents: 'none',
            }}
          />
        </AbsoluteFill>
      );
    }

    case 'film_flash':
    default: {
      const flash = Math.pow(Math.sin(p * Math.PI), 2);
      return (
        <AbsoluteFill style={{overflow: 'hidden'}}>
          <AbsoluteFill>{p < 0.5 ? sceneA : sceneB}</AbsoluteFill>
          <AbsoluteFill
            style={{
              pointerEvents: 'none',
              backgroundColor: '#FFF4DA',
              opacity: flash * 0.9,
            }}
          />
        </AbsoluteFill>
      );
    }
  }
};
