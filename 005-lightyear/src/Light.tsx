// 005 光年：10 个场景，沿用 004 的画风（深蓝星空 + 发光天体 + 仪器读数），新增“光子”和对数距离尺；转场用镜头推拉
import React from 'react';
import {AbsoluteFill, Easing} from 'remotion';
import {useCurrentFrame} from 'remotion';
import {FPS, LINES, SC} from './tl';
import {BigQuote, C, Earth, Frame, MoonBody, Readout, Scene, SmallLine, Stars, Sun, Tag, Subtitles, fmt, ramp, rng} from './lib';

const EXPO = Easing.out(Easing.exp);
const LIN = (x: number) => x;
const EASE = Easing.inOut(Easing.cubic);
const RED = '#ff8f5a'; // 参宿四（红超巨星）的颜色
const PH = '#fff1c2'; // 光子的颜色

const Svg: React.FC<{children: React.ReactNode}> = ({children}) => (
  <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
    <defs>
      <radialGradient id="pg"><stop offset="0" stopColor={PH} stopOpacity={0.9} /><stop offset="1" stopColor={PH} stopOpacity={0} /></radialGradient>
      <radialGradient id="rg"><stop offset="0" stopColor="#fff2e0" /><stop offset="0.25" stopColor={RED} stopOpacity={0.9} /><stop offset="1" stopColor={RED} stopOpacity={0} /></radialGradient>
      <radialGradient id="wg"><stop offset="0" stopColor="#ffffff" /><stop offset="0.3" stopColor="#cfe0ff" stopOpacity={0.8} /><stop offset="1" stopColor="#cfe0ff" stopOpacity={0} /></radialGradient>
    </defs>
    {children}
  </svg>
);

// 光子：亮点 + 拖尾。pos(u) 给出 u 时刻的位置，拖尾就是往回取几个时刻
const Photon: React.FC<{pos: (u: number) => [number, number]; u: number; trail?: number; op?: number; r?: number}> = ({pos, u, trail = 0.12, op = 1, r = 9}) => {
  const [x, y] = pos(u);
  return (
    <g opacity={op}>
      {Array.from({length: 12}, (_, i) => {
        const k = (i + 1) / 12; const [px, py] = pos(u - trail * k);
        return <circle key={i} cx={px} cy={py} r={r * (1 - k * 0.75)} fill={PH} opacity={(1 - k) * 0.55} />;
      })}
      <circle cx={x} cy={y} r={r * 4} fill="url(#pg)" />
      <circle cx={x} cy={y} r={r} fill="#fff" />
    </g>
  );
};

// 一颗会发光的星：r 是核心半径，grad 选颜色
const Glow: React.FC<{x: number; y: number; r: number; grad?: string; op?: number}> = ({x, y, r, grad = 'wg', op = 1}) => (
  <g opacity={op}>
    <circle cx={x} cy={y} r={r * 6} fill={`url(#${grad})`} opacity={0.55} />
    <circle cx={x} cy={y} r={r * 2.2} fill={`url(#${grad})`} />
    <line x1={x - r * 7} y1={y} x2={x + r * 7} y2={y} stroke="#fff" strokeWidth={1.5} opacity={0.35} />
    <line x1={x} y1={y - r * 7} x2={x} y2={y + r * 7} stroke="#fff" strokeWidth={1.5} opacity={0.35} />
  </g>
);

// ---------- 场景 1（钩子）：猎户座，参宿四“熄灭”→ 重新亮起 ----------
const ORION: [number, number, number][] = [[380, 560, 9], [720, 610, 6], [500, 900, 5], [565, 878, 5], [630, 856, 5], [430, 1190, 5], [740, 1170, 7.5]];
const HookScene: React.FC<{t: number}> = ({t}) => {
  const off = ramp(t, 0.25, 0.8, 1, 0.04), back = ramp(t, 1.3, 1.6, 0, 1, EXPO);
  const bop = Math.max(off, back) * (0.9 + 0.1 * Math.sin(t * 9));
  const ring = ramp(t, 1.3, 2.3, 0, 1, EXPO);
  const zoom = ramp(t, 0, 2.0, 1, 1.04, LIN) + ramp(t, 2.0, 4.3, 0, 0.18, EASE); // v1.3：反转落地后镜头加速推向参宿四，不留“讲完了”的停顿
  const dimAll = Math.max(ramp(t, 0.3, 0.8, 1, 0.35), ramp(t, 1.3, 1.5, 0, 1)); // v1.2：参宿四熄灭时整张星座一起暗下去
  const shake = t > 0.78 && t < 1.1 ? Math.sin(t * 90) * 7 * ramp(t, 0.78, 1.1, 1, 0) : 0; // 熄灭瞬间轻微震屏
  return (
    <>
      <Svg>
        <Stars t={t} />
        <g transform={`translate(${380 + shake} 560) scale(${zoom}) translate(-380 -560)`}>
          <g opacity={dimAll}>
          <path d="M380 560 L500 900 L565 878 L630 856 L720 610 M500 900 L430 1190 M630 856 L740 1170" stroke="#9fb6d8" strokeWidth={2} fill="none" strokeDasharray="4 10" opacity={0.35} />
          {ORION.slice(1).map(([x, y, r], i) => <Glow key={i} x={x} y={y} r={r * 0.6} />)}
          </g>
          <Glow x={380} y={560} r={16} grad="rg" op={bop} />
          {t > 0.6 && t < 1.3 && <circle cx={380} cy={560} r={70} fill="none" stroke={C.dim} strokeWidth={3} strokeDasharray="8 10" opacity={ramp(t, 0.6, 0.9)} />}
          {t > 1.3 && <circle cx={380} cy={560} r={40 + ring * 320} fill="none" stroke={RED} strokeWidth={6 * (1 - ring) + 1} opacity={1 - ring} />}
        </g>
        <Frame op={1} />
      </Svg>
      <Tag x={480} y={520} text="熄灭了？" color="#c9d3e3" size={58} op={ramp(t, 0.6, 0.8) * ramp(t, 1.2, 1.3, 1, 0)} />
      <Tag x={480} y={520} text="还亮着！" color={C.cyan} size={58} op={ramp(t, 1.35, 1.6)} />
      <Tag x={540} y={250} text="猎户座 · 参宿四" color={C.dim} center op={ramp(t, 1.6, 1.9)} />
    </>
  );
};

// ---------- 场景 2：光速。光子绕地球跑，1 秒 7.5 圈 ----------
const SpeedScene: React.FC<{t: number}> = ({t}) => {
  const cx = 540, cy = 780, R = 250;
  // 前 3.3 秒：光子慢放绕行（让人看清是一个光点）；3.3 秒起：计时 0→1 秒（慢放 2.6 倍），圈数 0→7.5
  const sec = ramp(t, 3.4, 6.0, 0, 1, LIN);
  const laps = ramp(t, 0, 3.3, 0, 0.9, LIN) + sec * 7.5;
  const pos = (u: number): [number, number] => {
    const L = ramp(u, 0, 3.3, 0, 0.9, LIN) + ramp(u, 3.4, 6.0, 0, 7.5, LIN);
    const a = -Math.PI / 2 + L * Math.PI * 2; return [cx + R * Math.cos(a), cy + R * Math.sin(a) * 0.36];
  };
  const km = ramp(t, 0.2, 2.2, 0, 299792, Easing.out(Easing.cubic));
  const front = Math.sin(-Math.PI / 2 + laps * Math.PI * 2) > 0; // 在地球前面才压住地球
  return (
    <>
      <Svg>
        <Stars t={t + 10} dx={-t * 6} />
        <ellipse cx={cx} cy={cy} rx={R} ry={R * 0.36} fill="none" stroke={C.cyan} strokeWidth={2} strokeDasharray="5 12" opacity={0.35} />
        {!front && <Photon pos={pos} u={t} trail={sec > 0 ? 0.05 : 0.5} />}
        <g transform={`translate(${cx} ${cy}) scale(${ramp(t, 0, 6.4, 1, 1.08, LIN)})`}><Earth id="e2" r={170} spin={t * 0.25} /></g>
        {front && <Photon pos={pos} u={t} trail={sec > 0 ? 0.05 : 0.5} />}
        <Frame op={1} />
      </Svg>
      <Readout x={110} y={240} label="光速" value={`${fmt(km)} km/s`} color={C.cyan} />
      <Readout x={970} y={1080} align="right" label={sec > 0 ? '计时（慢放）' : '真实光速下'} value={`${sec.toFixed(3)} s`} op={ramp(t, 3.2, 3.5)} />
      <Readout x={110} y={1080} label="绕地球" value={`${Math.min(7.5, sec * 7.5).toFixed(1)} 圈`} color={C.gold} op={ramp(t, 3.2, 3.5)} />
    </>
  );
};

// ---------- 场景 3：月光 1.3 秒 ----------
const MoonScene: React.FC<{t: number}> = ({t}) => {
  const ex = 300, ey = 1040, mx = 800, my = 420;
  const u = ramp(t, 0.5, 1.78, 0, 1, LIN); // 真实时长 1.28 秒
  const pos = (v: number): [number, number] => { const k = ramp(v, 0.5, 1.78, 0, 1, LIN); return [mx + (ex - mx) * k, my + (ey - my) * k]; };
  return (
    <>
      <Svg>
        <Stars t={t + 20} />
        <line x1={mx} y1={my} x2={ex} y2={ey} stroke={C.cyan} strokeWidth={2} strokeDasharray="5 12" opacity={0.4} />
        <g transform={`translate(${ex} ${ey})`}><Earth id="e3" r={120} spin={1 + t * 0.2} /></g>
        <g transform={`translate(${mx} ${my})`}><MoonBody id="m3" r={56} glow={1.3} /></g>
        {u < 1 && t > 0.45 && <Photon pos={pos} u={t} trail={0.18} />}
        {u >= 1 && <circle cx={ex} cy={ey} r={120 + ramp(t, 1.78, 2.6, 0, 90)} fill="none" stroke={PH} strokeWidth={4} opacity={ramp(t, 1.78, 2.6, 0.8, 0)} />}
      </Svg>
      <Readout x={110} y={240} label="月地距离" value="384,400 km" />
      <Readout x={970} y={1130} align="right" label="光走了" value={`${(u * 1.28).toFixed(2)} s`} color={C.gold} />
    </>
  );
};

// ---------- 场景 4：阳光 8 分 20 秒（快进） ----------
const SunScene: React.FC<{t: number}> = ({t}) => {
  const sx = 120, sy = 330, ex = 860, ey = 1060;
  const k = ramp(t, 0.4, 2.8, 0, 1, LIN), s = Math.round(k * 499);
  const pos = (v: number): [number, number] => { const q = ramp(v, 0.4, 2.8, 0, 1, LIN); return [sx + 260 + (ex - sx - 260) * q, sy + 180 + (ey - sy - 180) * q]; };
  return (
    <>
      <Svg>
        <Stars t={t + 30} opacity={0.6} />
        <g transform={`translate(${sx} ${sy})`}><Sun id="s4" r={300} t={t} /></g>
        <line x1={sx + 260} y1={sy + 180} x2={ex} y2={ey} stroke={C.gold} strokeWidth={2} strokeDasharray="5 12" opacity={0.35} />
        <g transform={`translate(${ex} ${ey})`}><Earth id="e4" r={34} spin={t} glow={1.2} /></g>
        {k < 1 && <Photon pos={pos} u={t} trail={0.25} />}
      </Svg>
      <Readout x={970} y={240} align="right" label="日地距离" value="1.496 亿 km" />
      <Readout x={110} y={1150} label="光走了（快进）" value={`${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`} color={C.gold} size={60} />
    </>
  );
};

// ---------- 场景 5：对数距离尺（光要走多久）→ 参宿四 → 明朝 ----------
const X = (sec: number) => 150 + 250 * Math.log10(sec);
const YR = 3.156e7;
const TICKS: [number, string][] = [[1, '1 秒'], [60, '1 分'], [3600, '1 小时'], [86400, '1 天'], [YR, '1 年'], [100 * YR, '100 年'], [1e4 * YR, '1 万年']];
const MARKS: {sec: number; name: string; val: string; color: string}[] = [
  {sec: 1.28, name: '月亮', val: '1.3 秒', color: C.moon},
  {sec: 499, name: '太阳', val: '8 分 19 秒', color: C.gold},
  {sec: 4.24 * YR, name: '比邻星', val: '4.24 年', color: C.cyan},
  {sec: 550 * YR, name: '参宿四', val: '约 550 年', color: RED},
];
const LadderScene: React.FC<{t: number}> = ({t}) => {
  const cam = t < 3.4 ? ramp(t, 0, 1.4, X(499), X(4.24 * YR)) : ramp(t, 3.4, 4.8, X(4.24 * YR), X(550 * YR));
  const y = 820, ming = ramp(t, 6.9, 7.6);
  const year = Math.round(ramp(t, 7.0, 8.6, 2026, 1476, Easing.out(Easing.cubic)));
  return (
    <>
      <Svg>
        <Stars t={t + 40} dx={-cam * 0.05} />
        <g transform={`translate(${540 - cam} 0)`} opacity={1 - ming * 0.85}>
          <line x1={0} y1={y} x2={3300} y2={y} stroke={C.cyan} strokeWidth={3} opacity={0.5} />
          {TICKS.map(([s, l], i) => (
            <g key={i}>
              <line x1={X(s)} y1={y - 14} x2={X(s)} y2={y + 14} stroke={C.cyan} strokeWidth={3} opacity={0.6} />
              <text x={X(s)} y={y + 60} fill={C.dim} fontSize={28} textAnchor="middle" fontFamily="Noto Sans CJK SC">{l}</text>
            </g>
          ))}
          {[0, 1, 2, 3, 4, 5].map((i) => { const u = ((t * 0.55 + i / 6) % 1); return <Photon key={i} pos={(v) => [X(1.28) + (3200 - X(1.28)) * (((v * 0.55 + i / 6) % 1 + 1) % 1), y]} u={t} trail={0.18} r={6} op={Math.sin(u * Math.PI)} />; })}
          {MARKS.map((m, i) => {
            const hot = Math.abs(X(m.sec) - cam) < 140;
            return (
              <g key={i}>
                <circle cx={X(m.sec)} cy={y} r={hot ? 18 : 11} fill={m.color} />
                <circle cx={X(m.sec)} cy={y} r={hot ? 44 : 26} fill="none" stroke={m.color} strokeWidth={2} opacity={0.5 + 0.3 * Math.sin(t * 4)} />
                <text x={X(m.sec)} y={y - 140} fill={m.color} fontSize={hot ? 72 : 34} fontWeight={700} textAnchor="middle" fontFamily="Noto Sans CJK SC">{m.name}</text>
                <text x={X(m.sec)} y={y - 70} fill={C.ink} fontSize={hot ? 56 : 28} textAnchor="middle" fontFamily="Noto Sans Mono CJK SC">{m.val}</text>
              </g>
            );
          })}
        </g>
        {(() => { const pk = ramp(t, 3.4, 4.6); const k0 = ramp(t, 0.6, 1.4) * (1 - pk), k1 = pk * (1 - ming);
          return <>{k0 > 0 && <Glow x={540} y={480} r={20 + Math.sin(t * 3) * 2} op={k0} />}{k1 > 0 && <Glow x={540} y={480} r={30 + Math.sin(t * 2.2) * 2} grad="rg" op={k1} />}</>; })()}
        {ming > 0 && <g opacity={ming * 0.45} transform={`rotate(${t * 4} 540 640)`}>
          {[120, 220, 320].map((r) => <circle key={r} cx={540} cy={640} r={r} fill="none" stroke="#c9a46a" strokeWidth={1.5} />)}
          {Array.from({length: 28}, (_, i) => { const a = (i / 28) * Math.PI * 2; return <line key={i} x1={540 + Math.cos(a) * 120} y1={640 + Math.sin(a) * 120} x2={540 + Math.cos(a) * 320} y2={640 + Math.sin(a) * 320} stroke="#c9a46a" strokeWidth={1} opacity={0.6} />; })}
          {Array.from({length: 40}, (_, i) => { const r = rng(200 + i); const a = r() * 6.28, d = 140 + r() * 170; return <circle key={i} cx={540 + Math.cos(a) * d} cy={640 + Math.sin(a) * d} r={2 + r() * 3} fill="#e8c88e" />; })}
        </g>}
        {ming > 0 && <Glow x={540} y={640} r={16 + ming * 22 + Math.sin(t * 2.2) * 2} grad="rg" op={ming} />}
        <Frame op={1} />
      </Svg>
      <Tag x={540} y={250} text="光从那里走到你眼里，要多久（对数刻度）" color={C.dim} center op={1 - ming} />
      <Readout x={540} y={940} align="center" label="光出发的那一年" value={`约 ${year} 年`} color={C.gold} size={76} op={ming} />
      <div style={{position: 'absolute', left: 540, top: 1110, transform: 'translateX(-50%)', opacity: ramp(t, 8.4, 8.9), display: 'flex', alignItems: 'center', gap: 22}}>
        <div style={{width: 74, height: 74, border: `4px solid #d9483b`, color: '#ff6a55', fontFamily: '"Noto Serif CJK SC", serif', fontSize: 50, fontWeight: 900,
          display: 'flex', alignItems: 'center', justifyContent: 'center', transform: `rotate(-6deg) scale(${ramp(t, 8.4, 8.8, 1.6, 1, EXPO)})`}}>明</div>
        <div style={{fontFamily: '"Noto Sans CJK SC", sans-serif', fontSize: 32, color: C.ink, letterSpacing: 3, whiteSpace: 'nowrap'}}>成化年间 · 距离误差约 ±80 光年</div>
      </div>
    </>
  );
};

// ---------- 场景 6：转折。会不会不在了？→ 4000 光年泡泡 → 一万年才熄灭一颗 → 都还亮着 ----------
const DOTS = (() => {
  const r = rng(31);
  return Array.from({length: 320}, (_, i) => {
    const a = r() * 6.283, d = i < 4 ? 1.06 + r() * 0.18 : r() ** 1.6; // 前 4 颗在泡泡外（少数更远的亮星）
    return {a, d, s: 1.4 + r() ** 3 * 4, p: r() * 6.28};
  });
})();
const beat = (t: number, at: number) => Math.exp(-(((t - at) / 0.12) ** 2)); // 心跳：at 秒处的一下短脉冲
const TurnScene: React.FC<{t: number}> = ({t}) => {
  const q = ramp(t, 0, 3.3), bub = ramp(t, 3.1, 4.3, 0, 1, EXPO), bars = ramp(t, 6.9, 7.6), lit = ramp(t, 10.5, 11.6);
  const cx = 540, cy = ramp(t, 6.6, 7.4, 780, 600), R = ramp(t, 6.6, 7.4, 400, 300);
  const b1 = ramp(t, 7.2, 8.0, 0, 1), b3 = ramp(t, 7.6, 8.5, 0, 1), b2 = ramp(t, 8.2, 9.8, 0, 1);
  const clr = ramp(t, 10.4, 10.7); // v1.3：0 颗弹出前清屏，视线只留给金色星群和“0 颗”
  const pulse = ramp(t, 9.8, 9.95) * ramp(t, 9.95, 10.4, 1, 0); // v1.3：黄条走满的瞬间亮一下
  return (
    <>
      <Svg>
        <Stars t={t + 50} opacity={0.7} />
        {bub < 1 && <Glow x={540} y={760} r={(26 + Math.sin(t * 3) * 3 * q) * (1 + 0.35 * (beat(t, 0.9) + beat(t, 1.9)) + ramp(t, 0, 3.1, 0, 0.25, LIN))} grad="rg" op={(1 - bub) * Math.min(1, 0.55 + 0.45 * Math.abs(Math.sin(t * 1.7)) + 0.5 * (beat(t, 0.9) + beat(t, 1.9)))} />}
        <g opacity={bub}>
          <circle cx={cx} cy={cy} r={R * bub} fill="#7fd6ff08" stroke={C.cyan} strokeWidth={2} strokeDasharray="6 10" opacity={0.6 * (1 - 0.75 * clr)} />
          {DOTS.map((d, i) => {
            const k = ramp(t, 3.2 + d.d * 1.2, 3.6 + d.d * 1.2);
            const tw = 0.55 + 0.45 * Math.sin(t * 3 + d.p);
            return <circle key={i} cx={cx + Math.cos(d.a) * d.d * R} cy={cy + Math.sin(d.a) * d.d * R} r={d.s * (1 + lit * 0.6)} fill={lit > 0 ? C.gold : '#cfe0ff'} opacity={k * (lit > 0 ? 0.6 + 0.4 * tw : tw)} />;
          })}
          <circle cx={cx} cy={cy} r={7} fill={C.gold} />
        </g>
        <Frame op={1} />
      </Svg>
      <Tag x={cx} y={cy + 16} text="你在这里" color={C.gold} size={26} center op={bub * (1 - bars)} />
      <Tag x={cx} y={cy - R - 56} text="半径 4000 光年" color={C.cyan} size={30} center op={bub * (1 - clr)} />
      <Readout x={110} y={200} label="肉眼可见（全天）" value="≈ 9,000 颗" op={bub * (1 - clr)} />
      <Tag x={780} y={210} text="示意，不按比例" color={C.dim} size={24} op={bub * 0.8 * (1 - clr)} />
      <div style={{position: 'absolute', left: 140, top: 960, opacity: bars * ramp(t, 10.1, 10.5, 1, 0)}}>
        <div style={{fontFamily: '"Noto Sans CJK SC"', fontSize: 30, color: C.cyan, letterSpacing: 3}}>光在路上：几百 ~ 4000 年</div>
        <div style={{height: 22, width: 800 * 0.4 * b1, background: C.cyan, borderRadius: 11, margin: '12px 0 34px', boxShadow: `0 0 18px ${C.cyan}`}} />
        <div style={{fontFamily: '"Noto Sans CJK SC"', fontSize: 30, color: C.ink, letterSpacing: 3, opacity: ramp(t, 7.5, 7.9)}}>人类有文字的历史：约 5,000 年</div>
        <div style={{height: 22, width: 800 * 0.5 * b3, background: C.ink, borderRadius: 11, margin: '12px 0 34px', boxShadow: `0 0 18px ${C.ink}88`}} />
        <div style={{fontFamily: '"Noto Sans CJK SC"', fontSize: 30, color: C.gold, letterSpacing: 3}}>熄灭一颗：约 10,000 年</div>
        <div style={{height: 22, width: 800 * b2, background: C.gold, borderRadius: 11, marginTop: 12, boxShadow: `0 0 ${18 + 40 * pulse}px ${C.gold}`, filter: `brightness(${1 + 0.6 * pulse})`}} />
      </div>
      <div style={{position: 'absolute', inset: 0, transform: `scale(${lit > 0 ? ramp(t, 10.5, 10.85, 0.8, 1.05) - ramp(t, 10.85, 11.15, 0, 0.05) : 0.8})`, transformOrigin: '540px 1080px'}}>
        <div style={{position: 'absolute', inset: 0, transform: `scale(${1 + 0.03 * Math.sin((t - 10.5) * 3.2) * lit})`, transformOrigin: '540px 1080px'}}>
          <Readout x={540} y={990} align="center" label="此刻已熄灭的" value="大概率 0 颗" color={C.gold} size={128} op={lit} />
        </div>
      </div>
    </>
  );
};

// ---------- 场景 7：金句 1。一颗星的光一路流向你 ----------
const Quote1: React.FC<{t: number}> = ({t}) => {
  const sx = 540, sy = 1020;
  return (
    <Svg>
      <Stars t={t + 70} dy={-t * 10} />
      {Array.from({length: 9}, (_, i) => {
        const ang = -0.5 + i * 0.125;
        return <Photon key={i} pos={(v) => { const k = ((v * 0.35 + i * 0.37) % 1); return [sx + Math.sin(ang) * k * 900, sy + Math.cos(ang) * k * 1100]; }} u={t} trail={0.25} r={5 + (i % 3)} op={0.8} />;
      })}
      <Glow x={sx} y={sy} r={22 + Math.sin(t * 2) * 2} />
    </Svg>
  );
};

// ---------- 场景 8：仙女座星系，250 万光年 ----------
const ARMS = (() => {
  const r = rng(53);
  return Array.from({length: 520}, (_, i) => {
    const arm = i % 2, k = r() ** 0.8, th = k * 9 + arm * Math.PI + (r() - 0.5) * 0.7;
    return {th, rad: 30 + k * 360 + (r() - 0.5) * 40, s: 1 + r() ** 4 * 3.5, b: r()};
  });
})();
const AndroScene: React.FC<{t: number}> = ({t}) => {
  const cx = 540, cy = 760, spin = t * 0.06, z = ramp(t, 0, 4.2, 0.92, 1.05, LIN);
  return (
    <>
      <Svg>
        <Stars t={t + 80} />
        <g transform={`translate(${cx} ${cy}) rotate(-32) scale(${z * 1.35} ${z * 1.35 * 0.42})`}>
          <circle r={160} fill="url(#wg)" opacity={0.5} />
          {ARMS.map((p, i) => <circle key={i} cx={Math.cos(p.th + spin) * p.rad} cy={Math.sin(p.th + spin) * p.rad} r={p.s} fill={p.b > 0.8 ? '#ffd9a8' : '#bcd3ff'} opacity={0.35 + 0.5 * p.b} />)}
          <circle r={50} fill="#fff4dc" opacity={0.9} />
        </g>
      </Svg>
      <Readout x={110} y={240} label="仙女座星系" value={`${fmt(ramp(t, 0.3, 2.2, 0, 2500000, Easing.out(Easing.cubic)))} 光年`} color={C.gold} />
      <Tag x={110} y={1110} text="通常条件下肉眼可见的最远天体" color={C.dim} size={30} op={ramp(t, 0.8, 1.3)} />
    </>
  );
};

// ---------- 场景 9：金句 2。地平线上仰望，星光像信一样缓缓落下 ----------
const STREAKS = (() => { const r = rng(91); return Array.from({length: 26}, () => ({x: r() * 1080, y0: 120 + r() * 700, v: 40 + r() * 70, l: 40 + r() * 90, p: r()})); })();
const Quote2: React.FC<{t: number}> = ({t}) => {
  const px = 640, py = 1655; // 剪影的头（放大前的坐标）
  const S = 2.1, hy = 1700 - (1700 - (py - 52)) * S; // v1.2：剪影以脚为基点放大 2.1 倍，hy=放大后头的中心
  const srcs: [number, number, string][] = [[200, 300, RED], [880, 220, '#bcd3ff'], [120, 760, '#cfe0ff'], [960, 640, PH]];
  return (
    <Svg>
      <Stars t={t + 90} dy={t * 6} />
      <Glow x={200} y={300} r={12} grad="rg" />
      <Glow x={880} y={220} r={9} />
      {STREAKS.map((s, i) => {
        const y = s.y0 + ((t * s.v + s.p * 600) % 600);
        return <line key={i} x1={s.x} y1={y - s.l} x2={s.x} y2={y} stroke={PH} strokeWidth={2} opacity={0.3 * Math.sin(((t * s.v + s.p * 600) % 600) / 600 * Math.PI)} strokeLinecap="round" />;
      })}
      {srcs.map(([sx, sy, col], i) => [0, 1, 2].map((j) => {
        const pos = (v: number): [number, number] => { const k = ((v * 0.32 + i * 0.23 + j / 3) % 1 + 1) % 1; const e = k * k; return [sx + (px - sx) * e, sy + (hy - sy) * e]; };
        return <Photon key={`${i}-${j}`} pos={pos} u={t} trail={0.3} r={5} op={ramp(t, 0.3 + i * 0.3, 1.0 + i * 0.3) * 0.9} />;
      }))}
      <circle cx={px} cy={hy} r={90 + 20 * Math.sin(t * 2.4)} fill="url(#pg)" opacity={ramp(t, 1, 2.5) * 0.5} />
      <path d="M0 1700 Q 260 1640 520 1680 T 1080 1650 L1080 1920 L0 1920 Z" fill="#02050c" />
      <path d="M0 1700 Q 260 1640 520 1680 T 1080 1650" stroke="#2a3a58" strokeWidth={2} fill="none" />
      {/* 仰望的人：头微微上扬 */}
      <defs><filter id="rim" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation={2.5} /></filter></defs>
      <g transform={`translate(${px} 1700) scale(${S}) translate(${-px} -1700)`}>
        {/* 冷色轮廓光：先画一层模糊的亮边，再盖上黑色剪影 */}
        <g fill="none" stroke="#9cc4ff" strokeWidth={3} opacity={0.55 + 0.25 * ramp(t, 0.5, 2)} filter="url(#rim)">
          <ellipse cx={px} cy={py - 52} rx={17} ry={20} transform={`rotate(-18 ${px} ${py - 52})`} />
          <path d={`M${px - 30} 1700 Q ${px - 28} ${py - 22} ${px - 4} ${py - 30} Q ${px + 22} ${py - 26} ${px + 30} 1700`} />
        </g>
        <g fill="#02050c" stroke="#5f7fb0" strokeWidth={1}>
          <ellipse cx={px} cy={py - 52} rx={17} ry={20} transform={`rotate(-18 ${px} ${py - 52})`} />
          <path d={`M${px - 30} 1700 Q ${px - 28} ${py - 22} ${px - 4} ${py - 30} Q ${px + 22} ${py - 26} ${px + 30} 1700 Z`} />
        </g>
      </g>
      {/* v1.2：光汇入后，人的眼睛位置亮起一颗暖色星点（情绪高潮） */}
      <Glow x={px} y={hy - 34} r={11 + 3 * Math.sin(t * 3)} op={ramp(t, 2.0, 2.8)} />
    </Svg>
  );
};

export const Light: React.FC = () => {
  const t = useCurrentFrame() / FPS;
  const q1 = LINES.find((l) => l.big && l.s < 45)!, q2 = LINES.find((l) => l.big && l.s > 45)!, tail = LINES.find((l) => l.small)!;
  return (
    <AbsoluteFill style={{background: C.bg, overflow: 'hidden'}}>
      <Scene t={t} s={SC.hook[0]} e={SC.hook[1]} inScale={1} outScale={1.5} dur={0.5}>{(lt) => <HookScene t={lt} />}</Scene>
      <Scene t={t} s={SC.speed[0]} e={SC.speed[1]} inScale={0.7} outScale={1.4} dur={0.6}>{(lt) => <SpeedScene t={lt} />}</Scene>
      <Scene t={t} s={SC.moon[0]} e={SC.moon[1]} inScale={1.3} outScale={0.6}>{(lt) => <MoonScene t={lt} />}</Scene>
      <Scene t={t} s={SC.sun[0]} e={SC.sun[1]} inScale={1.4} outScale={0.5} dur={0.7}>{(lt) => <SunScene t={lt} />}</Scene>
      <Scene t={t} s={SC.ladder[0]} e={SC.ladder[1]} inScale={1.5} outScale={1.3}>{(lt) => <LadderScene t={lt} />}</Scene>
      <Scene t={t} s={SC.turn[0]} e={SC.turn[1]} inScale={0.75} outScale={1.2}>{(lt) => <TurnScene t={lt} />}</Scene>
      <Scene t={t} s={SC.quote1[0]} e={SC.quote1[1]} inScale={1.1} outScale={0.6} dur={0.7}>{(lt) => <Quote1 t={lt} />}</Scene>
      <Scene t={t} s={SC.andro[0]} e={SC.andro[1]} inScale={1.6} outScale={1.25}>{(lt) => <AndroScene t={lt} />}</Scene>
      <Scene t={t} s={SC.quote2[0]} e={SC.quote2[1]} inScale={0.85} outScale={1.0}>{(lt) => <Quote2 t={lt} />}</Scene>
      <BigQuote t={t} line={q1} y={300} />
      <BigQuote t={t} line={q2} y={560} keyColor={C.warm} size={96} />
      <SmallLine t={t} line={tail} y={900} keyColor={C.warm} />
      <AbsoluteFill style={{background: 'linear-gradient(180deg, transparent 66%, #0008 73%, #0008 83%, transparent 90%)'}} />
      <Subtitles t={t} lines={LINES} keyColor={t < SC.hook[1] ? RED : C.gold} y={1390} />
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, transparent 55%, #000a 100%)'}} />
      <AbsoluteFill style={{background: '#000', opacity: ramp(t, SC.end[1] - 0.5, SC.end[1])}} />
    </AbsoluteFill>
  );
};
