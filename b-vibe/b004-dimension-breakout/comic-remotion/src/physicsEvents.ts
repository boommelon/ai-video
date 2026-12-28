// Auto-generated from audio/physics_events_r2.json (100% locked to b004_master_audio.wav!)
export const FPS = 60;
export const DURATION_S = 19.5;
export const TOTAL_FRAMES = 1170;
export const BPM = 128.0;
export const BEAT_S = 60 / BPM;

export const DULL_HIT_TIMES: number[] = [0.1333, 1.2, 2.4, 3.7833];
export const MISS_FAIL_TIME = 4.6667;
export const SLASH_START_TIME = 5.625;
export const DROP_TIME = 6.5625;
export const FINAL_CLEAR_TIME = 15.9375;

export const SHATTER_TIMES: number[] = [6.8833, 7.5167, 8.1167, 8.7833, 9.5167, 10.4167, 10.4333, 10.8, 11.1833, 11.3, 11.55, 11.9333, 12.2167, 12.4, 12.4333, 12.6667, 12.8, 12.9333, 12.9833, 13.0333, 13.05, 13.0667, 13.2, 13.3333, 13.4667, 13.6, 13.65, 13.7333, 13.8667, 13.8667, 14.0, 14.1333, 14.2667, 14.4, 14.4167, 14.5333, 14.6667, 14.7667, 14.8, 14.9333, 15.0667, 15.1, 15.2, 15.3333, 15.4667, 15.6, 15.7167, 15.7333, 15.95];

export const SCORE_KEYPOINTS: Array<{t: number; score: number; type: string}> = [{"t": 0.1333, "score": 1.7, "type": "brick_dull"}, {"t": 1.2, "score": 3.9, "type": "brick_dull"}, {"t": 2.4, "score": 8.3, "type": "brick_dull"}, {"t": 3.7833, "score": 8.3, "type": "brick_dull"}, {"t": 4.6667, "score": 8.3, "type": "miss_fail"}, {"t": 6.5667, "score": 16.5, "type": "ascend_drop"}, {"t": 7.5167, "score": 36.0, "type": "brick_shatter"}, {"t": 8.1167, "score": 78.2, "type": "brick_shatter"}, {"t": 8.7833, "score": 144.9, "type": "brick_shatter"}, {"t": 9.5167, "score": 217.8, "type": "brick_shatter"}, {"t": 10.3167, "score": 255.9, "type": "roof_breakthrough"}, {"t": 10.4167, "score": 256.7, "type": "brick_shatter"}, {"t": 10.8, "score": 276.0, "type": "brick_shatter"}, {"t": 11.1833, "score": 313.8, "type": "brick_shatter"}, {"t": 11.3, "score": 327.5, "type": "brick_shatter"}, {"t": 11.55, "score": 358.0, "type": "brick_shatter"}, {"t": 11.9333, "score": 402.7, "type": "brick_shatter"}, {"t": 12.4, "score": 440.8, "type": "brick_shatter"}, {"t": 12.4333, "score": 442.4, "type": "brick_shatter"}, {"t": 12.9833, "score": 465.4, "type": "brick_shatter"}, {"t": 13.0333, "score": 471.0, "type": "brick_shatter"}, {"t": 13.05, "score": 473.0, "type": "brick_shatter"}, {"t": 13.8667, "score": 600.3, "type": "brick_shatter"}, {"t": 14.7667, "score": 668.0, "type": "brick_shatter"}, {"t": 15.1, "score": 671.9, "type": "brick_shatter"}, {"t": 15.7167, "score": 672.6, "type": "brick_shatter"}, {"t": 15.95, "score": 672.6, "type": "final_clear"}];

export function getScoreAt(t: number): number {
  if (t <= 0.1) return 0;
  let prev = {t: 0, score: 0};
  for (const kp of SCORE_KEYPOINTS) {
    if (t < kp.t) {
      if (t >= 2.4 && t < 6.56) return 8.3;
      const frac = Math.max(0, Math.min(1, (t - prev.t) / Math.max(0.05, kp.t - prev.t)));
      return prev.score + (kp.score - prev.score) * frac;
    }
    prev = kp;
  }
  return 672.6;
}

export function getBeatPulse(t: number, sharp = 4.5): number {
  const phase = (t % BEAT_S) / BEAT_S;
  return Math.exp(-phase * sharp);
}

export function getRecentImpulse(t: number, times: number[], decay = 8.0): number {
  let best = 0;
  for (let i = 0; i < times.length; i++) {
    const dt = t - times[i];
    if (dt >= 0 && dt < 0.8) {
      const v = Math.exp(-dt * decay);
      if (v > best) best = v;
    }
  }
  return best;
}
