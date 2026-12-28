/**
 * CinemaTransitions — Film-grade stateless frame-pure transition primitives for Remotion (V4.3).
 *
 * Design laws:
 * 1. 100% stateless & deterministic (pure functions of `frame` / `fps`; zero Math.random(),
 *    zero CSS transition/animation).
 * 2. Zero static overhead: when a transition has settled, SVG filters and clip-paths disengage
 *    so typography stays razor-sharp and render speed stays high.
 * 3. Physical authenticity: directional velocity-driven motion blur, true SVG optical RGB
 *    chromatic split, 3-layer fibrous deckle-edge torn paper, 2.5D perspective fly-through,
 *    and optical iris focus match-cut.
 */
import React, {useId} from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {dampedSettle, Point2D, velocityAt} from './MotionPhysics';

/** Deterministic hash in [0, 1) for stateless procedural geometry & grain. */
export const detHash = (seed: number): number => {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
};

/** Smooth deterministic 1D value noise in [-1, 1] for organic torn-paper edges. */
const detNoise1D = (x: number, seed: number): number => {
  const i = Math.floor(x);
  const f = x - i;
  const u = f * f * (3 - 2 * f);
  const a = detHash(i * 19.19 + seed * 7.13) * 2 - 1;
  const b = detHash((i + 1) * 19.19 + seed * 7.13) * 2 - 1;
  return a + (b - a) * u;
};

/** High-acceleration S-curve (quintic smoothstep) for snappy whip-pan trajectories. */
const quinticInOut = (t: number): number => {
  const x = Math.max(0, Math.min(1, t));
  return x < 0.5 ? 16 * x * x * x * x * x : 1 - Math.pow(-2 * x + 2, 5) / 2;
};

/** Crisp cubic ease-out for physical settle. */
const cubicOut = (t: number): number => {
  const x = Math.max(0, Math.min(1, t));
  return 1 - Math.pow(1 - x, 3);
};

/** Exponential-like ease-in-out for Z-axis punch. */
const expoInOut = (t: number): number => {
  const x = Math.max(0, Math.min(1, t));
  if (x === 0 || x === 1) return x;
  return x < 0.5 ? Math.pow(2, 16 * x - 8) / 2 : (2 - Math.pow(2, -16 * x + 8)) / 2;
};

const sanitizeFilterId = (raw: string, prefix: string): string =>
  `${prefix}-${raw.replace(/[^a-zA-Z0-9_-]/g, '')}`;

/* -------------------------------------------------------------------------- */
/* 1. DirectionalBlurFilter & MotionBlurWrap                                  */
/* -------------------------------------------------------------------------- */

export type DirectionalBlurFilterProps = {
  /** Unique SVG filter ID (referenced via `url(#id)`). */
  id: string;
  /** Horizontal blur radius in px. */
  blurX?: number;
  /** Vertical blur radius in px. */
  blurY?: number;
  /**
   * Radial/zoom blur approximation in px (adds balanced isotropic blur when zooming
   * rapidly along the optical axis).
   */
  radialBlur?: number;
  /** Optional optical RGB chromatic split offset along X in px (e.g. 2px on peak whip frames). */
  rgbSplitX?: number;
  /** Optional optical RGB chromatic split offset along Y in px. */
  rgbSplitY?: number;
};

/**
 * DirectionalBlurFilter — Renders an SVG `<filter>` primitive combining true anisotropic
 * `<feGaussianBlur stdDeviation="bx by" />` with optional optical RGB channel separation.
 */
export const DirectionalBlurFilter: React.FC<DirectionalBlurFilterProps> = ({
  id,
  blurX = 0,
  blurY = 0,
  radialBlur = 0,
  rgbSplitX = 0,
  rgbSplitY = 0,
}) => {
  const {width, height} = useVideoConfig();
  const bx = Math.max(0, blurX + radialBlur * 0.65);
  const by = Math.max(0, blurY + radialBlur * 0.65);
  const hasSplit = Math.hypot(rgbSplitX, rgbSplitY) > 0.25;

  return (
    <svg
      width={0}
      height={0}
      aria-hidden="true"
      style={{position: 'absolute', width: 0, height: 0, pointerEvents: 'none'}}
    >
      <defs>
        <filter
          id={id}
          filterUnits="userSpaceOnUse"
          x={-180}
          y={-180}
          width={width + 360}
          height={height + 360}
          colorInterpolationFilters="sRGB"
        >
          <feGaussianBlur
            in="SourceGraphic"
            stdDeviation={`${bx.toFixed(2)} ${by.toFixed(2)}`}
            edgeMode="duplicate"
            result="blurred"
          />
          {hasSplit ? (
            <>
              <feColorMatrix
                in="blurred"
                type="matrix"
                values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0"
                result="chanR"
              />
              <feOffset
                in="chanR"
                dx={rgbSplitX.toFixed(2)}
                dy={rgbSplitY.toFixed(2)}
                result="shiftR"
              />
              <feColorMatrix
                in="blurred"
                type="matrix"
                values="0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0"
                result="chanG"
              />
              <feColorMatrix
                in="blurred"
                type="matrix"
                values="0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0"
                result="chanB"
              />
              <feOffset
                in="chanB"
                dx={(-rgbSplitX).toFixed(2)}
                dy={(-rgbSplitY).toFixed(2)}
                result="shiftB"
              />
              <feBlend in="shiftR" in2="chanG" mode="screen" result="rg" />
              <feBlend in="rg" in2="shiftB" mode="screen" />
            </>
          ) : null}
        </filter>
      </defs>
    </svg>
  );
};

export type MotionBlurWrapProps = {
  blurX?: number;
  blurY?: number;
  radialBlur?: number;
  rgbSplitX?: number;
  rgbSplitY?: number;
  /** Optional explicit filter ID; otherwise auto-generated via React `useId()`. */
  filterId?: string;
  style?: React.CSSProperties;
  children: React.ReactNode;
};

/**
 * MotionBlurWrap — Zero-overhead directional motion blur wrapper.
 * When blur & RGB split are below visual threshold (< 0.25px), detaches the SVG filter
 * completely so static frames pay zero GPU/CPU cost.
 */
export const MotionBlurWrap: React.FC<MotionBlurWrapProps> = ({
  blurX = 0,
  blurY = 0,
  radialBlur = 0,
  rgbSplitX = 0,
  rgbSplitY = 0,
  filterId,
  style,
  children,
}) => {
  const autoId = useId();
  const safeId = filterId ? sanitizeFilterId(filterId, 'mb') : sanitizeFilterId(autoId, 'mb');
  const active =
    blurX >= 0.25 ||
    blurY >= 0.25 ||
    radialBlur >= 0.25 ||
    Math.hypot(rgbSplitX, rgbSplitY) >= 0.25;

  if (!active) {
    return style ? <div style={style}>{children}</div> : <>{children}</>;
  }

  return (
    <>
      <DirectionalBlurFilter
        id={safeId}
        blurX={blurX}
        blurY={blurY}
        radialBlur={radialBlur}
        rgbSplitX={rgbSplitX}
        rgbSplitY={rgbSplitY}
      />
      <div
        style={{
          width: '100%',
          height: '100%',
          ...style,
          filter: `url(#${safeId})`,
          willChange: 'filter',
        }}
      >
        {children}
      </div>
    </>
  );
};

/* -------------------------------------------------------------------------- */
/* 2. WhipPanLayer                                                            */
/* -------------------------------------------------------------------------- */

export type WhipDirection = 'left' | 'right' | 'up' | 'down';

export type WhipPanLayerProps = {
  /** Camera whip direction ('left' = content sweeps in from right to left). */
  direction?: WhipDirection;
  /** Incoming whip duration in frames (recommended 7-9 frames). */
  inDurationFrames?: number;
  /** Optional outgoing whip duration in frames (0 = disabled). */
  outDurationFrames?: number;
  /** Total clip duration in frames (used when outDurationFrames > 0). */
  totalDurationFrames?: number;
  /** Peak directional blur in px at maximum whip velocity (recommended 18-28px). */
  maxBlurPx?: number;
  /** Peak optical RGB chromatic split in px during high-velocity frames (default 2.0px). */
  rgbSplitPx?: number;
  /** Subtle mechanical brake settle amplitude in px after whip lands (default 18px). */
  settleOvershootPx?: number;
  frameOverride?: number;
  children: React.ReactNode;
};

/**
 * WhipPanLayer — High-acceleration S-curve whip pan with velocity-driven directional blur
 * (computed via `velocityAt`) + 2px optical RGB chromatic aberration on peak-speed frames.
 */
export const WhipPanLayer: React.FC<WhipPanLayerProps> = ({
  direction = 'left',
  inDurationFrames = 8,
  outDurationFrames = 0,
  totalDurationFrames,
  maxBlurPx = 24,
  rgbSplitPx = 2.0,
  settleOvershootPx = 18,
  frameOverride,
  children,
}) => {
  const ctxFrame = useCurrentFrame();
  const {fps, width, height, durationInFrames} = useVideoConfig();
  const frame = frameOverride ?? ctxFrame;
  const totalF = totalDurationFrames ?? durationInFrames;

  const isHorizontal = direction === 'left' || direction === 'right';
  const sign = direction === 'left' || direction === 'up' ? 1 : -1;
  const travelDist = (isHorizontal ? width : height) * 1.06;

  const inDur = inDurationFrames > 0 ? Math.max(4, inDurationFrames) : 0;
  const outDur = outDurationFrames > 0 ? Math.max(4, outDurationFrames) : 0;
  const outStart = outDur > 0 ? totalF - outDur : Number.POSITIVE_INFINITY;

  const posAt = (f: number): Point2D => {
    let offset = 0;

    // Incoming whip pan + subtle physical brake settle
    if (inDur > 0 && f < inDur) {
      const p = quinticInOut(Math.max(0, f) / inDur);
      offset = sign * travelDist * (1 - p);
    } else if (inDur > 0 && f < inDur + 6 && settleOvershootPx > 0) {
      const settleT = (f - inDur) / fps;
      offset = -sign * settleOvershootPx * dampedSettle(settleT, 12, 16);
    }

    // Optional outgoing whip pan
    if (outDur > 0 && f >= outStart) {
      const pOut = quinticInOut(Math.min(1, (f - outStart) / outDur));
      offset += -sign * travelDist * pOut;
    }

    return isHorizontal ? {x: offset, y: 0} : {x: 0, y: offset};
  };

  const pos = posAt(frame);
  const vel = velocityAt(posAt, frame, 0.5);

  // Peak theoretical velocity of quinticInOut is 1.875 * travelDist / duration
  const refDur = outDur > 0 && frame >= outStart ? outDur : Math.max(4, inDur || outDur);
  const peakSpeed = Math.max(1, (1.875 * travelDist) / refDur);
  const normSpeed = Math.min(1, vel.speed / peakSpeed);

  // Zero blur when settled so static frames have zero SVG filter overhead
  const isMoving = normSpeed > 0.04;
  const blurX = isMoving && isHorizontal ? normSpeed * maxBlurPx : 0;
  const blurY = isMoving && !isHorizontal ? normSpeed * maxBlurPx : 0;

  // 2px optical RGB chromatic split exclusively during peak velocity burst
  const splitIntensity = normSpeed > 0.35 ? ((normSpeed - 0.35) / 0.65) * rgbSplitPx : 0;
  const rgbSplitX = isHorizontal ? splitIntensity * Math.sign(vel.vx || 1) : 0;
  const rgbSplitY = !isHorizontal ? splitIntensity * Math.sign(vel.vy || 1) : 0;

  // Slight dynamic scale stretch + overscan along motion axis (prevents black edge seams)
  const stretch = isMoving ? 1.035 + normSpeed * 0.035 : 1;
  const skewDeg = isMoving && isHorizontal ? Math.max(-2.4, Math.min(2.4, -(vel.vx / peakSpeed) * 2.2)) : 0;
  const transform =
    Math.abs(pos.x) > 0.05 || Math.abs(pos.y) > 0.05 || stretch > 1.001
      ? `translate3d(${pos.x.toFixed(2)}px, ${pos.y.toFixed(2)}px, 0) skewX(${skewDeg.toFixed(2)}deg) scale(${
          isHorizontal ? stretch.toFixed(4) : '1.03'
        }, ${!isHorizontal ? stretch.toFixed(4) : '1.03'})`
      : undefined;

  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <MotionBlurWrap
        blurX={blurX}
        blurY={blurY}
        rgbSplitX={rgbSplitX}
        rgbSplitY={rgbSplitY}
        style={{
          position: 'absolute',
          inset: 0,
          transform,
        }}
      >
        {children}
      </MotionBlurWrap>
    </AbsoluteFill>
  );
};

/* -------------------------------------------------------------------------- */
/* 3. PaperRipWipe                                                            */
/* -------------------------------------------------------------------------- */

export type PaperRipDirection = 'left-to-right' | 'top-to-bottom' | 'diagonal';

export type PaperRipWipeProps = {
  direction?: PaperRipDirection;
  /** Wipe duration in frames (default 11). */
  durationFrames?: number;
  /** Deterministic seed controlling jagged tear profile. */
  seed?: number;
  /** Rough white paper fiber deckle edge width in px (2-6px, default 5). */
  deckleWidthPx?: number;
  /** Exposed paper pulp edge tint (default warm cotton '#F5F1E8'). */
  edgeColor?: string;
  /** Cast shadow opacity underneath the torn paper lip (default 0.42). */
  shadowOpacity?: number;
  /** Number of vertices along the tear line (default 44). */
  jaggedSteps?: number;
  frameOverride?: number;
  children: React.ReactNode;
};

/**
 * PaperRipWipe — Procedural deterministic jagged torn-paper transition with 3 physical layers:
 * 1. Under-tear cast shadow (lifted paper depth)
 * 2. 2-6px irregular white cotton-fiber deckle edge
 * 3. Clipped main content layer
 */
export const PaperRipWipe: React.FC<PaperRipWipeProps> = ({
  direction = 'left-to-right',
  durationFrames = 11,
  seed = 137,
  deckleWidthPx = 18,
  edgeColor = '#F7F3E8',
  shadowOpacity = 0.56,
  jaggedSteps = 120,
  frameOverride,
  children,
}) => {
  const ctxFrame = useCurrentFrame();
  const {width, height, fps} = useVideoConfig();
  const autoId = useId();
  const frame = frameOverride ?? ctxFrame;

  const dur = Math.max(2, durationFrames);
  const rawP = Math.max(0, Math.min(1, frame / dur));

  if (rawP <= 0) {
    return null;
  }
  if (rawP >= 1) {
    return <AbsoluteFill>{children}</AbsoluteFill>;
  }

  // 12fps tactile stop-motion quantization with balanced S-curve (mid-frame sits cleanly near 50%)
  const qStep = Math.max(1, Math.round(fps / 12));
  const qFrame = Math.floor(frame / qStep) * qStep + qStep * 0.5;
  const qRawP = Math.max(0.05, Math.min(0.98, qFrame / dur));
  const p = 0.5 - 0.5 * Math.cos(Math.PI * qRawP);
  const steps = Math.max(48, jaggedSteps);
  const maxDeckle = Math.max(8, Math.min(26, deckleWidthPx));

  const mainPts: Point2D[] = [];
  const innerDecklePts: Point2D[] = [];
  const outerFiberPts: Point2D[] = [];
  const shadowPts: Point2D[] = [];

  const jitterAt = (i: number): number => {
    const macro = detNoise1D(i * 0.11, seed) * 36;
    const mid = detNoise1D(i * 0.44, seed + 17) * 14;
    const fine = (detHash(i * 41.3 + seed * 3.7) * 2 - 1) * 7.5;
    const micro = (detHash(i * 97.1 + seed * 13.9) * 2 - 1) * 4.0;
    return macro + mid + fine + micro;
  };

  const innerDeckleAt = (i: number): number =>
    maxDeckle * 0.38 + detHash(i * 29.7 + seed * 11.1) * (maxDeckle * 0.35);

  const outerFiberAt = (i: number): number =>
    maxDeckle * 0.85 + detHash(i * 63.1 + seed * 23.3) * (maxDeckle * 0.62);

  if (direction === 'left-to-right') {
    const baseX = interpolate(p, [0, 1], [-55, width + 65]);
    for (let i = 0; i <= steps; i++) {
      const y = (i / steps) * height;
      const x = baseX + jitterAt(i);
      const dwIn = innerDeckleAt(i);
      const dwOut = outerFiberAt(i);
      mainPts.push({x, y});
      innerDecklePts.push({x: x + dwIn, y});
      outerFiberPts.push({x: x + dwOut, y});
      shadowPts.push({x: x + dwOut + 16, y: y + 6});
    }
    const back = [
      {x: -70, y: height},
      {x: -70, y: 0},
    ];
    mainPts.push(...back);
    innerDecklePts.push(...back);
    outerFiberPts.push(...back);
    shadowPts.push(...back);
  } else if (direction === 'top-to-bottom') {
    const baseY = interpolate(p, [0, 1], [-55, height + 65]);
    for (let i = 0; i <= steps; i++) {
      const x = (i / steps) * width;
      const y = baseY + jitterAt(i);
      const dwIn = innerDeckleAt(i);
      const dwOut = outerFiberAt(i);
      mainPts.push({x, y});
      innerDecklePts.push({x, y: y + dwIn});
      outerFiberPts.push({x, y: y + dwOut});
      shadowPts.push({x: x + 6, y: y + dwOut + 16});
    }
    const back = [
      {x: width, y: -70},
      {x: 0, y: -70},
    ];
    mainPts.push(...back);
    innerDecklePts.push(...back);
    outerFiberPts.push(...back);
    shadowPts.push(...back);
  } else {
    const diagSpan = width + height;
    const sweep = interpolate(p, [0, 1], [-90, diagSpan + 110]);
    const nx = 0.7071;
    const ny = 0.7071;
    for (let i = 0; i <= steps; i++) {
      const u = i / steps;
      const x0 = u * (width + height) - height * 0.5;
      const y0 = sweep - x0;
      const j = jitterAt(i);
      const dwIn = innerDeckleAt(i);
      const dwOut = outerFiberAt(i);
      mainPts.push({x: x0 + nx * j, y: y0 + ny * j});
      innerDecklePts.push({x: x0 + nx * (j + dwIn), y: y0 + ny * (j + dwIn)});
      outerFiberPts.push({x: x0 + nx * (j + dwOut), y: y0 + ny * (j + dwOut)});
      shadowPts.push({x: x0 + nx * (j + dwOut + 18), y: y0 + ny * (j + dwOut + 18)});
    }
    const back = [
      {x: -130, y: height + 130},
      {x: -130, y: -130},
      {x: width + 130, y: -130},
    ];
    mainPts.push(...back);
    innerDecklePts.push(...back);
    outerFiberPts.push(...back);
    shadowPts.push(...back);
  }

  const toSvgPoints = (pts: Point2D[]): string =>
    pts.map((pt) => `${pt.x.toFixed(1)},${pt.y.toFixed(1)}`).join(' ');

  const toCssPolygon = (pts: Point2D[]): string =>
    `polygon(${pts.map((pt) => `${pt.x.toFixed(1)}px ${pt.y.toFixed(1)}px`).join(', ')})`;

  const shadowBlurId = sanitizeFilterId(autoId, 'rip-sh');
  const fiberRoughId = sanitizeFilterId(autoId, 'rip-fb');

  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      {/* Layers 1-3: Under-tear cast shadow + double-layer fibrous torn cotton-paper deckle */}
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        style={{position: 'absolute', inset: 0, overflow: 'visible'}}
      >
        <defs>
          <filter
            id={shadowBlurId}
            filterUnits="userSpaceOnUse"
            x={-80}
            y={-80}
            width={width + 160}
            height={height + 160}
          >
            <feGaussianBlur stdDeviation="9" />
          </filter>
          <filter
            id={fiberRoughId}
            filterUnits="userSpaceOnUse"
            x={-80}
            y={-80}
            width={width + 160}
            height={height + 160}
          >
            <feTurbulence type="fractalNoise" baseFrequency="0.09" numOctaves={3} seed={seed} result="noise" />
            <feDisplacementMap in="SourceGraphic" in2="noise" scale={7} xChannelSelector="R" yChannelSelector="G" />
          </filter>
        </defs>

        {/* Layer 1: Soft directional cast shadow underneath torn paper */}
        <polygon
          points={toSvgPoints(shadowPts)}
          fill={`rgba(8, 7, 6, ${shadowOpacity.toFixed(2)})`}
          filter={`url(#${shadowBlurId})`}
        />
        {/* Layer 2: Outer frayed cotton-pulp fiber tear edge (rough displaced texture) */}
        <polygon
          points={toSvgPoints(outerFiberPts)}
          fill="#EAE3D3"
          filter={`url(#${fiberRoughId})`}
        />
        {/* Layer 3: Inner bright torn paper core */}
        <polygon points={toSvgPoints(innerDecklePts)} fill={edgeColor} />
        {/* Fine tear-crease micro shadow along content boundary */}
        <polyline
          points={toSvgPoints(mainPts.slice(0, steps + 1))}
          fill="none"
          stroke="rgba(42, 34, 24, 0.24)"
          strokeWidth={1.6}
        />
      </svg>

      {/* Layer 4: Main clipped content */}
      <AbsoluteFill
        style={{
          pointerEvents: 'auto',
          clipPath: toCssPolygon(mainPts),
        }}
      >
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* -------------------------------------------------------------------------- */
/* 4. ZAxisFlyThrough                                                         */
/* -------------------------------------------------------------------------- */

export type ZAxisFlyThroughProps = {
  /** Transition mode when wrapping a single layer ('in' or 'out'). */
  mode?: 'in' | 'out';
  /**
   * Optional outgoing scene node. When provided, `ZAxisFlyThrough` renders BOTH the
   * outgoing fly-past (1.0 -> 2.7x + blur + fade) and incoming lock-in (`children`, 0.78 -> 1.0x)
   * simultaneously in a shared 2.5D perspective stage.
   */
  outgoing?: React.ReactNode;
  /** Transition duration in frames (default 11). */
  durationFrames?: number;
  /** Outgoing layer maximum zoom scale (recommended 2.2-3.2, default 2.7). */
  outMaxScale?: number;
  /** Incoming layer starting scale (default 0.78). */
  inStartScale?: number;
  /** Peak defocus blur in px during fly-through (default 14). */
  maxBlurPx?: number;
  /** 2.5D perspective depth in px (default 1200). */
  perspectivePx?: number;
  frameOverride?: number;
  children: React.ReactNode;
};

/**
 * ZAxisFlyThrough — 2.5D depth-of-field camera punch transition (`perspective: 1200px`).
 * Outgoing layer rockets past the lens (`1.0 -> 2.7x`, blurred & faded);
 * incoming layer pulls forward from `0.78x` with soft optical defocus to razor-sharp `1.0x`.
 */
export const ZAxisFlyThrough: React.FC<ZAxisFlyThroughProps> = ({
  mode = 'in',
  outgoing,
  durationFrames = 11,
  outMaxScale = 2.65,
  inStartScale = 1.4,
  maxBlurPx = 16,
  perspectivePx = 1200,
  frameOverride,
  children,
}) => {
  const ctxFrame = useCurrentFrame();
  const frame = frameOverride ?? ctxFrame;
  const dur = Math.max(2, durationFrames);
  const rawP = Math.max(0, Math.min(1, frame / dur));

  // Always enforce overscanned full-bleed incoming scale (>= 1.0) so no rectangular edges ever show
  const safeInStart = Math.max(1.24, inStartScale < 1.0 ? 1.4 : inStartScale);

  // Settled incoming state: zero transform/filter overhead
  if (!outgoing && mode === 'in' && rawP >= 1) {
    return <AbsoluteFill>{children}</AbsoluteFill>;
  }
  if (!outgoing && mode === 'out' && rawP >= 0.52) {
    return null;
  }

  // Clean non-muddy handoff:
  // First half (0..0.50): outgoing rockets past lens (1.0 -> outMaxScale, blur 0 -> maxBlurPx)
  // Second half (0.46..1.0): incoming enters full-bleed overscanned (safeInStart -> 1.0) & rack-focuses crisp!
  if (outgoing) {
    const outDone = rawP >= 0.52;
    const outU = Math.min(1, rawP / 0.5);
    const outEase = outU * outU * outU;
    const outScale = interpolate(outEase, [0, 1], [1.0, outMaxScale]);
    const outBlur = interpolate(outEase, [0, 1], [0, maxBlurPx]);
    const outOpacity = interpolate(rawP, [0, 0.36, 0.51], [1, 1, 0], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });

    const inActive = rawP >= 0.44;
    const inU = Math.max(0, Math.min(1, (rawP - 0.44) / 0.56));
    const inEase = cubicOut(inU);
    const inScale = rawP >= 1 ? 1 : interpolate(inEase, [0, 1], [safeInStart, 1.0]);
    const inBlur = rawP >= 1 ? 0 : interpolate(inEase, [0, 0.72, 1], [maxBlurPx * 0.85, 2.0, 0]);
    const inOpacity = rawP >= 1 ? 1 : interpolate(rawP, [0.44, 0.52], [0, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });

    return (
      <AbsoluteFill style={{perspective: `${perspectivePx}px`, overflow: 'hidden'}}>
        {inActive ? (
          <AbsoluteFill
            style={{
              opacity: inOpacity,
              transform: rawP >= 1 ? undefined : `scale(${inScale.toFixed(4)})`,
              filter: inBlur > 0.25 ? `blur(${inBlur.toFixed(2)}px)` : undefined,
            }}
          >
            {children}
          </AbsoluteFill>
        ) : null}

        {!outDone && outOpacity > 0.01 ? (
          <AbsoluteFill
            style={{
              pointerEvents: 'none',
              opacity: outOpacity,
              transform: `scale(${outScale.toFixed(4)})`,
              filter: outBlur > 0.25 ? `blur(${outBlur.toFixed(2)}px)` : undefined,
            }}
          >
            {outgoing}
          </AbsoluteFill>
        ) : null}
      </AbsoluteFill>
    );
  }

  if (mode === 'out') {
    const outU = Math.min(1, rawP / 0.5);
    const outEase = outU * outU * outU;
    const scale = interpolate(outEase, [0, 1], [1.0, outMaxScale]);
    const blur = interpolate(outEase, [0, 1], [0, maxBlurPx]);
    const opacity = interpolate(rawP, [0, 0.36, 0.51], [1, 1, 0], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
    const tunnelVig = interpolate(outEase, [0, 1], [0, 0.65]);

    return (
      <AbsoluteFill style={{perspective: `${perspectivePx}px`, overflow: 'hidden'}}>
        <AbsoluteFill
          style={{
            opacity,
            transform: `scale(${scale.toFixed(4)})`,
            filter: blur > 0.25 ? `blur(${blur.toFixed(2)}px)` : undefined,
          }}
        >
          {children}
        </AbsoluteFill>
        {tunnelVig > 0.02 ? (
          <AbsoluteFill
            style={{
              pointerEvents: 'none',
              background: `radial-gradient(circle at 50% 50%, rgba(6,8,12,0) 24%, rgba(6,8,12,${tunnelVig.toFixed(2)}) 100%)`,
            }}
          />
        ) : null}
      </AbsoluteFill>
    );
  }

  // Standalone 'in' mode: hidden until handoff peak (0.44), then overscanned full-bleed rack-focus!
  if (rawP < 0.44) {
    return null;
  }
  const inU = Math.max(0, Math.min(1, (rawP - 0.44) / 0.56));
  const inEase = cubicOut(inU);
  const inScale = interpolate(inEase, [0, 1], [safeInStart, 1.0]);
  const inBlur = interpolate(inEase, [0, 0.72, 1], [maxBlurPx * 0.85, 1.8, 0]);
  const inOpacity = interpolate(rawP, [0.44, 0.52], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill style={{perspective: `${perspectivePx}px`, overflow: 'hidden'}}>
      <AbsoluteFill
        style={{
          opacity: inOpacity,
          transform: `scale(${inScale.toFixed(4)})`,
          filter: inBlur > 0.25 ? `blur(${inBlur.toFixed(2)}px)` : undefined,
        }}
      >
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* -------------------------------------------------------------------------- */
/* 5. IrisFocusWipe                                                           */
/* -------------------------------------------------------------------------- */

export type IrisFocusWipeProps = {
  /** Normalized iris center X (0..1, default 0.5). */
  centerX?: number;
  /** Normalized iris center Y (0..1, default 0.5). */
  centerY?: number;
  /** Ellipse width/height ratio (1.0 = perfect circle, default 1.0). */
  aspectRatio?: number;
  /** Duration in frames (default 11). */
  durationFrames?: number;
  /** Optical focus ring highlight color along expanding perimeter. */
  ringColor?: string;
  /** Focus ring stroke width in px (default 3). */
  ringWidthPx?: number;
  /** If true, iris closes instead of opening. */
  invert?: boolean;
  frameOverride?: number;
  children: React.ReactNode;
};

/**
 * IrisFocusWipe — Circular/elliptical optical iris focus mask transition.
 * Purpose-built for circular Match Cuts (e.g., rotary dial -> radar scope).
 */
export const IrisFocusWipe: React.FC<IrisFocusWipeProps> = ({
  centerX = 0.5,
  centerY = 0.5,
  durationFrames = 11,
  ringColor = 'rgba(230, 168, 50, 0.42)',
  invert = false,
  frameOverride,
  children,
}) => {
  const ctxFrame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const frame = frameOverride ?? ctxFrame;

  const dur = Math.max(2, durationFrames);
  const rawP = Math.max(0, Math.min(1, frame / dur));

  if (!invert && rawP >= 1) {
    return <AbsoluteFill>{children}</AbsoluteFill>;
  }
  if (invert && rawP >= 1) {
    return null;
  }

  const eased = invert ? 1 - expoInOut(rawP) : expoInOut(rawP);
  const cx = centerX * width;
  const cy = centerY * height;

  // Max radius needed to clear the farthest corner from (cx, cy) including soft feather
  const maxDist = Math.max(
    Math.hypot(cx, cy),
    Math.hypot(width - cx, cy),
    Math.hypot(cx, height - cy),
    Math.hypot(width - cx, height - cy),
  );
  const feather = 44;
  const r = Math.max(0, eased * (maxDist + feather * 1.5));
  const innerR = Math.max(0, r - feather);
  const outerR = r + feather * 0.65;

  // Optical lens zoom inertia settling into focus (1.08 -> 1.0)
  const lensScale = interpolate(eased, [0, 1], [1.08, 1.0]);
  const haloOpacity = interpolate(rawP, [0, 0.18, 0.82, 1], [0.12, 0.85, 0.5, 0]);
  const maskCss = `radial-gradient(circle at ${cx.toFixed(1)}px ${cy.toFixed(1)}px, rgba(0,0,0,1) ${innerR.toFixed(1)}px, rgba(0,0,0,0) ${outerR.toFixed(1)}px)`;

  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      {/* Soft optical bokeh-feathered aperture reveal (zero hard PPT vector edge!) */}
      <AbsoluteFill
        style={{
          WebkitMaskImage: maskCss,
          maskImage: maskCss,
          transform: `scale(${lensScale.toFixed(4)})`,
          transformOrigin: `${cx.toFixed(1)}px ${cy.toFixed(1)}px`,
        }}
      >
        {children}
      </AbsoluteFill>

      {/* Soft optical lens flare halo along aperture bokeh rim */}
      {haloOpacity > 0.02 && r > 12 ? (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            mixBlendMode: 'screen',
            opacity: haloOpacity,
            background: `radial-gradient(circle at ${cx.toFixed(1)}px ${cy.toFixed(1)}px, transparent ${Math.max(0, r - 38).toFixed(1)}px, ${ringColor} ${r.toFixed(1)}px, rgba(255,244,214,0.16) ${(r + 16).toFixed(1)}px, transparent ${(r + 56).toFixed(1)}px)`,
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};
