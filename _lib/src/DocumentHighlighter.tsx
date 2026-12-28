import React from 'react';
import {Easing, interpolate, useCurrentFrame} from 'remotion';
import {quantizeFrame} from './MotionPhysics';
import {EDITORIAL_FONTS, SourceWatermark} from './ScreenSpotlightRig';

/**
 * DocumentHighlighter — V4.5 Vox / Johnny Harris / 陈总样片 Evidence & Highlighter Kit
 *
 * Calibrated from REAL_HITS_VFX_FORENSICS_LOCAL & REAL_HITS_VFX_TAXONOMY:
 * - Warm archival paper cards tilted -1.5° to +2° with thick white framing & soft contact shadow
 * - TRUE `mix-blend-mode: multiply` organic highlighter with SVG feTurbulence felt-tip edges
 *   (text stays 100% razor-sharp underneath — never covered by an opaque rectangle!)
 * - 12fps quantized handcrafted SVG curved arrows, red emphasis circles, and prohibited badges
 */

const EXPO_OUT = Easing.bezier(0.16, 1, 0.3, 1);

export interface EditorialPaperStageProps {
  children: React.ReactNode;
  backgroundColor?: string;
  sourceLabel?: string;
  /** Subtle slow push-in drift (1.0 -> 1.05) across the shot */
  slowDrift?: boolean;
  totalFrames?: number;
}

export const EditorialPaperStage: React.FC<EditorialPaperStageProps> = ({
  children,
  backgroundColor = '#EFEAE0',
  sourceLabel,
  slowDrift = true,
  totalFrames = 135,
}) => {
  const frame = useCurrentFrame();
  const driftScale = slowDrift
    ? interpolate(frame, [0, totalFrames], [1, 1.045], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      })
    : 1;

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
      {/* Subtle archival paper dot grain & soft vignette */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundImage:
            'radial-gradient(rgba(30, 26, 20, 0.045) 1px, transparent 0)',
          backgroundSize: '20px 20px',
          pointerEvents: 'none',
        }}
      />
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background:
            'radial-gradient(ellipse 85% 85% at 50% 48%, transparent 55%, rgba(45, 36, 24, 0.12) 100%)',
          pointerEvents: 'none',
        }}
      />
      <div
        style={{
          position: 'relative',
          width: '100%',
          height: '100%',
          transform: `scale(${driftScale})`,
          transformOrigin: 'center center',
        }}
      >
        {children}
      </div>
      {sourceLabel ? <SourceWatermark label={sourceLabel} dark={false} /> : null}
    </div>
  );
};

export interface EvidencePaperCardProps {
  publication: string;
  docDate?: string;
  headline: string;
  children: React.ReactNode;
  footerSource?: string;
  width?: number;
  tiltDeg?: number;
  enterFrame?: number;
  accentRuleColor?: string;
}

/**
 * Tilted archival document / financial report / error notice card
 * (陈总样片 / Vox / 差评君 proof-first framing).
 */
export const EvidencePaperCard: React.FC<EvidencePaperCardProps> = ({
  publication,
  docDate,
  headline,
  children,
  footerSource,
  width = 1120,
  tiltDeg = -1.4,
  enterFrame = 0,
  accentRuleColor = '#C83E37',
}) => {
  const frame = useCurrentFrame();
  const p = interpolate(frame, [enterFrame, enterFrame + 12], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EXPO_OUT,
  });

  return (
    <div
      style={{
        width,
        backgroundColor: '#FAF7F0',
        border: '8px solid #FFFFFF',
        borderRadius: 4,
        boxShadow:
          '0 28px 65px rgba(32, 24, 15, 0.18), 0 6px 18px rgba(32, 24, 15, 0.10)',
        padding: '34px 44px 30px',
        color: '#1A1D24',
        opacity: p,
        transform: `translateY(${(1 - p) * 26}px) rotate(${tiltDeg}deg) scale(${0.97 + 0.03 * p})`,
        transformOrigin: 'center center',
      }}
    >
      {/* Editorial red top rule + publication header */}
      <div
        style={{
          borderTop: `4px solid ${accentRuleColor}`,
          paddingTop: 14,
          marginBottom: 18,
          display: 'flex',
          alignItems: 'baseline',
          justifyContent: 'space-between',
        }}
      >
        <span
          style={{
            fontSize: 20,
            fontWeight: 700,
            letterSpacing: '0.06em',
            color: accentRuleColor,
          }}
        >
          {publication}
        </span>
        {docDate ? (
          <span
            style={{
              fontSize: 17,
              color: '#6B7280',
              fontFamily: EDITORIAL_FONTS.mono,
            }}
          >
            {docDate}
          </span>
        ) : null}
      </div>

      {/* Document Headline */}
      <div
        style={{
          fontSize: 44,
          fontWeight: 800,
          lineHeight: 1.3,
          color: '#111827',
          marginBottom: 24,
          fontFamily: EDITORIAL_FONTS.serif,
        }}
      >
        {headline}
      </div>

      {/* Document Body */}
      <div style={{fontSize: 31, lineHeight: 1.72, color: '#272E3B'}}>
        {children}
      </div>

      {/* Bottom Data Source */}
      {footerSource ? (
        <div
          style={{
            marginTop: 24,
            paddingTop: 14,
            borderTop: '1px solid rgba(26, 29, 36, 0.12)',
            fontSize: 16,
            color: '#6B7280',
            display: 'flex',
            justifyContent: 'space-between',
          }}
        >
          <span>{footerSource}</span>
          <span style={{fontFamily: EDITORIAL_FONTS.mono}}>VERIFIED RECORD</span>
        </div>
      ) : null}
    </div>
  );
};

export interface OrganicHighlighterProps {
  children: React.ReactNode;
  startFrame: number;
  durationFrames?: number;
  color?: string;
  filterId?: string;
}

/**
 * TRUE `mix-blend-mode: multiply` felt-tip highlighter sweep with
 * subtle 12fps SVG feTurbulence edge so text underneath stays 100% crisp.
 */
export const OrganicHighlighter: React.FC<OrganicHighlighterProps> = ({
  children,
  startFrame,
  durationFrames = 11,
  color = '#FFE055',
  filterId = 'v45-felt-highlight',
}) => {
  const frame = useCurrentFrame();
  const sweep = interpolate(
    frame,
    [startFrame, startFrame + durationFrames],
    [0, 100],
    {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: EXPO_OUT,
    },
  );
  // 12fps subtle organic felt-tip jitter
  const qSeed = (quantizeFrame(frame, 3) % 5) + 1;

  return (
    <span
      style={{
        position: 'relative',
        display: 'inline-block',
        padding: '0 6px',
        fontWeight: 700,
        color: '#111827',
        isolation: 'isolate',
      }}
    >
      {/* Inline SVG filter for organic marker edges */}
      <svg
        width="0"
        height="0"
        style={{position: 'absolute', pointerEvents: 'none'}}
      >
        <defs>
          <filter id={filterId} x="-4%" y="-15%" width="108%" height="130%">
            <feTurbulence
              type="fractalNoise"
              baseFrequency="0.045 0.14"
              numOctaves={2}
              seed={qSeed}
              result="noise"
            />
            <feDisplacementMap
              in="SourceGraphic"
              in2="noise"
              scale={2.4}
              xChannelSelector="R"
              yChannelSelector="G"
            />
          </filter>
        </defs>
      </svg>

      {/* Text layer */}
      <span style={{position: 'relative', zIndex: 1}}>{children}</span>

      {/* Multiply highlighter ink sweeping left-to-right */}
      <span
        style={{
          position: 'absolute',
          left: -2,
          right: -2,
          bottom: 2,
          height: '78%',
          backgroundColor: color,
          mixBlendMode: 'multiply',
          clipPath: `inset(0 ${100 - sweep}% 0 0 round 3px)`,
          filter: `url(#${filterId})`,
          zIndex: 2,
          pointerEvents: 'none',
        }}
      />
    </span>
  );
};

export interface HandCurvedArrowProps {
  x: number;
  y: number;
  width?: number;
  height?: number;
  startFrame: number;
  durationFrames?: number;
  color?: string;
  flipX?: boolean;
  /** 'curve-up' (default) or 'curve-down-left' (label at top-right, arrow sweeps down-left to target) */
  variant?: 'curve-up' | 'curve-down-left';
  label?: string;
}

/**
 * Vox-style bright yellow/vermilion hand-drawn curved pointer arrow
 * with 12fps posterized cadence and stroke-dashoffset draw-on.
 */
export const HandCurvedArrow: React.FC<HandCurvedArrowProps> = ({
  x,
  y,
  width = 210,
  height = 130,
  startFrame,
  durationFrames = 14,
  color = '#D97706',
  flipX = false,
  variant = 'curve-up',
  label,
}) => {
  const frame = useCurrentFrame();
  const qFrame = quantizeFrame(frame, 2);
  const progress = interpolate(
    qFrame,
    [startFrame, startFrame + durationFrames],
    [0, 1],
    {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: EXPO_OUT,
    },
  );
  if (progress <= 0.01) return null;

  const isDownLeft = variant === 'curve-down-left';
  const pathLen = 380;
  const labelOpacity = interpolate(
    frame,
    [startFrame, startFrame + Math.max(4, Math.floor(durationFrames * 0.45))],
    [0, 1],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
  );

  return (
    <div
      style={{
        position: 'absolute',
        left: x,
        top: y,
        zIndex: 35,
        pointerEvents: 'none',
      }}
    >
      {isDownLeft && label ? (
        <div
          style={{
            position: 'absolute',
            left: width - 52,
            top: -18,
            opacity: labelOpacity,
            backgroundColor: color,
            color: '#FFFFFF',
            padding: '8px 18px',
            borderRadius: 7,
            fontSize: 24,
            fontWeight: 800,
            whiteSpace: 'nowrap',
            boxShadow: '0 8px 20px rgba(0,0,0,0.18)',
          }}
        >
          {label}
        </div>
      ) : null}

      <svg
        width={width}
        height={height}
        viewBox={isDownLeft ? '0 0 220 260' : '0 0 210 130'}
        fill="none"
        style={{transform: !isDownLeft && flipX ? 'scaleX(-1)' : undefined}}
      >
        {isDownLeft ? (
          <>
            <path
              d="M 188 18 C 192 128, 134 205, 24 236"
              stroke={color}
              strokeWidth="6.5"
              strokeLinecap="round"
              strokeDasharray={pathLen}
              strokeDashoffset={pathLen * (1 - progress)}
            />
            <path
              d="M 54 214 L 20 237 L 58 250"
              stroke={color}
              strokeWidth="6.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeDasharray={110}
              strokeDashoffset={110 * (1 - Math.max(0, (progress - 0.65) / 0.35))}
            />
          </>
        ) : (
          <>
            <path
              d="M 16 108 C 52 38, 128 18, 188 46"
              stroke={color}
              strokeWidth="6.5"
              strokeLinecap="round"
              strokeDasharray={pathLen}
              strokeDashoffset={pathLen * (1 - progress)}
            />
            <path
              d="M 162 24 L 192 47 L 158 64"
              stroke={color}
              strokeWidth="6.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeDasharray={110}
              strokeDashoffset={110 * (1 - Math.max(0, (progress - 0.6) / 0.4))}
            />
          </>
        )}
      </svg>

      {!isDownLeft && label ? (
        <div
          style={{
            position: 'absolute',
            left: flipX ? width - 190 : 0,
            top: height - 12,
            opacity: labelOpacity,
            backgroundColor: color,
            color: '#FFFFFF',
            padding: '7px 16px',
            borderRadius: 6,
            fontSize: 22,
            fontWeight: 700,
            whiteSpace: 'nowrap',
            boxShadow: '0 8px 20px rgba(0,0,0,0.18)',
          }}
        >
          {label}
        </div>
      ) : null}
    </div>
  );
};

export interface ProhibitedBadgeProps {
  label: string;
  startFrame: number;
  color?: string;
}

/**
 * 陈总样片 style action-blocked badge (e.g. "手动重登 ×", "换台 ×").
 */
export const ProhibitedBadge: React.FC<ProhibitedBadgeProps> = ({
  label,
  startFrame,
  color = '#DC2626',
}) => {
  const frame = useCurrentFrame();
  const p = interpolate(frame, [startFrame, startFrame + 8], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EXPO_OUT,
  });
  if (p <= 0.01) return null;

  return (
    <div
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 12,
        padding: '12px 26px',
        borderRadius: 10,
        backgroundColor: 'rgba(220, 38, 38, 0.10)',
        border: `2.5px solid ${color}`,
        color,
        fontSize: 28,
        fontWeight: 800,
        opacity: p,
        transform: `scale(${1.12 - 0.12 * p})`,
      }}
    >
      <span>{label}</span>
      <span
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          justifyContent: 'center',
          width: 26,
          height: 26,
          borderRadius: '50%',
          backgroundColor: color,
          color: '#FFFFFF',
          fontSize: 18,
          fontWeight: 900,
        }}
      >
        ✕
      </span>
    </div>
  );
};
