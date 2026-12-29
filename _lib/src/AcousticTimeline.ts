export interface CharStamp {
  c: string;
  t0: number;
  t1: number;
}

export interface SubtitleCue {
  id: string;
  t0: number;
  t1: number;
  text: string;
  keywords: string[];
  speechT0?: number;
  speechT1?: number;
}

export interface BeatEvent {
  t: number;
  kind: 'cut' | 'step' | 'accent';
  strength?: number;
}

export function beatPulse(beats: BeatEvent[], t: number, halfLife = 0.14): number {
  let best = 0;
  for (const b of beats) {
    const dt = t - b.t;
    if (dt >= 0 && dt < 1.2) {
      const val = (b.strength ?? 1) * Math.exp(-dt / halfLife);
      if (val > best) best = val;
    }
  }
  return Math.min(1.5, best);
}

export function activeCue(cues: SubtitleCue[], t: number): SubtitleCue | null {
  for (const q of cues) {
    if (t >= q.t0 && t < q.t1) return q;
  }
  return null;
}

export function clamp01(x: number): number {
  return Math.max(0, Math.min(1, x));
}

export function easeOutExpo(x: number): number {
  const t = clamp01(x);
  return t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
}

export function easeInOutCubic(x: number): number {
  const t = clamp01(x);
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}
