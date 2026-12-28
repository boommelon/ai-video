import React from 'react';
import {AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame} from 'remotion';
import {BIG, MAIN, SMALL, SUBS, X0, f, df, toPx} from './data';

const FPS = 30;
const GOLD = '#ffcf6b';
const CYAN = '#6fd3ff';
const RED = '#ff6b6b';
const SANS = '"Noto Sans CJK SC", "Noto Sans SC", sans-serif';
const SERIF = '"Noto Serif CJK SC", "Noto Serif SC", serif';
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const fade = (t: number, a: number, b: number, d = 0.5) =>
  interpolate(t, [a, a + d, b - d, b], [0, 1, 1, 0], clamp);

// 星空：固定随机种子，每帧一致
const STARS = Array.from({length: 160}, (_, i) => {
  const r = (n: number) => ((Math.sin(i * 12.9898 + n * 78.233) * 43758.5453) % 1 + 1) % 1;
  return {x: r(1) * 1920, y: r(2) * 760, s: 0.6 + r(3) * 1.6, p: r(4) * 6.28};
});

const curvePath = (yShift = 0, scale = 1, wob = 0) => {
  const pts: string[] = [];
  for (let i = 0; i <= 140; i++) {
    const x = -1.05 + (2.15 * i) / 140;
    const {px, py} = toPx(x, f(x) * scale + 0.03 * wob * Math.sin(x * 5 + wob));
    pts.push(`${i ? 'L' : 'M'}${px.toFixed(1)},${(py + yShift).toFixed(1)}`);
  }
  return pts.join(' ');
};

// 沿一串梯度下降步骤取位置：每步之间缓动，并带一点"跳一步"的弧度
const along = (xs: number[], k: number) => {
  const i = Math.min(Math.floor(k), xs.length - 2);
  const u = Easing.inOut(Easing.cubic)(Math.min(Math.max(k - i, 0), 1));
  const x = xs[i] + (xs[i + 1] - xs[i]) * u;
  const lift = Math.sin(Math.PI * u) * Math.min(Math.abs(xs[i + 1] - xs[i]) * 90, 120);
  const p = toPx(x, f(x));
  return {...p, py: p.py - lift, x};
};

const Dot: React.FC<{px: number; py: number; color?: string; r?: number; o?: number}> = ({px, py, color = GOLD, r = 11, o = 1}) => (
  <g opacity={o}>
    <circle cx={px} cy={py} r={r * 3.2} fill={color} opacity={0.18} filter="url(#blur16)" />
    <circle cx={px} cy={py} r={r} fill={color} filter="url(#glow)" />
    <circle cx={px} cy={py} r={r * 0.45} fill="#fff" />
  </g>
);

const Subtitle: React.FC<{t: number}> = ({t}) => {
  const s = SUBS.find((x) => t >= x.from && t < x.to);
  if (!s) return null;
  const o = fade(t, s.from, s.to, 0.35);
  const y = interpolate(t, [s.from, s.from + 0.4], [14, 0], clamp);
  const parts = s.hl?.length ? s.text.split(new RegExp(`(${s.hl.join('|')})`)) : [s.text];
  return (
    <div style={{position: 'absolute', bottom: 92, width: '100%', textAlign: 'center', opacity: o, transform: `translateY(${y}px)`,
      fontFamily: SANS, fontSize: 46, fontWeight: 500, letterSpacing: 3, color: '#eef2f7', textShadow: '0 0 18px rgba(0,0,0,0.9)'}}>
      {parts.map((p, i) => (s.hl?.includes(p)
        ? <span key={i} style={{color: GOLD, textShadow: `0 0 22px ${GOLD}88`}}>{p}</span>
        : <span key={i}>{p}</span>))}
    </div>
  );
};

export const GradientDescent: React.FC = () => {
  const frame = useCurrentFrame();
  const t = frame / FPS;

  // —— 主角小点在不同段落的位置 ——
  const MID = 8; // 15–21 秒走 8 步到半山腰
  let dot = toPx(X0, f(X0)) as {px: number; py: number};
  if (t >= 15 && t < 30) dot = along(MAIN, interpolate(t, [15, 20.5], [0, MID], clamp));
  if (t >= 30) {
    const k = interpolate(t, [30, 33], [MID, 22], {...clamp, easing: Easing.in(Easing.quad)});
    const a = along(MAIN, k);
    const land = toPx(0.475, f(0.475));
    const w = interpolate(t, [32.6, 33], [0, 1], clamp);
    dot = {px: a.px + (land.px - a.px) * w, py: a.py + (land.py - a.py) * w};
  }
  const valley = toPx(0.475, f(0.475));

  // —— 各段可见度 ——
  const ridgesO = interpolate(t, [0, 2.5, 6.5, 9.5], [0, 1, 1, 0], clamp);
  const curveO = interpolate(t, [0.5, 3, 30, 31.5, 33, 34], [0, 1, 1, 0.45, 0.45, 1], clamp) * interpolate(t, [42, 45], [1, 0.35], clamp);
  const titleO = fade(t, 6, 9.2, 0.6);
  const dim = interpolate(t, [6, 6.6, 8.6, 9.2], [1, 0.25, 0.25, 1], clamp);
  const flash = interpolate(t, [33, 33.08, 34.2], [0, 0.85, 0], clamp);
  const ring = interpolate(t, [33, 35.5], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
  const camZoom = interpolate(t, [0, 9, 33, 34, 38, 45], [1.06, 1, 1, 1.04, 1.04, 0.94], clamp);

  // 切线箭头（12–15 秒）：沿下坡方向
  const slope = df(X0);
  const ang = Math.atan2(-slope * 470, 700); // 画面坐标里的坡角
  const arrowO = fade(t, 12, 15.2, 0.4);

  // 学习率对比（21–30 秒）
  const bigK = interpolate(t, [21.2, 23.8], [0, 7], clamp);
  const smallK = interpolate(t, [24.2, 26.8], [0, 4], clamp);
  const bigO = fade(t, 21, 24.2, 0.3);
  const smallO = fade(t, 24, 27.2, 0.3);

  // 步数 / 损失计数（15–21 秒）
  const step = Math.floor(interpolate(t, [15, 20.5], [0, MID], clamp));
  const lossNow = f(MAIN[step]);

  return (
    <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 70%, #0d1a2e 0%, #060a14 55%, #020308 100%)', overflow: 'hidden'}}>
      <Audio src={staticFile('bgm.wav')} />
      <svg width={1920} height={1080} style={{position: 'absolute', transform: `scale(${camZoom})`, transformOrigin: '50% 65%'}}>
        <defs>
          <filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
          <filter id="blur16" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="16" /></filter>
          <linearGradient id="edgeG" x1="0" y1="0" x2="1" y2="0"><stop offset="0.1" stopColor="#fff" stopOpacity="0" /><stop offset="0.2" stopColor="#fff" stopOpacity="1" /><stop offset="0.8" stopColor="#fff" stopOpacity="1" /><stop offset="0.9" stopColor="#fff" stopOpacity="0" /></linearGradient>
          <mask id="edge"><rect x="0" y="0" width="1920" height="1080" fill="url(#edgeG)" /></mask>
          <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={CYAN} stopOpacity="0.16" /><stop offset="1" stopColor={CYAN} stopOpacity="0" /></linearGradient>
        </defs>
        <g opacity={dim}>
          {STARS.map((s, i) => (
            <circle key={i} cx={s.x} cy={s.y} r={s.s} fill="#cfe6ff" opacity={0.25 + 0.35 * Math.sin(t * 1.3 + s.p) ** 2} />
          ))}
          <g mask="url(#edge)">
          {/* 远山：一层层山脊，开场后收拢成一条曲线（同一元素转场） */}
          {[5, 4, 3, 2, 1].map((k) => (
            <path key={k} d={curvePath(-k * 46 * (t < 20 ? interpolate(t, [5, 9], [1, 0], clamp) : interpolate(t, [39, 44.5], [0, 1], clamp)), 1 - k * 0.06, k)} fill="none" stroke={CYAN}
              strokeWidth={1.8} opacity={Math.max(ridgesO, interpolate(t, [39, 43], [0, 0.75], clamp)) * (0.85 - k * 0.12)} filter={k < 3 ? 'url(#glow)' : undefined} />
          ))}
          <path d={`${curvePath()} L1700,1080 L220,1080 Z`} fill="url(#fill)" opacity={curveO} />
          <path d={curvePath()} fill="none" stroke={CYAN} strokeWidth={2.4} opacity={curveO} filter="url(#glow)" />
          </g>

          {/* 走过的足迹 */}
          {t >= 15 && MAIN.slice(0, (t >= 30 ? 22 : step) + 1).map((x, i) => {
            const p = toPx(x, f(x));
            return <circle key={i} cx={p.px} cy={p.py} r={4} fill={GOLD} opacity={0.35 * (t >= 21 && t < 30 ? 0.4 : 1)} />;
          })}

          {/* 切线箭头 */}
          <g opacity={arrowO} transform={`translate(${toPx(X0, f(X0)).px},${toPx(X0, f(X0)).py}) rotate(${(ang * 180) / Math.PI}) translate(0,-34)`}>
            <line x1={-150} y1={0} x2={150} y2={0} stroke="#ffffff" strokeOpacity={0.35} strokeWidth={2} strokeDasharray="6 8" />
            <line x1={0} y1={0} x2={interpolate(t, [12.3, 13.3], [0, 170], clamp)} y2={0} stroke={GOLD} strokeWidth={5} strokeLinecap="round" />
            <path d={`M${interpolate(t, [12.3, 13.3], [0, 170], clamp)},0 l-18,-10 l0,20 z`} fill={GOLD} />
            <text x={60} y={-22} fill={GOLD} fontFamily={SANS} fontSize={26} opacity={interpolate(t, [13.2, 13.8], [0, 1], clamp)}>坡度</text>
          </g>

          {/* 学习率太大：红色幽灵点来回震荡 */}
          <g opacity={bigO}>
            {BIG.slice(0, Math.floor(bigK) + 1).map((x, i) => {
              const p = toPx(x, f(x));
              return <circle key={i} cx={p.px} cy={p.py} r={5} fill={RED} opacity={0.5} />;
            })}
            <Dot {...along(BIG, bigK)} color={RED} r={10} />
          </g>
          {/* 学习率太小：蓝色幽灵点慢慢挪 */}
          <g opacity={smallO}>
            <Dot {...along(SMALL, smallK)} color={CYAN} r={10} />
          </g>

          {/* 走过的路：金色光路逐渐画出 */}
          {t >= 34 && (() => {
            const pts: string[] = [];
            for (let i = 0; i <= 80; i++) { const x = X0 + ((0.475 - X0) * i) / 80; const p = toPx(x, f(x)); pts.push(`${i ? 'L' : 'M'}${p.px},${p.py - 3}`); }
            const prog = interpolate(t, [34, 37.5], [0, 1], {...clamp, easing: Easing.inOut(Easing.cubic)});
            return <path d={pts.join(' ')} fill="none" stroke={GOLD} strokeWidth={4} strokeLinecap="round" pathLength={1}
              strokeDasharray="1 1" strokeDashoffset={1 - prog} opacity={0.9} filter="url(#glow)" />;
          })()}
          {/* 冲击：光环扩散 */}
          {t >= 33 && (
            <g>
              <circle cx={valley.px} cy={valley.py} r={30 + ring * 520} fill="none" stroke={GOLD} strokeWidth={3 * (1 - ring) + 0.5} opacity={1 - ring} />
              <circle cx={valley.px} cy={valley.py} r={20 + ring * 260} fill="none" stroke="#fff" strokeWidth={2} opacity={(1 - ring) * 0.6} />
              <circle cx={valley.px} cy={valley.py} r={60} fill={GOLD} opacity={0.22 + 0.08 * Math.sin(t * 3)} filter="url(#blur16)" />
            </g>
          )}
          <Dot px={dot.px} py={dot.py} o={interpolate(t, [0.6, 1.6], [0, 1], clamp) * (t >= 21 && t < 30 ? 0.35 : 1)}
            r={11 + (t < 9 ? 2 * Math.sin(t * 4) ** 2 : 0) + (t >= 33 ? 3 : 0)} />
        </g>
      </svg>

      {/* 左上角栏目标签 */}
      <div style={{position: 'absolute', left: 72, top: 56, fontFamily: SANS, color: '#9fb3c8', opacity: 0.7 * interpolate(t, [1, 2.5], [0, 1], clamp)}}>
        <div style={{fontSize: 22, letterSpacing: 4}}>VIBE 知识大赏 · 01</div>
        <div style={{fontSize: 16, letterSpacing: 6, marginTop: 8, opacity: 0.7}}>梯度下降 / GRADIENT DESCENT</div>
      </div>

      {/* 公式 + 步数计数（15–21 秒） */}
      <div style={{position: 'absolute', right: 90, top: 70, textAlign: 'right', fontFamily: SANS, color: '#dfe8f2', opacity: fade(t, 15, 21.2, 0.5)}}>
        <div style={{fontFamily: SERIF, fontSize: 34, letterSpacing: 2}}>θ ← θ − <span style={{color: GOLD}}>η</span> · ∇L(θ)</div>
        <div style={{fontSize: 24, marginTop: 18, color: '#9fb3c8'}}>第 <span style={{color: GOLD, fontSize: 34}}>{step}</span> 步 · 损失 <span style={{color: GOLD, fontSize: 34}}>{lossNow.toFixed(3)}</span></div>
      </div>

      {/* 学习率标签（27–30 秒） */}
      <div style={{position: 'absolute', width: '100%', top: 250, textAlign: 'center', fontFamily: SERIF, opacity: fade(t, 27, 30.2, 0.4)}}>
        <div style={{fontSize: 120, color: GOLD, textShadow: `0 0 40px ${GOLD}aa`}}>η</div>
        <div style={{fontSize: 22, letterSpacing: 10, color: '#9fb3c8', marginTop: 6}}>LEARNING RATE · 学习率</div>
      </div>

      {/* 概念卡（6–9 秒） */}
      <div style={{position: 'absolute', width: '100%', top: 360, textAlign: 'center', opacity: titleO, transform: `scale(${interpolate(t, [6, 9], [0.94, 1.03], clamp)})`}}>
        <div style={{fontFamily: SERIF, fontSize: 150, fontWeight: 700, letterSpacing: 24, color: '#f4f1ea', textShadow: `0 0 50px ${CYAN}66, 0 0 12px #ffffff55`}}>梯度下降</div>
        <div style={{fontFamily: SERIF, fontSize: 30, letterSpacing: 18, color: CYAN, marginTop: 10, fontStyle: 'italic'}}>GRADIENT DESCENT</div>
      </div>

      {/* 结尾栏目落款 */}
      <div style={{position: 'absolute', width: '100%', bottom: 40, textAlign: 'center', fontFamily: SANS, fontSize: 18, letterSpacing: 8, color: '#9fb3c8', opacity: fade(t, 42.3, 45.1, 0.6) * 0.8}}>
        VIBE 知识大赏 · 每期讲透一个 AI 概念
      </div>

      <Subtitle t={t} />
      <AbsoluteFill style={{background: '#fff', opacity: flash, pointerEvents: 'none'}} />
      <AbsoluteFill style={{background: '#000', opacity: interpolate(t, [0, 0.4, 44.2, 45], [1, 0, 0, 0.8], clamp)}} />
    </AbsoluteFill>
  );
};
