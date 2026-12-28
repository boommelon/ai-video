// 004 月亮正在离开地球：8 个场景，统一画风（深蓝星空 + 发光天体 + 仪器读数），转场用镜头推拉
import React from 'react';
import {AbsoluteFill, Easing, useCurrentFrame} from 'remotion';
import {FPS, LINES, SC} from './tl';
import {BigQuote, C, Corona, Earth, Frame, MoonBody, Readout, Scene, SmallLine, Stars, Sun, Tag, Subtitles, fmt, ramp} from './lib';

const EXPO = Easing.out(Easing.exp);

const Svg: React.FC<{children: React.ReactNode}> = ({children}) => (
  <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>{children}</svg>
);
const P = (cx: number, cy: number, R: number, a: number) => [cx + R * Math.cos(a), cy + R * Math.sin(a)];
// 圆弧箭头：从角度 a0 走到 a1（弧度，屏幕坐标），终点画箭头
const ArcArrow: React.FC<{cx: number; cy: number; R: number; a0: number; a1: number; color: string; op: number; prog?: number}> = ({cx, cy, R, a0, a1, color, op, prog = 1}) => {
  const a = a0 + (a1 - a0) * prog;
  const [x0, y0] = P(cx, cy, R, a0), [x1, y1] = P(cx, cy, R, a);
  const large = Math.abs(a - a0) > Math.PI ? 1 : 0, sweep = a > a0 ? 1 : 0;
  const dir = Math.sign(a1 - a0), tx = -Math.sin(a) * dir, ty = Math.cos(a) * dir, nx = -ty, ny = tx;
  return (
    <g opacity={op}>
      <path d={`M${x0} ${y0} A${R} ${R} 0 ${large} ${sweep} ${x1} ${y1}`} stroke={color} strokeWidth={5} fill="none" strokeLinecap="round" />
      {prog > 0.05 && <path d={`M${x1 + tx * 26} ${y1 + ty * 26} L${x1 + nx * 13} ${y1 + ny * 13} L${x1 - nx * 13} ${y1 - ny * 13} Z`} fill={color} />}
    </g>
  );
};
const Arrow: React.FC<{x0: number; y0: number; x1: number; y1: number; color: string; op: number; prog?: number; w?: number}> = ({x0, y0, x1, y1, color, op, prog = 1, w = 5}) => {
  const x = x0 + (x1 - x0) * prog, y = y0 + (y1 - y0) * prog, L = Math.hypot(x1 - x0, y1 - y0), ux = (x1 - x0) / L, uy = (y1 - y0) / L;
  return (
    <g opacity={op}>
      <line x1={x0} y1={y0} x2={x - ux * 20} y2={y - uy * 20} stroke={color} strokeWidth={w} strokeLinecap="round" />
      {prog > 0.05 && <path d={`M${x} ${y} L${x - ux * 30 - uy * 14} ${y - uy * 30 + ux * 14} L${x - ux * 30 + uy * 14} ${y - uy * 30 - ux * 14} Z`} fill={color} />}
    </g>
  );
};

// ---------- 场景 1：月亮在后退（结果前置的钩子）+ 3.8 厘米 + 指甲尺 ----------
const SpaceScene: React.FC<{t: number}> = ({t}) => {
  const my = ramp(t, 0, 10, 610, 470, (x) => x), mr = ramp(t, 0, 10, 90, 80, (x) => x);
  const cm = ramp(t, 3.9, 5.6, 0, 3.8);
  const ruler = ramp(t, 6.8, 7.3), fill = ramp(t, 7.2, 8.6, 0, 3.8);
  const x0 = 160, px = 152; // 1 厘米 = 152 像素
  return (
    <>
      <Svg>
        <Stars t={t} dy={-t * 4} />
        {[4, 3, 2, 1].map((k) => <circle key={k} cx={540} cy={my + k * 34} r={mr} fill="#cfd8ea" opacity={0.05 * (5 - k)} />)}
        <line x1={540} y1={1500} x2={540} y2={my + mr + 16} stroke={C.cyan} strokeWidth={3} strokeDasharray="10 14" strokeDashoffset={t * 40} opacity={ramp(t, 0.3, 1.0) * 0.7} />
        <g transform={`translate(540 ${my})`}><MoonBody id="m1" r={mr} spin={t * 0.03} /></g>
        <g transform="translate(540 2330)"><Earth id="e1" r={820} spin={t * 0.08} /></g>
        <g opacity={ruler}>
          <rect x={x0 - 30} y={1035} width={5 * px + 60} height={150} rx={18} fill="#071425" stroke={C.cyan} strokeOpacity={0.35} />
          <rect x={x0} y={1060} width={fill * px} height={34} rx={6} fill={C.gold} opacity={0.9} />
          {Array.from({length: 51}, (_, i) => (
            <line key={i} x1={x0 + i * px / 10} x2={x0 + i * px / 10} y1={1100} y2={1100 + (i % 10 === 0 ? 40 : i % 5 === 0 ? 26 : 14)} stroke="#cfe6ff" strokeWidth={i % 10 === 0 ? 3 : 1.5} opacity={0.8} />
          ))}
          {Array.from({length: 6}, (_, i) => <text key={i} x={x0 + i * px} y={1172} fill="#cfe6ff" fontSize={24} textAnchor="middle" fontFamily="Noto Sans Mono CJK SC">{i}</text>)}
          <line x1={x0 + 3.8 * px} x2={x0 + 3.8 * px} y1={1048} y2={1100} stroke={C.gold} strokeWidth={4} opacity={ramp(t, 8.4, 8.8)} />
        </g>
      </Svg>
      <Frame op={ramp(t, 0.2, 1)} />
      <Readout x={580} y={760} label="地月距离" value="384,400 km" op={ramp(t, 0.5, 1.1)} />
      <Readout x={580} y={880} label="一年后" value={`+ ${fmt(cm, 1)} cm`} color={C.gold} op={ramp(t, 3.7, 4.1)} />
      <Tag x={540} y={150} text="◀◀ 时光倒带 · 回到今天" center color={C.cyan} size={34} op={Math.min(ramp(t, 0.1, 0.4), ramp(t, 2.6, 3.2, 1, 0))} />
      <Tag x={x0 + 3.8 * px} y={1196} text="3.8 cm ≈ 指甲一年长出的长度" center op={ramp(t, 8.5, 9.0)} color={C.gold} />
    </>
  );
};

// ---------- 场景 2：快进 10 亿年，轨道慢慢变大 ----------
const OrbitScene: React.FC<{t: number}> = ({t}) => {
  const cx = 540, cy = 830, R0 = 330, g = ramp(t, 0.8, 6.3, 0, 1, (x) => x);
  const R = (tt: number) => R0 * (1 + 0.1 * ramp(tt, 0.8, 6.3, 0, 1, (x) => x));
  const ang = (tt: number) => -Math.PI / 2 - tt * 1.7;
  const years = g * 1e9, km = years * 3.8e-5;
  return (
    <>
      <Svg>
        <Stars t={t + 10} />
        <circle cx={cx} cy={cy} r={R0} fill="none" stroke="#5f7da8" strokeWidth={2} strokeDasharray="6 10" opacity={0.6} />
        {Array.from({length: 70}, (_, i) => {
          const tt = t - i * 0.035; if (tt < 0) return null;
          const [x, y] = P(cx, cy, R(tt), ang(tt));
          return <circle key={i} cx={x} cy={y} r={7 * (1 - i / 70)} fill={C.cyan} opacity={0.5 * (1 - i / 70)} />;
        })}
        <g transform={`translate(${cx} ${cy})`}><Earth id="e2" r={110} spin={t * 1.4} /></g>
        <g transform={`translate(${P(cx, cy, R(t), ang(t)).join(' ')})`}><MoonBody id="m2" r={30} /></g>
      </Svg>
      <Frame op={1} />
      <Readout x={96} y={180} label="▶▶ 按现在的速度快进" value={`+ ${fmt(years / 1e8, 1)} 亿年`} color={C.cyan} />
      <Readout x={984} y={180} label="地月距离" value={`+ ${fmt(km)} km`} align="right" color={C.gold} />
      <Tag x={cx} y={cy + R0 + 70} text="虚线：今天的轨道" center op={ramp(t, 1.5, 2.2)} />
      <Tag x={540} y={1290} center text="（天体大小未按比例）" size={22} op={0.6} />
    </>
  );
};

// ---------- 场景 3：潮汐原理——隆起被地球带到前面，引力把月亮往前拽 ----------
const TideScene: React.FC<{t: number}> = ({t}) => {
  const cx = 540, cy = 890, r = 240;
  // v3.2：箭头出齐后画面不再定住——月亮沿轨道一直缓慢前行，轨道升高后再继续外漂约 18 px
  const R = ramp(t, 8.2, 10.4, 560, 620) + ramp(t, 9.0, 11.0, 0, 18, (x) => x);
  const ma = -Math.PI / 2 - t * 0.006; // 月亮从正上方慢慢往左（公转方向）走
  const [mx, my] = P(cx, cy, R, ma);
  const lead = ramp(t, 3.8, 5.2, 0, 0.32); // 隆起领先角（弧度，示意放大）
  const ba = ma - lead; // 隆起轴方向：往月亮运动方向（向左）偏
  const bulgeOp = ramp(t, 0.6, 1.6);
  const [tx, ty] = P(cx, cy, r + 92, ba);
  const pull = ramp(t, 7.2, 8.0);
  // v3 镜头：前段慢推地球和潮汐隆起；“潮水拽着月亮”起上移放大到 1.25 倍，焦点锁在月亮和“被往前拽”的箭头
  const k = ramp(t, 7.0, 8.6);
  const sc = ramp(t, 0, 7.0, 1, 1.1, (x) => x) + k * 0.15 + ramp(t, 8.6, 11.0, 0, 0.03, (x) => x);
  const fx = 540 - k * 60, fy = 890 - k * 560, py = ramp(t, 0, 7.0, 890, 860, (x) => x) - k * 220;
  return (
    <>
      <Svg><Stars t={t + 20} /></Svg>
      <div style={{position: 'absolute', inset: 0, transformOrigin: '0 0', transform: `translate(${540 - fx * sc}px, ${py - fy * sc}px) scale(${sc})`}}>
      <Svg>
        <circle cx={cx} cy={cy} r={560} fill="none" stroke="#5f7da8" strokeWidth={2} strokeDasharray="6 10" opacity={0.5 * ramp(t, 8.0, 8.6, 1, 0.6)} />
        <circle cx={cx} cy={cy} r={R} fill="none" stroke={C.gold} strokeWidth={2.5} strokeDasharray="6 10" opacity={ramp(t, 8.2, 8.8) * 0.8} />
        <g transform={`translate(${cx} ${cy}) rotate(${(ba * 180) / Math.PI + 90})`} opacity={bulgeOp}>
          <ellipse rx={r + 22} ry={r + 92} fill={C.cyan} opacity={0.22} />
          <ellipse rx={r + 22} ry={r + 92} fill="none" stroke={C.cyan} strokeWidth={3} opacity={0.7} />
        </g>
        <g transform={`translate(${cx} ${cy})`}><Earth id="e3" r={r} spin={t * 0.9} glow={0.6} /></g>
        <line x1={cx} y1={cy} x2={mx} y2={my} stroke="#9fb4d6" strokeWidth={2} strokeDasharray="4 10" opacity={bulgeOp * 0.5} />
        <ArcArrow cx={cx} cy={cy} R={r + 150} a0={Math.PI * 0.85} a1={Math.PI * 0.15} color={C.cyan} op={ramp(t, 3.2, 3.6)} prog={ramp(t, 3.2, 4.4)} />
        <ArcArrow cx={cx} cy={cy} R={R} a0={ma + 0.12} a1={ma - 0.2} color="#c9d3e6" op={ramp(t, 3.6, 4.0)} prog={ramp(t, 3.6, 4.6)} />
        <Arrow x0={tx} y0={ty} x1={mx - 30} y1={my + 70} color={C.gold} op={pull} prog={ramp(t, 7.2, 7.9)} />
        <Arrow x0={mx - 70} y0={my - 10} x1={mx - 210} y1={my - 10} color={C.gold} op={ramp(t, 7.8, 8.2)} prog={ramp(t, 7.8, 8.5)} w={6} />
        <g transform={`translate(${mx} ${my})`}><MoonBody id="m3" r={62} /></g>
      </Svg>
      <Tag x={tx - 250} y={ty - 20} text="潮汐隆起" color={C.cyan} size={32} op={ramp(t, 1.4, 2.0)} />
      <Tag x={cx} y={cy + r + 175} text="地球自转：1 天一圈" color={C.cyan} center op={ramp(t, 3.6, 4.2)} />
      <Tag x={mx + 90} y={my - 20} text="月亮：约 27 天一圈" op={ramp(t, 4.0, 4.6)} />
      <Tag x={mx - 230} y={my - 75} text="被往前拽" color={C.gold} size={32} op={ramp(t, 8.0, 8.5)} />
      <Tag x={mx + 90} y={my + 30} text="轨道升高 → 更远" color={C.gold} op={ramp(t, 8.8, 9.4)} />
      </div>
      <Frame op={1} />
      <Readout x={96} y={180} label="原理" value="潮汐摩擦" op={ramp(t, 0.3, 0.9)} size={40} />
    </>
  );
};

// ---------- 场景 4：一天在变长 ----------
const DayScene: React.FC<{t: number}> = ({t}) => {
  const cx = 540, cy = 860, r = 270, spin = 1.2 * t - 0.05 * t * t;
  const cent = ramp(t, 3.4, 6.2, 0, 5, (x) => x);
  return (
    <>
      <Svg>
        <Stars t={t + 30} />
        <g transform={`translate(${cx} ${cy})`}>
          {Array.from({length: 24}, (_, i) => {
            const a = (i / 24) * 6.283 - Math.PI / 2;
            return <line key={i} x1={Math.cos(a) * 360} y1={Math.sin(a) * 360} x2={Math.cos(a) * (i % 6 ? 380 : 400)} y2={Math.sin(a) * (i % 6 ? 380 : 400)} stroke="#9fc6ee" strokeWidth={i % 6 ? 2 : 4} opacity={0.6} />;
          })}
          {[0, 6, 12, 18].map((h, i) => { const a = (h / 24) * 6.283 - Math.PI / 2; return <text key={i} x={Math.cos(a) * 440} y={Math.sin(a) * 440 + 10} fill="#9fc6ee" fontSize={28} textAnchor="middle" fontFamily="Noto Sans Mono CJK SC">{h}h</text>; })}
          <line x1={0} y1={0} x2={Math.cos(spin * 0.8 - Math.PI / 2) * 355} y2={Math.sin(spin * 0.8 - Math.PI / 2) * 355} stroke={C.gold} strokeWidth={5} strokeLinecap="round" />
          <Earth id="e4" r={r} spin={spin} />
        </g>
      </Svg>
      <Frame op={1} />
      <Readout x={540} y={130} label="一天的长度" value={`24 小时 + ${fmt(cent * 2, 1)} 毫秒`} align="center" color={C.gold} />
      <Readout x={540} y={262} label="▶▶ 时间快进" value={`+ ${Math.round(cent * 100)} 年`} align="center" color={C.cyan} size={38} op={ramp(t, 3.2, 3.6)} />
      <Tag x={cx} y={cy + 492} text="自转在变慢" center op={ramp(t, 0.8, 1.4)} />
    </>
  );
};

// ---------- 金句 1：地月两端，中间一条虚线 ----------
const Quote1: React.FC<{t: number}> = ({t}) => {
  const ex = 540, ey = 1720, R0 = 760;
  // v3.2：拉大速度反差——地球外圈的青色箭头飞快转（转得太快），月亮角速度放慢、身后拖残影（追得太慢）
  const pos = (tt: number) => { const R = R0 + tt * 40, a = -Math.PI / 2 + 0.35 - tt * 0.035; return [R, ex + R * Math.cos(a), ey + R * Math.sin(a)]; };
  const [R, mx, my] = pos(t);
  return (
    <Svg>
      <Stars t={t + 40} opacity={0.7} />
      {[0, 1, 2, 3].map((k) => <circle key={k} cx={ex} cy={ey} r={R0 - 120 + k * 70 + t * 40} fill="none" stroke="#5f7da8" strokeWidth={2} strokeDasharray="6 12" opacity={0.12 + 0.1 * k} />)}
      <circle cx={ex} cy={ey} r={R} fill="none" stroke={C.gold} strokeWidth={2.5} strokeDasharray="6 12" opacity={0.6} />
      <g transform={`translate(${ex} ${ey})`}><Earth id="e5" r={300} spin={t * 6} glow={0.8} /></g>
      <g transform={`rotate(${-t * 85} ${ex} ${ey})`}>
        {[0, 1].map((k) => <ArcArrow key={k} cx={ex} cy={ey} R={350} a0={k * Math.PI + 0.9} a1={k * Math.PI + 0.1} color={C.cyan} op={ramp(t, 0.2, 0.7) * 0.85} />)}
      </g>
      {[1.8, 1.2, 0.6].map((d, k) => { const [, gx, gy] = pos(Math.max(0, t - d)); return <circle key={k} cx={gx} cy={gy} r={30} fill="#c9d3e6" opacity={(0.08 + k * 0.06) * ramp(t, d, d + 0.4)} />; })}
      <g transform={`translate(${mx} ${my})`}><MoonBody id="m5" r={34} /></g>
    </Svg>
  );
};

// ---------- 场景 5：日全食 → 6 亿年后只剩金环 ----------
// hook：开头特写（v3 用 easeOutExpo 让金环“炸”出来）；quote：金句 2 背景；默认：v3 地平线仰望视角，天上的日食变小
const EclipseScene: React.FC<{t: number; quote?: boolean; hook?: boolean}> = ({t, quote, hook}) => {
  const close = quote || hook;
  const cx = 540, cy = close ? 820 : 700, rs = close ? 210 : 125;
  const mx = close ? cx : ramp(t, 0, 1.0, cx - 300, cx);
  const rm = quote ? 186 : hook ? ramp(t, 0.6, 1.2, 222, 186, EXPO) : ramp(t, 2.3, 3.4, 132, 111);
  const cor = quote ? 0.15 : hook ? ramp(t, 0.6, 1.1, 1, 0.15, EXPO) : Math.min(ramp(t, 0.8, 1.2), ramp(t, 2.3, 3.0, 1, 0.15));
  const yrs = hook ? ramp(t, 0.6, 1.2, 0, 6, EXPO) : ramp(t, 2.3, 3.4, 0, 6);
  const ringT = hook ? 0.75 : 2.9;
  const dark = close ? 0 : Math.min(ramp(t, 0.6, 1.0), ramp(t, 2.6, 3.4, 1, 0.4)); // 全食时天色变暗
  // v3.1：hook 金环炸出后不再定住——镜头 1.0→1.08 慢推，日冕和金环描边一起呼吸
  const push = hook ? ramp(t, 1.2, 3.2, 1, 1.08, (x) => x) : 1;
  const br = hook ? (0.5 - 0.5 * Math.cos(Math.max(0, t - 1.1) * 4.2)) * ramp(t, 1.1, 1.5) : 0;
  return (
    <>
      <Svg>
        <defs>
          <radialGradient id="warm" cx="0.5" cy="0.43" r="0.7"><stop offset="0" stopColor="#4a2510" /><stop offset="1" stopColor="#0a0604" /></radialGradient>
          <linearGradient id="dusk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#0a0604" /><stop offset="0.55" stopColor="#2a160b" /><stop offset="0.85" stopColor="#6a3514" /></linearGradient>
        </defs>
        <rect width={1080} height={1920} fill={close ? 'url(#warm)' : 'url(#dusk)'} opacity={close ? 0.8 : ramp(t, 0, 0.8)} />
        <rect width={1080} height={1920} fill="#020205" opacity={dark * 0.55} />
        <Stars t={t + 50} opacity={close ? 0.35 : 0.2 + dark * 0.5} />
        <g transform={`translate(${cx} ${cy}) scale(${push}) translate(${-cx} ${-cy})`}>
          <g transform={`translate(${cx} ${cy})`}>
            <Sun id="s6" r={rs} t={t} />
            <Corona id="c6" r={rs} t={t} op={cor + br * 0.18} />
          </g>
          <circle cx={mx} cy={cy} r={rm} fill="#07080b" />
          <circle cx={mx} cy={cy} r={rm} fill="none" stroke="#ffe2a8" strokeWidth={2 + br * 3} opacity={0.35 + br * 0.3} />
        </g>
        {!close && <g transform={`translate(0 ${ramp(t, 0, 4.5, 30, 0, (x) => x)})`}>
          <path d="M0 1600 C 220 1560, 420 1575, 600 1605 S 900 1560, 1080 1585 L1080 1920 L0 1920 Z" fill="#140c08" />
          <path d="M0 1660 C 180 1630, 360 1640, 520 1668 S 860 1625, 1080 1650 L1080 1920 L0 1920 Z" fill="#050406" />
          {/* 小人仰望 */}
          <g transform="translate(760 1640)" fill="#050406">
            <circle cx={-6} cy={-74} r={13} />
            <rect x={-12} y={-60} width={22} height={52} rx={9} />
            <rect x={-10} y={-14} width={8} height={18} /><rect x={1} y={-14} width={8} height={18} />
          </g>
        </g>}
      </Svg>
      {!quote && <>
        <Frame op={1} color={C.warm} />
        <Readout x={96} y={180} label="月亮看起来的大小" value={t < ringT ? '≥ 太阳 · 日全食' : '< 太阳 · 只剩金环'} color={t < ringT ? C.ink : C.warm} />
        <Readout x={984} y={180} label="时间" value={yrs < 0.05 ? '今天' : `+ ${fmt(yrs, 1)} 亿年`} align="right" color={C.warm} />
        {!hook && <Tag x={cx} y={cy + rs + 70} text="金环：再也遮不住的光" center color={C.warm} op={ramp(t, 3.3, 3.8)} />}
      </>}
    </>
  );
};

// ---------- 结尾：地月远景，月亮沿着一点点变大的轨道慢慢退远 ----------
const EndScene: React.FC<{t: number}> = ({t}) => {
  const cx = 540, cy = 880, R = 300 + t * 14, a = -Math.PI / 2 - 0.5 - t * 0.12;
  return (
    <Svg>
      <Stars t={t + 60} />
      <circle cx={cx} cy={cy} r={300} fill="none" stroke="#5f7da8" strokeWidth={2} strokeDasharray="6 12" opacity={0.35} />
      <circle cx={cx} cy={cy} r={R} fill="none" stroke={C.gold} strokeWidth={2} strokeDasharray="6 12" opacity={0.5} />
      <g transform={`translate(${cx} ${cy})`}><Earth id="e7" r={80} spin={t * 0.6} glow={1.2} /></g>
      <g transform={`translate(${cx + R * Math.cos(a)} ${cy + R * Math.sin(a)})`}><MoonBody id="m7" r={22} glow={1.4} /></g>
    </Svg>
  );
};

export const Moon: React.FC = () => {
  const t = useCurrentFrame() / FPS;
  const q1 = LINES.find((l) => l.big && l.s > 30)!, q2 = LINES.find((l) => l.big && l.s > 45)!, tail = LINES.find((l) => l.small)!;
  return (
    <AbsoluteFill style={{background: C.bg, overflow: 'hidden'}}>
      <Scene t={t} s={SC.hook[0]} e={SC.hook[1]} inScale={1} outScale={1.5} dur={0.5}>{(lt) => <EclipseScene t={lt} hook />}</Scene>
      <Scene t={t} s={SC.space[0]} e={SC.space[1]} inScale={1.04} outScale={0.45} dur={0.8}>{(lt) => <SpaceScene t={lt} />}</Scene>
      <Scene t={t} s={SC.orbit[0]} e={SC.orbit[1]} inScale={1.7} outScale={1.6} dur={0.8}>{(lt) => <OrbitScene t={lt} />}</Scene>
      <Scene t={t} s={SC.tide[0]} e={SC.tide[1]} inScale={0.6}>{(lt) => <TideScene t={lt} />}</Scene>
      <Scene t={t} s={SC.day[0]} e={SC.day[1]}>{(lt) => <DayScene t={lt} />}</Scene>
      <Scene t={t} s={SC.quote1[0]} e={SC.quote1[1]} inScale={1.06}>{(lt) => <Quote1 t={lt} />}</Scene>
      <Scene t={t} s={SC.eclipse[0]} e={SC.eclipse[1]} inScale={1.25} outScale={1.15} dur={0.6}>{(lt) => <EclipseScene t={lt} />}</Scene>
      <Scene t={t} s={SC.quote2[0]} e={SC.quote2[1]} inScale={0.7} outScale={1.1}>{(lt) => <EclipseScene t={lt} quote />}</Scene>
      <Scene t={t} s={SC.end[0]} e={SC.end[1] + 1} inScale={1.12} dur={0.8}>{(lt) => <EndScene t={lt} />}</Scene>
      <BigQuote t={t} line={q1} y={330} />
      <BigQuote t={t} line={q2} y={1160} keyColor={C.warm} size={88} />
      <SmallLine t={t} line={tail} y={1470} keyColor={C.warm} />
      <AbsoluteFill style={{background: 'linear-gradient(180deg, transparent 66%, #0008 73%, #0008 83%, transparent 90%)', opacity: ramp(t, SC.end[0], SC.end[0] + 0.6, 1, 0)}} />
      <Subtitles t={t} lines={LINES} keyColor={t < SC.hook[1] || (t > SC.eclipse[0] && t < SC.end[0]) ? C.warm : C.gold} y={1390} />
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, transparent 55%, #000a 100%)'}} />
      <AbsoluteFill style={{background: '#000', opacity: ramp(t, SC.end[1] - 0.5, SC.end[1])}} />
    </AbsoluteFill>
  );
};
