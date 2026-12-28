// 006 熵增：13 个画面，颜色语义固定——金色=整齐/秩序，冷蓝灰=混乱/散开，橙色=能量/有人在用力
import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame} from 'remotion';
import {BigQuote, C, Frame, MONO, Readout, SANS, SERIF, Scene, Stars, Subtitles, Tag, ramp, rng} from './lib';
import {FPS, LINES, OFF, SC, oldT} from './tl';

const RED = '#ff6b6b';
const COLD = '#7f9cc4';
const ORD = C.gold;
const mix = (a: string, b: string, k: number) => {
  const p = (s: string) => [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16));
  const A = p(a), B = p(b);
  return `rgb(${A.map((v, i) => Math.round(v + (B[i] - v) * k)).join(',')})`;
};
const Svg: React.FC<{children: React.ReactNode}> = ({children}) => (
  <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>{children}</svg>
);

// ---------- 0–4.3 钩子：俯视书桌，放着不管，东西自己散开 ----------
const DESK = (() => {
  const r = rng(3);
  const cols = ['#d98b5f', '#6fa0c8', '#e7c86e', '#8fbf8a', '#c58fd0', '#e8e2d4', '#e8e2d4', '#7f8796', '#d96b6b', '#5f9e9a', '#e8e2d4', '#c9a26e', '#6fa0c8', '#e7c86e'];
  return cols.map((c, i) => {
    const row = Math.floor(i / 4), col = i % 4;
    const big = c === '#e8e2d4';
    return {c, w: big ? 150 : 120, h: big ? 200 : 46 + (i % 3) * 14,
      x0: 250 + col * 190, y0: 560 + row * 170, r0: 0,
      x1: 170 + r() * 740, y1: 430 + r() * 820, r1: (r() - 0.5) * 220, d: r() * 0.6};
  });
})();
const HookScene: React.FC<{t: number}> = ({t}) => {
  const days = Math.round(ramp(t, 0.1, 3.9, 0, 90, Easing.in(Easing.quad)));
  const pull = ramp(t, 1.8, 4.3, 1, 0.8);
  const cold = ramp(t, 3.2, 4.3); // v1.2：保留木纹桌面实体感直到 3.2s，再过渡到冷色星空
  return (
    <AbsoluteFill>
      <Svg>
        <Stars t={t} opacity={ramp(t, 3.3, 4.1) * 0.8} />
        <g transform={`translate(540 860) scale(${pull}) translate(-540 -860)`}>
          <rect x={120} y={400} width={840} height={920} rx={18} fill={mix('#3a2a1e', '#1c2433', cold)} stroke={mix('#7a5a3c', '#3c4a60', cold)} strokeWidth={4} />
          {Array.from({length: 9}, (_, i) => <line key={i} x1={120} x2={960} y1={460 + i * 100} y2={460 + i * 100} stroke="#0003" strokeWidth={2} />)}
          {DESK.map((d, i) => {
            const k = ramp(t, 0.15 + d.d, 3.9 + d.d * 0.3, 0, 1, Easing.bezier(0.3, 0, 0.3, 1));
            // v1.1：1.5–4 秒不再定住——每隔一件东西依次滑出桌沿、掉下去，其余持续缓慢漂
            const fall = i % 3 === 0 ? ramp(t, 1.6 + (i % 5) * 0.45, 2.5 + (i % 5) * 0.45, 0, 1, Easing.in(Easing.quad)) : 0;
            const creep = Math.max(0, t - 1.4) * (i % 2 ? 9 : -9);
            const x = interpolate(k, [0, 1], [d.x0, d.x1]) + Math.sin(t * 2 + i) * 3 * k + creep + fall * (d.x1 > 540 ? 160 : -160);
            const y = interpolate(k, [0, 1], [d.y0, d.y1]) + fall * 520;
            return <g key={i} transform={`translate(${x} ${y}) rotate(${d.r1 * k + fall * 160 + creep * 0.6})`} opacity={1 - fall * 0.6}>
              <rect x={-d.w / 2} y={-d.h / 2} width={d.w} height={d.h} rx={6} fill={d.c} opacity={0.92} />
              <rect x={-d.w / 2} y={-d.h / 2} width={d.w} height={d.h} rx={6} fill="none" stroke="#0005" strokeWidth={3} />
            </g>;
          })}
          {/* 灰尘：越久越多 */}
          {Array.from({length: 60}, (_, i) => {
            const r = rng(100 + i); const x = 140 + r() * 800, y = 420 + r() * 880;
            return <circle key={i} cx={x + Math.sin(t + i) * 6} cy={y - t * 8} r={1.5 + r() * 2} fill="#cfd8e6" opacity={ramp(t, i * 0.05, i * 0.05 + 0.5) * 0.35} />;
          })}
        </g>
      </Svg>
      <Readout x={90} y={180} label="放着不管" value={`第 ${days} 天`} color={mix(ORD, COLD, cold)} />
      <Readout x={990} y={180} label="收拾的次数" value="0" align="right" color={RED} op={ramp(t, 0.4, 0.8)} />
    </AbsoluteFill>
  );
};

// ---------- 4.3–10.6 扑克：发成整齐的 1 种 → 炸开成 8 后面 67 个零 ----------
const SUIT = ['♠', '♥', '♣', '♦'];
const RANK = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K'];
const CARDS = (() => {
  const r = rng(11);
  return Array.from({length: 52}, (_, i) => ({s: Math.floor(i / 13), n: i % 13,
    xo: 108 + (i % 13) * 72, yo: 560 + Math.floor(i / 13) * 112,
    xr: 120 + r() * 840, yr: 640 + r() * 600, rr: (r() - 0.5) * 340, ph: r() * 6.28}));
})();
const Card: React.FC<{x: number; y: number; rot: number; s: number; n: number; glow?: number; op?: number; scale?: number}> = ({x, y, rot, s, n, glow = 0, op = 1, scale = 1}) => {
  const red = s % 2 === 1;
  return (
    <g transform={`translate(${x} ${y}) rotate(${rot}) scale(${scale})`} opacity={op}>
      {glow > 0 && <rect x={-34} y={-46} width={68} height={92} rx={8} fill="none" stroke={ORD} strokeWidth={4} opacity={glow} style={{filter: 'blur(4px)'}} />}
      <rect x={-30} y={-42} width={60} height={84} rx={6} fill="#f4efe4" stroke="#00000055" strokeWidth={2} />
      <text x={0} y={-6} textAnchor="middle" fontFamily={SANS} fontWeight={700} fontSize={24} fill={red ? '#d23c3c' : '#1d2330'}>{RANK[n]}</text>
      <text x={0} y={26} textAnchor="middle" fontFamily={SANS} fontSize={28} fill={red ? '#d23c3c' : '#1d2330'}>{SUIT[s]}</text>
    </g>
  );
};
const F52 = '80658175170943878571660636856403766975289505440883277824000000000000'; // 52! 精确值，68 位
const DeckScene: React.FC<{t: number}> = ({t}) => {
  const ordered = ramp(t, 6.2, 6.6) * ramp(t, 7.4, 7.6, 1, 0);
  const digits = Math.round(ramp(t, 7.6, 9.6, 1, 68, Easing.in(Easing.quad)));
  const shown = F52.slice(0, digits);
  const rows = shown.match(/.{1,17}/g) ?? [];
  const push = ramp(t, 4.3, 10.6, 1, 1.06, Easing.linear);
  return (
    <AbsoluteFill>
      <Svg>
        <g transform={`translate(540 900) scale(${push}) translate(-540 -900)`}>
          {ordered > 0 && <rect x={58} y={498} width={964} height={460} rx={14} fill="none" stroke={ORD} strokeWidth={3} opacity={ordered * (0.6 + 0.4 * Math.sin(t * 6))} />}
          {CARDS.map((c, i) => {
            const deal = ramp(t, 4.4 + i * 0.033, 4.75 + i * 0.033, 0, 1, Easing.out(Easing.cubic));
            const boom = ramp(t, 7.45 + (i % 7) * 0.02, 8.3 + (i % 7) * 0.02, 0, 1, Easing.out(Easing.back(1.4)));
            const sx = 540, sy = 1300;
            const xo = interpolate(deal, [0, 1], [sx, c.xo]), yo = interpolate(deal, [0, 1], [sy, c.yo]);
            const drift = boom * 14;
            const x = interpolate(boom, [0, 1], [xo, c.xr]) + Math.sin(t * 0.9 + c.ph) * drift;
            const y = interpolate(boom, [0, 1], [yo, c.yr]) + Math.cos(t * 0.7 + c.ph) * drift;
            return <Card key={i} x={x} y={y} rot={c.rr * boom + Math.sin(t + c.ph) * 4 * boom} s={c.s} n={c.n} op={deal} glow={ordered * 0.8} />;
          })}
        </g>
      </Svg>
      <Readout x={540} y={190} align="center" label="排整齐的方式" value="1 种" color={ORD} size={72} op={ramp(t, 4.6, 5.0) * ramp(t, 7.4, 7.6, 1, 0)} />
      <div style={{position: 'absolute', top: 175, width: 1080, textAlign: 'center', opacity: ramp(t, 7.5, 7.7)}}>
        <div style={{fontFamily: SANS, fontSize: 26, color: C.dim, letterSpacing: 4}}>打乱的排法（52 的阶乘）</div>
        {/* v1.2：68 位精确值缩小虚化放在上方，不与 8 × 10⁶⁷ 重叠 */}
        <div style={{fontFamily: MONO, fontSize: 20, lineHeight: 1.15, color: COLD, fontWeight: 700, opacity: 0.18, filter: 'blur(0.8px)', marginTop: 4}}>
          {rows.map((r, i) => <div key={i}>{r}</div>)}
        </div>
        <div style={{fontFamily: MONO, fontSize: 104, color: COLD, fontWeight: 700, marginTop: 6, textShadow: `0 0 30px ${COLD}cc, 0 4px 20px #000`,
          opacity: ramp(t, 8.0, 8.4), transform: `scale(${ramp(t, 8.0, 8.5, 1.4, 1, Easing.out(Easing.back(1.6)))})`}}>8 × 10<sup style={{fontSize: 60}}>67</sup></div>
        <div style={{fontFamily: SANS, fontSize: 30, color: C.ink, marginTop: 6, opacity: ramp(t, 8.6, 9.0)}}>8 后面跟 67 个零</div>
      </div>
    </AbsoluteFill>
  );
};

// ---------- 10.6–16.5 宇宙时间轴：每秒洗一亿次，洗到今天 → 洗回原样的概率 ----------
const CosmosScene: React.FC<{t: number}> = ({t}) => {
  const p = ramp(t, 10.8, 13.4, 0, 1, Easing.inOut(Easing.quad));
  const shuffles = 1e8 * 4.35e17 * Math.max(p, 1e-12);
  const ex = Math.floor(Math.log10(shuffles)), man = shuffles / 10 ** ex;
  // v1.1：删掉“小数点后 42 个零”的纯数字画面 → 进度条走到“今天”，镜头推到播放头，一堆乱牌定格
  const probIn = ramp(t, 13.5, 14.1);
  const x = 160 + p * 760;
  const lineY = 860;
  const freeze = ramp(t, 13.6, 14.3, 0, 1, Easing.out(Easing.cubic));
  return (
    <AbsoluteFill>
      <Svg>
        <Stars t={t} opacity={0.7} dx={-p * 40} />
        <g opacity={Math.max(0, 1 - probIn * 1.4)}>
          <line x1={160} x2={920} y1={lineY} y2={lineY} stroke="#ffffff33" strokeWidth={4} />
          <line x1={160} x2={x} y1={lineY} y2={lineY} stroke={COLD} strokeWidth={6} />
          <circle cx={160} cy={lineY} r={14 + Math.sin(t * 8) * 3} fill="#fff" style={{filter: 'drop-shadow(0 0 16px #fff)'}} />
          <circle cx={x} cy={lineY} r={12} fill={COLD} style={{filter: `drop-shadow(0 0 14px ${COLD})`}} />
          {/* 播放头周围不停飞散的小牌：表示一直在洗 */}
          {Array.from({length: 14}, (_, i) => {
            const ph = ((t * 2.2 + i / 14) % 1);
            const a = i * 2.4;
            return <rect key={i} x={x + Math.cos(a) * ph * 120 - 9} y={lineY + Math.sin(a) * ph * 120 - 13} width={18} height={26} rx={3} fill="#f4efe4" opacity={(1 - ph) * 0.8 * (1 - probIn)} transform={`rotate(${a * 40 + t * 200} ${x + Math.cos(a) * ph * 120} ${lineY + Math.sin(a) * ph * 120})`} />;
          })}
        </g>
      </Svg>
      <Tag x={110} y={lineY + 34} text="宇宙诞生 · 138 亿年前" op={1 - probIn} />
      <Tag x={920} y={lineY + 34} text="今天" center op={1 - probIn} />
      <div style={{position: 'absolute', top: 230, width: 1080, textAlign: 'center', opacity: ramp(t, 10.7, 11.0) * (1 - probIn)}}>
        <div style={{fontFamily: SANS, fontSize: 26, color: C.dim, letterSpacing: 4}}>每秒洗 1 亿次，已经洗了</div>
        <div style={{fontFamily: MONO, fontSize: 72, color: COLD, fontWeight: 700, textShadow: `0 0 18px ${COLD}55`}}>{man.toFixed(1)} × 10<sup style={{fontSize: 42}}>{ex}</sup> 次</div>
      </div>
      {/* 乱牌定格：从播放头弹出、铺满画面，然后只剩极慢的漂浮 */}
      <AbsoluteFill style={{opacity: freeze}}>
        <Svg>
          {CARDS.map((c, i) => {
            const cx = interpolate(freeze, [0, 1], [920, c.xr]) + Math.sin(t * 0.4 + c.ph) * 4;
            const cy = interpolate(freeze, [0, 1], [lineY, c.yr - 60]) + Math.cos(t * 0.35 + c.ph) * 4;
            return <Card key={i} x={cx} y={cy} rot={c.rr * freeze} s={c.s} n={c.n} scale={0.4 + freeze * 0.75} />;
          })}
        </Svg>
        <Readout x={540} y={250} align="center" label="洗到今天 · 恰好洗回原样的概率" value="≈ 5 × 10⁻⁴³" color={RED} size={76} op={ramp(t, 14.0, 14.4)} />
        <Tag x={540} y={1210} text="还是一团乱牌" center color="#c9d3e3" size={34} op={ramp(t, 14.4, 14.8)} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// ---------- 16.5–20 气体盒：100 个分子，挤在一边只有极少的排法 ----------
const MOL = (() => { const r = rng(21); return Array.from({length: 100}, () => ({xl: 220 + r() * 300, yl: 520 + r() * 500, xa: 220 + r() * 640, ya: 520 + r() * 500, ph: r() * 6.28, sp: 1 + r() * 2})); })();
const GasScene: React.FC<{t: number}> = ({t}) => {
  const open = ramp(t, 17.1, 17.5);
  const k = ramp(t, 17.2, 19.0, 0, 1, Easing.out(Easing.quad));
  return (
    <AbsoluteFill>
      <Svg>
        <rect x={200} y={500} width={680} height={540} rx={10} fill="#0b1526" stroke="#ffffff44" strokeWidth={4} />
        <line x1={540} x2={540} y1={500 - open * 560} y2={1040 - open * 560} stroke={ORD} strokeWidth={6} opacity={1 - open} />
        {MOL.map((m, i) => {
          const x = interpolate(k, [0, 1], [m.xl, m.xa]) + Math.sin(t * 6 * m.sp + m.ph) * 9;
          const y = interpolate(k, [0, 1], [m.yl, m.ya]) + Math.cos(t * 5 * m.sp + m.ph) * 9;
          return <circle key={i} cx={x} cy={y} r={9} fill={mix(ORD, COLD, k)} opacity={0.9} />;
        })}
      </Svg>
      <Readout x={540} y={220} align="center" label="100 个分子全挤在左半边的概率" value="1/2¹⁰⁰ ≈ 8 × 10⁻³¹" color={ORD} size={56} op={ramp(t, 16.7, 17.0)} />
      <Tag x={540} y={1070} text="不是有人推它们，是“散开”的排法多得多" center op={ramp(t, 18.3, 18.7)} color="#c9d3e3" />
    </AbsoluteFill>
  );
};

// ---------- 20–23.4 公式：S = k log W ----------
const FormulaScene: React.FC<{t: number}> = ({t}) => {
  const ch = ['S', ' ', '=', ' ', 'k', ' ', 'log', ' ', 'W'];
  return (
    <AbsoluteFill>
      <Svg>
        {MOL.map((m, i) => <circle key={i} cx={m.xa + Math.sin(t * 5 * m.sp + m.ph) * 12} cy={m.ya - 60 + Math.cos(t * 4 * m.sp + m.ph) * 12} r={5} fill={COLD} opacity={0.25} />)}
      </Svg>
      <div style={{position: 'absolute', top: 260, width: 1080, textAlign: 'center', fontFamily: SERIF, fontSize: 150, fontWeight: 700, color: ORD,
        opacity: ramp(t, 20.0, 20.4), transform: `scale(${ramp(t, 20, 20.5, 1.3, 1)})`, textShadow: `0 0 40px ${ORD}88`}}>1877</div>
      <Tag x={540} y={470} text="路德维希 · 玻尔兹曼（奥地利物理学家）" center op={ramp(t, 20.3, 20.7)} color="#c9d3e3" size={32} />
      <div style={{position: 'absolute', top: 640, width: 1080, textAlign: 'center', fontFamily: SERIF, fontStyle: 'italic', fontSize: 128, color: C.ink}}>
        {ch.map((c, i) => {
          const a = 20.6 + i * 0.12;
          return <span key={i} style={{display: 'inline-block', whiteSpace: 'pre', opacity: ramp(t, a, a + 0.4), filter: `blur(${ramp(t, a, a + 0.4, 12, 0)}px)`,
            color: c === 'W' ? COLD : c === 'S' ? ORD : C.ink, textShadow: c === 'W' || c === 'S' ? '0 0 30px currentColor' : undefined}}>{c}</span>;
        })}
      </div>
      <Tag x={290} y={880} text="S：熵（有多乱）" center op={ramp(t, 21.8, 22.2)} color={ORD} size={34} />
      <Tag x={800} y={880} text="W：可能的排法数" center op={ramp(t, 22.1, 22.5)} color={COLD} size={34} />
    </AbsoluteFill>
  );
};

// ---------- 23.4–26.8 墓碑：维也纳中央公墓 ----------
const TombScene: React.FC<{t: number}> = ({t}) => {
  const push = ramp(t, 23.4, 26.8, 1, 1.1, Easing.linear);
  return (
    <AbsoluteFill>
      <Svg>
        <defs>
          <linearGradient id="stone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#d9d6cf" /><stop offset="1" stopColor="#7d7a74" /></linearGradient>
          <radialGradient id="tl" cx="0.5" cy="0.35" r="0.6"><stop offset="0" stopColor="#f3c56b33" /><stop offset="1" stopColor="#0000" /></radialGradient>
        </defs>
        <rect x={0} y={300} width={1080} height={1000} fill="url(#tl)" />
        <g transform={`translate(540 900) scale(${push}) translate(-540 -900)`}>
          <path d="M330 1220 L330 520 Q330 400 540 400 Q750 400 750 520 L750 1220 Z" fill="url(#stone)" />
          {/* 胸像：头 + 肩 */}
          <ellipse cx={540} cy={690} rx={74} ry={92} fill="#efece6" />
          <path d="M410 900 Q420 790 540 780 Q660 790 670 900 Z" fill="#efece6" />
          <text x={540} y={520} textAnchor="middle" fontFamily={SERIF} fontStyle="italic" fontSize={62} fill="#3b3a36" opacity={ramp(t, 23.7, 24.3)}>S = k. log W</text>
          <text x={540} y={1010} textAnchor="middle" fontFamily={SERIF} fontSize={30} fill="#3b3a36" letterSpacing={2}>LUDWIG BOLTZMANN</text>
          <text x={540} y={1066} textAnchor="middle" fontFamily={SERIF} fontSize={32} fill="#3b3a36">1844 – 1906</text>
          <rect x={250} y={1220} width={580} height={40} fill="#5d5a55" />
        </g>
        {Array.from({length: 40}, (_, i) => { const r = rng(300 + i); return <circle key={i} cx={100 + r() * 880 + Math.sin(t + i) * 20} cy={((r() * 1300 + t * 30) % 1300) + 300} r={1.5 + r() * 2} fill={ORD} opacity={0.3} />; })}
      </Svg>
      <Tag x={540} y={210} text="维也纳中央公墓 · 玻尔兹曼墓（示意）" center op={ramp(t, 23.6, 24.0)} color="#c9d3e3" size={30} />
      {/* 公式发光：刻字处的金色扫光（v1.2：随时间横向扫过，避免静态感） */}
      <AbsoluteFill style={{background: `radial-gradient(ellipse 220px 64px at ${ramp(t, 23.8, 26.5, 360, 720)}px ${500 + (1 - push) * 40}px, ${ORD}44, transparent)`, opacity: ramp(t, 23.8, 24.4)}} />
    </AbsoluteFill>
  );
};

// ---------- 30.3–41 人：由粒子组成，一直在用力维持形状 ----------
const inBody = (x: number, y: number) =>
  ((x - 540) ** 2 / 70 ** 2 + (y - 520) ** 2 / 82 ** 2 < 1) || // 头
  (x > 450 && x < 630 && y > 610 && y < 900) || // 躯干
  (x > 395 && x < 450 && y > 625 && y < 870) || (x > 630 && x < 685 && y > 625 && y < 870) || // 手臂
  (x > 460 && x < 535 && y > 900 && y < 1180) || (x > 545 && x < 620 && y > 900 && y < 1180); // 腿
const BODY = (() => {
  const r = rng(55), out: {x: number; y: number; ph: number; dx: number; dy: number}[] = [];
  while (out.length < 520) { const x = 380 + r() * 320, y = 430 + r() * 760; if (inBody(x, y)) out.push({x, y, ph: r() * 6.28, dx: (r() - 0.5) * 900, dy: (r() - 0.5) * 900}); }
  return out;
})();
const BodyScene: React.FC<{t: number}> = ({t}) => {
  const flow = ramp(t, 33.8, 34.4);
  const bulb = ramp(t, 37.4, 38.0);
  const beat = 1 + 0.06 * Math.max(0, Math.sin(t * 7.5)) ** 8;
  const shift = bulb * -150;
  return (
    <AbsoluteFill>
      <Svg>
        <g transform={`translate(${shift} 0) translate(540 800) scale(${(1 - bulb * 0.12) * beat}) translate(-540 -800)`}>
          <ellipse cx={540} cy={800} rx={260} ry={480} fill={C.warm} opacity={0.06 + flow * 0.06} style={{filter: 'blur(40px)'}} />
          {BODY.map((p, i) => {
            // 每个粒子在 4 秒周期里有一小段时间“掉出去”变冷，随后被新的暖色粒子补上
            const cyc = ((t * 0.25 + p.ph / 6.28) % 1);
            const loss = cyc > 0.86 ? (cyc - 0.86) / 0.14 : 0;
            const x = p.x + Math.sin(t * 2 + p.ph) * 3 + p.dx * loss * 0.3;
            const y = p.y + Math.cos(t * 2 + p.ph) * 3 + p.dy * loss * 0.3;
            return <circle key={i} cx={x} cy={y} r={4.2} fill={mix(ORD, COLD, loss)} opacity={1 - loss * 0.7} />;
          })}
        </g>
        {/* 能量进（橙）、热量出（蓝） */}
        {Array.from({length: 28}, (_, i) => {
          const ph = (t * 0.55 + i / 28) % 1;
          const inn = i % 2 === 0;
          const x = inn ? interpolate(ph, [0, 1], [60, 470]) + shift : interpolate(ph, [0, 1], [640, 1040]) + shift;
          const y = (inn ? 560 + (i % 7) * 50 : 620 + (i % 7) * 60) + Math.sin(ph * 9 + i) * 18;
          return <circle key={i} cx={x} cy={y} r={inn ? 7 : 6} fill={inn ? C.warm : COLD} opacity={flow * Math.sin(ph * Math.PI) * (1 - bulb * 0.45)} />;
        })}
        {/* 80 瓦灯泡（v1.2：灯丝与光晕随呼吸脉动） */}
        <g opacity={bulb} transform="translate(800 740)">
          <circle r={150 + (beat - 1) * 400} fill={C.warm} opacity={0.14 + (beat - 1) * 2.2} style={{filter: 'blur(30px)'}} />
          <path d="M-70 0 A70 70 0 1 1 70 0 Q50 40 40 80 L-40 80 Q-50 40 -70 0 Z" fill="#ffe2a8" opacity={0.88 + (beat - 1) * 1.8} style={{filter: `drop-shadow(0 0 ${26 + (beat - 1) * 350}px ${C.warm})`}} />
          <rect x={-40} y={86} width={80} height={44} rx={6} fill="#8a8f99" />
          <path d="M-22 20 L-10 -10 L0 20 L10 -10 L22 20" stroke="#c9762a" strokeWidth={4 + (beat - 1) * 30} fill="none" />
        </g>
      </Svg>
      <Tag x={540} y={1215} text="身体在持续换掉旧的、补上新的" center op={ramp(t, 31.0, 31.5) * (1 - flow)} color="#c9d3e3" />
      {/* v1.1：墨水段删掉后，“房间只是类比”的注释挤到这里 */}
      <Tag x={540} y={1262} text="热力学第二定律只严格适用于孤立系统（房间、人都只是类比）" center size={22} op={ramp(t, 31.0, 31.5) * (1 - flow)} />
      <Tag x={150} y={500} text="食物 · 氧气" op={flow * (1 - bulb)} color={C.warm} size={32} />
      <Tag x={760} y={540} text="热量 · 废物" op={flow * (1 - bulb)} color={COLD} size={32} />
      <Readout x={800} y={950} align="center" label="静息时的功率" value="≈ 80 W" color={C.warm} size={70} op={bulb} />
      <Tag x={540} y={1240} text="薛定谔《生命是什么》1944：生命以“负熵”为食" center size={26} op={ramp(t, 38.4, 38.9)} color="#c9d3e3" />
      <Readout x={90} y={190} label="体内" value={flow > 0.5 ? '有序 · 维持中' : '有序'} color={ORD} op={ramp(t, 30.6, 31.0)} size={40} />
    </AbsoluteFill>
  );
};

// ---------- 36.6–43.0 金句 1（v1.2：桥接句用“乱桌面 + 粒子人体”双微缩剪影，38.6s 再切扑克归位） ----------
const Quote1: React.FC<{t: number}> = ({t}) => {
  const bridge = ramp(t, 39.3, 39.7) * ramp(t, 41.1, 41.5, 1, 0);
  const cardsIn = ramp(t, 41.1, 41.5);
  const sweep = ramp(t, 41.3, 44.6, 0, 1, Easing.inOut(Easing.quad));
  const hx = 60 + sweep * 960;
  return (
    <AbsoluteFill>
      <Svg>
        {bridge > 0.01 && (
          <g opacity={bridge * 0.78}>
            <g transform="translate(290 880) scale(0.42) translate(-540 -860)">
              <rect x={120} y={400} width={840} height={920} rx={24} fill="#1c2433" stroke="#3c4a60" strokeWidth={6} />
              {DESK.map((d, i) => <rect key={i} x={d.x1 - d.w / 2} y={d.y1 - d.h / 2} width={d.w} height={d.h} rx={6} fill={d.c} transform={`rotate(${d.r1} ${d.x1} ${d.y1})`} />)}
            </g>
            <g transform="translate(790 880) scale(0.55) translate(-540 -800)">
              {BODY.filter((_, i) => i % 2 === 0).map((p, i) => (
                <circle key={i} cx={p.x + Math.sin(t * 2 + p.ph) * 4} cy={p.y + Math.cos(t * 2 + p.ph) * 4} r={5} fill={ORD} opacity={0.85} />
              ))}
            </g>
          </g>
        )}
        <g opacity={cardsIn} transform="translate(540 900) scale(0.92) translate(-540 -760)">
          {CARDS.map((c, i) => {
            const k = ramp(hx, c.xo - 40, c.xo + 60, 0, 1);
            const x = interpolate(k, [0, 1], [c.xr + Math.sin(t + c.ph) * 14, c.xo]);
            const y = interpolate(k, [0, 1], [c.yr + Math.cos(t + c.ph) * 14, c.yo]);
            return <Card key={i} x={x} y={y + 80} rot={c.rr * (1 - k)} s={c.s} n={c.n} glow={k * 0.7} op={0.55 + k * 0.45} />;
          })}
        </g>
        <rect x={hx - 30} y={560} width={60} height={820} fill={C.warm} opacity={cardsIn * 0.22 * Math.sin(sweep * Math.PI)} style={{filter: 'blur(26px)'}} />
      </Svg>
      <Readout x={540} y={1250} align="center" label="排法" value="回到 1 种" color={ORD} size={44} op={ramp(t, 44.3, 44.7)} />
    </AbsoluteFill>
  );
};

// ---------- 45.6–55 两个人：不联系就走散；有人发出一条消息，线又连上 ----------
const THREAD = (() => { const r = rng(77); return Array.from({length: 40}, (_, i) => ({u: i / 39, ph: r() * 6.28, fy: 200 + r() * 600, fx: (r() - 0.5) * 300})); })();
const People: React.FC<{t: number; apart: number; join: number; pulse: number}> = ({t, apart, join, pulse}) => {
  const ax = 330 - apart * 150, bx = 750 + apart * 150, y = 1080;
  const warm = 1 - apart * 0.7 + join * 0.7;
  const lost = apart * (1 - join);
  return (
    <g>
      {THREAD.map((p, i) => {
        const x = interpolate(p.u, [0, 1], [ax, bx]) + p.fx * lost;
        const yy = y + Math.sin(p.u * Math.PI) * 30 + Math.sin(t * 2 + p.ph) * 4 + p.fy * lost;
        return <circle key={i} cx={x} cy={yy} r={5} fill={mix(C.warm, COLD, lost)} opacity={1 - lost * 0.75} />;
      })}
      {pulse > 0 && pulse < 1 && <circle cx={interpolate(pulse, [0, 1], [ax, bx])} cy={y + Math.sin(pulse * Math.PI) * 30} r={14} fill="#fff" style={{filter: `drop-shadow(0 0 20px ${C.warm})`}} />}
      {[ax, bx].map((x, i) => (
        <g key={i}>
          <circle cx={x} cy={y} r={90} fill={mix(C.warm, COLD, 1 - Math.min(1, warm))} opacity={0.25} style={{filter: 'blur(24px)'}} />
          <circle cx={x} cy={y} r={34 + Math.sin(t * 3 + i) * 2} fill={mix('#ffd9a0', '#8fa6c8', 1 - Math.min(1, warm))} />
        </g>
      ))}
    </g>
  );
};
const ApartScene: React.FC<{t: number}> = ({t}) => {
  const apart = ramp(t, 45.9, 49.3, 0, 1, Easing.inOut(Easing.quad));
  const last = t < 46.9 ? '3 天' : t < 48.0 ? '3 个月' : '1 年';
  return (
    <AbsoluteFill>
      <Svg><Stars t={t} opacity={0.5} /><People t={t} apart={apart} join={0} pulse={0} /></Svg>
      <Readout x={540} y={300} align="center" label="上次联系" value={last} color={mix(C.warm, COLD, apart)} size={80} op={ramp(t, 45.9, 46.2)} />
    </AbsoluteFill>
  );
};
const Quote2: React.FC<{t: number}> = ({t}) => {
  const pulse = ramp(t, 50.2, 51.4, 0, 1, Easing.inOut(Easing.quad));
  const join = ramp(t, 51.0, 52.6, 0, 1, Easing.out(Easing.cubic));
  const halo = ramp(t, 51.4, 53.0, 0, 1, Easing.out(Easing.quad));
  const bx = 750 + (1 - join * 0.6) * 150;
  return (
    <AbsoluteFill>
      <Svg>
        <Stars t={t} opacity={0.5} />
        <People t={t} apart={1 - join * 0.6} join={join} pulse={pulse} />
        {halo > 0 && halo < 1 && <circle cx={bx} cy={1080} r={34 + halo * 170} fill="none" stroke={C.warm} strokeWidth={4 * (1 - halo)} opacity={(1 - halo) * 0.85} />}
      </Svg>
      <Tag x={540} y={1210} text="已发送" center op={ramp(t, 51.4, 51.8) * ramp(t, 54.2, 54.6, 1, 0)} color="#ffe8c2" size={34} />
    </AbsoluteFill>
  );
};

export const Entropy: React.FC = () => {
  const t = useCurrentFrame() / FPS;
  const q1 = LINES.find((l) => l.big && l.s < 45)!, q2 = LINES.find((l) => l.big && l.s > 45)!;
  const o = oldT(t); // v1 时间：场景内部动画、底色仍按 v1 写
  // 底色随情绪变：钩子暖→冷，原理段冷，生命段转暖，结尾暖
  const bg = o < 30 ? mix('#120d0a', '#060b16', ramp(o, 0.5, 4)) : mix('#060b16', '#140c08', ramp(o, 30.5, 34) * (1 - ramp(o, 45.6, 48) * 0.6) + ramp(o, 51, 53) * 0.6);
  const G = OFF.gas, L = OFF.life, Q = OFF.quote1, A = OFF.apart;
  return (
    <AbsoluteFill style={{background: bg, overflow: 'hidden'}}>
      <Scene t={t} s={SC.hook[0]} e={SC.hook[1]} inScale={1} outScale={1.5} dur={0.5}>{() => <HookScene t={t} />}</Scene>
      <Scene t={t} s={4.3} e={10.6} inScale={0.7} outScale={1.3} dur={0.5}>{() => <DeckScene t={t} />}</Scene>
      <Scene t={t} s={10.6} e={15.7} inScale={1.3} outScale={0.7}>{() => <CosmosScene t={t} />}</Scene>
      <Scene t={t} s={15.7} e={19.1} inScale={1.4} outScale={1.2} dur={0.5}>{() => <GasScene t={t + G} />}</Scene>
      <Scene t={t} s={19.1} e={22.5} inScale={0.8} outScale={1.3} dur={0.5}>{() => <FormulaScene t={t + G} />}</Scene>
      <Scene t={t} s={22.5} e={25.9} inScale={0.75} outScale={0.5} dur={0.5}>{() => <TombScene t={t + G} />}</Scene>
      <Scene t={t} s={SC.life[0]} e={SC.life[1]} inScale={1.4} outScale={0.8}>{() => <BodyScene t={t + L} />}</Scene>
      <Scene t={t} s={SC.quote1[0]} e={SC.quote1[1]} inScale={1.2} outScale={0.7} dur={0.6}>{() => <Quote1 t={t + Q} />}</Scene>
      <Scene t={t} s={SC.apart[0]} e={SC.apart[1]} inScale={1.3} outScale={1.0} dur={0.5}>{() => <ApartScene t={t + A} />}</Scene>
      <Scene t={t} s={SC.quote2[0]} e={SC.quote2[1]} inScale={1.0} outScale={1.0}>{() => <Quote2 t={t + A} />}</Scene>
      <BigQuote t={t} line={q1} y={250} keyColor={C.warm} />
      <BigQuote t={t} line={q2} y={520} keyColor={C.warm} size={96} />
      <AbsoluteFill style={{background: 'linear-gradient(180deg, transparent 66%, #0008 73%, #0008 83%, transparent 90%)'}} />
      <Subtitles t={t} lines={LINES} keyColor={t < SC.hook[1] ? RED : o > 45.6 ? C.warm : t >= SC.quote1[0] ? C.warm : C.gold} y={1390} />
      <Svg><Frame op={ramp(t, 4.4, 5.0) * (1 - ramp(t, SC.quote1[0], SC.quote1[0] + 0.5))} /></Svg>
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, transparent 55%, #000a 100%)'}} />
      <AbsoluteFill style={{background: '#000', opacity: ramp(t, SC.end[1] - 0.5, SC.end[1])}} />
    </AbsoluteFill>
  );
};
