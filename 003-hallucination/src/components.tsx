// 可复用组件（第一批 4 个）：CameraRig、WordSyncCaption、ProbabilityBarRace、KineticBigStat
import React from 'react';
import {interpolate, spring, Easing} from 'remotion';
import {SEG, FPS} from './tl';

export const C = {
  bg: '#0a0f1f', ink: '#eef2f8', dim: '#7d8aa3', cyan: '#5ad1ff', yel: '#ffd84d',
  red: '#ff5a5f', green: '#3ddc97', violet: '#a78bfa', panel: '#141c33', line: '#2a3658',
};
export const SANS = '"Noto Sans CJK SC", "Noto Sans SC", sans-serif';
export const MONO = '"Noto Sans Mono CJK SC", "DejaVu Sans Mono", monospace';
// 安全区：底部 20%、右侧 15% 会被平台标题和按钮挡住，核心内容放在 x 80–1600、y 50–860
export const SAFE = {x0: 80, x1: 1600, y0: 50, y1: 860, cx: 840};

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
export const lin = (t: number, a: number, b: number, v0: number, v1: number, ease?: (x: number) => number) =>
  interpolate(t, [a, b], [v0, v1], ease ? {...clamp, easing: ease} : clamp);
/** 在 a 出现、b 消失的淡入淡出 */
export const fade = (t: number, a: number, b: number, d = 0.3) =>
  b - a < 2 * d ? lin(t, a, a + d, 0, 1) : interpolate(t, [a, a + d, b - d, b], [0, 1, 1, 0], clamp);
/** 弹性出现：返回 0→1（带过冲） */
export const pop = (t: number, at: number, damping = 11) =>
  t < at ? 0 : spring({frame: (t - at) * FPS, fps: FPS, config: {damping, stiffness: 160, mass: 0.7}});
export const rnd = (i: number, n: number) => ((Math.sin(i * 12.9898 + n * 78.233) * 43758.5453) % 1 + 1) % 1;
export const easeOut = Easing.out(Easing.cubic);

/** ① 镜头：场景内推近 + 漂移；每个字幕短句开始时轻推一下（跟念白节奏），入场时从大收回（解决“静止多”） */
export const CameraRig: React.FC<{t: number; a: number; b: number; zoom?: number; seed?: number; shake?: number; intro?: number; children: React.ReactNode}> =
  ({t, a, b, zoom = 0.08, seed = 0, shake = 0, intro = 0.06, children}) => {
    const p = lin(t, a, b, 0, 1);
    const enter = intro > 0.06 ? lin(t, a, a + 2.5, intro, 0, Easing.inOut(Easing.cubic)) : lin(t, a, a + 0.5, intro, 0, easeOut);
    const kick = KICKS_LAZY().reduce((acc, k) => (t >= k && t < k + 0.45 ? acc + 0.025 * (1 - (t - k) / 0.45) ** 2 : acc), 0);
    const s = 1 + zoom * p + enter + kick;
    const x = Math.sin(t * 0.7 + seed) * 30 + (shake ? Math.sin(t * 90) * shake * 18 : 0);
    const y = Math.cos(t * 0.55 + seed * 2) * 16 + (shake ? Math.cos(t * 77) * shake * 12 : 0);
    return (
      <div style={{position: 'absolute', inset: 0, transform: `translate(${x}px, ${y}px) scale(${s})`, transformOrigin: `${SAFE.cx}px 120px`}}>
        {children}
      </div>
    );
  };

/** ② 逐词字幕：读 timeline，按标点分成短块，念到哪个词哪个词变黄放大 */
type Chunk = {words: {t: number; d: number; w: string}[]; a: number; b: number};
const CHUNKS: Chunk[] = (() => {
  const out: Chunk[] = [];
  const norm = (s: string) => s.replace(/[^\p{L}\p{N}]/gu, '');
  SEG.forEach((s, si) => {
    // 句子按标点切成块，记录每块的归一化字数
    const parts = s.text.split(/(?<=[，。：；？！、])/).map(norm).filter(Boolean);
    let k = 0, filled = 0;
    const groups: Chunk['words'][] = parts.map(() => []);
    s.words.forEach((w) => {
      while (k < parts.length - 1 && filled >= parts[k].length) { k++; filled = 0; }
      groups[k].push(w); filled += norm(w.w).length;
    });
    const nextStart = si + 1 < SEG.length ? SEG[si + 1].start : s.end + 3;
    groups.filter((g) => g.length).forEach((g, gi, arr) => {
      const a = g[0].t - 0.08;
      const b = gi + 1 < arr.length ? arr[gi + 1][0].t - 0.08 : Math.min(s.end + 0.6, nextStart - 0.08);
      out.push({words: g, a, b});
    });
  });
  return out;
})();

const KICKS_LAZY = () => CHUNKS.map((c) => c.a + 0.08);
export const WordSyncCaption: React.FC<{t: number; y?: number; hide?: [number, number][]}> = ({t, y = 748, hide = []}) => {
  const ch = CHUNKS.find((c) => t >= c.a && t < c.b);
  if (!ch || hide.some(([a, b]) => t >= a && t < b)) return null;
  const inP = lin(t, ch.a, ch.a + 0.12, 0, 1);
  return (
    <div style={{position: 'absolute', left: SAFE.x0, width: SAFE.x1 - SAFE.x0, top: y, display: 'flex', justifyContent: 'center'}}>
      <div style={{padding: '10px 34px', borderRadius: 22, background: 'rgba(5,8,18,0.72)', boxShadow: '0 0 30px rgba(0,0,0,0.5)',
        fontFamily: SANS, fontWeight: 800, fontSize: 60, letterSpacing: 2, whiteSpace: 'nowrap', opacity: inP,
        transform: `translateY(${(1 - inP) * 14}px)`}}>
        {ch.words.map((w, i) => {
          const on = t >= w.t - 0.03 && t < w.t + Math.max(w.d, 0.18) + 0.04;
          const past = t >= w.t + w.d;
          const s = on ? 1.14 : 1;
          return (
            <span key={i} style={{display: 'inline-block', transform: `scale(${s})`, margin: '0 1px',
              color: on ? C.yel : past ? C.ink : 'rgba(238,242,248,0.5)', textShadow: on ? `0 0 18px ${C.yel}` : 'none'}}>{w.w}</span>
          );
        })}
      </div>
    </div>
  );
};

/** ③ 概率条：候选词的分数先乱跳，到 settle 定格，到 pick 选中一个（其它变暗） */
export type Cand = {label: string; p: number; show?: string};
export const ProbabilityBarRace: React.FC<{
  t: number; items: Cand[]; x: number; y: number; w: number; rowH?: number; appear: number; settle: number;
  pick?: number; pickIndex?: number; flash?: number[]; color?: string; labelW?: number; fontSize?: number; scaleMax?: number;
}> = ({t, items, x, y, w, rowH = 104, appear, settle, pick = 1e9, pickIndex = 0, flash = [], color = C.cyan, labelW = 150, fontSize = 66, scaleMax = 1}) => {
  const barW = w - labelW - 230;
  return (
    <div style={{position: 'absolute', left: x, top: y, width: w}}>
      {items.map((it, i) => {
        const ap = pop(t, appear + i * 0.12, 14);
        const jitter = 0.35 + 0.65 * Math.abs(Math.sin(t * (5 + i * 1.7) + i * 2.1));
        const settleP = lin(t, settle - 0.1, settle + 0.5, 0, 1, easeOut);
        const v = (it.p * (1 - settleP) * jitter + it.p * settleP) * ap;
        const picked = t >= pick && i === pickIndex;
        const dimmed = t >= pick && i !== pickIndex;
        const fl = flash[i] !== undefined ? Math.max(0, 1 - Math.abs(t - flash[i] - 0.25) / 0.45) : 0;
        const col = picked ? C.yel : color;
        return (
          <div key={i} style={{position: 'absolute', top: i * rowH, left: 0, height: rowH - 22, width: w, display: 'flex', alignItems: 'center',
            opacity: Math.min(1, ap) * (dimmed ? 0.28 : 1), transform: `translateX(${(1 - Math.min(1, ap)) * -40}px) scale(${1 + fl * 0.06 + (picked ? 0.04 : 0)})`,
            transformOrigin: 'left center'}}>
            <div style={{width: labelW - 20, height: rowH - 22, borderRadius: 18, border: `5px solid ${col}`, color: C.ink, fontFamily: SANS, fontWeight: 900,
              fontSize, display: 'flex', alignItems: 'center', justifyContent: 'center', background: picked ? 'rgba(255,216,77,0.18)' : C.panel,
              boxShadow: `0 0 ${18 + fl * 30}px ${col}`}}>{it.label}</div>
            <div style={{marginLeft: 22, width: barW, height: (rowH - 22) * 0.62, borderRadius: 14, background: 'rgba(255,255,255,0.06)', position: 'relative'}}>
              <div style={{position: 'absolute', left: 0, top: 0, bottom: 0, width: Math.max(8, (barW * v) / scaleMax), borderRadius: 14,
                background: `linear-gradient(90deg, ${col}aa, ${col})`, boxShadow: `0 0 22px ${col}`}} />
            </div>
            <div style={{marginLeft: 24, fontFamily: SANS, fontWeight: 800, fontSize: fontSize * 0.78, color: col, width: 200}}>
              {t < settle ? `${(v * 100).toFixed(it.p < 0.01 ? 2 : 0)}%` : (it.show ?? `${Math.round(it.p * 100)}%`)}
            </div>
          </div>
        );
      })}
    </div>
  );
};

/** ④ 大字弹出：占屏的数字或结论词，弹性放大后轻微呼吸 */
export const KineticBigStat: React.FC<{t: number; at: number; text: string; x?: number; y: number; size: number; color?: string;
  until?: number; glow?: boolean; rotate?: number; width?: number}> =
  ({t, at, text, x = SAFE.x0, y, size, color = C.ink, until = 1e9, glow = true, rotate = 0, width = SAFE.x1 - SAFE.x0}) => {
    const p = pop(t, at, 9);
    if (p <= 0) return null;
    const breathe = 1 + 0.015 * Math.sin((t - at) * 3);
    const out = lin(t, until - 0.25, until, 1, 0);
    return (
      <div style={{position: 'absolute', left: x, top: y, width, textAlign: 'center', fontFamily: SANS, fontWeight: 900, fontSize: size,
        color, lineHeight: 1.15, opacity: Math.min(1, p * 1.5) * out, transform: `scale(${(0.35 + 0.65 * p) * breathe}) rotate(${rotate}deg)`,
        textShadow: glow ? `0 0 28px ${color}88, 0 6px 0 rgba(0,0,0,0.35)` : 'none', whiteSpace: 'pre-line'}}>{text}</div>
    );
  };

/** 背景：深色网格点阵缓慢漂移 + 两团柔光，保证每一帧都在动 */
export const Backdrop: React.FC<{t: number; tint?: string}> = ({t, tint = C.cyan}) => (
  <svg width={1920} height={1080} style={{position: 'absolute', inset: 0}}>
    <rect width={1920} height={1080} fill={C.bg} />
    <defs>
      <radialGradient id="blob" cx="50%" cy="50%" r="50%"><stop offset="0" stopColor={tint} stopOpacity="0.22" /><stop offset="1" stopColor={tint} stopOpacity="0" /></radialGradient>
      <radialGradient id="blob2" cx="50%" cy="50%" r="50%"><stop offset="0" stopColor={C.violet} stopOpacity="0.18" /><stop offset="1" stopColor={C.violet} stopOpacity="0" /></radialGradient>
    </defs>
    <circle cx={500 + Math.sin(t * 0.3) * 160} cy={380 + Math.cos(t * 0.25) * 90} r={620} fill="url(#blob)" />
    <circle cx={1350 + Math.cos(t * 0.22) * 180} cy={700 + Math.sin(t * 0.3) * 100} r={560} fill="url(#blob2)" />
    {Array.from({length: 23 * 13}, (_, k) => {
      const i = k % 23, j = Math.floor(k / 23);
      const x = ((i * 90 + t * 14) % 2070) - 60, y = j * 90 + 20 + Math.sin(t * 0.8 + i * 0.5) * 4;
      return <circle key={k} cx={x} cy={y} r={2.2} fill="#3a4a72" opacity={0.35 + 0.3 * Math.sin(t * 1.3 + k) ** 2} />;
    })}
  </svg>
);
