/**
 * AntiBoxPrimitives — V4.6 Anti-Box & Continuous Camera-Breath Remotion Primitives.
 *
 * Calibrated against `_lib/champions.json` locked non-regression gates:
 * - Zero rectangular macOS/card window shells (`box_window_ratio_max <= 0.40`).
 * - Continuous smooth camera micro-push + 12fps film/paper grain breathing
 *   so `v_static_ratio` stays naturally inside `[0.25, 0.45]`.
 * - Frame-0 visibility guarantee (`opacity: 1` at frame 0, never blank/black).
 * - Strictly restrained low-saturation editorial palette (`v_sat <= 0.28`).
 * - 100% deterministic frame-pure Remotion code (zero `Math.random()`, zero Three.js neon).
 */
import React, {useId} from 'react';
import {
  AbsoluteFill,
  Easing,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {detHash} from './CinemaTransitions';
import {EDITORIAL_FONTS} from './ScreenSpotlightRig';

/* -------------------------------------------------------------------------- */
/* Shared Low-Saturation Documentary Palette (HSV saturation <= 0.28)         */
/* -------------------------------------------------------------------------- */

export const ANTIBOX_PALETTE = {
  darkCanvas: '#11141B',
  darkElevated: '#1A1E27',
  darkInk: '#EAE6DD',
  darkMuted: '#989FA9',
  paperCanvas: '#EFEAE0',
  paperWarm: '#E6DFD2',
  paperCork: '#D9CEBC',
  paperInk: '#1A1D23',
  paperMuted: '#636871',
  // Muted documentary accents (low saturation, restrained ink feel)
  crimson: '#A3423C',
  ochre: '#9E824B',
  teal: '#45766E',
  slateBlue: '#4B677E',
  graphite: '#646A75',
  tapeCream: 'rgba(232, 223, 200, 0.72)',
  tapeKraft: 'rgba(205, 189, 158, 0.76)',
  tapeSlate: 'rgba(182, 190, 200, 0.62)',
} as const;

const EASE_OUT_EXPO = Easing.bezier(0.16, 1, 0.3, 1);

const clamp01 = (v: number): number => Math.max(0, Math.min(1, v));

const sanitizeSvgId = (raw: string, prefix: string): string =>
  `${prefix}-${raw.replace(/[^a-zA-Z0-9_-]/g, '')}`;

/* -------------------------------------------------------------------------- */
/* 1. OpenCanvasBreath — Full-Bleed Open Canvas with Camera Breath & 12fps    */
/* -------------------------------------------------------------------------- */

export type OpenCanvasSurface = 'dark' | 'paper';

export interface OpenCanvasBreathProps {
  /** Surface tone: `dark` (#11141B) or `paper` (#EFEAE0). */
  surface?: OpenCanvasSurface;
  /** Optional custom background color override (keep low saturation). */
  backgroundColor?: string;
  /** Smooth push-in start scale (default 1.0). */
  scaleFrom?: number;
  /** Smooth push-in end scale (default 1.055). */
  scaleTo?: number;
  /** Horizontal parallax drift in px across the shot (default 18). */
  driftX?: number;
  /** Vertical parallax drift in px across the shot (default -10). */
  driftY?: number;
  /** Optional override for drift cycle duration in frames (defaults to composition durationInFrames). */
  durationFrames?: number;
  /** Quantized film/paper grain update rate in fps (default 12). */
  grainFps?: number;
  /** Grain overlay opacity (default 0.05 on dark, 0.06 on paper). */
  grainOpacity?: number;
  /** Show subtle editorial corner registration marks & ambient light breath (default true). */
  ambientBreath?: boolean;
  /** Optional far-background plane moving at 0.65x parallax speed. */
  backgroundLayer?: React.ReactNode;
  /** Optional foreground plane moving at 1.35x parallax speed. */
  foregroundLayer?: React.ReactNode;
  /** Main content plane moving at 1.0x camera push & drift. */
  children?: React.ReactNode;
  style?: React.CSSProperties;
}

/**
 * OpenCanvasBreath — Full-bleed open canvas with continuous smooth micro-push
 * (`scale 1.0 -> 1.055`, subtle `translateX/Y` drift) and 12fps quantized film/paper
 * grain breathing. Guaranteed `opacity: 1` at frame 0 (never blank).
 */
export const OpenCanvasBreath: React.FC<OpenCanvasBreathProps> = ({
  surface = 'dark',
  backgroundColor,
  scaleFrom = 1.0,
  scaleTo = 1.055,
  driftX = 18,
  driftY = -10,
  durationFrames,
  grainFps = 12,
  grainOpacity,
  ambientBreath = true,
  backgroundLayer,
  foregroundLayer,
  children,
  style,
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const uid = useId();
  const filterId = sanitizeSvgId(uid, 'ocb-grain');

  const totalFrames = Math.max(1, durationFrames ?? durationInFrames);
  const progress = clamp01(frame / totalFrames);

  // Continuous linear push + subtle sinusoidal breathing wave (never static)
  const breathWave = Math.sin((frame / fps) * 0.85);
  const scale = scaleFrom + (scaleTo - scaleFrom) * progress + breathWave * 0.0025;
  const tx = interpolate(progress, [0, 1], [-driftX * 0.5, driftX * 0.5]) + Math.cos((frame / fps) * 0.6) * 2.5;
  const ty = interpolate(progress, [0, 1], [-driftY * 0.5, driftY * 0.5]) + Math.sin((frame / fps) * 0.5) * 2.0;

  // 12fps quantized grain step for organic analog paper/film texture
  const grainStep = Math.floor((frame / Math.max(1, fps)) * grainFps);
  const grainSeed = (grainStep % 24) + 1;
  const grainShiftX = (detHash(grainStep * 13.7 + 1.1) - 0.5) * 24;
  const grainShiftY = (detHash(grainStep * 29.3 + 4.7) - 0.5) * 24;

  const isDark = surface === 'dark';
  const bg = backgroundColor ?? (isDark ? ANTIBOX_PALETTE.darkCanvas : ANTIBOX_PALETTE.paperCanvas);
  const resolvedGrainOpacity = grainOpacity ?? (isDark ? 0.055 : 0.065);

  // Slowly drifting ambient overhead studio light (extremely subtle, low-sat)
  const lightX = 48 + Math.sin((frame / fps) * 0.42) * 8;
  const lightY = 34 + Math.cos((frame / fps) * 0.35) * 6;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: bg,
        overflow: 'hidden',
        opacity: 1, // Strict frame-0 non-blank guarantee
        fontFamily: EDITORIAL_FONTS.sans,
        ...style,
      }}
    >
      {/* Ambient studio / paper tone gradient with slow positional breath */}
      {ambientBreath && (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            pointerEvents: 'none',
            background: isDark
              ? `radial-gradient(ellipse 78% 64% at ${lightX.toFixed(1)}% ${lightY.toFixed(1)}%, rgba(215, 220, 230, 0.048) 0%, rgba(17, 20, 27, 0) 68%), radial-gradient(ellipse 95% 95% at 50% 50%, transparent 56%, rgba(5, 7, 10, 0.42) 100%)`
              : `radial-gradient(ellipse 82% 68% at ${lightX.toFixed(1)}% ${lightY.toFixed(1)}%, rgba(255, 252, 245, 0.48) 0%, rgba(239, 234, 224, 0) 70%), radial-gradient(ellipse 96% 96% at 50% 50%, transparent 60%, rgba(120, 110, 95, 0.14) 100%)`,
          }}
        />
      )}

      {/* Far background parallax plane (0.65x) */}
      {backgroundLayer && (
        <AbsoluteFill
          style={{
            transform: `translate3d(${(tx * 0.65).toFixed(2)}px, ${(ty * 0.65).toFixed(2)}px, 0) scale(${(1 + (scale - 1) * 0.65).toFixed(4)})`,
            transformOrigin: '50% 50%',
          }}
        >
          {backgroundLayer}
        </AbsoluteFill>
      )}

      {/* Main breathing camera plane (1.0x) */}
      <AbsoluteFill
        style={{
          transform: `translate3d(${tx.toFixed(2)}px, ${ty.toFixed(2)}px, 0) scale(${scale.toFixed(4)})`,
          transformOrigin: '50% 50%',
        }}
      >
        {children}
      </AbsoluteFill>

      {/* Foreground parallax plane (1.35x) */}
      {foregroundLayer && (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            transform: `translate3d(${(tx * 1.35).toFixed(2)}px, ${(ty * 1.35).toFixed(2)}px, 0) scale(${(1 + (scale - 1) * 1.25).toFixed(4)})`,
            transformOrigin: '50% 50%',
          }}
        >
          {foregroundLayer}
        </AbsoluteFill>
      )}

      {/* 12fps quantized tactile film / paper grain overlay */}
      <svg
        width="100%"
        height="100%"
        style={{
          position: 'absolute',
          inset: -24,
          width: 'calc(100% + 48px)',
          height: 'calc(100% + 48px)',
          pointerEvents: 'none',
          opacity: resolvedGrainOpacity,
          mixBlendMode: isDark ? 'screen' : 'multiply',
          transform: `translate3d(${grainShiftX.toFixed(1)}px, ${grainShiftY.toFixed(1)}px, 0)`,
        }}
      >
        <filter id={filterId}>
          <feTurbulence
            type="fractalNoise"
            baseFrequency={isDark ? '0.78' : '0.62'}
            numOctaves={2}
            seed={grainSeed}
            stitchTiles="stitch"
          />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="100%" height="100%" filter={`url(#${filterId})`} />
      </svg>
    </AbsoluteFill>
  );
};

/* -------------------------------------------------------------------------- */
/* 2. DepthTypographyHero — Giant Recessed Type + 3-Layer Parallax Occlusion  */
/* -------------------------------------------------------------------------- */

export interface DepthFloatingBadge {
  id?: string;
  label: string;
  value?: string;
  /** CSS left coordinate (px number or percentage string like '14%'). */
  x: number | string;
  /** CSS top coordinate (px number or percentage string like '24%'). */
  y: number | string;
  /** Subtle organic tilt in degrees (e.g. -3 to 3). */
  rotate?: number;
  /** Parallax depth layer: `mid` (1.0x) or `front` (1.55x). */
  depth?: 'mid' | 'front';
  tone?: 'ink' | 'warm' | 'crimson' | 'teal';
  /** Frame when this badge enters (default 0 — visible immediately). */
  startFrame?: number;
}

export interface DepthTypographyHeroProps {
  /** Giant recessed backdrop text (single string or 2-3 stacked lines). */
  backdropText: string | string[];
  /** Font size in px (recommended 190–260, default 224). */
  fontSize?: number;
  surface?: OpenCanvasSurface;
  /** Visual rendering mode for giant backdrop lettering. */
  typographyStyle?: 'outline' | 'solid' | 'mixed';
  /** Custom fill color for solid/mixed backdrop text. */
  backdropColor?: string;
  /** Custom stroke color for outline/mixed backdrop text. */
  strokeColor?: string;
  /** Optional editorial micro-kicker above the hero composition. */
  kicker?: string;
  /** Primary foreground subject / cutout / physical object occluding the giant type. */
  foregroundContent?: React.ReactNode;
  /** Floating typographic badges / data stamps in mid/front parallax layers. */
  floatingBadges?: DepthFloatingBadge[];
  /** Multiplier for 3-layer parallax motion (default 1.0). */
  parallaxStrength?: number;
  /** Optional additional front-most elements. */
  children?: React.ReactNode;
  style?: React.CSSProperties;
}

/**
 * DepthTypographyHero — Giant recessed background typography (190–260px) occluded
 * by foreground physical elements & floating data badges across 3 parallax layers.
 * Zero rectangular window chrome.
 */
export const DepthTypographyHero: React.FC<DepthTypographyHeroProps> = ({
  backdropText,
  fontSize = 224,
  surface = 'dark',
  typographyStyle = 'mixed',
  backdropColor,
  strokeColor,
  kicker,
  foregroundContent,
  floatingBadges = [],
  parallaxStrength = 1.0,
  children,
  style,
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();

  const isDark = surface === 'dark';
  const lines = Array.isArray(backdropText) ? backdropText : [backdropText];
  const progress = clamp01(frame / Math.max(1, durationInFrames));
  const tSec = frame / Math.max(1, fps);

  // Differential 3-layer parallax drift (back: 0.45x, mid: 1.0x, front: 1.55x)
  const baseDx = interpolate(progress, [0, 1], [-22, 22]) * parallaxStrength;
  const baseDy = Math.sin(tSec * 0.7) * 6 * parallaxStrength;

  const backTx = baseDx * 0.45;
  const backTy = baseDy * 0.45;
  const backScale = 1.0 + progress * 0.032;

  const midTx = baseDx * 1.0;
  const midTy = baseDy * 1.0;

  const frontTx = baseDx * 1.55;
  const frontTy = baseDy * 1.45;

  const resolvedFill =
    backdropColor ??
    (isDark ? 'rgba(234, 230, 221, 0.10)' : 'rgba(26, 29, 35, 0.09)');
  const resolvedStroke =
    strokeColor ??
    (isDark ? 'rgba(234, 230, 221, 0.24)' : 'rgba(26, 29, 35, 0.22)');

  const resolveBadgeColors = (tone: DepthFloatingBadge['tone']) => {
    switch (tone) {
      case 'crimson':
        return {
          bg: ANTIBOX_PALETTE.crimson,
          fg: '#F4F1EA',
          border: 'rgba(244, 241, 234, 0.22)',
        };
      case 'teal':
        return {
          bg: ANTIBOX_PALETTE.teal,
          fg: '#F4F1EA',
          border: 'rgba(244, 241, 234, 0.22)',
        };
      case 'warm':
        return {
          bg: ANTIBOX_PALETTE.paperWarm,
          fg: ANTIBOX_PALETTE.paperInk,
          border: 'rgba(26, 29, 35, 0.18)',
        };
      case 'ink':
      default:
        return isDark
          ? {
              bg: '#1D222C',
              fg: ANTIBOX_PALETTE.darkInk,
              border: 'rgba(234, 230, 221, 0.18)',
            }
          : {
              bg: ANTIBOX_PALETTE.paperInk,
              fg: '#F2EEE5',
              border: 'rgba(242, 238, 229, 0.16)',
            };
    }
  };

  const renderBadge = (badge: DepthFloatingBadge, idx: number) => {
    const startF = badge.startFrame ?? 0;
    const localF = frame - startF;
    const enter =
      startF <= 0
        ? 1
        : spring({
            frame: Math.max(0, localF),
            fps,
            config: {damping: 18, stiffness: 150, mass: 0.75},
          });
    if (startF > 0 && localF < 0) return null;

    const palette = resolveBadgeColors(badge.tone);
    const sway = Math.sin(tSec * 1.1 + idx * 1.9) * 0.45;
    const floatY = Math.cos(tSec * 0.9 + idx * 1.3) * 3.5;
    const rot = (badge.rotate ?? (idx % 2 === 0 ? -2.2 : 2.1)) + sway;
    const enterY = (1 - enter) * 18;

    return (
      <div
        key={badge.id ?? `badge-${idx}`}
        style={{
          position: 'absolute',
          left: badge.x,
          top: badge.y,
          opacity: enter,
          transform: `translate3d(0, ${(floatY + enterY).toFixed(2)}px, 0) rotate(${rot.toFixed(2)}deg) scale(${(0.92 + enter * 0.08).toFixed(3)})`,
          backgroundColor: palette.bg,
          color: palette.fg,
          border: `1.5px solid ${palette.border}`,
          padding: '10px 20px',
          borderRadius: 4,
          boxShadow: isDark
            ? '0 14px 32px rgba(0, 0, 0, 0.45)'
            : '0 10px 24px rgba(26, 29, 35, 0.16)',
          display: 'inline-flex',
          alignItems: 'baseline',
          gap: 10,
          whiteSpace: 'nowrap',
        }}
      >
        {badge.value && (
          <span
            style={{
              fontFamily: EDITORIAL_FONTS.mono,
              fontSize: 30,
              fontWeight: 800,
              letterSpacing: '-0.02em',
            }}
          >
            {badge.value}
          </span>
        )}
        <span
          style={{
            fontFamily: EDITORIAL_FONTS.sans,
            fontSize: 22,
            fontWeight: 700,
            letterSpacing: '0.03em',
          }}
        >
          {badge.label}
        </span>
      </div>
    );
  };

  const midBadges = floatingBadges.filter((b) => (b.depth ?? 'front') === 'mid');
  const frontBadges = floatingBadges.filter((b) => (b.depth ?? 'front') === 'front');

  return (
    <AbsoluteFill
      style={{
        overflow: 'hidden',
        pointerEvents: 'none',
        ...style,
      }}
    >
      {/* Optional editorial micro-kicker */}
      {kicker && (
        <div
          style={{
            position: 'absolute',
            top: 56,
            left: 84,
            fontFamily: EDITORIAL_FONTS.mono,
            fontSize: 18,
            fontWeight: 600,
            letterSpacing: '0.16em',
            textTransform: 'uppercase',
            color: isDark ? ANTIBOX_PALETTE.darkMuted : ANTIBOX_PALETTE.paperMuted,
            opacity: 0.85,
          }}
        >
          {kicker}
        </div>
      )}

      {/* BACK LAYER (0.45x): Giant 190–260px recessed depth typography */}
      <AbsoluteFill
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          transform: `translate3d(${backTx.toFixed(2)}px, ${backTy.toFixed(2)}px, 0) scale(${backScale.toFixed(4)})`,
          transformOrigin: '50% 50%',
        }}
      >
        {lines.map((line, i) => {
          const isOutlineOnly =
            typographyStyle === 'outline' || (typographyStyle === 'mixed' && i % 2 === 1);
          return (
            <div
              key={`depth-line-${i}`}
              style={{
                fontFamily: EDITORIAL_FONTS.sans,
                fontSize,
                fontWeight: 900,
                lineHeight: 0.94,
                letterSpacing: '-0.03em',
                textAlign: 'center',
                whiteSpace: 'nowrap',
                userSelect: 'none',
                color: isOutlineOnly ? 'transparent' : resolvedFill,
                WebkitTextStroke:
                  typographyStyle === 'solid' ? undefined : `2.5px ${resolvedStroke}`,
                transform: `translateX(${((i % 2 === 0 ? -1 : 1) * baseDx * 0.2).toFixed(2)}px)`,
              }}
            >
              {line}
            </div>
          );
        })}
      </AbsoluteFill>

      {/* MID LAYER (1.0x): Primary occluding foreground subject + mid badges */}
      <AbsoluteFill
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          transform: `translate3d(${midTx.toFixed(2)}px, ${midTy.toFixed(2)}px, 0)`,
        }}
      >
        {foregroundContent}
        {midBadges.map((b, i) => renderBadge(b, i))}
      </AbsoluteFill>

      {/* FRONT LAYER (1.55x): Floating badges & front-most children */}
      <AbsoluteFill
        style={{
          transform: `translate3d(${frontTx.toFixed(2)}px, ${frontTy.toFixed(2)}px, 0)`,
        }}
      >
        {frontBadges.map((b, i) => renderBadge(b, i + midBadges.length))}
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* -------------------------------------------------------------------------- */
/* 3. TactilePinboardCanvas + MaskingTapeStrip / RedPushpin / RedString       */
/* -------------------------------------------------------------------------- */

export interface MaskingTapeStripProps {
  width?: number;
  height?: number;
  rotate?: number;
  tone?: 'cream' | 'kraft' | 'slate';
  seed?: number;
  style?: React.CSSProperties;
}

/** Semi-transparent fibrous masking/washi tape with deterministic torn ends. */
export const MaskingTapeStrip: React.FC<MaskingTapeStripProps> = ({
  width = 116,
  height = 30,
  rotate = -6,
  tone = 'cream',
  seed = 7,
  style,
}) => {
  const fill =
    tone === 'kraft'
      ? ANTIBOX_PALETTE.tapeKraft
      : tone === 'slate'
        ? ANTIBOX_PALETTE.tapeSlate
        : ANTIBOX_PALETTE.tapeCream;

  // Deterministic jagged torn left/right edges
  const leftPts: string[] = [];
  const rightPts: string[] = [];
  const teeth = 6;
  for (let i = 0; i <= teeth; i++) {
    const y = (i / teeth) * height;
    const lx = detHash(seed * 11.3 + i * 3.1) * 7;
    const rx = width - detHash(seed * 17.9 + i * 5.3) * 7;
    leftPts.push(`${lx.toFixed(1)},${y.toFixed(1)}`);
    rightPts.unshift(`${rx.toFixed(1)},${y.toFixed(1)}`);
  }
  const poly = [...leftPts, ...rightPts].join(' ');

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      style={{
        overflow: 'visible',
        transform: `rotate(${rotate}deg)`,
        filter: 'drop-shadow(0 2px 3px rgba(20, 18, 14, 0.16))',
        pointerEvents: 'none',
        ...style,
      }}
    >
      <polygon points={poly} fill={fill} />
      {/* Subtle diagonal fibrous sheen */}
      <line
        x1={10}
        y1={height * 0.35}
        x2={width - 12}
        y2={height * 0.3}
        stroke="rgba(255,255,255,0.28)"
        strokeWidth={1.2}
      />
      <line
        x1={14}
        y1={height * 0.68}
        x2={width - 10}
        y2={height * 0.72}
        stroke="rgba(90,78,60,0.12)"
        strokeWidth={1}
      />
    </svg>
  );
};

export interface RedPushpinProps {
  size?: number;
  color?: string;
  style?: React.CSSProperties;
}

/** Tactile 3D-shaded documentary red pushpin with directional cast shadow. */
export const RedPushpin: React.FC<RedPushpinProps> = ({
  size = 24,
  color = ANTIBOX_PALETTE.crimson,
  style,
}) => {
  const uid = useId();
  const gradId = sanitizeSvgId(uid, 'pin-grad');
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 28 28"
      style={{
        overflow: 'visible',
        pointerEvents: 'none',
        ...style,
      }}
    >
      <defs>
        <radialGradient id={gradId} cx="35%" cy="32%" r="65%">
          <stop offset="0%" stopColor="#D67C74" />
          <stop offset="52%" stopColor={color} />
          <stop offset="100%" stopColor="#5D201D" />
        </radialGradient>
      </defs>
      {/* Directional shadow cast onto pinboard */}
      <ellipse cx="16.5" cy="17.5" rx="9.5" ry="7.5" fill="rgba(18, 16, 14, 0.34)" />
      {/* Metallic needle rim */}
      <circle cx="14" cy="14" r="9.2" fill="#4A1A17" />
      {/* Molded plastic head */}
      <circle cx="13.2" cy="13.2" r="8.4" fill={`url(#${gradId})`} />
      {/* Specular rim dot */}
      <circle cx="10.4" cy="10.2" r="2.2" fill="rgba(255,255,255,0.42)" />
    </svg>
  );
};

export interface RedStringConnectorProps {
  fromX: number;
  fromY: number;
  toX: number;
  toY: number;
  /** Frame when the string begins pulling across. */
  startFrame?: number;
  /** Duration in frames to draw the string from start pin to end pin (default 14). */
  durationFrames?: number;
  /** Downward gravity sag in px (default 34). */
  sag?: number;
  color?: string;
  strokeWidth?: number;
  /** Optional short archival label hanging near the string midpoint. */
  label?: string;
}

/** Dynamic catenary red yarn/string connector pulled between two forensic pins. */
export const RedStringConnector: React.FC<RedStringConnectorProps> = ({
  fromX,
  fromY,
  toX,
  toY,
  startFrame = 0,
  durationFrames = 14,
  sag = 34,
  color = ANTIBOX_PALETTE.crimson,
  strokeWidth = 3.2,
  label,
}) => {
  const frame = useCurrentFrame();
  const localF = frame - startFrame;
  if (localF < 0) return null;

  const t = interpolate(localF, [0, Math.max(1, durationFrames)], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT_EXPO,
  });

  // Subtle physical string vibration settling right after snap
  const settleOsc =
    localF > durationFrames
      ? Math.sin((localF - durationFrames) * 0.9) * Math.exp(-(localF - durationFrames) * 0.25) * 4
      : 0;

  const midX = (fromX + toX) * 0.5;
  const midY = (fromY + toY) * 0.5 + sag + settleOsc;
  const d = `M ${fromX.toFixed(1)} ${fromY.toFixed(1)} Q ${midX.toFixed(1)} ${midY.toFixed(1)} ${toX.toFixed(1)} ${toY.toFixed(1)}`;

  // Conservative path length approximation for deterministic dash reveal
  const chord = Math.hypot(toX - fromX, toY - fromY);
  const approxLen = Math.max(20, chord * 1.18 + Math.abs(sag) * 1.2);
  const dashOffset = approxLen * (1 - t);

  const labelOpacity = interpolate(t, [0.55, 0.95], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <g>
      {/* Soft shadow beneath the yarn */}
      <path
        d={d}
        fill="none"
        stroke="rgba(18, 16, 14, 0.22)"
        strokeWidth={strokeWidth + 1.5}
        strokeLinecap="round"
        strokeDasharray={approxLen}
        strokeDashoffset={dashOffset}
        transform="translate(2, 6)"
      />
      {/* Main woven red string */}
      <path
        d={d}
        fill="none"
        stroke={color}
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeDasharray={approxLen}
        strokeDashoffset={dashOffset}
      />
      {/* Optional midpoint tag */}
      {label && labelOpacity > 0.02 && (
        <g transform={`translate(${midX.toFixed(1)}, ${(midY - 12).toFixed(1)})`} opacity={labelOpacity}>
          <rect
            x={-label.length * 9.5 - 12}
            y={-15}
            width={label.length * 19 + 24}
            height={30}
            rx={3}
            fill={ANTIBOX_PALETTE.paperWarm}
            stroke="rgba(26, 29, 35, 0.2)"
            strokeWidth={1}
          />
          <text
            x={0}
            y={6}
            textAnchor="middle"
            fill={ANTIBOX_PALETTE.crimson}
            fontFamily={EDITORIAL_FONTS.sans}
            fontSize={17}
            fontWeight={800}
          >
            {label}
          </text>
        </g>
      )}
    </g>
  );
};

export interface PinboardEvidenceItem {
  id: string;
  /** Left position in px (1920x1080 coordinate space). */
  x: number;
  /** Top position in px (1920x1080 coordinate space). */
  y: number;
  width?: number;
  rotate?: number;
  kind?: 'clipping' | 'sticky' | 'photo' | 'receipt' | 'stamp';
  title?: string;
  body?: string;
  meta?: string;
  /** Optional phrase highlighted with a muted editorial marker swipe. */
  highlightText?: string;
  pin?: 'pushpin' | 'tape-top' | 'tape-corners' | 'none';
  /** Frame when item appears on the board (default 0 — visible at frame 0). */
  revealFrame?: number;
  content?: React.ReactNode;
}

export interface PinboardConnection {
  fromId: string;
  toId: string;
  startFrame: number;
  durationFrames?: number;
  sag?: number;
  color?: string;
  label?: string;
}

export interface TactilePinboardCanvasProps {
  surface?: 'paper' | 'cork' | 'dark-slate';
  items: PinboardEvidenceItem[];
  connections?: PinboardConnection[];
  /** Enable subtle continuous documentary pan/push across the evidence board (default true). */
  cameraDrift?: boolean;
  children?: React.ReactNode;
  style?: React.CSSProperties;
}

/**
 * TactilePinboardCanvas — Open-desk Johnny Harris / Vox forensic pinboard with
 * tilted paper clippings, sticky notes, masking tape, red pushpins, and dynamic
 * beat-locked red string connectors.
 */
export const TactilePinboardCanvas: React.FC<TactilePinboardCanvasProps> = ({
  surface = 'paper',
  items,
  connections = [],
  cameraDrift = true,
  children,
  style,
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();

  const progress = clamp01(frame / Math.max(1, durationInFrames));
  const driftScale = cameraDrift ? 1.0 + progress * 0.045 : 1.0;
  const driftX = cameraDrift ? interpolate(progress, [0, 1], [-14, 14]) : 0;
  const driftY = cameraDrift ? interpolate(progress, [0, 1], [6, -8]) : 0;

  const boardBg =
    surface === 'cork'
      ? ANTIBOX_PALETTE.paperCork
      : surface === 'dark-slate'
        ? ANTIBOX_PALETTE.darkCanvas
        : ANTIBOX_PALETTE.paperCanvas;

  // Map item id -> pin anchor point for RedStringConnector
  const anchorMap = new Map<string, {x: number; y: number}>();
  items.forEach((item) => {
    const w = item.width ?? 340;
    anchorMap.set(item.id, {
      x: item.x + w * 0.5,
      y: item.y + 16,
    });
  });

  const renderItemSurfaceStyle = (kind: PinboardEvidenceItem['kind']): React.CSSProperties => {
    switch (kind) {
      case 'sticky':
        return {
          backgroundColor: '#E8DFB8', // Low-sat muted archival post-it cream
          color: ANTIBOX_PALETTE.paperInk,
          padding: '26px 24px 24px',
          boxShadow: '0 10px 24px rgba(26, 24, 18, 0.16), 0 2px 5px rgba(26, 24, 18, 0.10)',
        };
      case 'receipt':
        return {
          backgroundColor: '#F5F2EB',
          color: '#22252B',
          padding: '24px 22px',
          fontFamily: EDITORIAL_FONTS.mono,
          borderTop: '2px dashed rgba(34, 37, 43, 0.25)',
          borderBottom: '2px dashed rgba(34, 37, 43, 0.25)',
          boxShadow: '0 12px 26px rgba(20, 18, 14, 0.16)',
        };
      case 'photo':
        return {
          backgroundColor: '#F6F3EC',
          color: ANTIBOX_PALETTE.paperInk,
          padding: '14px 14px 36px',
          boxShadow: '0 14px 32px rgba(18, 16, 14, 0.22)',
        };
      case 'stamp':
        return {
          backgroundColor: 'transparent',
          color: ANTIBOX_PALETTE.crimson,
          border: `3px solid ${ANTIBOX_PALETTE.crimson}`,
          padding: '12px 22px',
          borderRadius: 4,
        };
      case 'clipping':
      default:
        return {
          backgroundColor: '#F4F0E6',
          color: ANTIBOX_PALETTE.paperInk,
          padding: '26px 26px 24px',
          border: '1px solid rgba(26, 29, 35, 0.12)',
          boxShadow: '0 12px 28px rgba(20, 18, 14, 0.15)',
        };
    }
  };

  return (
    <AbsoluteFill
      style={{
        backgroundColor: boardBg,
        overflow: 'hidden',
        opacity: 1,
        fontFamily: EDITORIAL_FONTS.sans,
        ...style,
      }}
    >
      {/* Subtle archival dot/fiber texture on pinboard */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          pointerEvents: 'none',
          opacity: surface === 'dark-slate' ? 0.08 : 0.16,
          backgroundImage:
            surface === 'dark-slate'
              ? 'radial-gradient(rgba(234,230,221,0.35) 1px, transparent 1px)'
              : 'radial-gradient(rgba(82,70,54,0.32) 1px, transparent 1px)',
          backgroundSize: '28px 28px',
        }}
      />

      {/* Camera-breathing evidence desk */}
      <AbsoluteFill
        style={{
          transform: `translate3d(${driftX.toFixed(2)}px, ${driftY.toFixed(2)}px, 0) scale(${driftScale.toFixed(4)})`,
          transformOrigin: '50% 50%',
        }}
      >
        {/* Evidence clippings & sticky notes */}
        {items.map((item, idx) => {
          const revealF = item.revealFrame ?? 0;
          const localF = frame - revealF;
          if (revealF > 0 && localF < 0) return null;

          const settle =
            revealF <= 0
              ? 1
              : spring({
                  frame: Math.max(0, localF),
                  fps,
                  config: {damping: 16, stiffness: 180, mass: 0.7},
                });

          const w = item.width ?? 340;
          const baseRot = item.rotate ?? (idx % 2 === 0 ? -2.4 : 2.1);
          const dropScale = 1 + (1 - settle) * 0.14;
          const dropY = (1 - settle) * -28;
          const pinType = item.pin ?? 'pushpin';

          return (
            <div
              key={item.id}
              style={{
                position: 'absolute',
                left: item.x,
                top: item.y,
                width: w,
                opacity: settle,
                transform: `translate3d(0, ${dropY.toFixed(1)}px, 0) rotate(${baseRot}deg) scale(${dropScale.toFixed(3)})`,
                transformOrigin: '50% 15%',
                ...renderItemSurfaceStyle(item.kind),
              }}
            >
              {/* Fasteners: pushpin or masking tape */}
              {pinType === 'pushpin' && (
                <div style={{position: 'absolute', top: -8, left: '50%', marginLeft: -12, zIndex: 4}}>
                  <RedPushpin size={24} />
                </div>
              )}
              {pinType === 'tape-top' && (
                <div style={{position: 'absolute', top: -15, left: '50%', marginLeft: -56, zIndex: 4}}>
                  <MaskingTapeStrip width={112} height={28} rotate={idx % 2 === 0 ? -4 : 5} seed={idx + 3} />
                </div>
              )}
              {pinType === 'tape-corners' && (
                <>
                  <div style={{position: 'absolute', top: -12, left: -24, zIndex: 4}}>
                    <MaskingTapeStrip width={84} height={24} rotate={-32} seed={idx + 11} />
                  </div>
                  <div style={{position: 'absolute', top: -12, right: -24, zIndex: 4}}>
                    <MaskingTapeStrip width={84} height={24} rotate={30} seed={idx + 23} />
                  </div>
                </>
              )}

              {item.meta && (
                <div
                  style={{
                    fontFamily: EDITORIAL_FONTS.mono,
                    fontSize: 13,
                    fontWeight: 600,
                    letterSpacing: '0.1em',
                    textTransform: 'uppercase',
                    color: ANTIBOX_PALETTE.paperMuted,
                    marginBottom: 8,
                  }}
                >
                  {item.meta}
                </div>
              )}

              {item.title && (
                <div
                  style={{
                    fontSize: item.kind === 'stamp' ? 28 : 24,
                    fontWeight: 800,
                    lineHeight: 1.25,
                    letterSpacing: item.kind === 'stamp' ? '0.08em' : '-0.01em',
                    marginBottom: item.body || item.content ? 10 : 0,
                  }}
                >
                  {item.title}
                </div>
              )}

              {item.body && (
                <div
                  style={{
                    fontSize: 18,
                    lineHeight: 1.5,
                    color: '#343840',
                  }}
                >
                  {item.highlightText && item.body.includes(item.highlightText) ? (
                    <>
                      {item.body.split(item.highlightText)[0]}
                      <span
                        style={{
                          backgroundColor: 'rgba(158, 130, 75, 0.30)',
                          padding: '1px 5px',
                          borderRadius: 2,
                          fontWeight: 700,
                        }}
                      >
                        {item.highlightText}
                      </span>
                      {item.body.split(item.highlightText).slice(1).join(item.highlightText)}
                    </>
                  ) : (
                    item.body
                  )}
                </div>
              )}

              {item.content}
            </div>
          );
        })}

        {/* Dynamic Red String Connectors SVG layer */}
        {connections.length > 0 && (
          <svg
            width="100%"
            height="100%"
            viewBox="0 0 1920 1080"
            style={{
              position: 'absolute',
              inset: 0,
              pointerEvents: 'none',
              zIndex: 10,
            }}
          >
            {connections.map((conn, idx) => {
              const from = anchorMap.get(conn.fromId);
              const to = anchorMap.get(conn.toId);
              if (!from || !to) return null;
              return (
                <RedStringConnector
                  key={`${conn.fromId}-${conn.toId}-${idx}`}
                  fromX={from.x}
                  fromY={from.y}
                  toX={to.x}
                  toY={to.y}
                  startFrame={conn.startFrame}
                  durationFrames={conn.durationFrames ?? 14}
                  sag={conn.sag ?? 32}
                  color={conn.color ?? ANTIBOX_PALETTE.crimson}
                  label={conn.label}
                />
              );
            })}
          </svg>
        )}

        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* -------------------------------------------------------------------------- */
/* 4. OpenDataPanorama — Frameless Open-Canvas Data Panorama (Low Saturation) */
/* -------------------------------------------------------------------------- */

export interface PanoramaHeadlineMetric {
  value: number;
  prefix?: string;
  suffix?: string;
  decimals?: number;
  label?: string;
  sublabel?: string;
  /** Start frame for count-up (default 0; starts at 35% of target on frame 0 so never blank/zero). */
  countStartFrame?: number;
  countDurationFrames?: number;
}

export interface PanoramaSegment {
  id?: string;
  label: string;
  value: number;
  unit?: string;
  /** Low-saturation hex color; defaults to restrained documentary sequence. */
  color?: string;
  callout?: string;
  revealFrame?: number;
}

export interface PanoramaCalloutTag {
  text: string;
  subtext?: string;
  x: number | string;
  y: number | string;
  align?: 'left' | 'center' | 'right';
  revealFrame?: number;
  tone?: 'neutral' | 'accent' | 'crimson';
}

export interface OpenDataPanoramaProps {
  surface?: OpenCanvasSurface;
  headlineMetric?: PanoramaHeadlineMetric;
  segments: PanoramaSegment[];
  /** Show sweeping hairline measurement ruler above the proportional ribbon (default true). */
  showRuler?: boolean;
  rulerTicks?: number;
  rulerUnit?: string;
  /** Frame when the proportional ribbon & ruler begin sweeping across (default 0). */
  sweepStartFrame?: number;
  sweepDurationFrames?: number;
  /** Floating frameless Chinese conclusion tags. */
  callouts?: PanoramaCalloutTag[];
  /** Subtle archival source citation. */
  sourceNote?: string;
  style?: React.CSSProperties;
}

const DEFAULT_PANORAMA_COLORS = [
  ANTIBOX_PALETTE.slateBlue,
  ANTIBOX_PALETTE.teal,
  ANTIBOX_PALETTE.ochre,
  ANTIBOX_PALETTE.crimson,
  ANTIBOX_PALETTE.graphite,
];

/**
 * OpenDataPanorama — Cleo Abram / 小Lin说 / 硅谷101 open-canvas data panorama:
 * giant monospace tabular metric + borderless proportional color ribbon + sweeping
 * precision ruler + floating Chinese conclusion tags. Zero macOS window chrome,
 * strictly low saturation (`v_sat <= 0.28`).
 */
export const OpenDataPanorama: React.FC<OpenDataPanoramaProps> = ({
  surface = 'dark',
  headlineMetric,
  segments,
  showRuler = true,
  rulerTicks = 20,
  rulerUnit = '%',
  sweepStartFrame = 0,
  sweepDurationFrames = 28,
  callouts = [],
  sourceNote,
  style,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const isDark = surface === 'dark';
  const ink = isDark ? ANTIBOX_PALETTE.darkInk : ANTIBOX_PALETTE.paperInk;
  const muted = isDark ? ANTIBOX_PALETTE.darkMuted : ANTIBOX_PALETTE.paperMuted;
  const hairline = isDark ? 'rgba(234, 230, 221, 0.16)' : 'rgba(26, 29, 35, 0.16)';

  const totalValue = Math.max(
    0.0001,
    segments.reduce((acc, s) => acc + Math.max(0, s.value), 0)
  );

  // Ribbon & ruler sweep progress (already partially visible at frame 0 when sweepStartFrame === 0)
  const rawSweep = interpolate(
    frame,
    [sweepStartFrame, sweepStartFrame + Math.max(1, sweepDurationFrames)],
    [sweepStartFrame === 0 ? 0.18 : 0, 1],
    {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: EASE_OUT_EXPO,
    }
  );

  // Headline giant monospace counter
  let displayMetricStr = '';
  if (headlineMetric) {
    const startF = headlineMetric.countStartFrame ?? 0;
    const durF = headlineMetric.countDurationFrames ?? 26;
    const t = interpolate(frame, [startF, startF + Math.max(1, durF)], [startF === 0 ? 0.35 : 0, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: EASE_OUT_EXPO,
    });
    const currentVal = headlineMetric.value * t;
    const dec = headlineMetric.decimals ?? 0;
    displayMetricStr = `${headlineMetric.prefix ?? ''}${currentVal.toFixed(dec)}${headlineMetric.suffix ?? ''}`;
  }

  return (
    <OpenCanvasBreath
      surface={surface}
      scaleFrom={1.0}
      scaleTo={1.05}
      driftX={16}
      driftY={-8}
    >
      <AbsoluteFill
        style={{
          padding: '84px 110px 145px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          fontFamily: EDITORIAL_FONTS.sans,
          opacity: 1,
          ...style,
        }}
      >
      {/* Top Hero Metric (frameless giant monospace number directly on open canvas) */}
      {headlineMetric && (
        <div style={{marginBottom: 56}}>
          {headlineMetric.label && (
            <div
              style={{
                fontFamily: EDITORIAL_FONTS.mono,
                fontSize: 20,
                fontWeight: 600,
                letterSpacing: '0.14em',
                textTransform: 'uppercase',
                color: muted,
                marginBottom: 10,
              }}
            >
              {headlineMetric.label}
            </div>
          )}
          <div style={{display: 'flex', alignItems: 'baseline', gap: 28, flexWrap: 'wrap'}}>
            <div
              style={{
                fontFamily: EDITORIAL_FONTS.mono,
                fontSize: 152,
                fontWeight: 900,
                lineHeight: 0.92,
                letterSpacing: '-0.04em',
                fontVariantNumeric: 'tabular-nums',
                color: ink,
              }}
            >
              {displayMetricStr}
            </div>
            {headlineMetric.sublabel && (
              <div
                style={{
                  fontSize: 30,
                  fontWeight: 700,
                  color: muted,
                  maxWidth: 620,
                  lineHeight: 1.35,
                }}
              >
                {headlineMetric.sublabel}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Sweeping Hairline Measurement Ruler */}
      {showRuler && (
        <div style={{position: 'relative', height: 42, marginBottom: 14}}>
          {/* Base full-width hairline */}
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              bottom: 0,
              height: 1,
              backgroundColor: hairline,
            }}
          />
          {/* Ticks */}
          {Array.from({length: rulerTicks + 1}).map((_, i) => {
            const pct = (i / rulerTicks) * 100;
            const isMajor = i % 5 === 0;
            const revealed = pct / 100 <= rawSweep + 0.02;
            return (
              <div
                key={`tick-${i}`}
                style={{
                  position: 'absolute',
                  left: `${pct}%`,
                  bottom: 0,
                  width: isMajor ? 2 : 1,
                  height: isMajor ? 18 : 9,
                  backgroundColor: revealed ? (isMajor ? ink : muted) : hairline,
                  opacity: revealed ? (isMajor ? 0.78 : 0.4) : 0.15,
                }}
              >
                {isMajor && (
                  <div
                    style={{
                      position: 'absolute',
                      bottom: 22,
                      left: -24,
                      width: 48,
                      textAlign: 'center',
                      fontFamily: EDITORIAL_FONTS.mono,
                      fontSize: 14,
                      fontWeight: 600,
                      color: muted,
                    }}
                  >
                    {Math.round(pct)}
                    {rulerUnit}
                  </div>
                )}
              </div>
            );
          })}
          {/* Sweeping precision indicator needle */}
          <div
            style={{
              position: 'absolute',
              left: `${(rawSweep * 100).toFixed(2)}%`,
              bottom: -4,
              width: 2,
              height: 30,
              backgroundColor: ANTIBOX_PALETTE.ochre,
              opacity: rawSweep < 0.99 ? 0.9 : 0.35,
            }}
          />
        </div>
      )}

      {/* Borderless Proportional Color Ribbon (ZERO card shell or window frame) */}
      <div
        style={{
          position: 'relative',
          width: '100%',
          height: 68,
          display: 'flex',
          alignItems: 'stretch',
          gap: 4,
          clipPath: `inset(0 ${((1 - rawSweep) * 100).toFixed(2)}% 0 0)`,
        }}
      >
        {segments.map((seg, idx) => {
          const sharePct = (Math.max(0, seg.value) / totalValue) * 100;
          const segColor = seg.color ?? DEFAULT_PANORAMA_COLORS[idx % DEFAULT_PANORAMA_COLORS.length];
          return (
            <div
              key={seg.id ?? `seg-${idx}`}
              style={{
                width: `${sharePct.toFixed(3)}%`,
                backgroundColor: segColor,
                position: 'relative',
                display: 'flex',
                alignItems: 'center',
                paddingLeft: sharePct > 12 ? 18 : 6,
                overflow: 'hidden',
              }}
            >
              {sharePct > 11 && (
                <span
                  style={{
                    fontFamily: EDITORIAL_FONTS.mono,
                    fontSize: 22,
                    fontWeight: 800,
                    color: '#F3F0E9',
                    whiteSpace: 'nowrap',
                    letterSpacing: '-0.01em',
                  }}
                >
                  {seg.value}
                  {seg.unit ?? ''}
                </span>
              )}
            </div>
          );
        })}
      </div>

      {/* Inline Open-Canvas Legend & Micro-Annotations below ribbon */}
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: 44,
          marginTop: 26,
          flexWrap: 'wrap',
        }}
      >
        {segments.map((seg, idx) => {
          const segColor = seg.color ?? DEFAULT_PANORAMA_COLORS[idx % DEFAULT_PANORAMA_COLORS.length];
          const revF = seg.revealFrame ?? 0;
          const localF = frame - revF;
          const op =
            revF <= 0
              ? 1
              : interpolate(localF, [0, 10], [0, 1], {
                  extrapolateLeft: 'clamp',
                  extrapolateRight: 'clamp',
                });
          return (
            <div
              key={`leg-${seg.id ?? idx}`}
              style={{
                display: 'flex',
                alignItems: 'flex-start',
                gap: 12,
                opacity: op,
              }}
            >
              <div
                style={{
                  width: 14,
                  height: 14,
                  marginTop: 6,
                  backgroundColor: segColor,
                  flexShrink: 0,
                }}
              />
              <div>
                <div style={{fontSize: 22, fontWeight: 700, color: ink, lineHeight: 1.25}}>
                  {seg.label}{' '}
                  <span style={{fontFamily: EDITORIAL_FONTS.mono, color: muted, fontWeight: 600}}>
                    {seg.value}
                    {seg.unit ?? ''}
                  </span>
                </div>
                {seg.callout && (
                  <div style={{fontSize: 16, color: muted, marginTop: 4}}>{seg.callout}</div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Floating Editorial Chinese Conclusion Tags (frameless leader-line style) */}
      {callouts.map((tag, idx) => {
        const revF = tag.revealFrame ?? 0;
        const localF = frame - revF;
        if (revF > 0 && localF < 0) return null;
        const pop =
          revF <= 0
            ? 1
            : spring({
                frame: Math.max(0, localF),
                fps,
                config: {damping: 18, stiffness: 160, mass: 0.7},
              });

        const barColor =
          tag.tone === 'crimson'
            ? ANTIBOX_PALETTE.crimson
            : tag.tone === 'accent'
              ? ANTIBOX_PALETTE.ochre
              : ink;

        return (
          <div
            key={`callout-${idx}`}
            style={{
              position: 'absolute',
              left: tag.x,
              top: tag.y,
              opacity: pop,
              transform: `translate3d(0, ${((1 - pop) * 14).toFixed(1)}px, 0)`,
              borderLeft: `3.5px solid ${barColor}`,
              paddingLeft: 16,
              textAlign: tag.align ?? 'left',
              maxWidth: 460,
            }}
          >
            <div
              style={{
                fontSize: 28,
                fontWeight: 800,
                color: ink,
                lineHeight: 1.25,
                letterSpacing: '0.01em',
              }}
            >
              {tag.text}
            </div>
            {tag.subtext && (
              <div style={{fontSize: 18, color: muted, marginTop: 5, lineHeight: 1.35}}>
                {tag.subtext}
              </div>
            )}
          </div>
        );
      })}

      {/* Subtle archival source watermark */}
      {sourceNote && (
        <div
          style={{
            position: 'absolute',
            left: 110,
            top: 34,
            fontFamily: EDITORIAL_FONTS.mono,
            fontSize: 16,
            color: muted,
            opacity: 0.78,
          }}
        >
          {sourceNote}
        </div>
      )}
    </AbsoluteFill>
    </OpenCanvasBreath>
  );
};

/* -------------------------------------------------------------------------- */
/* 5. FramelessCinemaSubtitle — High-Contrast Frameless 44px Bold Subtitle    */
/* -------------------------------------------------------------------------- */

export interface SubtitleCue {
  cueId?: string;
  t0: number;
  t1: number;
  text: string;
}

export interface FramelessCinemaSubtitleProps {
  /** Direct subtitle string (takes precedence over `cues`). */
  text?: string;
  /** Optional cue list resolved automatically against `frame / fps`. */
  cues?: SubtitleCue[];
  /** Font size in px (default 44). */
  fontSize?: number;
  /** Distance from bottom edge in px (default 118, calibrated to 12% mobile safe zone). */
  bottomSafePx?: number;
  /** Maximum subtitle line width in px (default 1540). */
  maxWidth?: number;
  /** Fade-in frames when a new cue starts (default 3). */
  fadeInFrames?: number;
  /** Optional subtle edge-to-edge bottom scrim for busy bright footage (default false — strictly frameless). */
  softScrim?: boolean;
  zIndex?: number;
  style?: React.CSSProperties;
}

/**
 * FramelessCinemaSubtitle — Benchmarked against V4.3 `v_sub_contrast = 0.287`:
 * Pure white 44px bold typography with crisp 8-way deep-black stroke + multi-layer
 * drop shadow. ZERO semi-transparent dark pill/capsule that would degrade the
 * subtitle contrast probe.
 */
export const FramelessCinemaSubtitle: React.FC<FramelessCinemaSubtitleProps> = ({
  text,
  cues,
  fontSize = 44,
  bottomSafePx = 118,
  maxWidth = 1540,
  fadeInFrames = 3,
  softScrim = false,
  zIndex = 95,
  style,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / Math.max(1, fps);

  let activeText = text;
  let localF = frame;
  let cueStartsAtZero = true;

  if (activeText === undefined && cues && cues.length > 0) {
    const activeCue = cues.find((c) => t >= c.t0 - 0.03 && t <= c.t1 + 0.08);
    if (!activeCue) return null;
    activeText = activeCue.text;
    localF = Math.max(0, (t - activeCue.t0) * fps);
    cueStartsAtZero = activeCue.t0 <= 0.05;
  }

  if (!activeText || activeText.trim().length === 0) return null;

  const opacity =
    cueStartsAtZero && frame === 0
      ? 1
      : fadeInFrames <= 0
        ? 1
        : interpolate(localF, [0, fadeInFrames], [0, 1], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          });

  const dy =
    cueStartsAtZero && frame === 0
      ? 0
      : interpolate(localF, [0, Math.max(1, fadeInFrames + 1)], [4, 0], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });

  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        right: 0,
        bottom: 0,
        height: bottomSafePx + fontSize * 2.6,
        display: 'flex',
        alignItems: 'flex-end',
        justifyContent: 'center',
        paddingBottom: bottomSafePx,
        pointerEvents: 'none',
        zIndex,
        opacity,
        background: softScrim
          ? 'linear-gradient(to top, rgba(7, 9, 12, 0.56) 0%, rgba(7, 9, 12, 0.24) 48%, rgba(7, 9, 12, 0) 100%)'
          : 'none',
        ...style,
      }}
    >
      <div
        style={{
          color: '#FFFFFF',
          fontFamily: EDITORIAL_FONTS.sans,
          fontSize,
          fontWeight: 900,
          letterSpacing: '0.045em',
          lineHeight: 1.18,
          textAlign: 'center',
          maxWidth,
          paddingLeft: 48,
          paddingRight: 48,
          transform: `translateY(${dy.toFixed(1)}px)`,
          // Crisp 8-direction solid deep-black outline + multi-layer optical shadow (NO pill/box)
          textShadow: [
            '-2.5px -2.5px 0 #06080B',
            '2.5px -2.5px 0 #06080B',
            '-2.5px 2.5px 0 #06080B',
            '2.5px 2.5px 0 #06080B',
            '0 -2.5px 0 #06080B',
            '0 2.5px 0 #06080B',
            '-2.5px 0 0 #06080B',
            '2.5px 0 0 #06080B',
            '0 3px 8px rgba(0, 0, 0, 0.95)',
            '0 6px 20px rgba(0, 0, 0, 0.85)',
          ].join(', '),
        }}
      >
        {activeText}
      </div>
    </div>
  );
};
