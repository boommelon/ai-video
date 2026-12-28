/**
 * MotionPhysics — Stateless frame-pure derived physics primitives for Remotion.
 *
 * Ported & refined from video-shotcraft/assets/lib/helpers/motion.ts.
 * Remotion renders frames concurrently and out-of-order, so all physical quantities
 * (velocity, motion trails, damped bounce, handcrafted 12fps quantization) MUST be
 * computed deterministically as pure functions of `frame`.
 */

export type Point2D = {x: number; y: number};

export type Velocity2D = {
  vx: number;
  vy: number;
  speed: number;
  direction: number;
};

/**
 * Central-difference velocity & heading at `frame` for a pure position trajectory `posAt(f)`.
 * Use `speed` and `direction` to drive motion blur, directional stretch, or impact shake.
 */
export const velocityAt = (
  posAt: (f: number) => Point2D,
  frame: number,
  dt = 0.5,
): Velocity2D => {
  const safeDt = dt > 0 ? dt : 0.5;
  const before = posAt(frame - safeDt);
  const after = posAt(frame + safeDt);
  const vx = (after.x - before.x) / (2 * safeDt);
  const vy = (after.y - before.y) / (2 * safeDt);
  return {
    vx,
    vy,
    speed: Math.hypot(vx, vy),
    direction: Math.atan2(vy, vx),
  };
};

/**
 * Stateless delayed sampling for echo trails, secondary follow-through, and shadow lag.
 */
export const lagged = <T>(
  stateAt: (f: number) => T,
  frame: number,
  delayFrames: number,
): T => stateAt(frame - delayFrames);

/**
 * Closed-form underdamped oscillation for impact settle, rubber stamp rebound, and ruler rattle.
 * Returns 0 for t <= 0, decaying smoothly as exp(-damping * t) * sin(2π * freq * t).
 */
export const dampedSettle = (t: number, freq: number, damping: number): number =>
  t <= 0 ? 0 : Math.exp(-damping * t) * Math.sin(2 * Math.PI * freq * t);

/**
 * Quantize frame to a lower cadence (e.g. step=2 or 3 on 30fps -> 15fps/10fps handcrafted paper feel)
 * without breaking Remotion determinism.
 */
export const quantizeFrame = (frame: number, step = 3): number => {
  const s = Math.max(1, Math.round(step));
  return Math.floor(frame / s) * s;
};
