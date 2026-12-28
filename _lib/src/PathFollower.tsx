/**
 * PathFollower.tsx — Cinema Path Evolution + Tangent Energy Head + Lagged Comet Trail
 * Built on @remotion/paths@4.0.547 + _lib/src/MotionPhysics.ts (100% stateless frame-pure).
 *
 * Prevents two notorious @remotion/paths pitfalls:
 * 1. `evolvePath(progress > 1)` retracting stroke backwards -> strictly clamped to [0, 1].
 * 2. `getTangentAtLength(path, 0)` returning `{x: 0, y: 0}` -> clamped to [eps, totalLen - eps].
 */
import React, {useId, useMemo} from 'react';
import {
  evolvePath,
  getLength,
  getPointAtLength,
  getSubpaths,
  getTangentAtLength,
} from '@remotion/paths';
import {lagged, velocityAt, type Point2D} from './MotionPhysics';

export type PathPose = {
  x: number;
  y: number;
  angleDeg: number;
};

/**
 * Non-linear asymmetric quartic S-curve for cinema stroke evolution:
 * Slow deliberate start -> high-velocity mid-flight (~2.25x+ avg speed) -> crisp damped stop.
 */
export const cinemaStrokeEase = (u: number): number => {
  const t = Math.max(0, Math.min(1, u));
  // Subtle asymmetric bias (peak velocity slightly before midpoint for energetic punch)
  const b = Math.pow(t, 0.92);
  return b < 0.5 ? 8 * b * b * b * b : 1 - Math.pow(-2 * b + 2, 4) / 2;
};

/**
 * Safe evolvePath wrapper: clamps progress to [0, 1] so spring overshoot never retracts the stroke.
 */
export const safeEvolvePath = (
  progress: number,
  path: string,
): {strokeDasharray: string; strokeDashoffset: number} => {
  const clamped = Math.max(0, Math.min(1, Number.isFinite(progress) ? progress : 0));
  return evolvePath(clamped, path);
};

/**
 * Safe point + tangent lookup that never returns null or `{0, 0}` horizontal-snap glitch at length=0.
 */
export const samplePoseAt = (
  path: string,
  totalLen: number,
  progress: number,
): PathPose => {
  if (!Number.isFinite(totalLen) || totalLen <= 1e-6) {
    const p0 = getPointAtLength(path, 0) ?? {x: 0, y: 0};
    return {x: p0.x, y: p0.y, angleDeg: 0};
  }
  const clamped = Math.max(0, Math.min(1, Number.isFinite(progress) ? progress : 0));
  const len = clamped * totalLen;
  const eps = Math.min(0.05, Math.max(1e-4, totalLen * 0.001));
  const safePtLen = Math.min(Math.max(0, len), Math.max(0, totalLen - 1e-4));
  const safeTanLen = Math.min(Math.max(eps, len), Math.max(eps, totalLen - eps));

  const pt = getPointAtLength(path, safePtLen) ?? {x: 0, y: 0};
  const tan = getTangentAtLength(path, safeTanLen) ?? {x: 1, y: 0};
  const angleDeg =
    tan.x === 0 && tan.y === 0 ? 0 : (Math.atan2(tan.y, tan.x) * 180) / Math.PI;
  return {x: pt.x, y: pt.y, angleDeg};
};

export type PathFollowerProps = {
  d: string;
  frame: number;
  startFrame: number;
  durationFrames: number;
  strokeColor?: string;
  glowColor?: string;
  strokeWidth?: number;
  /** Stagger in frames when `d` contains multiple `M` subpaths */
  subpathStaggerFrames?: number;
  showEnergyHead?: boolean;
  /** Head style: sharp arrowhead ('arrow') or glowing orb ('orb') */
  headStyle?: 'arrow' | 'orb';
  /** Trail rendering mode: 'full' (evolved full stroke) or 'comet' (gradient-fading traveling comet) */
  trailMode?: 'full' | 'comet';
  /** Comet tail length as fraction of path length (0.15..0.55, default 0.34) */
  cometTailFraction?: number;
  /** Custom easing curve (defaults to `cinemaStrokeEase`) */
  ease?: (u: number) => number;
};

const TAIL_OFFSETS = [1, 2, 3, 4, 5] as const;
const TAIL_OPACITIES = [0.55, 0.34, 0.2, 0.11, 0.05] as const;

export const PathFollower: React.FC<PathFollowerProps> = ({
  d,
  frame,
  startFrame,
  durationFrames,
  strokeColor = '#38BDF8',
  glowColor = '#7DD3FC',
  strokeWidth = 4,
  subpathStaggerFrames = 3,
  showEnergyHead = true,
  headStyle = 'arrow',
  trailMode = 'full',
  cometTailFraction = 0.34,
  ease = cinemaStrokeEase,
}) => {
  const autoId = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  // Pre-split subpaths & cache lengths ONCE (zero per-frame parse overhead)
  const subpaths = useMemo(() => {
    const raw = getSubpaths(d);
    const list = raw.length > 0 ? raw : [d];
    return list.map((sub) => ({
      d: sub,
      totalLen: getLength(sub),
    }));
  }, [d]);

  const safeDur = Math.max(1, durationFrames);

  return (
    <g>
      {subpaths.map((sub, idx) => {
        const localStart = startFrame + idx * subpathStaggerFrames;
        const progressAt = (f: number) => ease((f - localStart) / safeDur);

        const prog = progressAt(frame);
        if (prog <= 0.0005) return null;

        const safeProg = Math.min(1, Math.max(0, prog));
        const dash = safeEvolvePath(safeProg, sub.d);

        const posAt = (f: number): Point2D => {
          const p = samplePoseAt(sub.d, sub.totalLen, progressAt(f));
          return {x: p.x, y: p.y};
        };

        const headPose = samplePoseAt(sub.d, sub.totalLen, safeProg);
        const vel = velocityAt(posAt, frame, 0.5);
        // Stretch comet head along tangent proportional to instantaneous speed
        const stretchX = 1 + Math.min(1.6, vel.speed * 0.022);
        const headVisible = showEnergyHead && safeProg > 0.01 && safeProg < 0.995;

        // True gradient comet mode: traveling luminous segment that fades smoothly to 0 at tail
        if (trailMode === 'comet') {
          const tailFrac = Math.max(0.12, Math.min(0.6, cometTailFraction));
          const tailStartProg = Math.max(0, safeProg - tailFrac);
          const tailPose = samplePoseAt(sub.d, sub.totalLen, tailStartProg);
          const segLen = Math.max(1, (safeProg - tailStartProg) * sub.totalLen);
          const cometDash = {
            strokeDasharray: `${segLen.toFixed(1)} ${(sub.totalLen * 2).toFixed(1)}`,
            strokeDashoffset: -(tailStartProg * sub.totalLen),
          };
          const gradId = `pf-comet-${autoId}-${idx}`;
          const settledPulse =
            safeProg >= 0.995
              ? 0.28 + 0.14 * Math.sin((frame - localStart) * 0.22 + idx * 1.4)
              : 0;

          return (
            <g key={idx}>
              <defs>
                <linearGradient
                  id={gradId}
                  gradientUnits="userSpaceOnUse"
                  x1={tailPose.x}
                  y1={tailPose.y}
                  x2={headPose.x}
                  y2={headPose.y}
                >
                  <stop offset="0%" stopColor={glowColor} stopOpacity={0} />
                  <stop offset="45%" stopColor={glowColor} stopOpacity={0.55} />
                  <stop offset="82%" stopColor={strokeColor} stopOpacity={0.95} />
                  <stop offset="100%" stopColor="#FFFFFF" stopOpacity={1} />
                </linearGradient>
              </defs>

              {safeProg < 0.995 ? (
                <>
                  {/* Wide soft optical comet bloom */}
                  <path
                    d={sub.d}
                    fill="none"
                    stroke={`url(#${gradId})`}
                    strokeWidth={strokeWidth * 3.2}
                    strokeOpacity={0.34}
                    strokeLinecap="round"
                    {...cometDash}
                  />
                  {/* Razor-bright tapered gradient comet core */}
                  <path
                    d={sub.d}
                    fill="none"
                    stroke={`url(#${gradId})`}
                    strokeWidth={strokeWidth * 1.15}
                    strokeLinecap="round"
                    {...cometDash}
                  />
                  {/* Luminous energy head orb + elongated optical flare */}
                  {showEnergyHead && safeProg > 0.01 && (
                    <g
                      transform={`translate(${headPose.x.toFixed(1)}, ${headPose.y.toFixed(1)}) rotate(${headPose.angleDeg.toFixed(1)}) scale(${stretchX.toFixed(2)}, 1)`}
                    >
                      <ellipse
                        cx={0}
                        cy={0}
                        rx={strokeWidth * 3.4}
                        ry={strokeWidth * 1.5}
                        fill={glowColor}
                        opacity={0.48}
                      />
                      <ellipse
                        cx={0}
                        cy={0}
                        rx={strokeWidth * 1.8}
                        ry={strokeWidth * 0.85}
                        fill="#FFFFFF"
                        opacity={0.96}
                      />
                    </g>
                  )}
                </>
              ) : (
                /* After arrival: graceful subtle breathing energy shimmer along locked lane (never dead white line) */
                <path
                  d={sub.d}
                  fill="none"
                  stroke={glowColor}
                  strokeWidth={strokeWidth * 0.9}
                  strokeOpacity={settledPulse}
                  strokeLinecap="round"
                />
              )}
            </g>
          );
        }

        return (
          <g key={idx}>
            {/* Zero-filter optical glow: wide translucent under-stroke (no Chromium blur cache thrash) */}
            <path
              d={sub.d}
              fill="none"
              stroke={glowColor}
              strokeWidth={strokeWidth * 3.0}
              strokeOpacity={0.22}
              strokeLinecap="round"
              strokeLinejoin="round"
              {...dash}
            />
            {/* Crisp core stroke */}
            <path
              d={sub.d}
              fill="none"
              stroke={strokeColor}
              strokeWidth={strokeWidth}
              strokeLinecap="round"
              strokeLinejoin="round"
              {...dash}
            />
            {/* 5-stage exponential decay comet tail via MotionPhysics.lagged() */}
            {headVisible &&
              TAIL_OFFSETS.map((lag, tIdx) => {
                const lp = lagged(progressAt, frame, lag);
                if (lp <= 0.005) return null;
                const pose = samplePoseAt(sub.d, sub.totalLen, lp);
                const r = Math.max(1.5, strokeWidth * (1.15 - tIdx * 0.18));
                return (
                  <circle
                    key={lag}
                    cx={pose.x}
                    cy={pose.y}
                    r={r}
                    fill={glowColor}
                    opacity={TAIL_OPACITIES[tIdx]}
                  />
                );
              })}
            {/* Tangent-aligned energy head / arrowhead */}
            {headVisible && (
              <g
                transform={`translate(${headPose.x.toFixed(1)}, ${headPose.y.toFixed(1)}) rotate(${headPose.angleDeg.toFixed(1)}) scale(${stretchX.toFixed(2)}, 1)`}
              >
                <ellipse
                  cx={0}
                  cy={0}
                  rx={strokeWidth * 2.4}
                  ry={strokeWidth * 1.1}
                  fill={glowColor}
                  opacity={0.45}
                />
                {headStyle === 'orb' ? (
                  <circle cx={0} cy={0} r={strokeWidth * 1.15} fill="#FFFFFF" />
                ) : (
                  <polygon
                    points={`${strokeWidth * 2.2},0 ${-strokeWidth * 1.2},${-strokeWidth * 0.9} ${-strokeWidth * 0.5},0 ${-strokeWidth * 1.2},${strokeWidth * 0.9}`}
                    fill="#FFFFFF"
                  />
                )}
              </g>
            )}
          </g>
        );
      })}
    </g>
  );
};
