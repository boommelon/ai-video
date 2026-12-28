// 003《假如 AI 不知道答案，它会怎么办？》主程序：10 个场景，时间全部来自 timeline.json
import React from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {C, SANS, SAFE, lin, fade, pop, rnd, easeOut, CameraRig, WordSyncCaption, ProbabilityBarRace, KineticBigStat, Backdrop} from './components';
import {FPS, wt, ss, se, scene, Scene} from './tl';

type P = {t: number; sc: Scene};
const abs = (x: number, y: number, extra: React.CSSProperties = {}): React.CSSProperties => ({position: 'absolute', left: x, top: y, ...extra});
const txt = (size: number, color = C.ink, weight = 800): React.CSSProperties => ({fontFamily: SANS, fontSize: size, color, fontWeight: weight});

const Bubble: React.FC<{x: number; y: number; w: number; me?: boolean; o: number; s?: number; children: React.ReactNode}> = ({x, y, w, me, o, s = 1, children}) => (
  <div style={abs(x, y, {width: w, padding: '28px 40px', borderRadius: 36, background: me ? '#2a6fe0' : C.panel, border: me ? 'none' : `4px solid ${C.line}`,
    opacity: o, transform: `scale(${s})`, transformOrigin: me ? 'right center' : 'left center', boxShadow: '0 12px 40px rgba(0,0,0,0.45)'})}>{children}</div>
);

// ① 钩子：林黛玉倒拔垂杨柳 → 红叉 → 真相
const Hook: React.FC<P> = ({t}) => {
  const ans = '出自《红楼梦》第四十二回。';
  const typed = ans.slice(0, Math.floor(lin(t, wt(1, '张口') - 0.2, wt(1, '回') + 0.1, 0, ans.length)));
  const xAt = ss(2);
  const xp = pop(t, xAt, 8);
  const truth = pop(t, wt(2, '倒拔'), 12);
  return (
    <CameraRig t={t} a={0} b={ss(3)} intro={0.15} zoom={0.03} shake={lin(t, xAt, xAt + 0.35, 1, 0) * (t >= xAt ? 1 : 0)}>
      <Bubble x={760} y={70} w={820} me o={Math.min(1, pop(t, 0, 14))} s={0.9 + 0.1 * Math.min(1, pop(t, 0, 14))}>
        <div style={{...txt(64, '#fff', 800), whiteSpace: 'pre-line'}}>{'林黛玉倒拔垂杨柳，\n出自《红楼梦》第几回？'}</div>
      </Bubble>
      <div style={abs(100, 355, {width: 120, height: 120, borderRadius: 60, background: `linear-gradient(135deg, ${C.cyan}, ${C.violet})`,
        ...txt(46, '#06101f', 900), display: 'flex', alignItems: 'center', justifyContent: 'center', opacity: lin(t, 0.6, 0.9, 0, 1)})}>AI</div>
      <Bubble x={250} y={340} w={1260} o={lin(t, ss(1) - 0.6, ss(1) - 0.2, 0, 1)}>
        <div style={txt(84, C.ink, 900)}>{typed}<span style={{opacity: Math.sin(t * 12) > 0 && typed.length < ans.length ? 1 : 0, color: C.cyan}}>▌</span></div>
        {t < wt(2, '倒拔') && <div style={{...txt(34, C.green, 700), marginTop: 8, opacity: lin(t, wt(1, '回') + 0.2, wt(1, '回') + 0.5, 0, 1)}}>✓ 语气非常肯定</div>}
      </Bubble>
      <div style={abs(250, 360, {display: 'flex', gap: 22, padding: '34px 44px', borderRadius: 36, background: C.panel, border: `4px solid ${C.line}`,
        opacity: lin(t, 0.6, 0.9, 0, 1) * lin(t, ss(1) - 0.7, ss(1) - 0.5, 1, 0)})}>
        {[0, 1, 2].map((k) => <div key={k} style={{width: 34, height: 34, borderRadius: 17, background: C.cyan, transform: `translateY(${-Math.abs(Math.sin(t * 6 - k * 0.6)) * 26}px)`, boxShadow: `0 0 16px ${C.cyan}`}} />)}
      </div>
      {/* 红叉砸下 */}
      <svg width={1920} height={1080} style={{position: 'absolute', inset: 0, opacity: Math.min(1, xp * 2)}}>
        <g transform={`translate(800 440) scale(${2.4 - 1.4 * xp}) rotate(${(1 - xp) * 20})`} style={{filter: `drop-shadow(0 0 24px ${C.red})`}}>
          <line x1={-230} y1={-160} x2={230} y2={160} stroke={C.red} strokeWidth={34} strokeLinecap="round" />
          <line x1={230} y1={-160} x2={-230} y2={160} stroke={C.red} strokeWidth={34} strokeLinecap="round" />
        </g>
      </svg>
      <div style={abs(250, 670, {width: 1300, padding: '18px 36px', borderRadius: 26, border: `5px solid ${C.green}`, background: 'rgba(61,220,151,0.12)',
        opacity: Math.min(1, truth), transform: `translateY(${(1 - Math.min(1, truth)) * 60}px)`, boxShadow: `0 0 30px ${C.green}66`})}>
        <span style={txt(58, C.green, 900)}>真相：</span>
        <span style={txt(58, C.ink, 800)}>倒拔垂杨柳的是《水浒传》里的鲁智深</span>
      </div>
    </CameraRig>
  );
};

// ② 标题：假如 AI 不知道答案，它为什么不说“不知道”？
const Title: React.FC<P> = ({t, sc}) => (
  <CameraRig t={t} a={sc.a} b={sc.b} zoom={0.08}>
    <svg width={1920} height={1080} style={{position: 'absolute', inset: 0}}>
      <text x={SAFE.cx + 330} y={720} fontSize={760} fontFamily={SANS} fontWeight={900} fill={C.cyan} opacity={0.08}
        transform={`rotate(${Math.sin(t) * 6} ${SAFE.cx + 330} 450)`} textAnchor="middle">?</text>
    </svg>
    <KineticBigStat t={t} at={ss(3)} text="假如 AI 不知道答案" y={170} size={130} />
    <KineticBigStat t={t} at={wt(3, '为什么')} text="它为什么不说「不知道」？" y={390} size={104} color={C.yel} />
  </CameraRig>
);

// ③ 不是百科全书，是文字接龙机
const Machine: React.FC<P> = ({t, sc}) => {
  const book = pop(t, ss(4), 13), mach = pop(t, wt(4, '文字'), 12);
  const cross = lin(t, wt(4, '而是') - 0.1, wt(4, '而是') + 0.25, 0, 1, easeOut);
  const big = t >= ss(5);
  const chain = '今天天气真好今天天气真好';
  const nOut = Math.floor(Math.max(0, t - wt(4, '机')) * 3.2);
  return (
    <CameraRig t={t} a={sc.a} b={sc.b}>
      <div style={{opacity: big ? lin(t, ss(5), ss(5) + 0.3, 1, 0.25) : 1}}>
        {/* 百科全书 */}
        <svg width={1920} height={1080} style={{position: 'absolute', inset: 0}}>
          <g transform={`translate(420 400) scale(${Math.min(1.05, book)})`}>
            <rect x={-200} y={-240} width={400} height={460} rx={22} fill="#26314f" stroke={C.cyan} strokeWidth={8} />
            <rect x={-170} y={-210} width={20} height={400} fill={C.cyan} opacity={0.5} />
            {[0, 1, 2, 3, 4].map((k) => <rect key={k} x={-110} y={-150 + k * 70} width={260 - (k % 2) * 60} height={16} rx={8} fill="#8fa3cc" />)}
            <text x={0} y={300} textAnchor="middle" fontFamily={SANS} fontSize={58} fontWeight={900} fill={C.ink}>百科全书</text>
            <line x1={-240} y1={-260} x2={-240 + 480 * cross} y2={-260 + 560 * cross} stroke={C.red} strokeWidth={24} strokeLinecap="round" />
          </g>
          {/* 文字接龙机 */}
          <g transform={`translate(1150 380) scale(${Math.min(1.05, mach)})`}>
            <rect x={-260} y={-200} width={520} height={360} rx={40} fill="#1a2747" stroke={C.yel} strokeWidth={8} style={{filter: `drop-shadow(0 0 20px ${C.yel}88)`}} />
            {[[-140, -60, 70], [0, -40, 50], [130, -70, 60]].map(([gx, gy, r], k) => (
              <g key={k} transform={`translate(${gx} ${gy}) rotate(${t * (k % 2 ? -90 : 120)})`}>
                <circle r={r} fill="none" stroke={C.yel} strokeWidth={10} strokeDasharray="18 12" />
                <circle r={r * 0.35} fill={C.yel} opacity={0.8} />
              </g>
            ))}
            <rect x={-200} y={60} width={400} height={70} rx={16} fill="#0a0f1f" stroke={C.line} strokeWidth={4} />
            <text x={0} y={240} textAnchor="middle" fontFamily={SANS} fontSize={58} fontWeight={900} fill={C.yel}>文字接龙机</text>
          </g>
        </svg>
        {/* 从出字口一个个吐出来的字 */}
        {Array.from({length: Math.min(nOut, chain.length)}, (_, k) => {
          const age = (t - wt(4, '机')) - k / 3.2;
          return <div key={k} style={abs(1330 + age * 170, 418 - Math.sin(age * 2) * 20, {...txt(56, C.ink, 900), opacity: lin(age, 0, 0.2, 0, 1) * lin(age, 1.2, 1.8, 1, 0)})}>{chain[k]}</div>;
        })}
      </div>
      {big && ['猜', '下', '一个', '字'].map((w, k) => (
        <KineticBigStat key={k} t={t} at={wt(5, w)} text={w} x={[230, 480, 730, 1210][k]} width={w === '一个' ? 460 : 230}
          y={250} size={210} color={k === 0 ? C.yel : C.ink} />
      ))}
    </CameraRig>
  );
};

// ④ 概率条：今天天气真 → 好 68% …
const Bars: React.FC<P> = ({t, sc}) => {
  const pick1 = ss(8), fly = lin(t, pick1, pick1 + 0.5, 0, 1, easeOut);
  const round2 = wt(8, '再');
  const pick2 = wt(8, '一句话');
  const prompt = '今天天气真' + (fly >= 1 ? '好' : '') + (t >= pick2 + 0.4 ? '！' : '');
  const r1 = t < round2;
  return (
    <CameraRig t={t} a={sc.a} b={sc.b}>
      <div style={abs(140, 70, {padding: '18px 44px', borderRadius: 24, background: C.panel, border: `5px solid ${C.cyan}`, boxShadow: `0 0 26px ${C.cyan}66`})}>
        <span style={txt(40, C.dim, 700)}>输入：</span>
        <span style={txt(92, C.ink, 900)}>{prompt}</span>
        <span style={{...txt(92, C.cyan, 900), opacity: Math.sin(t * 9) > 0 ? 1 : 0.15}}>▌</span>
      </div>
      <div style={abs(1180, 110, txt(32, C.dim, 700))}>（分数为示意）</div>
      {/* 第一轮：好 / 热 / 差 / 紫 */}
      <div style={{opacity: r1 ? 1 : lin(t, round2, round2 + 0.3, 1, 0)}}>
        <ProbabilityBarRace t={t} x={140} y={280} w={1400} appear={wt(6, '候选')} settle={ss(7)} pick={pick1} pickIndex={0}
          flash={[wt(7, '好'), wt(7, '热'), -9, wt(7, '紫')]}
          items={[{label: '好', p: 0.68}, {label: '热', p: 0.21}, {label: '差', p: 0.09}, {label: '紫', p: 0.0001, show: '0.01%'}]} />
      </div>
      {/* “好”飞到句尾 */}
      {t >= pick1 && fly < 1 && (
        <div style={abs(160 + (575 - 160) * fly, 290 - (290 - 88) * fly, txt(96, C.yel, 900))}>好</div>
      )}
      {!r1 && (
        <ProbabilityBarRace t={t} x={140} y={280} w={1400} appear={round2} settle={round2 + 0.6} pick={pick2} pickIndex={0} color={C.violet}
          items={[{label: '！', p: 0.41}, {label: '。', p: 0.33}, {label: '啊', p: 0.17}, {label: '，', p: 0.09}]} />
      )}
    </CameraRig>
  );
};

// 砖块路：一块砖一个词，小球一路跳过去
const Brick: React.FC<{x: number; y: number; w: number; h?: number; fs?: number; label: string; pct?: string; col: string; o: number; dashed?: boolean; s?: number}> =
  ({x, y, w, h = 130, fs = 54, label, pct, col, o, dashed, s = 1}) => (
    <div style={abs(x, y, {width: w, height: h, borderRadius: 18, border: `6px ${dashed ? 'dashed' : 'solid'} ${col}`, opacity: o,
      background: dashed ? 'rgba(255,90,95,0.08)' : `${col}2a`, boxShadow: dashed ? 'none' : `0 0 26px ${col}88`, transform: `scale(${s})`,
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center'})}>
      <div style={txt(fs, C.ink, 900)}>{label}</div>
      {pct && <div style={txt(fs * 0.55, col, 800)}>{pct}</div>}
    </div>
  );

const Ball: React.FC<{x: number; y: number}> = ({x, y}) => (
  <div style={abs(x - 30, y - 30, {width: 60, height: 60, borderRadius: 30, background: `radial-gradient(circle at 35% 35%, #fff, ${C.cyan})`, boxShadow: `0 0 34px ${C.cyan}`})} />
);
const hopX = (t: number, times: number[], xs: number[]) => {
  let k = 0;
  while (k < times.length - 1 && t >= times[k + 1]) k++;
  const a = times[k], b = times[k + 1] ?? a + 1;
  const p = times[k + 1] === undefined ? 1 : lin(t, a, Math.min(b, a + 0.45), 0, 1, easeOut);
  const x = xs[k] + ((xs[k + 1] ?? xs[k]) - xs[k]) * (times[k + 1] === undefined ? 0 : p);
  const yOff = times[k + 1] === undefined ? 0 : -Math.sin(Math.PI * p) * 110;
  return {x, yOff, k};
};

const Road: React.FC<P> = ({t, sc}) => {
  const words = ['地球', '绕着', '太阳', '转'];
  const pct = ['99%', '98%', '99%', '97%'];
  const times = [ss(9) + 0.3, wt(9, '训练'), wt(9, '无数'), wt(9, '每'), wt(9, '稳稳当当')];
  const xs = [190, 520, 850, 1180, 1180];
  const {x, yOff} = hopX(t, times, xs);
  return (
    <CameraRig t={t} a={sc.a} b={sc.b}>
      <div style={abs(140, 100, txt(68, C.ink, 900))}>常识题：<span style={{color: C.green}}>地球绕着什么转？</span></div>
      <div style={abs(140, 200, txt(44, C.dim, 700))}>训练数据里见过无数次 → 每一步都很有把握</div>
      {words.map((w, k) => (
        <Brick key={k} x={xs[k] + 70} y={400} w={300} h={200} fs={92} label={w} pct={pct[k]} col={C.green} o={Math.min(1, pop(t, times[k] - 0.2, 12))}
          s={Math.min(1, 0.6 + 0.4 * pop(t, times[k] - 0.2, 12))} />
      ))}
      <Ball x={x + 220} y={368 + yOff} />
    </CameraRig>
  );
};

// ⑤ 悬崖：没见过的问题 → 每个候选分都很低 → 照样挑一个铺下去
const Cliff: React.FC<P> = ({t, sc}) => {
  const warn = wt(10, '悬崖');
  const pick = wt(11, '挑'), place = wt(11, '往下'), sure = wt(11, '自信');
  const times = [ss(10), wt(10, '的', 1), wt(10, '生日'), place + 0.2];
  const xs = [100, 330, 560, 900];
  const {x, yOff} = hopX(t, times, xs);
  const fall = lin(t, warn, warn + 0.4, 0, 1);
  return (
    <CameraRig t={t} a={sc.a} b={sc.b} shake={t >= warn ? lin(t, warn, warn + 0.3, 0.7, 0) : 0}>
      <div style={abs(110, 80, txt(60, C.ink, 900))}>冷门题：<span style={{color: C.red}}>一个普通人的生日是哪天？</span></div>
      {['他', '的', '生日'].map((w, k) => <Brick key={k} x={xs[k] + 50} y={560} w={200} label={w} col={C.green} o={1} />)}
      {/* 悬崖和深渊 */}
      <svg width={1920} height={1080} style={{position: 'absolute', inset: 0}}>
        <defs><linearGradient id="abyss" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#000" stopOpacity="0" /><stop offset="1" stopColor="#000" stopOpacity="0.9" /></linearGradient></defs>
        <rect x={810} y={690} width={900} height={400} fill="url(#abyss)" />
        <path d="M 70 690 L 810 690 L 830 760 L 800 1080 L 70 1080 Z" fill="#1d2a48" stroke={C.green} strokeWidth={6} />
        <line x1={830} y1={690} x2={830} y2={1080} stroke={C.red} strokeWidth={10} opacity={fall} strokeDasharray="30 20" style={{filter: `drop-shadow(0 0 16px ${C.red})`}} />
      </svg>
      <div style={abs(520, 465, {...txt(54, C.red, 900), opacity: fall, transform: `scale(${0.6 + 0.4 * Math.min(1, pop(t, warn, 9))})`})}>⚠ 前面没路了</div>
      <ProbabilityBarRace t={t} x={890} y={170} w={720} rowH={78} labelW={250} fontSize={40} appear={ss(11)} settle={wt(11, '一点点')} pick={pick} pickIndex={1}
        color={C.red} scaleMax={0.05}
        items={[{label: '3月12日', p: 0.004, show: '0.4%'}, {label: '9月10日', p: 0.003, show: '0.3%'}, {label: '6月1日', p: 0.003, show: '0.3%'}, {label: '11月2日', p: 0.002, show: '0.2%'}]} />
      <div style={abs(890, 490, txt(28, C.dim, 700))}>（分数为示意，条长放大了 20 倍）</div>
      <Brick x={880} y={560} w={300} label="9月10日" col={t >= sure ? C.ink : C.red} dashed={t < sure} o={Math.min(1, pop(t, place, 12))} />
      <div style={abs(1210, 600, {...txt(40, C.yel, 900), opacity: Math.min(1, pop(t, sure, 10))})}>✓ 语气非常确定</div>
      <Ball x={x + 150} y={528 + yOff} />
    </CameraRig>
  );
};

// ⑥ 考试：论文 → 选择题 → 1/365 vs 0 → 排行榜 → 不会也要蒙
const Exam: React.FC<P> = ({t, sc}) => {
  const part = (i: number, next: number) => fade(t, ss(i) - 0.2, next, 0.25);
  const lb = ['模型 A', '模型 B', '模型 C'];
  return (
    <CameraRig t={t} a={sc.a} b={sc.b}>
      {/* 论文 */}
      <div style={{opacity: part(12, ss(13) - 0.1)}}>
        <div style={abs(300, 110 + (1 - Math.min(1, pop(t, wt(12, 'OpenAI'), 12))) * 80, {width: 1100, padding: '40px 56px', borderRadius: 28, background: '#f4f1ea', color: '#1b2030',
          boxShadow: '0 20px 60px rgba(0,0,0,0.5)', transform: `rotate(${-2 + Math.sin(t) * 0.6}deg)`})}>
          <div style={txt(40, '#5a6275', 800)}>OpenAI · 2025 年 9 月</div>
          <div style={{...txt(64, '#10131c', 900), fontFamily: 'serif', marginTop: 10}}>Why Language Models Hallucinate</div>
          <div style={{...txt(46, '#3b4257', 800), marginTop: 12}}>《语言模型为什么会产生幻觉》</div>
          {[0, 1, 2].map((k) => <div key={k} style={{height: 14, borderRadius: 7, background: '#cfd3dc', marginTop: 22, width: `${92 - k * 14}%`}} />)}
        </div>
      </div>
      {/* 选择题 */}
      <div style={{opacity: part(13, ss(14) - 0.1)}}>
        <div style={abs(140, 90, txt(60, C.ink, 900))}>第 7 题（不会做）</div>
        {['A', 'B', 'C', 'D'].map((o, k) => (
          <div key={k} style={abs(160 + k * 250, 210, {width: 190, height: 190, borderRadius: 95, border: `6px solid ${k === 2 && t >= wt(13, '蒙') ? C.yel : C.line}`,
            ...txt(100, C.ink, 900), display: 'flex', alignItems: 'center', justifyContent: 'center',
            transform: `scale(${k === 2 ? 1 + 0.2 * Math.min(1, pop(t, wt(13, '蒙'), 8)) - 0.2 * (t >= wt(13, '蒙') ? 0 : 0) : 1})`,
            background: k === 2 && t >= wt(13, '蒙') ? 'rgba(255,216,77,0.2)' : 'transparent'})}>{o}</div>
        ))}
        <div style={abs(160, 450, {...txt(76, C.yel, 900), opacity: Math.min(1, pop(t, wt(13, '可能'), 10))})}>蒙一个 → 可能得分</div>
        <div style={abs(160, 580, {...txt(76, C.dim, 900), opacity: Math.min(1, pop(t, wt(13, '空着'), 10))})}>空着　 → 一定 0 分</div>
      </div>
      {/* 1/365 vs 0 */}
      <div style={{opacity: part(14, ss(15) - 0.1)}}>
        <div style={abs(140, 110, {...txt(56, C.ink, 800), width: 700, textAlign: 'center'})}>猜「9月10日」</div>
        <div style={abs(900, 110, {...txt(56, C.ink, 800), width: 700, textAlign: 'center'})}>说「不知道」</div>
        <KineticBigStat t={t} at={wt(14, '三百六十五')} text="1/365" x={140} width={700} y={210} size={210} color={C.yel} />
        <div style={abs(140, 500, {...txt(52, C.yel, 800), width: 700, textAlign: 'center', opacity: lin(t, wt(14, '机会'), wt(14, '机会') + 0.3, 0, 1)})}>有机会得分</div>
        <KineticBigStat t={t} at={wt(14, '保证')} text="0" x={900} width={700} y={210} size={210} color={C.dim} />
        <div style={abs(900, 500, {...txt(52, C.dim, 800), width: 700, textAlign: 'center', opacity: lin(t, wt(14, '零分'), wt(14, '零分') + 0.3, 0, 1)})}>保证零分</div>
      </div>
      {/* 排行榜 */}
      <div style={{opacity: part(15, ss(16) - 0.1)}}>
        <div style={abs(140, 90, txt(60, C.ink, 900))}>排行榜：<span style={{color: C.yel}}>只看答对了几题</span></div>
        {lb.map((m, k) => {
          const g = lin(t, ss(15) + 0.4 + k * 0.25, ss(15) + 1.4 + k * 0.25, 0, 1, easeOut);
          return (
            <div key={k} style={abs(140, 200 + k * 120, {display: 'flex', alignItems: 'center'})}>
              <div style={{...txt(46, C.ink, 800), width: 220}}>{m}</div>
              <div style={{width: (900 - k * 110) * g, height: 70, borderRadius: 14, background: `linear-gradient(90deg, ${C.cyan}99, ${C.cyan})`, boxShadow: `0 0 20px ${C.cyan}`}} />
              <div style={{...txt(46, C.cyan, 800), marginLeft: 20}}>{Math.round((82 - k * 6) * g)}</div>
            </div>
          );
        })}
        <div style={abs(140, 580, {...txt(50, C.red, 900), opacity: Math.min(1, pop(t, wt(15, '打分'), 10))})}>答错 = 0 分　说“不知道” = 0 分</div>
      </div>
      {/* 不会也要蒙 */}
      <div style={{opacity: part(16, sc.b)}}>
        <svg width={1920} height={1080} style={{position: 'absolute', inset: 0}}>
          <g transform={`translate(400 ${420 + Math.sin(t * 3) * 8})`}>
            <circle r={150} fill="#26314f" stroke={C.cyan} strokeWidth={8} />
            <circle cx={-50} cy={-20} r={16} fill={C.ink} /><circle cx={50} cy={-20} r={16} fill={C.ink} />
            <path d="M -50 60 Q 0 90 50 60" stroke={C.ink} strokeWidth={8} fill="none" strokeLinecap="round" />
            <path d="M -170 -150 L 0 -220 L 170 -150 L 0 -90 Z" fill={C.yel} />
            <line x1={150} y1={-150} x2={150} y2={-60} stroke={C.yel} strokeWidth={8} />
          </g>
        </svg>
        <div style={abs(660, 200, txt(60, C.ink, 900))}>很会考试的学生</div>
        <KineticBigStat t={t} at={wt(16, '不会')} text="不会，也要蒙" x={620} width={980} y={330} size={140} color={C.red} rotate={-6} />
      </div>
    </CameraRig>
  );
};

// ⑦ 数据：o4-mini vs gpt-5-thinking-mini（SimpleQA，OpenAI 公布）
const StackBar: React.FC<{t: number; y: number; name: string; tag: string; parts: {k: string; v: number; col: string; at: number}[]}> = ({t, y, name, tag, parts}) => {
  const W = 1360;
  let acc = 0;
  return (
    <div style={abs(140, y)}>
      <div style={txt(46, C.ink, 900)}>{tag}<span style={{...txt(34, C.dim, 700), marginLeft: 18}}>{name}</span></div>
      <div style={{position: 'relative', width: W, height: 120, marginTop: 14, borderRadius: 18, background: 'rgba(255,255,255,0.05)', overflow: 'hidden'}}>
        {parts.map((p, k) => {
          const g = lin(t, p.at, p.at + 0.5, 0, 1, easeOut);
          const left = acc; acc += p.v * W;
          return (
            <div key={k} style={{position: 'absolute', left, top: 0, height: 120, width: p.v * W * g, background: p.col, display: 'flex', alignItems: 'center',
              justifyContent: 'center', overflow: 'hidden', boxShadow: `inset 0 0 0 3px rgba(0,0,0,0.25)`}}>
              <span style={{...txt(p.v > 0.1 ? 44 : 24, '#0a0f1f', 900), whiteSpace: 'nowrap', opacity: g}}>{p.v > 0.1 ? `${p.k} ${Math.round(p.v * 100)}%` : `${Math.round(p.v * 100)}%`}</span>
            </div>
          );
        })}
        <div style={{position: 'absolute', top: 0, bottom: 0, width: 220, left: ((t * 520) % (W + 600)) - 300,
          background: 'linear-gradient(90deg, rgba(255,255,255,0), rgba(255,255,255,0.35), rgba(255,255,255,0))', opacity: lin(t, parts[0].at, parts[0].at + 0.5, 0, 1)}} />
      </div>
    </div>
  );
};

const Data: React.FC<P> = ({t, sc}) => {
  const end = ss(20);
  return (
    <CameraRig t={t} a={sc.a} b={sc.b}>
      <div style={abs(140, 80, txt(56, C.ink, 900))}>同一套问答题（SimpleQA），两个模型的表现</div>
      <div style={{opacity: lin(t, end, end + 0.4, 1, 0.3)}}>
        <StackBar t={t} y={170} tag="老模型" name="OpenAI o4-mini" parts={[
          {k: '答对', v: 0.24, col: C.green, at: wt(18, '答对')}, {k: '答错', v: 0.75, col: C.red, at: wt(18, '答错')}, {k: '说不知道', v: 0.01, col: '#9aa6bf', at: wt(18, '弃权')}]} />
        <StackBar t={t} y={410} tag="新模型" name="gpt-5-thinking-mini" parts={[
          {k: '答对', v: 0.22, col: C.green, at: wt(19, '答对')}, {k: '答错', v: 0.26, col: C.red, at: wt(19, '答错')}, {k: '说不知道', v: 0.52, col: '#9aa6bf', at: wt(19, '不')}]} />
      </div>
      <KineticBigStat t={t} at={wt(20, '胡说')} text="答错 75% → 26%" y={250} size={150} color={C.yel} />
      <div style={abs(140, 680, txt(26, C.dim, 600))}>数据：OpenAI《Why language models hallucinate》（2025-09），引自 GPT-5 System Card 的 SimpleQA 结果</div>
    </CameraRig>
  );
};

// ⑧ 建议
const Tip: React.FC<P> = ({t, sc}) => {
  const p2 = ss(22), p3 = ss(23);
  const tip = '不确定就直接说不知道。';
  const typed = tip.slice(0, Math.floor(lin(t, wt(22, '不'), se(22), 0, tip.length)));
  return (
    <CameraRig t={t} a={sc.a} b={sc.b}>
      <div style={{opacity: lin(t, p2 - 0.2, p2 + 0.2, 1, 0)}}>
        <KineticBigStat t={t} at={ss(21)} text="不是故意骗你" y={170} size={130} />
        <KineticBigStat t={t} at={wt(21, '打分')} text="是打分规则教会了它硬猜" y={390} size={84} color={C.yel} />
      </div>
      <div style={{opacity: lin(t, p2 - 0.2, p2 + 0.2, 0, 1)}}>
        <div style={abs(140, 100, txt(60, C.ink, 900))}>问冷门的事，提示词里加一句：</div>
        <div style={abs(140, 210, {width: 1400, padding: '36px 48px', borderRadius: 28, background: C.panel, border: `6px solid ${C.green}`, boxShadow: `0 0 34px ${C.green}77`})}>
          <span style={txt(76, C.ink, 900)}>{typed}</span><span style={{...txt(76, C.green, 900), opacity: Math.sin(t * 9) > 0 ? 1 : 0.2}}>▌</span>
        </div>
        <div style={abs(140, 470, {display: 'flex', alignItems: 'center', opacity: Math.min(1, pop(t, p3, 11))})}>
          <svg width={120} height={120}><circle cx={50} cy={50} r={34} stroke={C.cyan} strokeWidth={10} fill="none" /><line x1={76} y1={76} x2={110} y2={110} stroke={C.cyan} strokeWidth={14} strokeLinecap="round" /></svg>
          <span style={{...txt(64, C.cyan, 900), marginLeft: 20}}>重要的信息，自己再查一遍</span>
        </div>
      </div>
    </CameraRig>
  );
};

// ⑨ 结尾提问
const End: React.FC<P> = ({t, sc}) => (
  <CameraRig t={t} a={sc.a} b={sc.b} zoom={0.06}>
    <KineticBigStat t={t} at={ss(24)} text={'你被 AI 一本正经骗过\n最离谱的一次是什么？'} y={140} size={120} />
    <div style={abs(SAFE.cx - 230, 500, {width: 460, padding: '20px 0', textAlign: 'center', borderRadius: 50, background: C.yel, ...txt(58, '#0a0f1f', 900),
      opacity: Math.min(1, pop(t, wt(24, '评论区'), 10)), transform: `scale(${1 + 0.04 * Math.sin(t * 4)})`})}>评论区说说</div>
  </CameraRig>
);

const MAP: Record<string, React.FC<P>> = {hook: Hook, title: Title, machine: Machine, bars: Bars, road: Road, cliff: Cliff, exam: Exam, data: Data, tip: Tip, end: End};
const TINT: Record<string, string> = {hook: C.cyan, title: C.yel, machine: C.yel, bars: C.cyan, road: C.green, cliff: C.red, exam: C.yel, data: C.violet, tip: C.green, end: C.yel};

export const Hallucination: React.FC = () => {
  const t = useCurrentFrame() / FPS;
  const names = Object.keys(MAP);
  const cur = names.map(scene).find((s) => t >= s.a && t < s.b) ?? scene('end');
  const S = MAP[cur.name];
  const o = cur.name === 'hook' ? 1 : lin(t, cur.a, cur.a + 0.25, 0, 1);
  const flash = cur.name === 'hook' ? 0 : lin(t, cur.a, cur.a + 0.18, 0.35, 0);
  return (
    <AbsoluteFill style={{background: C.bg, overflow: 'hidden'}}>
      <Backdrop t={t} tint={TINT[cur.name]} />
      <div style={{position: 'absolute', inset: 0, opacity: o}}><S t={t} sc={cur} /></div>
      <AbsoluteFill style={{background: '#fff', opacity: flash}} />
      <WordSyncCaption t={t} hide={[[wt(2, '倒拔') - 0.1, ss(3) - 0.25]]} />
    </AbsoluteFill>
  );
};
