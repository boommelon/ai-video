export const W = 1080;
export const H = 1920;

// Direction C: Persona 5 x Spider-Verse Pop Print Palette
// Zero black neon void. Zero SaaS blue-grey dashboard.
export const C = {
  INK: '#141114',
  CREAM: '#F6EFE2',
  PAPER: '#FFF8EA',
  TANGERINE: '#EE4123',
  RED_STAMP: '#D9261C',
  YELLOW: '#FFD426',
  YELLOW_SOFT: '#FFE875',
  COBALT: '#1454C9',
  COBALT_DEEP: '#0D3891',
  CYAN: '#1CC8EE',
  CORAL: '#FF3864',
  WHITE: '#FFFFFF',
  GREY_SHADOW: '#CFC4B0',
};

export const FONT_CJK =
  '"Noto Sans CJK SC", "Microsoft YaHei", "PingFang SC", "SimHei", sans-serif';
export const FONT_SERIF =
  '"Noto Serif CJK SC", "Noto Sans CJK SC", "SimSun", serif';
export const FONT_NUM =
  '"Impact", "Arial Black", "DejaVu Sans", "Noto Sans CJK SC", sans-serif';

// 9:16 platform safe zones (Douyin / Kuaishou / XHS)
export const SAFE_RIGHT = 162; // keep critical text x <= 918
export const SAFE_BOTTOM = 384; // keep critical text y <= 1536

// Deterministic pseudo-random helper (never Math.random!)
export function hash01(seed: number): number {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

export function clamp(v: number, lo = 0, hi = 1): number {
  return Math.max(lo, Math.min(hi, v));
}

export function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

export function smoothstep(a: number, b: number, x: number): number {
  const u = clamp((x - a) / Math.max(1e-6, b - a), 0, 1);
  return u * u * (3 - 2 * u);
}

export function popScale(dt: number, dur = 0.28): number {
  if (dt <= 0) return 0;
  if (dt >= dur) return 1;
  const u = dt / dur;
  // Snappy comic overshoot spring: 0 -> 1.24 -> 0.94 -> 1.0
  return 1 - Math.exp(-u * 10) * Math.cos(u * Math.PI * 2.7);
}
