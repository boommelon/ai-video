// 时间轴：所有画面时间都从配音的 timeline.json 来（以声音为轴）
import T from './timeline.json';

export type Word = {t: number; d: number; w: string};
export type Seg = {i: number; scene: string; text: string; start: number; end: number; words: Word[]};
export const SEG: Seg[] = (T as any).segments;
export const TOTAL: number = (T as any).total;
export const TAIL = 2.5; // 配音结束后结尾画面再停 2.5 秒
export const FPS = 30;
export const DURATION = Math.ceil((TOTAL + TAIL) * FPS);

/** 第 i 句里第 nth 个包含 w 的词的开始时间（找不到就用句子开始） */
export const wt = (i: number, w: string, nth = 0): number => {
  const hit = SEG[i].words.filter((x) => x.w.includes(w));
  return (hit[nth] ?? hit[0] ?? {t: SEG[i].start}).t;
};
export const ss = (i: number) => SEG[i].start;
export const se = (i: number) => SEG[i].end;

/** 场景区间：从该场景第一句开始前 0.25 秒，到下一个场景开始 */
export type Scene = {name: string; a: number; b: number; segs: number[]};
export const SCENES: Scene[] = (() => {
  const out: Scene[] = [];
  SEG.forEach((s) => {
    const last = out[out.length - 1];
    if (last && last.name === s.scene) last.segs.push(s.i);
    else out.push({name: s.scene, a: Math.max(0, s.start - 0.25), b: 0, segs: [s.i]});
  });
  out.forEach((s, k) => (s.b = k + 1 < out.length ? out[k + 1].a : TOTAL + TAIL));
  return out;
})();
export const scene = (name: string) => SCENES.find((s) => s.name === name)!;
