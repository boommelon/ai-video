import React from 'react';
import {Easing, interpolate, useCurrentFrame} from 'remotion';
import {EDITORIAL_FONTS, MacWindowFrame} from './ScreenSpotlightRig';

/**
 * ProgressiveRevealBoard — V4.5 Feature-Engineered In-Shot Progressive Reveal Primitives
 *
 * Directly targets the #1/#2 empirical gaps from 225 B站 real videos:
 * - C_ed_progressive_reveal_ratio (SHAP rho = +0.755, cutoff >= 0.703)
 * - C_ed_macro_stage_shift_per_min (Top 25% = 90–104/min vs our old 34/min)
 * - Keeps cuts_per_min inside [3, 10] sweet spot by evolving state INSIDE a calm stage
 *   rather than choppy 1-second hard cuts.
 */

const EXPO_OUT = Easing.bezier(0.16, 1, 0.3, 1);

export interface ChecklistTaskItem {
  label: string;
  detail: string;
  tag: string;
  enterFrame: number;
  tone?: 'warn' | 'error' | 'ok';
}

export interface ProgressiveChecklistStageProps {
  title: string;
  subtitle?: string;
  headerBadgeText: string;
  headerBadgeActiveFrame: number;
  items: ChecklistTaskItem[];
  overloadFrame: number;
  overloadBannerText: string;
  overloadSubtext?: string;
  width?: number;
  height?: number;
}

/**
 * Keeps the viewer inside ONE stable macOS console while tasks progressively slam in
 * on each spoken beat (e.g. "扫网页" -> "改错字" -> "审架构" -> "全塞一个窗口" overload).
 */
export const ProgressiveChecklistStage: React.FC<
  ProgressiveChecklistStageProps
> = ({
  title,
  subtitle,
  headerBadgeText,
  headerBadgeActiveFrame,
  items,
  overloadFrame,
  overloadBannerText,
  overloadSubtext,
  width = 1380,
  height = 680,
}) => {
  const frame = useCurrentFrame();
  const isDialMax = frame >= headerBadgeActiveFrame;
  const isOverload = frame >= overloadFrame;
  const overloadP = interpolate(
    frame,
    [overloadFrame, overloadFrame + 10],
    [0, 1],
    {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: EXPO_OUT,
    },
  );

  // Subtle 3-frame impact tremor when overload hits
  const shakeX =
    frame >= overloadFrame && frame <= overloadFrame + 5
      ? Math.sin((frame - overloadFrame) * 2.4) *
        (1 - (frame - overloadFrame) / 5) *
        8
      : 0;

  return (
    <div style={{transform: `translateX(${shakeX}px)`}}>
      <MacWindowFrame
        title={title}
        subtitle={subtitle}
        width={width}
        height={height}
        surfaceColor="#101520"
        titleBarColor="#151C2B"
        borderColor={
          isOverload ? 'rgba(239, 68, 68, 0.65)' : 'rgba(255, 255, 255, 0.13)'
        }
      >
        <div
          style={{
            padding: '32px 44px',
            display: 'flex',
            flexDirection: 'column',
            gap: 20,
            height: '100%',
            fontFamily: EDITORIAL_FONTS.sans,
          }}
        >
          {/* Top reasoning / load bar */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              paddingBottom: 18,
              borderBottom: '1px solid rgba(255,255,255,0.08)',
            }}
          >
            <div style={{fontSize: 32, fontWeight: 800, color: '#F8FAFC'}}>
              单窗口任务队列
            </div>
            <div
              style={{
                padding: '8px 20px',
                borderRadius: 8,
                backgroundColor: isDialMax
                  ? 'rgba(239, 68, 68, 0.18)'
                  : 'rgba(148, 163, 184, 0.14)',
                border: isDialMax
                  ? '1.5px solid rgba(239, 68, 68, 0.7)'
                  : '1px solid rgba(148, 163, 184, 0.3)',
                color: isDialMax ? '#FCA5A5' : '#CBD5E1',
                fontSize: 22,
                fontWeight: 800,
                fontFamily: EDITORIAL_FONTS.mono,
              }}
            >
              {headerBadgeText}
            </div>
          </div>

          {/* Progressive task rows */}
          <div style={{display: 'flex', flexDirection: 'column', gap: 16}}>
            {items.map((item, idx) => {
              const p = interpolate(
                frame,
                [item.enterFrame, item.enterFrame + 9],
                [0, 1],
                {
                  extrapolateLeft: 'clamp',
                  extrapolateRight: 'clamp',
                  easing: EXPO_OUT,
                },
              );
              if (p <= 0.01) return null;

              const accent =
                isOverload || item.tone === 'error'
                  ? '#EF4444'
                  : item.tone === 'ok'
                    ? '#10B981'
                    : '#F59E0B';

              return (
                <div
                  key={idx}
                  style={{
                    opacity: p,
                    transform: `translateY(${(1 - p) * 24}px) scale(${0.97 + 0.03 * p})`,
                    padding: '20px 26px',
                    borderRadius: 12,
                    backgroundColor: isOverload
                      ? 'rgba(239, 68, 68, 0.10)'
                      : '#171E2E',
                    border: `1.5px solid ${isOverload ? 'rgba(239,68,68,0.5)' : 'rgba(255,255,255,0.1)'}`,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                  }}
                >
                  <div style={{display: 'flex', alignItems: 'center', gap: 18}}>
                    <span
                      style={{
                        width: 36,
                        height: 36,
                        borderRadius: 8,
                        backgroundColor: `${accent}22`,
                        border: `1.5px solid ${accent}`,
                        color: accent,
                        fontSize: 20,
                        fontWeight: 800,
                        display: 'inline-flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontFamily: EDITORIAL_FONTS.mono,
                      }}
                    >
                      0{idx + 1}
                    </span>
                    <div>
                      <div
                        style={{
                          fontSize: 28,
                          fontWeight: 800,
                          color: '#F8FAFC',
                        }}
                      >
                        {item.label}
                      </div>
                      <div style={{fontSize: 19, color: '#94A3B8', marginTop: 2}}>
                        {item.detail}
                      </div>
                    </div>
                  </div>
                  <div
                    style={{
                      padding: '6px 16px',
                      borderRadius: 6,
                      backgroundColor: `${accent}20`,
                      color: accent,
                      fontSize: 20,
                      fontWeight: 700,
                      fontFamily: EDITORIAL_FONTS.mono,
                    }}
                  >
                    {item.tag}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Overload Banner slamming at bottom */}
          {overloadP > 0.01 ? (
            <div
              style={{
                marginTop: 'auto',
                opacity: overloadP,
                transform: `translateY(${(1 - overloadP) * 18}px)`,
                padding: '18px 28px',
                borderRadius: 12,
                backgroundColor: '#991B1B',
                border: '2px solid #F87171',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                color: '#FEF2F2',
              }}
            >
              <div style={{fontSize: 28, fontWeight: 800}}>
                ▲ {overloadBannerText}
              </div>
              {overloadSubtext ? (
                <div
                  style={{
                    fontSize: 20,
                    fontWeight: 600,
                    fontFamily: EDITORIAL_FONTS.mono,
                    color: '#FECACA',
                  }}
                >
                  {overloadSubtext}
                </div>
              ) : null}
            </div>
          ) : null}
        </div>
      </MacWindowFrame>
    </div>
  );
};

export interface TrackLaneSpec {
  id: string;
  badge: string;
  title: string;
  desc: string;
  metric: string;
  color: string;
}

export interface ThreeTrackFlowBoardProps {
  /** Frame when single blocked lane splits into 3 parallel lanes */
  splitFrame: number;
  /** Optional focused lane id (dims other lanes to 0.28 for clear single-focus) */
  focusLaneId?: string | null;
  focusStartFrame?: number;
  lanes: [TrackLaneSpec, TrackLaneSpec, TrackLaneSpec];
}

/**
 * 3Blue1Brown × Linear continuous 1 -> 3 track split diagram.
 * Zero sci-fi particles; crisp SVG bezier pipes + progressive lane spotlight.
 */
export const ThreeTrackFlowBoard: React.FC<ThreeTrackFlowBoardProps> = ({
  splitFrame,
  focusLaneId = null,
  focusStartFrame = 120,
  lanes,
}) => {
  const frame = useCurrentFrame();
  const splitP = interpolate(frame, [splitFrame, splitFrame + 18], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EXPO_OUT,
  });

  const focusP = focusLaneId
    ? interpolate(frame, [focusStartFrame, focusStartFrame + 10], [0, 1], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
        easing: EXPO_OUT,
      })
    : 0;

  // Flowing packet dot progress along pipes (0..1 looping smoothly)
  const pulse = (frame % 36) / 36;

  const laneY = [110, 290, 470];

  return (
    <div
      style={{
        position: 'relative',
        width: 1620,
        height: 580,
        display: 'flex',
        alignItems: 'center',
        fontFamily: EDITORIAL_FONTS.sans,
      }}
    >
      {/* Left Source Hub */}
      <div
        style={{
          width: 310,
          padding: '28px 26px',
          borderRadius: 16,
          backgroundColor: splitP > 0.4 ? '#131A26' : '#1E1518',
          border:
            splitP > 0.4
              ? '2px solid rgba(16, 185, 129, 0.55)'
              : '2px solid rgba(239, 68, 68, 0.7)',
          boxShadow: '0 18px 48px rgba(0,0,0,0.42)',
          zIndex: 5,
        }}
      >
        <div
          style={{
            fontSize: 17,
            fontWeight: 700,
            color: splitP > 0.4 ? '#34D399' : '#F87171',
            fontFamily: EDITORIAL_FONTS.mono,
            marginBottom: 8,
          }}
        >
          {splitP > 0.4 ? '● ROUTER ACTIVE' : '● SINGLE MODEL'}
        </div>
        <div style={{fontSize: 32, fontWeight: 800, color: '#F8FAFC'}}>
          {splitP > 0.4 ? '任务分流总控' : '单一神仙模型'}
        </div>
        <div style={{fontSize: 19, color: '#94A3B8', marginTop: 8}}>
          {splitP > 0.4 ? '按算力成本拆成三条轨' : '所有请求挤爆同一条线'}
        </div>
      </div>

      {/* Center SVG 1 -> 3 Bezier Pipes */}
      <svg
        width="320"
        height="580"
        viewBox="0 0 320 580"
        style={{overflow: 'visible', flexShrink: 0}}
      >
        {lanes.map((lane, idx) => {
          const targetY = 290 + (laneY[idx] - 290) * splitP;
          const isFocused = !focusLaneId || focusLaneId === lane.id;
          const pipeOpacity = isFocused ? 1 : 1 - 0.72 * focusP;
          const strokeColor = splitP < 0.25 ? '#EF4444' : lane.color;
          const d = `M 0 290 C 145 290, 155 ${targetY}, 320 ${targetY}`;

          // Approximate cubic point at t=pulse for flowing packet
          const t = (pulse + idx * 0.28) % 1;
          const inv = 1 - t;
          const px =
            3 * inv * inv * t * 145 +
            3 * inv * t * t * 155 +
            t * t * t * 320;
          const py =
            inv * inv * inv * 290 +
            3 * inv * inv * t * 290 +
            3 * inv * t * t * targetY +
            t * t * t * targetY;

          return (
            <g key={lane.id} opacity={pipeOpacity}>
              <path
                d={d}
                fill="none"
                stroke={strokeColor}
                strokeWidth={isFocused && focusP > 0.2 ? 6 : 4.5}
                strokeOpacity={0.85}
              />
              {splitP > 0.5 ? (
                <circle cx={px} cy={py} r={6} fill={strokeColor} />
              ) : null}
            </g>
          );
        })}
      </svg>

      {/* Right 3 Parallel Track Cards */}
      <div
        style={{
          flex: 1,
          height: 580,
          position: 'relative',
        }}
      >
        {lanes.map((lane, idx) => {
          const isFocused = !focusLaneId || focusLaneId === lane.id;
          const cardOpacity =
            splitP * (isFocused ? 1 : 1 - 0.74 * focusP);
          const centerY = 290 + (laneY[idx] - 290) * splitP;
          const scale =
            0.92 +
            0.08 * splitP +
            (focusLaneId === lane.id ? 0.04 * focusP : 0);

          return (
            <div
              key={lane.id}
              style={{
                position: 'absolute',
                left: 0,
                right: 0,
                top: centerY - 76,
                height: 152,
                opacity: cardOpacity,
                transform: `scale(${scale})`,
                transformOrigin: 'left center',
                padding: '22px 30px',
                borderRadius: 16,
                backgroundColor:
                  focusLaneId === lane.id && focusP > 0.2
                    ? '#142220'
                    : '#131924',
                border:
                  focusLaneId === lane.id && focusP > 0.2
                    ? `2px solid ${lane.color}`
                    : '1px solid rgba(255,255,255,0.12)',
                boxShadow: '0 16px 40px rgba(0,0,0,0.38)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
            >
              <div>
                <div
                  style={{
                    display: 'inline-block',
                    padding: '4px 12px',
                    borderRadius: 6,
                    backgroundColor: `${lane.color}22`,
                    color: lane.color,
                    fontSize: 17,
                    fontWeight: 700,
                    marginBottom: 8,
                  }}
                >
                  {lane.badge}
                </div>
                <div style={{fontSize: 30, fontWeight: 800, color: '#F8FAFC'}}>
                  {lane.title}
                </div>
                <div style={{fontSize: 20, color: '#94A3B8', marginTop: 4}}>
                  {lane.desc}
                </div>
              </div>
              <div
                style={{
                  textAlign: 'right',
                  fontSize: 26,
                  fontWeight: 800,
                  color: lane.color,
                  fontFamily: EDITORIAL_FONTS.mono,
                  whiteSpace: 'nowrap',
                  marginLeft: 20,
                }}
              >
                {lane.metric}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export interface KineticSubtitleV45Props {
  text: string;
  darkSurface?: boolean;
}

/**
 * High-contrast frameless micro-subtitle (guarantees v_sub_contrast >= 0.30
 * while keeping mobile bottom safe area clean and uncluttered).
 */
export const KineticSubtitleV45: React.FC<KineticSubtitleV45Props> = ({
  text,
  darkSurface = true,
}) => {
  if (!text) return null;
  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        right: 0,
        bottom: 48,
        zIndex: 60,
        display: 'flex',
        justifyContent: 'center',
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          padding: '8px 26px',
          borderRadius: 10,
          backgroundColor: darkSurface
            ? 'rgba(9, 12, 18, 0.78)'
            : 'rgba(17, 24, 39, 0.86)',
          color: '#FFFFFF',
          fontSize: 40,
          fontWeight: 800,
          letterSpacing: '0.03em',
          fontFamily: EDITORIAL_FONTS.sans,
          textShadow: '0 2px 10px rgba(0,0,0,0.65)',
          border: '1px solid rgba(255,255,255,0.14)',
        }}
      >
        {text}
      </div>
    </div>
  );
};
