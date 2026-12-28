/**
 * AnimationCraft.tsx — Disney 12-Principles Expressive Animation Engine for Remotion.
 *
 * 100% stateless & frame-pure (zero Math.random(), zero CSS transitions/keyframes).
 * Every helper works cleanly with concurrent/out-of-order Remotion frame rendering.
 *
 * Solves the #1 flaw of AI/code videos ("stiff geometric shapes sliding linearly"):
 *  1. Volume-preserving squash & stretch (`squashStretch`, `impactSquash`)
 *  2. 4-phase anticipation -> launch -> overshoot -> damped settle (`anticipationPunch`)
 *  3. Pure-function actor hit-stop (`hitStopFrame`) without slowing down media playback
 *  4. Hand-drawn 12fps "on twos" line boil (`InkBoilWrap`)
 *  5. Velocity-aligned ghost smear trail (`SmearTrail`)
 *  6. Articulated 7-mood character actor with gaze tracking, blinking & contact shadow (`ExpressiveActor`)
 *  7. Grounded contact shadow (`GroundShadow`), multi-plane depth stage (`ParallaxDiorama`),
 *     and beat-aware dolly/dutch-tilt camera rig (`DynamicCameraRig`)
 */
import React, {useId} from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import {dampedSettle, quantizeFrame, velocityAt, type Point2D} from './MotionPhysics';
import {detHash} from './CinemaTransitions';

/* -------------------------------------------------------------------------- */
/* Core Scalar & Spring Curves                                                */
/* -------------------------------------------------------------------------- */

export const clampVal = (v: number, lo = 0, hi = 1): number =>
  Math.max(lo, Math.min(hi, v));

export const lerpVal = (a: number, b: number, t: number): number => a + (b - a) * t;

export const smoothstepVal = (edge0: number, edge1: number, x: number): number => {
  const u = clampVal((x - edge0) / Math.max(1e-6, edge1 - edge0), 0, 1);
  return u * u * (3 - 2 * u);
};

export const easeOutBack = (u: number, overshoot = 1.70158): number => {
  const t = clampVal(u, 0, 1) - 1;
  return 1 + (overshoot + 1) * t * t * t + overshoot * t * t;
};

export const easeOutExpoFast = (u: number): number => {
  const t = clampVal(u, 0, 1);
  return t >= 1 ? 1 : 1 - Math.pow(2, -10 * t);
};

/**
 * Closed-form second-order damped harmonic step response (0 -> overshoot -> 1).
 */
export const secondOrderSpring = (
  t: number,
  options?: {freq?: number; damping?: number},
): number => {
  if (t <= 0) return 0;
  const freq = options?.freq ?? 2.6;
  const damping = options?.damping ?? 6.8;
  const omega = 2 * Math.PI * freq;
  return 1 - Math.exp(-damping * t) * (Math.cos(omega * t) + (damping / omega) * Math.sin(omega * t));
};

/**
 * 4-phase Disney action curve:
 *   [0 .. antEnd]       : Anticipation pullback (dips to -pullback)
 *   [antEnd .. snapEnd] : High-velocity launch straight past target to (1 + overshoot)
 *   [snapEnd .. 1]      : Crisp damped settle into 1.0
 */
export const anticipationPunch = (
  u: number,
  options?: {antEnd?: number; snapEnd?: number; pullback?: number; overshoot?: number},
): number => {
  const t = clampVal(u, 0, 1);
  const antEnd = options?.antEnd ?? 0.22;
  const snapEnd = options?.snapEnd ?? 0.56;
  const pullback = options?.pullback ?? 0.18;
  const overshoot = options?.overshoot ?? 0.16;

  if (t <= 0) return 0;
  if (t >= 1) return 1;

  if (t < antEnd) {
    const p = t / Math.max(1e-5, antEnd);
    return -pullback * Math.sin(p * Math.PI * 0.5) * Math.sin(p * Math.PI * 0.85);
  }
  if (t < snapEnd) {
    const p = (t - antEnd) / Math.max(1e-5, snapEnd - antEnd);
    const start = -pullback * Math.sin(Math.PI * 0.85);
    const eased = 1 - Math.pow(1 - p, 3);
    return lerpVal(start, 1 + overshoot, eased);
  }
  const p = (t - snapEnd) / Math.max(1e-5, 1 - snapEnd);
  return 1 + overshoot * Math.exp(-p * 5.2) * Math.cos(p * Math.PI * 1.9);
};

/**
 * Rhythmic staggered pop entry for lists, blocks, dominoes, or words.
 */
export const staggerPop = (
  frame: number,
  startFrame: number,
  index: number,
  stepFrames = 4,
  fps = 30,
  options?: {freq?: number; damping?: number},
): number => {
  const dt = (frame - (startFrame + index * stepFrames)) / Math.max(1, fps);
  return secondOrderSpring(dt, {freq: options?.freq ?? 3.1, damping: options?.damping ?? 7.8});
};

/* -------------------------------------------------------------------------- */
/* Volume-Preserving Squash & Stretch                                         */
/* -------------------------------------------------------------------------- */

export type Scale2D = {sx: number; sy: number; angleDeg: number};

/**
 * Velocity-driven squash & stretch conserving area (`sx * sy === 1`).
 */
export const squashStretch = (
  vx: number,
  vy: number,
  maxDeform = 0.28,
  speedNorm = 32,
): Scale2D => {
  const speed = Math.hypot(vx, vy);
  if (speed < 0.05) return {sx: 1, sy: 1, angleDeg: 0};
  const amt = clampVal(speed / Math.max(1, speedNorm), 0, 1) * maxDeform;
  const sx = 1 + amt;
  const sy = 1 / sx; // exact area conservation
  return {sx, sy, angleDeg: (Math.atan2(vy, vx) * 180) / Math.PI};
};

/**
 * Impact squash pulse (flattens vertically and widens horizontally right on landing/hit,
 * then rings back to 1.0 with underdamped oscillation). `sx * sy === 1`.
 */
export const impactSquash = (
  dtSec: number,
  strength = 0.34,
  decay = 9.5,
  freq = 4.2,
): {sx: number; sy: number} => {
  if (dtSec < 0 || dtSec > 1.5) return {sx: 1, sy: 1};
  const squash = strength * Math.exp(-decay * dtSec) * Math.cos(2 * Math.PI * freq * dtSec);
  const sy = clampVal(1 - squash, 0.58, 1.42);
  const sx = 1 / sy;
  return {sx, sy};
};

/* -------------------------------------------------------------------------- */
/* Pure-Function Hit-Stop (Tactile Actor Impact Freeze)                       */
/* -------------------------------------------------------------------------- */

export type HitStopEvent = {
  /** Frame index where impact occurs. */
  atFrame: number;
  /** Number of frames actor physics pauses (recommended 2..4). */
  holdFrames?: number;
};

/**
 * Maps real frame index -> frozen simulation frame index for tactile hit-stop punches.
 * Use ONLY for procedural actor/prop collisions (NOT for slowing down live-action clips!).
 * Camera shake, shock rings, and particles should keep running on real `frame`.
 */
export const hitStopFrame = (frame: number, events: HitStopEvent[]): number => {
  let held = 0;
  for (let i = 0; i < events.length; i++) {
    const at = events[i].atFrame;
    const hold = Math.max(0, events[i].holdFrames ?? 3);
    if (frame <= at) break;
    if (frame <= at + hold) {
      return frame - (frame - at) - held;
    }
    held += hold;
  }
  return Math.max(0, frame - held);
};

/* -------------------------------------------------------------------------- */
/* Idle Living Breath (No Dead Frozen Actors!)                                */
/* -------------------------------------------------------------------------- */

export const livingBreath = (
  tSec: number,
  rateHz = 0.55,
  amp = 0.032,
  phase = 0,
): {sx: number; sy: number; dy: number; tiltDeg: number} => {
  const s = Math.sin(2 * Math.PI * rateHz * tSec + phase);
  const c = Math.cos(2 * Math.PI * rateHz * tSec * 0.72 + phase * 1.3);
  const sy = 1 + s * amp;
  return {
    sx: 1 / sy,
    sy,
    dy: -s * amp * 42,
    tiltDeg: c * 1.6,
  };
};

/* -------------------------------------------------------------------------- */
/* 12fps Hand-Drawn Ink Boil ("On Twos" Tactile Edge Life)                    */
/* -------------------------------------------------------------------------- */

export interface InkBoilWrapProps {
  /** Boil cadence in fps (default 10 for organic handmade feel). */
  cadenceFps?: number;
  /** Displacement scale in px (keep subtle: 1.5..4.0). */
  strength?: number;
  /** Noise frequency (lower = wavier ink, higher = rough paper tooth). */
  frequency?: number;
  /** Optional explicit frame override. */
  frameOverride?: number;
  style?: React.CSSProperties;
  children: React.ReactNode;
}

export const InkBoilWrap: React.FC<InkBoilWrapProps> = ({
  cadenceFps = 10,
  strength = 2.2,
  frequency = 0.038,
  frameOverride,
  style,
  children,
}) => {
  const ctxFrame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const filterId = `ink-boil-${uid}`;
  const frame = frameOverride ?? ctxFrame;
  const step = Math.max(1, Math.round(fps / Math.max(1, cadenceFps)));
  const q = quantizeFrame(frame, step);
  const seed = (Math.abs(Math.floor(q / step)) % 31) + 1;

  if (strength <= 0.05) {
    return <div style={style}>{children}</div>;
  }

  return (
    <div style={{position: 'relative', ...style}}>
      <svg
        width={0}
        height={0}
        aria-hidden="true"
        style={{position: 'absolute', width: 0, height: 0, pointerEvents: 'none'}}
      >
        <defs>
          <filter id={filterId} x="-8%" y="-8%" width="116%" height="116%">
            <feTurbulence
              type="fractalNoise"
              baseFrequency={frequency}
              numOctaves="2"
              seed={seed}
              result="boilNoise"
            />
            <feDisplacementMap
              in="SourceGraphic"
              in2="boilNoise"
              scale={strength}
              xChannelSelector="R"
              yChannelSelector="G"
            />
          </filter>
        </defs>
      </svg>
      <div style={{filter: `url(#${filterId})`}}>{children}</div>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* SmearTrail — Velocity-Aligned Ghost Echo / Comic Motion Smear              */
/* -------------------------------------------------------------------------- */

export interface SmearTrailProps {
  posAt: (f: number) => Point2D;
  frame: number;
  count?: number;
  lagStep?: number;
  radius: number;
  color: string;
  outlineColor?: string;
  minSpeed?: number;
  opacityScale?: number;
}

export const SmearTrail: React.FC<SmearTrailProps> = ({
  posAt,
  frame,
  count = 5,
  lagStep = 0.75,
  radius,
  color,
  outlineColor,
  minSpeed = 3.5,
  opacityScale = 0.48,
}) => {
  const vel = velocityAt(posAt, frame, 0.5);
  if (vel.speed < minSpeed) return null;

  const nodes: React.ReactNode[] = [];
  for (let i = count; i >= 1; i--) {
    const p = posAt(frame - i * lagStep);
    const ratio = 1 - i / (count + 1);
    const r = Math.max(2, radius * (0.42 + ratio * 0.52));
    const stretch = 1 + Math.min(1.15, vel.speed * 0.025) * ratio;
    const op = opacityScale * ratio * ratio;
    nodes.push(
      <ellipse
        key={i}
        cx={p.x}
        cy={p.y}
        rx={r * stretch}
        ry={r * (1 / Math.sqrt(stretch))}
        fill={color}
        stroke={outlineColor}
        strokeWidth={outlineColor ? 2 : 0}
        opacity={op}
        transform={`rotate(${((vel.direction * 180) / Math.PI).toFixed(1)} ${p.x.toFixed(1)} ${p.y.toFixed(1)})`}
      />,
    );
  }
  return <g pointerEvents="none">{nodes}</g>;
};

/* -------------------------------------------------------------------------- */
/* GroundShadow — Physically Grounded Contact Shadow                          */
/* -------------------------------------------------------------------------- */

export const GroundShadow: React.FC<{
  cx: number;
  cy: number;
  baseRx: number;
  baseRy?: number;
  elevationPx?: number;
  color?: string;
  maxOpacity?: number;
}> = ({
  cx,
  cy,
  baseRx,
  baseRy,
  elevationPx = 0,
  color = '#141210',
  maxOpacity = 0.28,
}) => {
  const elev = Math.max(0, elevationPx);
  const scale = 1 / (1 + elev * 0.0042);
  const op = maxOpacity * Math.pow(scale, 1.35);
  const ry = (baseRy ?? baseRx * 0.22) * (0.75 + 0.25 * scale);
  return (
    <ellipse
      cx={cx}
      cy={cy}
      rx={baseRx * scale}
      ry={ry}
      fill={color}
      opacity={clampVal(op, 0.02, 0.6)}
    />
  );
};

/* -------------------------------------------------------------------------- */
/* ImpactShockRing — Crisp Expanding Concentric Ring + Radial Sparks          */
/* -------------------------------------------------------------------------- */

export const ImpactShockRing: React.FC<{
  cx: number;
  cy: number;
  dtSec: number;
  durationSec?: number;
  maxRadius?: number;
  color: string;
  inkColor?: string;
  sparks?: number;
  seed?: number;
}> = ({
  cx,
  cy,
  dtSec,
  durationSec = 0.42,
  maxRadius = 150,
  color,
  inkColor,
  sparks = 8,
  seed = 17,
}) => {
  if (dtSec <= 0 || dtSec >= durationSec) return null;
  const u = clampVal(dtSec / durationSec, 0, 1);
  const e = easeOutExpoFast(u);
  const r = 14 + maxRadius * e;
  const sw = Math.max(1.5, 11 * (1 - u));
  const op = Math.pow(1 - u, 1.3);

  const lines: React.ReactNode[] = [];
  for (let i = 0; i < sparks; i++) {
    const a = (i / Math.max(1, sparks)) * Math.PI * 2 + (detHash(seed + i * 7.1) - 0.5) * 0.45;
    const r0 = r * (0.72 + detHash(seed + i * 3.3) * 0.14);
    const r1 = r0 + (22 + detHash(seed + i * 5.7) * 34) * (1 - u * 0.5);
    lines.push(
      <line
        key={i}
        x1={cx + Math.cos(a) * r0}
        y1={cy + Math.sin(a) * r0}
        x2={cx + Math.cos(a) * r1}
        y2={cy + Math.sin(a) * r1}
        stroke={color}
        strokeWidth={Math.max(2, 6 * (1 - u))}
        strokeLinecap="round"
        opacity={op}
      />,
    );
  }

  return (
    <g pointerEvents="none">
      {inkColor && (
        <circle
          cx={cx}
          cy={cy}
          r={r}
          fill="none"
          stroke={inkColor}
          strokeWidth={sw + 4}
          opacity={op * 0.45}
        />
      )}
      <circle cx={cx} cy={cy} r={r} fill="none" stroke={color} strokeWidth={sw} opacity={op} />
      {lines}
    </g>
  );
};

/* -------------------------------------------------------------------------- */
/* ExpressiveActor — Reusable 7-Mood Articulated Character (SVG)              */
/* -------------------------------------------------------------------------- */

export type ActorMood =
  | 'focused'
  | 'struggling'
  | 'shocked'
  | 'eureka'
  | 'smug'
  | 'exhausted'
  | 'serene';

export interface ExpressiveActorProps {
  cx: number;
  cy: number;
  size?: number;
  shape?: 'pill' | 'squircle' | 'orb';
  mood: ActorMood;
  bodyColor: string;
  accentColor: string;
  inkColor?: string;
  /** Optional world-space point the eyes should track toward. */
  lookAt?: Point2D;
  /** Height above ground floor (drives grounded shadow scaling). */
  elevation?: number;
  /** Horizontal/vertical scale override (e.g. from squashStretch/impactSquash). */
  sx?: number;
  sy?: number;
  rotDeg?: number;
  /** Current time in seconds (drives blink, breath, sweat bob, sparkle float). */
  t?: number;
  strokeWidth?: number;
  showShadow?: boolean;
  /** Optional sunglasses drop progress 0..1 when mood === 'smug'. */
  shadesDrop?: number;
  /** Seed for natural blink timing. */
  seed?: number;
}

export const ExpressiveActor: React.FC<ExpressiveActorProps> = ({
  cx,
  cy,
  size = 96,
  shape = 'squircle',
  mood,
  bodyColor,
  accentColor,
  inkColor = '#171513',
  lookAt,
  elevation = 0,
  sx = 1,
  sy = 1,
  rotDeg = 0,
  t = 0,
  strokeWidth = 5.5,
  showShadow = true,
  shadesDrop = 1,
  seed = 1,
}) => {
  const breath = livingBreath(t, mood === 'struggling' ? 1.4 : 0.55, mood === 'exhausted' ? 0.018 : 0.032, seed);
  const w = shape === 'pill' ? size * 1.48 : size;
  const h = shape === 'pill' ? size * 0.68 : size;
  const rx = shape === 'orb' ? size * 0.5 : shape === 'pill' ? h * 0.44 : size * 0.28;

  // Natural deterministic blink cycle (~every 3.2s)
  const blinkPhase = (t + detHash(seed * 7.7) * 2.8) % 3.2;
  const isBlinking =
    mood !== 'shocked' && mood !== 'smug' && blinkPhase > 3.04 && blinkPhase < 3.16;

  // Gaze vector clamped inside eye socket
  let gx = 0;
  let gy = 0;
  if (lookAt) {
    const dx = lookAt.x - cx;
    const dy = lookAt.y - cy;
    const d = Math.hypot(dx, dy) || 1;
    gx = (dx / d) * Math.min(size * 0.06, d * 0.08);
    gy = (dy / d) * Math.min(size * 0.045, d * 0.06);
  }

  const eyeOffX = w * 0.21;
  const eyeY = -h * 0.07;
  const shadesY = (1 - clampVal(shadesDrop, 0, 1)) * -size * 0.72;
  const jitX = mood === 'struggling' ? Math.sin(t * 52 + seed) * 2.4 : 0;

  return (
    <g>
      {showShadow && (
        <GroundShadow
          cx={cx}
          cy={cy + h * 0.5 + elevation + 8}
          baseRx={w * 0.48}
          baseRy={size * 0.11}
          elevationPx={elevation}
          color={inkColor}
          maxOpacity={0.26}
        />
      )}

      <g
        transform={`translate(${(cx + jitX).toFixed(1)}, ${(cy + breath.dy).toFixed(1)}) rotate(${(rotDeg + breath.tiltDeg).toFixed(2)}) scale(${(sx * breath.sx).toFixed(3)}, ${(sy * breath.sy).toFixed(3)})`}
      >
        {/* Hard offset grounded silhouette shadow */}
        <rect
          x={-w / 2 + strokeWidth * 0.9}
          y={-h / 2 + strokeWidth * 1.0}
          width={w}
          height={h}
          rx={rx}
          fill={inkColor}
          opacity={0.92}
        />

        {/* Body */}
        <rect
          x={-w / 2}
          y={-h / 2}
          width={w}
          height={h}
          rx={rx}
          fill={bodyColor}
          stroke={inkColor}
          strokeWidth={strokeWidth}
        />

        {/* Top directional cel highlight */}
        <rect
          x={-w * 0.36}
          y={-h * 0.4}
          width={w * 0.72}
          height={h * 0.18}
          rx={h * 0.09}
          fill="#FFFFFF"
          opacity={0.34}
        />

        {/* Bottom subtle core shadow crescent */}
        <rect
          x={-w * 0.43}
          y={h * 0.25}
          width={w * 0.86}
          height={h * 0.17}
          rx={h * 0.08}
          fill={inkColor}
          opacity={0.14}
        />

        {/* --- Mood Expressions --- */}
        {mood === 'focused' && (
          <g>
            {isBlinking ? (
              <>
                <line x1={-eyeOffX - 10} y1={eyeY} x2={-eyeOffX + 10} y2={eyeY} stroke={inkColor} strokeWidth={5} strokeLinecap="round" />
                <line x1={eyeOffX - 10} y1={eyeY} x2={eyeOffX + 10} y2={eyeY} stroke={inkColor} strokeWidth={5} strokeLinecap="round" />
              </>
            ) : (
              <>
                <circle cx={-eyeOffX + gx} cy={eyeY + gy} r={size * 0.075} fill={inkColor} />
                <circle cx={eyeOffX + gx} cy={eyeY + gy} r={size * 0.075} fill={inkColor} />
                <circle cx={-eyeOffX + gx - 2.5} cy={eyeY + gy - 2.5} r={size * 0.025} fill="#FFF" />
                <circle cx={eyeOffX + gx - 2.5} cy={eyeY + gy - 2.5} r={size * 0.025} fill="#FFF" />
              </>
            )}
            <line x1={-eyeOffX - 12} y1={eyeY - size * 0.14} x2={-eyeOffX + 8} y2={eyeY - size * 0.11} stroke={inkColor} strokeWidth={4.5} strokeLinecap="round" />
            <line x1={eyeOffX + 12} y1={eyeY - size * 0.14} x2={eyeOffX - 8} y2={eyeY - size * 0.11} stroke={inkColor} strokeWidth={4.5} strokeLinecap="round" />
            <path d={`M ${-size * 0.1} ${h * 0.2} Q 0 ${h * 0.23} ${size * 0.1} ${h * 0.18}`} fill="none" stroke={inkColor} strokeWidth={4.5} strokeLinecap="round" />
          </g>
        )}

        {mood === 'struggling' && (
          <g>
            {/* Fierce > < squint eyes */}
            <path d={`M ${-eyeOffX - 11} ${eyeY - 10} L ${-eyeOffX + 9} ${eyeY} L ${-eyeOffX - 11} ${eyeY + 10}`} fill="none" stroke={inkColor} strokeWidth={5.5} strokeLinecap="round" strokeLinejoin="round" />
            <path d={`M ${eyeOffX + 11} ${eyeY - 10} L ${eyeOffX - 9} ${eyeY} L ${eyeOffX + 11} ${eyeY + 10}`} fill="none" stroke={inkColor} strokeWidth={5.5} strokeLinecap="round" strokeLinejoin="round" />
            {/* Clenched teeth mouth */}
            <rect x={-w * 0.18} y={h * 0.12} width={w * 0.36} height={h * 0.18} rx={4} fill="#FFFFFF" stroke={inkColor} strokeWidth={4} />
            <line x1={-w * 0.06} y1={h * 0.12} x2={-w * 0.06} y2={h * 0.3} stroke={inkColor} strokeWidth={3} />
            <line x1={w * 0.06} y1={h * 0.12} x2={w * 0.06} y2={h * 0.3} stroke={inkColor} strokeWidth={3} />
            {/* Animated sweat drop */}
            <g transform={`translate(${w * 0.44}, ${-h * 0.36 + Math.sin(t * 9) * 5}) rotate(18)`}>
              <path d="M 0 -14 C 10 2 11 10 0 13 C -11 10 -10 2 0 -14 Z" fill="#38BDF8" stroke={inkColor} strokeWidth={3.5} />
            </g>
          </g>
        )}

        {mood === 'shocked' && (
          <g>
            <circle cx={-eyeOffX} cy={eyeY} r={size * 0.14} fill="#FFFFFF" stroke={inkColor} strokeWidth={4.5} />
            <circle cx={eyeOffX} cy={eyeY} r={size * 0.14} fill="#FFFFFF" stroke={inkColor} strokeWidth={4.5} />
            <circle cx={-eyeOffX + gx} cy={eyeY + gy} r={size * 0.042} fill={inkColor} />
            <circle cx={eyeOffX + gx} cy={eyeY + gy} r={size * 0.042} fill={inkColor} />
            <ellipse cx={0} cy={h * 0.21} rx={size * 0.08} ry={size * 0.1} fill={inkColor} />
            {/* Exclamation spikes */}
            <g stroke={inkColor} strokeWidth={4.5} strokeLinecap="round">
              <line x1={-w * 0.26} y1={-h * 0.62} x2={-w * 0.36} y2={-h * 0.86} />
              <line x1={0} y1={-h * 0.66} x2={0} y2={-h * 0.94} />
              <line x1={w * 0.26} y1={-h * 0.62} x2={w * 0.36} y2={-h * 0.86} />
            </g>
          </g>
        )}

        {mood === 'eureka' && (
          <g>
            <circle cx={-eyeOffX + gx} cy={eyeY + gy} r={size * 0.12} fill="#FFFFFF" stroke={inkColor} strokeWidth={4.5} />
            <circle cx={eyeOffX + gx} cy={eyeY + gy} r={size * 0.12} fill="#FFFFFF" stroke={inkColor} strokeWidth={4.5} />
            <circle cx={-eyeOffX + gx} cy={eyeY + gy} r={size * 0.055} fill={inkColor} />
            <circle cx={eyeOffX + gx} cy={eyeY + gy} r={size * 0.055} fill={inkColor} />
            <path d={`M ${-size * 0.12} ${h * 0.17} Q 0 ${h * 0.32} ${size * 0.12} ${h * 0.17}`} fill="none" stroke={inkColor} strokeWidth={4.5} strokeLinecap="round" />
            {/* Glowing lightbulb / diamond spark above head */}
            <g transform={`translate(0, ${-h * 0.84 + Math.sin(t * 7) * 5})`}>
              <polygon
                points="0,-20 7,-7 20,0 7,7 0,20 -7,7 -20,0 -7,-7"
                fill={accentColor}
                stroke={inkColor}
                strokeWidth={3.5}
              />
            </g>
          </g>
        )}

        {mood === 'smug' && (
          <g>
            <path d={`M ${-size * 0.16} ${h * 0.2} Q ${size * 0.04} ${h * 0.28} ${size * 0.2} ${h * 0.1}`} fill="none" stroke={inkColor} strokeWidth={5} strokeLinecap="round" />
            {/* Drop-in angular shades */}
            <g transform={`translate(0, ${shadesY.toFixed(1)})`}>
              <rect x={-w * 0.42} y={eyeY - size * 0.1} width={w * 0.84} height={size * 0.06} fill={inkColor} />
              <polygon
                points={`${-w * 0.4},${eyeY - size * 0.08} ${-w * 0.04},${eyeY - size * 0.08} ${-w * 0.1},${eyeY + size * 0.12} ${-w * 0.34},${eyeY + size * 0.12}`}
                fill={inkColor}
              />
              <polygon
                points={`${w * 0.04},${eyeY - size * 0.08} ${w * 0.4},${eyeY - size * 0.08} ${w * 0.34},${eyeY + size * 0.12} ${w * 0.1},${eyeY + size * 0.12}`}
                fill={inkColor}
              />
              <polygon
                points={`${-w * 0.32},${eyeY - size * 0.06} ${-w * 0.24},${eyeY - size * 0.06} ${-w * 0.29},${eyeY + size * 0.09} ${-w * 0.34},${eyeY + size * 0.09}`}
                fill="#FFFFFF"
                opacity={0.92}
              />
              <polygon
                points={`${w * 0.12},${eyeY - size * 0.06} ${w * 0.2},${eyeY - size * 0.06} ${w * 0.15},${eyeY + size * 0.09} ${w * 0.1},${eyeY + size * 0.09}`}
                fill="#FFFFFF"
                opacity={0.92}
              />
            </g>
            {/* Glint sparkle */}
            <polygon
              points={`${w * 0.52},${-h * 0.34} ${w * 0.56},${-h * 0.22} ${w * 0.68},${-h * 0.18} ${w * 0.56},${-h * 0.14} ${w * 0.52},${-h * 0.02} ${w * 0.48},${-h * 0.14} ${w * 0.36},${-h * 0.18} ${w * 0.48},${-h * 0.22}`}
              fill={accentColor}
              stroke={inkColor}
              strokeWidth={3}
              transform={`translate(0, ${Math.sin(t * 6) * 4})`}
            />
          </g>
        )}

        {mood === 'exhausted' && (
          <g>
            {/* Spiral dizzy eyes */}
            <path d={`M ${-eyeOffX - 9} ${eyeY - 4} L ${-eyeOffX + 9} ${eyeY + 6} M ${-eyeOffX + 9} ${eyeY - 4} L ${-eyeOffX - 9} ${eyeY + 6}`} stroke={inkColor} strokeWidth={4.5} strokeLinecap="round" />
            <path d={`M ${eyeOffX - 9} ${eyeY - 4} L ${eyeOffX + 9} ${eyeY + 6} M ${eyeOffX + 9} ${eyeY - 4} L ${eyeOffX - 9} ${eyeY + 6}`} stroke={inkColor} strokeWidth={4.5} strokeLinecap="round" />
            <path d={`M ${-size * 0.14} ${h * 0.2} Q ${-size * 0.06} ${h * 0.13} 0 ${h * 0.2} Q ${size * 0.06} ${h * 0.27} ${size * 0.14} ${h * 0.2}`} fill="none" stroke={inkColor} strokeWidth={4.5} strokeLinecap="round" />
          </g>
        )}

        {mood === 'serene' && (
          <g>
            <path d={`M ${-eyeOffX - 11} ${eyeY + 2} Q ${-eyeOffX} ${eyeY - 10} ${-eyeOffX + 11} ${eyeY + 2}`} fill="none" stroke={inkColor} strokeWidth={4.5} strokeLinecap="round" />
            <path d={`M ${eyeOffX - 11} ${eyeY + 2} Q ${eyeOffX} ${eyeY - 10} ${eyeOffX + 11} ${eyeY + 2}`} fill="none" stroke={inkColor} strokeWidth={4.5} strokeLinecap="round" />
            <path d={`M ${-size * 0.1} ${h * 0.16} Q 0 ${h * 0.24} ${size * 0.1} ${h * 0.16}`} fill="none" stroke={inkColor} strokeWidth={4} strokeLinecap="round" />
          </g>
        )}
      </g>
    </g>
  );
};

/* -------------------------------------------------------------------------- */
/* ParallaxDiorama — 3-Layer Depth Separation Stage                           */
/* -------------------------------------------------------------------------- */

export interface ParallaxDioramaProps {
  /** Normalized pan offset in [-1, 1]. */
  panX?: number;
  panY?: number;
  /** Subtle camera dolly scale (>= 1). */
  zoom?: number;
  /** Max horizontal parallax travel in px at foreground plane. */
  strengthPx?: number;
  backLayer?: React.ReactNode;
  midLayer?: React.ReactNode;
  frontLayer?: React.ReactNode;
  style?: React.CSSProperties;
}

export const ParallaxDiorama: React.FC<ParallaxDioramaProps> = ({
  panX = 0,
  panY = 0,
  zoom = 1,
  strengthPx = 38,
  backLayer,
  midLayer,
  frontLayer,
  style,
}) => (
  <AbsoluteFill style={{overflow: 'hidden', ...style}}>
    {backLayer && (
      <AbsoluteFill
        style={{
          transform: `translate3d(${(-panX * strengthPx * 0.32).toFixed(2)}px, ${(-panY * strengthPx * 0.22).toFixed(2)}px, 0) scale(${(1 + (zoom - 1) * 0.45).toFixed(4)})`,
          transformOrigin: '50% 50%',
        }}
      >
        {backLayer}
      </AbsoluteFill>
    )}
    {midLayer && (
      <AbsoluteFill
        style={{
          transform: `translate3d(${(-panX * strengthPx * 0.85).toFixed(2)}px, ${(-panY * strengthPx * 0.65).toFixed(2)}px, 0) scale(${zoom.toFixed(4)})`,
          transformOrigin: '50% 50%',
        }}
      >
        {midLayer}
      </AbsoluteFill>
    )}
    {frontLayer && (
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          transform: `translate3d(${(-panX * strengthPx * 1.45).toFixed(2)}px, ${(-panY * strengthPx * 1.1).toFixed(2)}px, 0) scale(${(1 + (zoom - 1) * 1.25).toFixed(4)})`,
          transformOrigin: '50% 50%',
        }}
      >
        {frontLayer}
      </AbsoluteFill>
    )}
  </AbsoluteFill>
);

/* -------------------------------------------------------------------------- */
/* DynamicCameraRig — Alive Handheld Breath + Beat Dolly + Impact Recoil      */
/* -------------------------------------------------------------------------- */

export interface DynamicCameraRigProps {
  /** Frame indices where impacts kick the lens with damped shake + dutch tilt. */
  impactFrames?: number[];
  /** Shake strength multiplier (default 1.0). */
  impactStrength?: number;
  /** Subtle continuous breathing sway (0 disables). */
  handheldBreath?: number;
  /** Base zoom level (>= 1.0). */
  zoom?: number;
  /** Base dutch tilt angle in deg. */
  tiltDeg?: number;
  /** Pan offset in px. */
  panX?: number;
  panY?: number;
  /** Edge overscan to guarantee zero blank corners during shake/tilt. */
  overscan?: number;
  children: React.ReactNode;
}

export const DynamicCameraRig: React.FC<DynamicCameraRigProps> = ({
  impactFrames = [],
  impactStrength = 1.0,
  handheldBreath = 1.0,
  zoom = 1.0,
  tiltDeg = 0,
  panX = 0,
  panY = 0,
  overscan = 1.035,
  children,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / Math.max(1, fps);

  let dx = panX + Math.sin(t * 0.9) * 3.2 * handheldBreath;
  let dy = panY + Math.cos(t * 0.7) * 2.4 * handheldBreath;
  let rot = tiltDeg + Math.sin(t * 0.55) * 0.25 * handheldBreath;
  let extraScale = 0;

  for (let i = 0; i < impactFrames.length; i++) {
    const lf = frame - impactFrames[i];
    if (lf >= 0 && lf <= 10) {
      const env = Math.exp(-lf * 0.42);
      const sett = dampedSettle(lf / Math.max(1, fps), 14, 12);
      const jx = detHash(impactFrames[i] * 19.3 + lf * 7.7) * 2 - 1;
      const jy = detHash(impactFrames[i] * 31.1 + lf * 11.3) * 2 - 1;
      dx += (jx * 14 * env + sett * 10) * impactStrength;
      dy += (jy * 11 * env + sett * 8) * impactStrength;
      rot += (jx * 1.15 * env + sett * 0.7) * impactStrength;
      extraScale += 0.022 * env * impactStrength;
    }
  }

  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <AbsoluteFill
        style={{
          transform: `translate3d(${dx.toFixed(2)}px, ${dy.toFixed(2)}px, 0) rotate(${rot.toFixed(3)}deg) scale(${(zoom * overscan + extraScale).toFixed(4)})`,
          transformOrigin: '50% 50%',
        }}
      >
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
