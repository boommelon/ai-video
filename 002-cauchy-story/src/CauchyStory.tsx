import React from 'react';
import {AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame} from 'remotion';
import {SCENES, SUBS} from './data';

const FPS = 30;
const AMBER = '#ffb85c';
const GOLD = '#ffd88a';
const CYAN = '#6fd3ff';
const RED = '#ff6b6b';
const INK = '#f3eee4';
const SANS = '"Noto Sans CJK SC", sans-serif';
const SERIF = '"Noto Serif CJK SC", serif';
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const lin = (t: number, a: number, b: number, v0: number, v1: number, ease?: (x: number) => number) =>
  interpolate(t, [a, b], [v0, v1], ease ? {...clamp, easing: ease} : clamp);
const fade = (t: number, a: number, b: number, d = 0.6) => interpolate(t, [a, a + d, b - d, b], [0, 1, 1, 0], clamp);
const rnd = (i: number, n: number) => ((Math.sin(i * 12.9898 + n * 78.233) * 43758.5453) % 1 + 1) % 1;

const Defs = () => (
  <defs>
    <filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
    <filter id="soft" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="18" /></filter>
    <radialGradient id="flame" cx="50%" cy="65%" r="50%"><stop offset="0" stopColor="#fff6d8" /><stop offset="0.35" stopColor={GOLD} /><stop offset="1" stopColor="#ff7a1a" stopOpacity="0" /></radialGradient>
    <radialGradient id="candleLight" cx="50%" cy="50%" r="50%"><stop offset="0" stopColor={AMBER} stopOpacity="0.35" /><stop offset="1" stopColor={AMBER} stopOpacity="0" /></radialGradient>
  </defs>
);

const Stars: React.FC<{t: number; n?: number; o?: number; color?: string}> = ({t, n = 140, o = 1, color = '#d6e8ff'}) => (
  <g opacity={o}>
    {Array.from({length: n}, (_, i) => (
      <circle key={i} cx={rnd(i, 1) * 1920} cy={rnd(i, 2) * 1080} r={0.6 + rnd(i, 3) * 1.5} fill={color}
        opacity={0.2 + 0.4 * Math.sin(t * 1.2 + rnd(i, 4) * 6.28) ** 2} />
    ))}
  </g>
);

// ① 开场：聊天气泡 → 碎成粒子
const Chat: React.FC<{t: number}> = ({t}) => {
  const reply = '好的，我们换一种更温柔的说法——';
  const shown = reply.slice(0, Math.floor(lin(t, 1.4, 3.4, 0, reply.length)));
  const shatter = lin(t, 4.0, 6.0, 0, 1, Easing.in(Easing.quad));
  return (
    <svg width={1920} height={1080}>
      <Stars t={t} o={0.6} />
      <g opacity={1 - shatter}>
        <rect x={1010} y={300} width={560} height={92} rx={46} fill="#2a78d6" opacity={lin(t, 0.3, 0.8, 0, 1)} />
        <text x={1290} y={358} textAnchor="middle" fill="#fff" fontFamily={SANS} fontSize={34} opacity={lin(t, 0.3, 0.8, 0, 1)}>帮我把这句话改得温柔一点</text>
        <rect x={350} y={450} width={680} height={92} rx={46} fill="#1b2433" stroke="#33445e" opacity={lin(t, 1.1, 1.5, 0, 1)} />
        <text x={400} y={508} fill="#e9eef5" fontFamily={SANS} fontSize={34} opacity={lin(t, 1.1, 1.5, 0, 1)}>{shown}</text>
      </g>
      {Array.from({length: 260}, (_, i) => {
        const fromUser = i % 2 === 0;
        const x0 = fromUser ? 1010 + rnd(i, 5) * 560 : 350 + rnd(i, 5) * 680;
        const y0 = (fromUser ? 300 : 450) + rnd(i, 6) * 92;
        const ang = rnd(i, 7) * 6.28; const sp = 200 + rnd(i, 8) * 700;
        return <circle key={i} cx={x0 + Math.cos(ang) * sp * shatter} cy={y0 + Math.sin(ang) * sp * shatter - 200 * shatter}
          r={1.5 + rnd(i, 9) * 2.2} fill={i % 5 ? CYAN : GOLD} opacity={shatter > 0 ? (1 - shatter * 0.85) : 0} />;
      })}
    </svg>
  );
};

// ② 1847 巴黎书房：烛光、窗外星空与轨道、纸上的开普勒方程
const Room: React.FC<{t: number; galaxy?: number}> = ({t, galaxy = 0}) => {
  const flick = 1 + 0.06 * Math.sin(t * 17) + 0.04 * Math.sin(t * 7.3);
  const eqs = ['M = E − e · sin E', 'r = a (1 − e · cos E)', 'tan(ν/2) = √((1+e)/(1−e)) · tan(E/2)'];
  const ang = t * 0.7;
  return (
    <svg width={1920} height={1080}>
      <rect width={1920} height={1080} fill="#0b0806" />
      <circle cx={430} cy={560} r={620 * flick} fill="url(#candleLight)" />
      {/* 窗 */}
      <g>
        <rect x={1150} y={140} width={560} height={600} fill="#060b18" stroke="#3a2a1a" strokeWidth={14} />
        <clipPath id="win"><rect x={1157} y={147} width={546} height={586} /></clipPath>
        <g clipPath="url(#win)">
          {Array.from({length: 70}, (_, i) => (
            <circle key={i} cx={1157 + rnd(i, 11) * 546} cy={147 + rnd(i, 12) * 586} r={0.7 + rnd(i, 13) * 1.4} fill="#e6efff"
              opacity={(0.3 + 0.5 * Math.sin(t * 1.5 + i) ** 2) * (1 - galaxy)} />
          ))}
          <ellipse cx={1430} cy={440} rx={200} ry={90} fill="none" stroke={GOLD} strokeOpacity={0.45 * (1 - galaxy)} strokeDasharray="4 7" />
          <circle cx={1430} cy={440} r={14} fill={GOLD} opacity={0.9 * (1 - galaxy)} filter="url(#glow)" />
          <circle cx={1430 + 200 * Math.cos(ang)} cy={440 + 90 * Math.sin(ang)} r={6} fill="#cfe6ff" opacity={1 - galaxy} />
          {galaxy > 0 && <Galaxy t={t} cx={1430} cy={440} scale={0.5} o={galaxy} n={900} />}
        </g>
        <line x1={1430} y1={147} x2={1430} y2={733} stroke="#3a2a1a" strokeWidth={10} />
        <line x1={1157} y1={440} x2={1703} y2={440} stroke="#3a2a1a" strokeWidth={10} />
      </g>
      {/* 桌面 */}
      <rect x={0} y={800} width={1920} height={280} fill="#1a110a" />
      <rect x={0} y={800} width={1920} height={4} fill="#3b2614" />
      {/* 蜡烛 */}
      <rect x={410} y={640} width={40} height={165} fill="#efe3c8" rx={4} />
      <ellipse cx={430} cy={600} rx={18 * flick} ry={42 * flick} fill="url(#flame)" filter="url(#glow)" />
      {/* 纸与方程 */}
      <g transform="translate(640,690) skewX(-18)">
        <rect x={0} y={0} width={560} height={150} fill="#e9dcc0" opacity={0.92} />
        {eqs.map((e, i) => {
          const w = lin(t, 0.8 + i * 1.1, 2.0 + i * 1.1, 0, 1);
          return (
            <g key={i}>
              <clipPath id={`eq${i}`}><rect x={30} y={18 + i * 42} width={500 * w} height={40} /></clipPath>
              <text x={34} y={48 + i * 42} fontFamily={SERIF} fontStyle="italic" fontSize={28} fill="#2b1d10" clipPath={`url(#eq${i})`}>{e}</text>
            </g>
          );
        })}
      </g>
    </svg>
  );
};

// ③ 六个未知数：轨道根数
const Unknowns: React.FC<{t: number}> = ({t}) => {
  const items = [['a', '半长轴'], ['e', '偏心率'], ['i', '倾角'], ['Ω', '升交点经度'], ['ω', '近日点幅角'], ['τ', '过近日点时刻']];
  return (
    <svg width={1920} height={1080}>
      <rect width={1920} height={1080} fill="#0b0806" />
      <circle cx={960} cy={480} r={700} fill="url(#candleLight)" opacity={0.6} />
      {items.map(([s, n], i) => {
        const a0 = (i / 6) * 6.28 - 1.57 + t * 0.15;
        const x = 960 + Math.cos(a0) * 330; const y = 470 + Math.sin(a0) * 250;
        const o = lin(t, i * 0.25, i * 0.25 + 0.5, 0, 1);
        return (
          <g key={i} opacity={o}>
            {items.map((_, j) => j > i && (
              <line key={j} x1={x} y1={y} x2={960 + Math.cos((j / 6) * 6.28 - 1.57 + t * 0.15) * 330} y2={470 + Math.sin((j / 6) * 6.28 - 1.57 + t * 0.15) * 250}
                stroke={AMBER} strokeOpacity={0.12} />
            ))}
            <text x={x} y={y + 22} textAnchor="middle" fontFamily={SERIF} fontStyle="italic" fontSize={92} fill={GOLD} filter="url(#glow)">{s}</text>
            <text x={x} y={y + 70} textAnchor="middle" fontFamily={SANS} fontSize={22} fill="#c9b79a">{n}</text>
            <text x={x + 52} y={y - 30} fontFamily={SERIF} fontSize={36} fill="#ffffff" opacity={0.35 + 0.3 * Math.sin(t * 3 + i) ** 2}>?</text>
          </g>
        );
      })}
    </svg>
  );
};

// ④ 误差之山：伪 3D 网格曲面 + 小球沿最陡方向一步步下山
const Z = (x: number, y: number) => 0.32 * (x * x + 1.3 * y * y) + 0.18 * Math.sin(2.2 * x) * Math.cos(1.7 * y);
const P = (x: number, y: number) => ({X: 960 + (x - y) * 165, Y: 610 + (x + y) * 75 - Z(x, y) * 70});
const GD = (() => {
  const pts = [[1.95, -1.75]];
  for (let k = 0; k < 14; k++) {
    const [x, y] = pts[k]; const h = 1e-3;
    const gx = (Z(x + h, y) - Z(x - h, y)) / (2 * h); const gy = (Z(x, y + h) - Z(x, y - h)) / (2 * h);
    pts.push([x - 0.55 * gx, y - 0.55 * gy]);
  }
  return pts;
})();
const Mountain: React.FC<{t: number}> = ({t}) => {
  const lines: string[] = [];
  for (let i = -11; i <= 11; i++) {
    const a: string[] = []; const b: string[] = [];
    for (let j = -11; j <= 11; j++) {
      const p = P(i * 0.2, j * 0.2); a.push(`${j === -11 ? 'M' : 'L'}${p.X},${p.Y}`);
      const q = P(j * 0.2, i * 0.2); b.push(`${j === -11 ? 'M' : 'L'}${q.X},${q.Y}`);
    }
    lines.push(a.join(' '), b.join(' '));
  }
  const k = lin(t, 7.0, 9.3, 0, GD.length - 1, Easing.inOut(Easing.quad));
  const i0 = Math.min(Math.floor(k), GD.length - 2); const u = k - i0;
  const bx = GD[i0][0] + (GD[i0 + 1][0] - GD[i0][0]) * u; const by = GD[i0][1] + (GD[i0 + 1][1] - GD[i0][1]) * u;
  const ball = P(bx, by);
  const s0 = P(GD[0][0], GD[0][1]); const s1 = P(GD[1][0], GD[1][1]);
  const arrowO = lin(t, 6.2, 6.6, 0, 1) * lin(t, 7.3, 7.8, 1, 0);
  const rise = lin(t, 0, 2.0, 0, 1, Easing.out(Easing.cubic));
  return (
    <svg width={1920} height={1080}>
      <rect width={1920} height={1080} fill="#0a0705" />
      <Stars t={t} n={60} o={0.35} color="#ffe9c8" />
      <g opacity={rise} transform={`translate(0,${(1 - rise) * 60})`}>
        {lines.map((d, i) => <path key={i} d={d} fill="none" stroke={AMBER} strokeWidth={1.1} opacity={0.4} />)}
        {t > 2.5 && <text x={P(2.2, -2.2).X - 40} y={P(2.2, -2.2).Y - 30} fontFamily={SANS} fontSize={26} fill="#c9b79a" opacity={lin(t, 2.5, 3.2, 0, 1)}>误差大</text>}
        {t > 2.5 && <text x={P(0, 0).X - 30} y={P(0, 0).Y + 70} fontFamily={SANS} fontSize={26} fill="#c9b79a" opacity={lin(t, 2.8, 3.5, 0, 1)}>误差小</text>}
        {GD.slice(0, Math.floor(k) + 1).map(([x, y], i) => { const p = P(x, y); return <circle key={i} cx={p.X} cy={p.Y} r={4} fill={GOLD} opacity={0.6} />; })}
        <g opacity={arrowO}>
          <line x1={s0.X} y1={s0.Y} x2={s0.X + (s1.X - s0.X) * 1.6} y2={s0.Y + (s1.Y - s0.Y) * 1.6} stroke={GOLD} strokeWidth={5} strokeLinecap="round" />
          <text x={s0.X + 30} y={s0.Y - 28} fontFamily={SANS} fontSize={26} fill={GOLD}>下降最快的方向</text>
        </g>
        <circle cx={ball.X} cy={ball.Y} r={34} fill={GOLD} opacity={0.25} filter="url(#soft)" />
        <circle cx={ball.X} cy={ball.Y} r={13} fill={GOLD} filter="url(#glow)" opacity={lin(t, 3.2, 3.8, 0, 1)} />
      </g>
    </svg>
  );
};

// ⑤ 标题卡：三页论文
const Title: React.FC<{t: number}> = ({t}) => (
  <svg width={1920} height={1080}>
    <rect width={1920} height={1080} fill="#0a0705" />
    <circle cx={960} cy={520} r={620} fill="url(#candleLight)" opacity={0.7} />
    {[0, 1, 2].map((i) => {
      const spread = lin(t, 2.8, 4.0, 0, 1, Easing.out(Easing.cubic));
      return (
        <g key={i} transform={`translate(${960 + (i - 1) * 230 * spread},${640}) rotate(${(i - 1) * 7 * spread})`} opacity={lin(t, 2.6, 3.2, 0, 0.9)}>
          <rect x={-120} y={-160} width={240} height={320} fill="#e9dcc0" />
          <text x={0} y={-120} textAnchor="middle" fontFamily={SERIF} fontSize={14} fill="#3b2a18">COMPTES RENDUS</text>
          {Array.from({length: 13}, (_, k) => <rect key={k} x={-95} y={-95 + k * 18} width={190 * (0.6 + rnd(k + i * 20, 3) * 0.4)} height={5} fill="#7a6650" opacity={0.6} />)}
          <text x={0} y={145} textAnchor="middle" fontFamily={SERIF} fontSize={18} fill="#3b2a18">— {536 + i} —</text>
        </g>
      );
    })}
    <text x={960} y={330} textAnchor="middle" fontFamily={SERIF} fontWeight={700} fontSize={150} letterSpacing={24} fill={INK}
      opacity={lin(t, 0.2, 1.0, 0, 1) * lin(t, 2.4, 3.0, 1, 0.25)} filter="url(#glow)">梯度下降</text>
    <text x={960} y={400} textAnchor="middle" fontFamily={SERIF} fontStyle="italic" fontSize={28} letterSpacing={6} fill={AMBER}
      opacity={lin(t, 0.6, 1.4, 0, 1) * lin(t, 2.4, 3.0, 1, 0.4)}>A.-L. Cauchy · Comptes Rendus, t. 25, 1847</text>
  </svg>
);

// 顶部时间轴（30–57 秒共享，转场的连接线）
const Timeline: React.FC<{t: number}> = ({t}) => {
  const years = [1847, 1951, 1986, 2020];
  const xs = [300, 760, 1160, 1620];
  const pos = interpolate(t, [30, 32.5, 39, 40.5, 48, 49.5], [xs[0], xs[1], xs[1], xs[2], xs[2], xs[3]], {...clamp, easing: Easing.inOut(Easing.cubic)});
  const o = fade(t, 29.8, 57.2, 0.8);
  return (
    <svg width={1920} height={1080} style={{position: 'absolute'}}>
      <g opacity={o}>
        <line x1={240} y1={120} x2={1680} y2={120} stroke="#8aa0b8" strokeOpacity={0.35} strokeWidth={2} />
        <line x1={240} y1={120} x2={pos} y2={120} stroke={GOLD} strokeWidth={3} />
        {years.map((y, i) => (
          <g key={y} opacity={pos >= xs[i] - 2 ? 1 : 0.35}>
            <circle cx={xs[i]} cy={120} r={pos >= xs[i] - 2 ? 8 : 5} fill={pos >= xs[i] - 2 ? GOLD : '#8aa0b8'} />
            <text x={xs[i]} y={88} textAnchor="middle" fontFamily={SERIF} fontSize={30} fill={pos >= xs[i] - 2 ? GOLD : '#8aa0b8'}>{y}</text>
          </g>
        ))}
        <circle cx={pos} cy={120} r={16} fill={GOLD} opacity={0.35} filter="url(#soft)" />
      </g>
    </svg>
  );
};

// ⑥ 1951：数据云里随手抽一小把
const SGD: React.FC<{t: number}> = ({t}) => {
  const batch = Math.floor(t / 0.6);
  const pts = Array.from({length: 320}, (_, i) => {
    const c = i % 2; const r = rnd(i, 21) * 150; const a = rnd(i, 22) * 6.28;
    return {x: (c ? 1180 : 760) + Math.cos(a) * r * 1.3, y: 600 + Math.sin(a) * r * 0.9, c};
  });
  const sep = lin(t, 3.2, 9, -0.6, 0.18);
  return (
    <svg width={1920} height={1080}>
      <rect width={1920} height={1080} fill="#060a12" />
      <Stars t={t} n={70} o={0.4} />
      {pts.map((p, i) => {
        const pick = t > 3 && rnd(i, batch + 31) < 0.04;
        return <circle key={i} cx={p.x} cy={p.y} r={pick ? 9 : 4} fill={p.c ? CYAN : '#9b8cff'} opacity={pick ? 1 : 0.35} filter={pick ? 'url(#glow)' : undefined} />;
      })}
      {/* 分界线：每抽一把就转一点 */}
      <g transform={`translate(970,600) rotate(${(sep * 180) / Math.PI * 1.6 + 8})`} opacity={lin(t, 3.2, 4.0, 0, 1)}>
        <line x1={0} y1={-330} x2={0} y2={330} stroke={GOLD} strokeWidth={3} strokeDasharray="10 10" />
      </g>
      <text x={1500} y={880} fontFamily={SANS} fontSize={26} fill="#9fb3c8" opacity={lin(t, 3.5, 4.2, 0, 1)}>每次只看几个点 → 立刻调整一点</text>
    </svg>
  );
};

// ⑦ 1986：神经网络，前向（蓝）与误差反传（红）
const Backprop: React.FC<{t: number}> = ({t}) => {
  const layers = [4, 6, 6, 3]; const X = [520, 820, 1120, 1420];
  const nodes = layers.map((n, l) => Array.from({length: n}, (_, k) => ({x: X[l], y: 600 + (k - (n - 1) / 2) * 92})));
  const fwd = (t * 0.9) % 1; const back = t > 3 ? ((t - 3) * 0.9) % 1 : -1;
  const edges: JSX.Element[] = [];
  for (let l = 0; l < 3; l++) nodes[l].forEach((a, i) => nodes[l + 1].forEach((b, j) => {
    const key = `${l}-${i}-${j}`; const w = rnd(l * 100 + i * 10 + j, 41);
    const adj = t > 5 ? Math.sin(t * 2 + w * 9) * 0.25 : 0;
    edges.push(<line key={key} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={t > 5 ? GOLD : '#5b7a99'} strokeOpacity={0.18 + 0.2 * w + adj} strokeWidth={1 + w * 1.6} />);
    const fl = (fwd * 3 - l); if (fl >= 0 && fl <= 1 && t < 3.2) edges.push(<circle key={key + 'f'} cx={a.x + (b.x - a.x) * fl} cy={a.y + (b.y - a.y) * fl} r={3.5} fill={CYAN} />);
    const bl = back >= 0 ? (back * 3 - (2 - l)) : -1; if (bl >= 0 && bl <= 1) edges.push(<circle key={key + 'b'} cx={b.x + (a.x - b.x) * bl} cy={b.y + (a.y - b.y) * bl} r={4} fill={RED} />);
  }));
  return (
    <svg width={1920} height={1080}>
      <rect width={1920} height={1080} fill="#060a12" />
      <Stars t={t} n={60} o={0.35} />
      {edges}
      {nodes.flat().map((n, i) => <circle key={i} cx={n.x} cy={n.y} r={15} fill="#0c1424" stroke={CYAN} strokeWidth={2.5} filter="url(#glow)" />)}
      <text x={1520} y={606} fontFamily={SANS} fontSize={28} fill={RED} opacity={lin(t, 3, 3.6, 0, 1)}>← 误差</text>
      <text x={330} y={606} fontFamily={SANS} fontSize={28} fill={CYAN} opacity={lin(t, 0.3, 1.0, 0, 1) * lin(t, 3, 3.6, 1, 0.3)}>输入 →</text>
    </svg>
  );
};

// ⑧ 2020：1750 亿参数星海；54 秒全部一起挪一步
const Galaxy: React.FC<{t: number; cx?: number; cy?: number; scale?: number; o?: number; n?: number; shift?: number}> =
  ({t, cx = 960, cy = 560, scale = 1, o = 1, n = 1400, shift = 0}) => (
  <g opacity={o}>
    {Array.from({length: n}, (_, i) => {
      const arm = i % 3; const r = Math.pow(rnd(i, 51), 0.6) * 640; const a = arm * 2.09 + r * 0.008 + rnd(i, 52) * 0.6 + t * 0.05;
      const x = cx + (Math.cos(a) * r + (rnd(i, 53) - 0.5) * 40) * scale; const y = cy + (Math.sin(a) * r * 0.45 + (rnd(i, 54) - 0.5) * 30) * scale;
      return <circle key={i} cx={x - shift * 18 * scale} cy={y + shift * 10 * scale} r={(0.8 + rnd(i, 55) * 1.8) * Math.max(scale, 0.5)}
        fill={rnd(i, 56) > 0.85 ? GOLD : '#cfe6ff'} opacity={0.35 + 0.5 * rnd(i, 57)} />;
    })}
  </g>
);
const Params: React.FC<{t: number}> = ({t}) => {
  const count = Math.floor(lin(t, 0.5, 3.0, 0, 175, Easing.out(Easing.cubic)));
  const shift = lin(t, 6.3, 6.9, 0, 1, Easing.out(Easing.cubic));
  return (
    <>
      <svg width={1920} height={1080}>
        <rect width={1920} height={1080} fill="#03050b" />
        <g transform={`translate(960,560) scale(${lin(t, 0, 9.5, 0.85, 1.12)}) translate(-960,-560)`}>
          <Galaxy t={t} shift={shift} />
          {t >= 6.3 && <Galaxy t={t} o={0.25 * (1 - shift)} />}
        </g>
      </svg>
      <div style={{position: 'absolute', width: '100%', top: 430, textAlign: 'center', fontFamily: SERIF, color: INK,
        opacity: lin(t, 0.3, 1.0, 0, 1) * lin(t, 3.6, 4.4, 1, 0), textShadow: '0 0 30px #000'}}>
        <div style={{fontSize: 120, letterSpacing: 4}}>{count.toLocaleString('en-US')},000,000,000</div>
        <div style={{fontFamily: SANS, fontSize: 28, letterSpacing: 10, color: '#9fb3c8', marginTop: 10}}>GPT-3 的参数个数</div>
      </div>
    </>
  );
};

const Subtitle: React.FC<{t: number}> = ({t}) => {
  const s = SUBS.find((x) => t >= x.from && t < x.to);
  if (!s) return null;
  const o = fade(t, s.from, s.to, 0.35);
  const parts = s.hl?.length ? s.text.split(new RegExp(`(${s.hl.join('|')})`)) : [s.text];
  return (
    <div style={{position: 'absolute', bottom: 80, width: '100%', textAlign: 'center', opacity: o, transform: `translateY(${lin(t, s.from, s.from + 0.4, 12, 0)}px)`,
      fontFamily: SANS, fontSize: 44, fontWeight: 500, letterSpacing: 2, color: '#f2f4f7', textShadow: '0 0 16px rgba(0,0,0,0.95), 0 0 4px #000'}}>
      {parts.map((p, i) => (s.hl?.includes(p) ? <span key={i} style={{color: GOLD}}>{p}</span> : <span key={i}>{p}</span>))}
    </div>
  );
};

const Layer: React.FC<{t: number; range: readonly [number, number]; children: (lt: number) => React.ReactNode}> = ({t, range, children}) => {
  const [a, b] = range;
  if (t < a || t > b) return null;
  const o = interpolate(t, [a, a + 0.6, b - 0.6, b], [a === 0 ? 1 : 0, 1, 1, b >= 75 ? 1 : 0], clamp);
  return <AbsoluteFill style={{opacity: o}}>{children(t - a)}</AbsoluteFill>;
};

export const CauchyStory: React.FC = () => {
  const t = useCurrentFrame() / FPS;
  const flash = interpolate(t, [54, 54.08, 55.2], [0, 0.8, 0], clamp);
  // 结尾：回到书房，窗外星空换成参数星海，最后拉远
  const endGalaxy = lin(t, 63.5, 67, 0, 1);
  const endZoom = lin(t, 57, 75, 1.0, 1.07);
  return (
    <AbsoluteFill style={{background: '#000', overflow: 'hidden'}}>
      <Audio src={staticFile('bgm.wav')} />
      <svg width={0} height={0} style={{position: 'absolute'}}><Defs /></svg>
      <Layer t={t} range={SCENES.chat}>{(lt) => <Chat t={lt} />}</Layer>
      <Layer t={t} range={SCENES.paris}>{(lt) => <AbsoluteFill style={{transform: `scale(${lin(lt, 0, 6.6, 1.08, 1)})`}}><Room t={lt} /></AbsoluteFill>}</Layer>
      <Layer t={t} range={SCENES.unknowns}>{(lt) => <Unknowns t={lt} />}</Layer>
      <Layer t={t} range={SCENES.mountain}>{(lt) => <Mountain t={lt} />}</Layer>
      <Layer t={t} range={SCENES.title}>{(lt) => <Title t={lt} />}</Layer>
      <Layer t={t} range={SCENES.sgd}>{(lt) => <SGD t={lt} />}</Layer>
      <Layer t={t} range={SCENES.backprop}>{(lt) => <Backprop t={lt} />}</Layer>
      <Layer t={t} range={SCENES.galaxy}>{(lt) => <Params t={lt} />}</Layer>
      <Layer t={t} range={SCENES.ending}>{(lt) => <AbsoluteFill style={{transform: `scale(${endZoom})`}}><Room t={lt + 20} galaxy={endGalaxy} /></AbsoluteFill>}</Layer>
      <Timeline t={t} />
      {/* 年份大字：1847 巴黎 */}
      <div style={{position: 'absolute', left: 120, top: 110, fontFamily: SERIF, color: GOLD, opacity: fade(t, 6.2, 11.8, 0.7), textShadow: `0 0 30px ${AMBER}`}}>
        <div style={{fontSize: 96, letterSpacing: 6}}>1847</div>
        <div style={{fontSize: 30, letterSpacing: 14, color: '#c9b79a', marginTop: 4}}>巴 黎</div>
      </div>
      {/* 结尾落款 */}
      <div style={{position: 'absolute', left: 120, top: 110, fontFamily: SERIF, color: GOLD, opacity: fade(t, 69, 75.2, 1.0), textShadow: `0 0 30px ${AMBER}`}}>
        <div style={{fontSize: 80, letterSpacing: 6}}>1847 → 今天</div>
        <div style={{fontFamily: SANS, fontSize: 20, letterSpacing: 8, color: '#9fb3c8', marginTop: 14}}>VIBE 知识大赏 · AI 的老故事</div>
      </div>
      <Subtitle t={t} />
      <AbsoluteFill style={{background: '#fff', opacity: flash}} />
      <AbsoluteFill style={{background: '#000', opacity: interpolate(t, [0, 0.4, 74, 75], [1, 0, 0, 0.85], clamp)}} />
    </AbsoluteFill>
  );
};
