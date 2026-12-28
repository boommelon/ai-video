import React from 'react';
import {Easing, interpolate, useCurrentFrame} from 'remotion';
import {velocityAt} from './MotionPhysics';

/**
 * ScreenSpotlightRig — V4.5 A-Line High-Credibility UI & Screen Showcase Engine
 *
 * Calibrated from REAL_HITS_VFX_TAXONOMY & REAL_HITS_VFX_FORENSICS_LOCAL:
 * - Screen Studio / Linear / Vercel / 差评君 / Bob同学 aesthetic
 * - 90% calm dark micro-grid & whitespace + 8% tactile glass/macOS chrome + 2% crisp focus accent
 * - Zero sci-fi neon, zero cartoonish bounce, 100% Remotion frame-deterministic
 */

export const EDITORIAL_FONTS = {
  sans: '"Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", sans-serif',
  serif: '"Noto Serif CJK SC", "Songti SC", Georgia, serif',
  mono: '"Noto Sans Mono CJK SC", "Liberation Mono", "DejaVu Sans Mono", monospace',
};

const FAST_OUT_LONG_BRAKE = Easing.bezier(0.22, 1, 0.36, 1);

export interface DarkGridStageProps {
  children: React.ReactNode;
  backgroundColor?: string;
  gridColor?: string;
  gridSize?: number;
  sourceLabel?: string;
  accentGlowColor?: string;
}

/**
 * Clean dark carbon micro-grid desk (汤姆CC / Linear / Vercel style)
 * with optional top-left editorial source watermark (*来源 ...).
 */
export const DarkGridStage: React.FC<DarkGridStageProps> = ({
  children,
  backgroundColor = '#0D1017',
  gridColor = 'rgba(255, 255, 255, 0.042)',
  gridSize = 36,
  sourceLabel,
  accentGlowColor = 'rgba(16, 185, 129, 0.06)',
}) => {
  return (
    <div
      style={{
        position: 'relative',
        width: '100%',
        height: '100%',
        backgroundColor,
        overflow: 'hidden',
        fontFamily: EDITORIAL_FONTS.sans,
      }}
    >
      {/* Hairline micro-grid */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundImage: `linear-gradient(to right, ${gridColor} 1px, transparent 1px), linear-gradient(to bottom, ${gridColor} 1px, transparent 1px)`,
          backgroundSize: `${gridSize}px ${gridSize}px`,
        }}
      />
      {/* Ultra-subtle radial studio overhead ambient light (restrained, never neon) */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background: `radial-gradient(ellipse 70% 55% at 50% 35%, ${accentGlowColor} 0%, transparent 72%), radial-gradient(ellipse 90% 90% at 50% 50%, transparent 55%, rgba(0,0,0,0.45) 100%)`,
          pointerEvents: 'none',
        }}
      />
      {children}
      {sourceLabel ? <SourceWatermark label={sourceLabel} dark /> : null}
    </div>
  );
};

export interface SourceWatermarkProps {
  label: string;
  dark?: boolean;
}

/**
 * 差评君 / Vox style restrained top-left source attribution pill.
 */
export const SourceWatermark: React.FC<SourceWatermarkProps> = ({
  label,
  dark = true,
}) => {
  return (
    <div
      style={{
        position: 'absolute',
        top: 28,
        left: 36,
        zIndex: 40,
        display: 'inline-flex',
        alignItems: 'center',
        gap: 8,
        padding: '6px 14px',
        borderRadius: 6,
        backgroundColor: dark
          ? 'rgba(15, 20, 28, 0.78)'
          : 'rgba(247, 244, 236, 0.88)',
        border: dark
          ? '1px solid rgba(255,255,255,0.12)'
          : '1px solid rgba(20,24,31,0.14)',
        color: dark ? 'rgba(226, 232, 240, 0.85)' : 'rgba(30, 35, 45, 0.82)',
        fontSize: 18,
        fontWeight: 500,
        letterSpacing: '0.02em',
        fontFamily: EDITORIAL_FONTS.sans,
      }}
    >
      <span
        style={{
          width: 6,
          height: 6,
          borderRadius: '50%',
          backgroundColor: dark ? '#10B981' : '#D97706',
        }}
      />
      <span>{label}</span>
    </div>
  );
};

export interface MacWindowFrameProps {
  title: string;
  subtitle?: string;
  width: number;
  height: number;
  children: React.ReactNode;
  sheenStartFrame?: number;
  surfaceColor?: string;
  borderColor?: string;
  titleBarColor?: string;
}

/**
 * Crisp macOS window frame with muted traffic lights, 1px inner highlight,
 * multi-layer diffused shadow, and restrained 15-deg Linear-style specular sheen.
 */
export const MacWindowFrame: React.FC<MacWindowFrameProps> = ({
  title,
  subtitle,
  width,
  height,
  children,
  sheenStartFrame = 4,
  surfaceColor = '#111622',
  borderColor = 'rgba(255, 255, 255, 0.13)',
  titleBarColor = '#161C2A',
}) => {
  const frame = useCurrentFrame();
  const sheenProgress = interpolate(
    frame,
    [sheenStartFrame, sheenStartFrame + 16],
    [-0.35, 1.35],
    {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: FAST_OUT_LONG_BRAKE,
    },
  );
  const showSheen = frame >= sheenStartFrame && frame <= sheenStartFrame + 18;

  return (
    <div
      style={{
        position: 'relative',
        width,
        height,
        borderRadius: 16,
        backgroundColor: surfaceColor,
        border: `1px solid ${borderColor}`,
        boxShadow:
          '0 28px 70px rgba(0, 0, 0, 0.58), 0 8px 24px rgba(0, 0, 0, 0.36), inset 0 1px 0 rgba(255, 255, 255, 0.14)',
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      {/* Title bar */}
      <div
        style={{
          height: 46,
          minHeight: 46,
          backgroundColor: titleBarColor,
          borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '0 18px',
        }}
      >
        <div style={{display: 'flex', alignItems: 'center', gap: 9}}>
          <span
            style={{
              width: 12,
              height: 12,
              borderRadius: '50%',
              backgroundColor: 'rgba(255, 95, 86, 0.72)',
            }}
          />
          <span
            style={{
              width: 12,
              height: 12,
              borderRadius: '50%',
              backgroundColor: 'rgba(255, 189, 46, 0.72)',
            }}
          />
          <span
            style={{
              width: 12,
              height: 12,
              borderRadius: '50%',
              backgroundColor: 'rgba(39, 201, 63, 0.72)',
            }}
          />
        </div>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            color: 'rgba(226, 232, 240, 0.82)',
            fontSize: 16,
            fontWeight: 500,
            fontFamily: EDITORIAL_FONTS.mono,
          }}
        >
          <span>{title}</span>
          {subtitle ? (
            <span
              style={{
                padding: '2px 8px',
                borderRadius: 4,
                backgroundColor: 'rgba(255,255,255,0.06)',
                color: 'rgba(148, 163, 184, 0.9)',
                fontSize: 13,
              }}
            >
              {subtitle}
            </span>
          ) : null}
        </div>
        <div style={{width: 54}} />
      </div>

      {/* Window viewport */}
      <div style={{position: 'relative', flex: 1, overflow: 'hidden'}}>
        {children}
      </div>

      {/* Restrained 15-deg Linear specular sheen */}
      {showSheen ? (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            pointerEvents: 'none',
            background: `linear-gradient(105deg, transparent ${(sheenProgress - 0.14) * 100}%, rgba(255,255,255,0.085) ${sheenProgress * 100}%, transparent ${(sheenProgress + 0.14) * 100}%)`,
          }}
        />
      ) : null}
    </div>
  );
};

export interface CursorSpotlightKeyframe {
  frame: number;
  /** Normalized cursor X inside window (0..1) */
  x: number;
  /** Normalized cursor Y inside window (0..1) */
  y: number;
  /** Camera zoom factor (1.0 = full window, 1.55..2.0 = spotlight close-up) */
  zoom: number;
  /** Whether a tactile click happens on this keyframe */
  click?: boolean;
}

export interface ScreenSpotlightRigProps {
  title: string;
  subtitle?: string;
  windowWidth?: number;
  windowHeight?: number;
  keyframes: CursorSpotlightKeyframe[];
  sourceLabel?: string;
  /** Restrained 2.5D tilt in degrees (default 3.5) */
  tiltDeg?: number;
  children: React.ReactNode;
  /** Optional callouts rendered in stage space (never blurred by zoom) */
  overlay?: React.ReactNode;
}

const sampleSpotlightState = (
  keyframes: CursorSpotlightKeyframe[],
  frame: number,
): {x: number; y: number; zoom: number; clickAge: number} => {
  if (keyframes.length === 0) {
    return {x: 0.5, y: 0.5, zoom: 1, clickAge: 999};
  }
  const sorted = [...keyframes].sort((a, b) => a.frame - b.frame);
  if (frame <= sorted[0].frame) {
    return {
      x: sorted[0].x,
      y: sorted[0].y,
      zoom: sorted[0].zoom,
      clickAge: sorted[0].click && frame === sorted[0].frame ? 0 : 999,
    };
  }
  const last = sorted[sorted.length - 1];
  if (frame >= last.frame) {
    const lastClick = [...sorted].reverse().find((k) => k.click && k.frame <= frame);
    return {
      x: last.x,
      y: last.y,
      zoom: last.zoom,
      clickAge: lastClick ? frame - lastClick.frame : 999,
    };
  }

  let idx = 0;
  for (let i = 0; i < sorted.length - 1; i++) {
    if (frame >= sorted[i].frame && frame <= sorted[i + 1].frame) {
      idx = i;
      break;
    }
  }
  const a = sorted[idx];
  const b = sorted[idx + 1];
  const span = Math.max(1, b.frame - a.frame);
  const rawT = (frame - a.frame) / span;
  const eased = FAST_OUT_LONG_BRAKE(Math.max(0, Math.min(1, rawT)));

  // Slight human Bezier arc offset on X/Y so cursor never moves on a robotic straight ruler
  const arcLift = Math.sin(Math.PI * eased) * 0.025 * (b.x >= a.x ? -1 : 1);

  const lastClick = [...sorted].reverse().find((k) => k.click && k.frame <= frame);
  return {
    x: a.x + (b.x - a.x) * eased,
    y: a.y + (b.y - a.y) * eased + arcLift,
    zoom: a.zoom + (b.zoom - a.zoom) * eased,
    clickAge: lastClick ? frame - lastClick.frame : 999,
  };
};

/**
 * Screen Studio / Linear style spotlight rig:
 * Smooth human Bezier cursor -> tactile click ring -> anchor-locked smooth zoom
 * -> restrained 2.5D tilt -> non-focus radial dimming.
 */
export const ScreenSpotlightRig: React.FC<ScreenSpotlightRigProps> = ({
  title,
  subtitle,
  windowWidth = 1480,
  windowHeight = 820,
  keyframes,
  sourceLabel,
  tiltDeg = 3.2,
  children,
  overlay,
}) => {
  const frame = useCurrentFrame();
  const state = sampleSpotlightState(keyframes, frame);

  // Entrance settle (high damping, zero bounce)
  const enterProgress = interpolate(frame, [0, 14], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: FAST_OUT_LONG_BRAKE,
  });

  // Compute cursor velocity for subtle directional stretch
  const vel = velocityAt(
    (f) => {
      const s = sampleSpotlightState(keyframes, f);
      return {x: s.x * windowWidth, y: s.y * windowHeight};
    },
    frame,
    0.5,
  );
  const cursorStretch = Math.min(1.12, 1 + vel.speed * 0.0022);

  // Camera pan so zoomed focus point stays comfortably inside viewport (never clipped on right edge)
  const zoomDelta = Math.max(0, state.zoom - 1);
  const focusOffsetX = (0.5 - state.x) * windowWidth * zoomDelta * 0.96;
  const focusOffsetY = (0.5 - state.y) * windowHeight * zoomDelta * 0.86;

  // Restrained 2.5D perspective tilt that relaxes slightly as we zoom in
  const activeTiltY =
    interpolate(state.x, [0, 1], [tiltDeg, -tiltDeg], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    }) * Math.max(0.25, 1 - zoomDelta * 0.55);
  const activeTiltX =
    interpolate(state.y, [0, 1], [-tiltDeg * 0.5, tiltDeg * 0.5], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    }) * Math.max(0.25, 1 - zoomDelta * 0.55);

  // Click ring & micro-press animation
  const clickActive = state.clickAge >= 0 && state.clickAge <= 14;
  const clickRingScale = clickActive
    ? interpolate(state.clickAge, [0, 14], [0.4, 2.3], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
        easing: FAST_OUT_LONG_BRAKE,
      })
    : 0;
  const clickRingOpacity = clickActive
    ? interpolate(state.clickAge, [0, 3, 14], [0.85, 0.65, 0], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      })
    : 0;
  const cursorPressScale =
    state.clickAge >= 0 && state.clickAge <= 4
      ? interpolate(state.clickAge, [0, 2, 4], [1, 0.86, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        })
      : 1;

  // Spotlight radial mask opacity when zoomed in
  const dimOpacity = interpolate(state.zoom, [1.05, 1.5], [0, 0.52], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  const cursorPxX = state.x * windowWidth;
  const cursorPxY = state.y * (windowHeight - 46);

  // Fade out top-left watermark during deep zoom so it never collides with zoomed UI headlines
  const watermarkOpacity = interpolate(state.zoom, [1.12, 1.32], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <DarkGridStage sourceLabel={watermarkOpacity > 0.05 ? sourceLabel : undefined}>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          perspective: 1800,
        }}
      >
        <div
          style={{
            opacity: enterProgress,
            transform: `translate3d(${focusOffsetX}px, ${focusOffsetY + (1 - enterProgress) * 28}px, 0) scale(${state.zoom * (0.96 + 0.04 * enterProgress)}) rotateY(${activeTiltY}deg) rotateX(${activeTiltX}deg)`,
            transformOrigin: 'center center',
          }}
        >
          <MacWindowFrame
            title={title}
            subtitle={subtitle}
            width={windowWidth}
            height={windowHeight}
          >
            {children}

            {/* Spotlight dim overlay keeping focus region crystal clear */}
            {dimOpacity > 0.01 ? (
              <div
                style={{
                  position: 'absolute',
                  inset: 0,
                  pointerEvents: 'none',
                  background: `radial-gradient(circle 280px at ${cursorPxX}px ${cursorPxY}px, transparent 0%, transparent 56%, rgba(8, 11, 17, ${dimOpacity}) 100%)`,
                }}
              />
            ) : null}

            {/* Tactile click ring */}
            {clickActive ? (
              <div
                style={{
                  position: 'absolute',
                  left: cursorPxX - 24,
                  top: cursorPxY - 24,
                  width: 48,
                  height: 48,
                  borderRadius: '50%',
                  border: '2.5px solid #10B981',
                  backgroundColor: 'rgba(16, 185, 129, 0.14)',
                  opacity: clickRingOpacity,
                  transform: `scale(${clickRingScale})`,
                  pointerEvents: 'none',
                }}
              />
            ) : null}

            {/* High-precision macOS-style vector cursor */}
            <div
              style={{
                position: 'absolute',
                left: cursorPxX,
                top: cursorPxY,
                pointerEvents: 'none',
                transform: `scale(${cursorPressScale}) scaleX(${cursorStretch})`,
                transformOrigin: '0 0',
                filter: 'drop-shadow(0 4px 10px rgba(0,0,0,0.55))',
                zIndex: 30,
              }}
            >
              <svg width="30" height="36" viewBox="0 0 24 28" fill="none">
                <path
                  d="M2.5 2L2.5 22.8L8.1 17.6L12.3 25.8L15.6 24.1L11.5 16L19.5 16L2.5 2Z"
                  fill="#0B0E14"
                  stroke="#FFFFFF"
                  strokeWidth="2.1"
                  strokeLinejoin="round"
                />
              </svg>
            </div>
          </MacWindowFrame>
        </div>
      </div>
      {overlay}
    </DarkGridStage>
  );
};

export interface HighlightCalloutTagProps {
  text: string;
  subtext?: string;
  x: number;
  y: number;
  enterFrame?: number;
  accentColor?: string;
  textColor?: string;
}

/**
 * 差评君 / 俯仰观照 style crisp Chinese highlight callout sticker
 * pinned in stage space for instant readability on mobile screens.
 */
export const HighlightCalloutTag: React.FC<HighlightCalloutTagProps> = ({
  text,
  subtext,
  x,
  y,
  enterFrame = 0,
  accentColor = '#2563EB',
  textColor = '#FFFFFF',
}) => {
  const frame = useCurrentFrame();
  const p = interpolate(frame, [enterFrame, enterFrame + 10], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: FAST_OUT_LONG_BRAKE,
  });

  if (p <= 0.01) return null;

  return (
    <div
      style={{
        position: 'absolute',
        left: x,
        top: y,
        zIndex: 45,
        opacity: p,
        transform: `translateY(${(1 - p) * 14}px) scale(${0.96 + 0.04 * p})`,
        backgroundColor: accentColor,
        color: textColor,
        padding: '12px 22px',
        borderRadius: 10,
        boxShadow: '0 14px 36px rgba(0,0,0,0.45)',
        border: '1px solid rgba(255,255,255,0.22)',
        fontFamily: EDITORIAL_FONTS.sans,
      }}
    >
      <div style={{fontSize: 28, fontWeight: 700, lineHeight: 1.25}}>{text}</div>
      {subtext ? (
        <div
          style={{
            fontSize: 18,
            fontWeight: 500,
            opacity: 0.9,
            marginTop: 4,
          }}
        >
          {subtext}
        </div>
      ) : null}
    </div>
  );
};
