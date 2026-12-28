import React from 'react';
import {Easing, interpolate, useCurrentFrame} from 'remotion';
import {EDITORIAL_FONTS} from './ScreenSpotlightRig';

/**
 * EditorialFlowSplit — V4.5 Bob同学 / 汤姆CC / 陈总 / Kurzgesagt / Polymatter
 * Formula Cards, High-Contrast Split Comparison, and Tabular-Nums Metric Cards.
 *
 * Calibrated from REAL_HITS_VFX_FORENSICS_LOCAL & REAL_HITS_VFX_TAXONOMY:
 * - Zero sci-fi particles; crisp 2D geometry + single semantic accent color
 * - Strict `font-variant-numeric: tabular-nums` so rolling numbers never jitter horizontally
 * - `clip-path: inset(...)` smooth split reveal with restrained VS center badge
 */

const EXPO_OUT = Easing.bezier(0.16, 1, 0.3, 1);

export interface FormulaTerm {
  label: string;
  sublabel?: string;
  operatorAfter?: '+' | '=' | '→';
  highlight?: boolean;
}

export interface DashedFormulaCardProps {
  terms: FormulaTerm[];
  startFrame?: number;
  staggerFrames?: number;
  accentColor?: string;
  dark?: boolean;
}

/**
 * Bob同学_ style crisp dashed-border formula strip (`[主节点] + [备节点] = [零中断接力]`).
 * Instant cognitive clarity in <2 seconds.
 */
export const DashedFormulaCard: React.FC<DashedFormulaCardProps> = ({
  terms,
  startFrame = 0,
  staggerFrames = 7,
  accentColor = '#10B981',
  dark = true,
}) => {
  const frame = useCurrentFrame();

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 20,
        fontFamily: EDITORIAL_FONTS.sans,
      }}
    >
      {terms.map((term, idx) => {
        const t0 = startFrame + idx * staggerFrames;
        const p = interpolate(frame, [t0, t0 + 10], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
          easing: EXPO_OUT,
        });
        const isHi = Boolean(term.highlight);

        return (
          <React.Fragment key={idx}>
            <div
              style={{
                opacity: p,
                transform: `translateY(${(1 - p) * 16}px) scale(${0.95 + 0.05 * p})`,
                padding: '20px 34px',
                borderRadius: 14,
                border: isHi
                  ? `2.5px solid ${accentColor}`
                  : dark
                    ? '2px dashed rgba(226, 232, 240, 0.36)'
                    : '2px dashed rgba(26, 29, 36, 0.42)',
                backgroundColor: isHi
                  ? dark
                    ? 'rgba(16, 185, 129, 0.16)'
                    : 'rgba(16, 185, 129, 0.12)'
                  : dark
                    ? 'rgba(255, 255, 255, 0.04)'
                    : '#FFFFFF',
                textAlign: 'center',
                minWidth: 230,
              }}
            >
              <div
                style={{
                  fontSize: 32,
                  fontWeight: 800,
                  color: isHi
                    ? accentColor
                    : dark
                      ? '#F8FAFC'
                      : '#111827',
                  lineHeight: 1.25,
                }}
              >
                {term.label}
              </div>
              {term.sublabel ? (
                <div
                  style={{
                    marginTop: 6,
                    fontSize: 18,
                    fontWeight: 500,
                    color: dark ? '#94A3B8' : '#64748B',
                  }}
                >
                  {term.sublabel}
                </div>
              ) : null}
            </div>

            {term.operatorAfter ? (
              <div
                style={{
                  opacity: p,
                  fontSize: 40,
                  fontWeight: 800,
                  color: dark ? 'rgba(148, 163, 184, 0.85)' : '#475569',
                  padding: '0 4px',
                }}
              >
                {term.operatorAfter}
              </div>
            ) : null}
          </React.Fragment>
        );
      })}
    </div>
  );
};

export interface TabularMetricProps {
  label: string;
  fromValue: number;
  toValue: number;
  unit?: string;
  decimals?: number;
  startFrame: number;
  durationFrames?: number;
  accentColor?: string;
  dark?: boolean;
}

/**
 * Magazine-grade rolling metric strictly using `font-variant-numeric: tabular-nums`
 * so digits never jitter horizontally during count-up/count-down.
 */
export const TabularMetric: React.FC<TabularMetricProps> = ({
  label,
  fromValue,
  toValue,
  unit = '',
  decimals = 0,
  startFrame,
  durationFrames = 20,
  accentColor = '#10B981',
  dark = true,
}) => {
  const frame = useCurrentFrame();
  const p = interpolate(
    frame,
    [startFrame, startFrame + durationFrames],
    [0, 1],
    {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: EXPO_OUT,
    },
  );
  const current = fromValue + (toValue - fromValue) * p;
  const formatted =
    decimals > 0 ? current.toFixed(decimals) : Math.round(current).toString();

  return (
    <div style={{fontFamily: EDITORIAL_FONTS.sans}}>
      <div
        style={{
          fontSize: 20,
          fontWeight: 600,
          color: dark ? '#94A3B8' : '#64748B',
          marginBottom: 6,
        }}
      >
        {label}
      </div>
      <div
        style={{
          display: 'flex',
          alignItems: 'baseline',
          gap: 8,
        }}
      >
        <span
          style={{
            fontSize: 72,
            fontWeight: 900,
            lineHeight: 1.05,
            color: accentColor,
            fontFamily: EDITORIAL_FONTS.mono,
            fontVariantNumeric: 'tabular-nums',
            letterSpacing: '-0.02em',
          }}
        >
          {formatted}
        </span>
        {unit ? (
          <span
            style={{
              fontSize: 26,
              fontWeight: 700,
              color: dark ? '#CBD5E1' : '#334155',
            }}
          >
            {unit}
          </span>
        ) : null}
      </div>
    </div>
  );
};

export interface SplitCompareSide {
  badge: string;
  title: string;
  metrics: {
    label: string;
    from: number;
    to: number;
    unit: string;
    decimals?: number;
  }[];
  bullets: string[];
}

export interface EditorialSplitCompareProps {
  left: SplitCompareSide;
  right: SplitCompareSide;
  revealStartFrame?: number;
  centerLabel?: string;
}

/**
 * Kurzgesagt / Vox / Polymatter high-contrast left/right split comparison.
 * Left: desaturated cool-gray/muted-red ("Before / Old").
 * Right: crisp deep-emerald dark card ("After / Automated") wiping smoothly via clip-path.
 */
export const EditorialSplitCompare: React.FC<EditorialSplitCompareProps> = ({
  left,
  right,
  revealStartFrame = 14,
  centerLabel = 'VS',
}) => {
  const frame = useCurrentFrame();
  const rightReveal = interpolate(
    frame,
    [revealStartFrame, revealStartFrame + 16],
    [0, 100],
    {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: EXPO_OUT,
    },
  );
  const badgeScale = interpolate(
    frame,
    [revealStartFrame + 6, revealStartFrame + 16],
    [0.6, 1],
    {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: EXPO_OUT,
    },
  );

  return (
    <div
      style={{
        position: 'relative',
        width: '100%',
        height: 468,
        borderRadius: 18,
        overflow: 'hidden',
        border: '1px solid rgba(255,255,255,0.12)',
        boxShadow: '0 24px 60px rgba(0,0,0,0.45)',
        display: 'flex',
        fontFamily: EDITORIAL_FONTS.sans,
      }}
    >
      {/* Left Side — Old / Traditional (desaturated slate + muted red accent) */}
      <div
        style={{
          flex: 1,
          backgroundColor: '#16181F',
          padding: '38px 76px 38px 56px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
        }}
      >
        <div>
          <span
            style={{
              display: 'inline-block',
              padding: '6px 16px',
              borderRadius: 6,
              backgroundColor: 'rgba(229, 72, 77, 0.16)',
              border: '1px solid rgba(229, 72, 77, 0.45)',
              color: '#F87171',
              fontSize: 20,
              fontWeight: 700,
              marginBottom: 16,
            }}
          >
            {left.badge}
          </span>
          <div
            style={{
              fontSize: 38,
              fontWeight: 800,
              color: '#CBD5E1',
              marginBottom: 30,
            }}
          >
            {left.title}
          </div>
          <div style={{display: 'flex', justifyContent: 'space-between', maxWidth: 500}}>
            {left.metrics.map((m, idx) => (
              <TabularMetric
                key={idx}
                label={m.label}
                fromValue={m.from}
                toValue={m.to}
                unit={m.unit}
                decimals={m.decimals}
                startFrame={6}
                accentColor="#E5484D"
                dark
              />
            ))}
          </div>
        </div>

        <div style={{display: 'flex', flexDirection: 'column', gap: 12}}>
          {left.bullets.map((b, i) => (
            <div
              key={i}
              style={{
                fontSize: 23,
                color: '#94A3B8',
                display: 'flex',
                alignItems: 'center',
                gap: 10,
              }}
            >
              <span style={{color: '#E5484D', fontWeight: 800}}>✕</span>
              <span>{b}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Right Side — Automated / New (crisp deep emerald accent, clip-path reveal) */}
      <div
        style={{
          flex: 1,
          backgroundColor: '#0E1A18',
          padding: '38px 56px 38px 82px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          borderLeft: '1px solid rgba(16, 185, 129, 0.3)',
          clipPath: `inset(0 ${100 - rightReveal}% 0 0)`,
        }}
      >
        <div>
          <span
            style={{
              display: 'inline-block',
              padding: '6px 16px',
              borderRadius: 6,
              backgroundColor: 'rgba(16, 185, 129, 0.18)',
              border: '1px solid rgba(16, 185, 129, 0.5)',
              color: '#34D399',
              fontSize: 20,
              fontWeight: 700,
              marginBottom: 16,
            }}
          >
            {right.badge}
          </span>
          <div
            style={{
              fontSize: 38,
              fontWeight: 800,
              color: '#F8FAFC',
              marginBottom: 30,
            }}
          >
            {right.title}
          </div>
          <div style={{display: 'flex', justifyContent: 'space-between', maxWidth: 500}}>
            {right.metrics.map((m, idx) => (
              <TabularMetric
                key={idx}
                label={m.label}
                fromValue={m.from}
                toValue={m.to}
                unit={m.unit}
                decimals={m.decimals}
                startFrame={revealStartFrame + 6}
                accentColor="#10B981"
                dark
              />
            ))}
          </div>
        </div>

        <div style={{display: 'flex', flexDirection: 'column', gap: 12}}>
          {right.bullets.map((b, i) => (
            <div
              key={i}
              style={{
                fontSize: 23,
                color: '#E2E8F0',
                fontWeight: 500,
                display: 'flex',
                alignItems: 'center',
                gap: 10,
              }}
            >
              <span style={{color: '#10B981', fontWeight: 800}}>✓</span>
              <span>{b}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Center hairline divider + restrained VS pill */}
      <div
        style={{
          position: 'absolute',
          left: '50%',
          top: 0,
          bottom: 0,
          width: 2,
          backgroundColor: 'rgba(255,255,255,0.16)',
          transform: 'translateX(-1px)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <div
          style={{
            width: 58,
            height: 58,
            borderRadius: '50%',
            backgroundColor: '#0D1017',
            border: '2px solid rgba(255,255,255,0.28)',
            color: '#F8FAFC',
            fontSize: 20,
            fontWeight: 800,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            transform: `scale(${badgeScale})`,
            boxShadow: '0 8px 24px rgba(0,0,0,0.5)',
          }}
        >
          {centerLabel}
        </div>
      </div>
    </div>
  );
};
