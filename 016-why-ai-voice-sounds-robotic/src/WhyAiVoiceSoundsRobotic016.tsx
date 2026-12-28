import React from 'react';
import {
  AbsoluteFill,
  Audio,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import timeline from './timeline.json';

type Segment = {
  id: string;
  t: number;
  scene: string;
  label: string;
  transitionSec?: number;
};

type Subtitle = {
  start?: number;
  end?: number;
  t0?: number;
  t1?: number;
  text: string;
  keywords?: string[];
};

// Adaptive Design System: Nordic Acoustic Anechoic Lab
const BG_LIGHT = '#F4F3EE';
const SURFACE_LIGHT = '#E9E6DC';
const INK = '#16181D';
const MUTED = '#64748B';
const BG_DARK = '#12151B';
const SURFACE_DARK = '#1C212B';

// Strictly 3 semantic colors
const ROBOT_RED = '#DC2626';
const HUMAN_TEAL = '#0D9488';
const FOCUS_AMBER = '#D97706';

const FONT_SANS =
  '"Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", -apple-system, sans-serif';
const FONT_MONO =
  '"Liberation Mono", "JetBrains Mono", "Noto Sans Mono CJK SC", Consolas, monospace';

function getActiveSegment(t: number, segments: Segment[]) {
  let idx = 0;
  for (let i = 0; i < segments.length; i++) {
    if (t >= segments[i].t) idx = i;
  }
  const seg = segments[idx] || {id: 's1_hook_ear', t: 0, scene: 's1_hook_ear', label: ''};
  const nextT = idx + 1 < segments.length ? segments[idx + 1].t : timeline.durationSec || 70;
  return {
    idx,
    seg,
    localT: Math.max(0, t - seg.t),
    segDur: Math.max(0.2, nextT - seg.t),
  };
}

// ---------------------------------------------------------------------------
// Shared Acoustic Lab Stage Backdrop (High Whitespace, Physical Scale Ticks)
// ---------------------------------------------------------------------------
const AcousticBackdrop: React.FC<{dark?: boolean; t: number; sectionLabel: string}> = ({
  dark = false,
  t,
  sectionLabel,
}) => {
  const bg = dark ? BG_DARK : BG_LIGHT;
  const tickColor = dark ? 'rgba(255,255,255,0.10)' : 'rgba(22,24,29,0.09)';
  const labelColor = dark ? 'rgba(255,255,255,0.52)' : MUTED;
  const shift = (t * 18) % 64;

  return (
    <AbsoluteFill style={{backgroundColor: bg, overflow: 'hidden'}}>
      {/* Subtle acoustic dot matrix */}
      <svg
        width="1920"
        height="1080"
        style={{position: 'absolute', inset: 0, opacity: dark ? 0.35 : 0.45}}
      >
        <defs>
          <pattern
            id={dark ? 'dotsDark' : 'dotsLight'}
            width="64"
            height="64"
            patternUnits="userSpaceOnUse"
            patternTransform={`translate(${-shift * 0.25}, 0)`}
          >
            <circle cx="32" cy="32" r="1.4" fill={tickColor} />
          </pattern>
        </defs>
        <rect width="1920" height="1080" fill={`url(#${dark ? 'dotsDark' : 'dotsLight'})`} />
      </svg>

      {/* Top millimeter acoustic ruler */}
      <div
        style={{
          position: 'absolute',
          top: 34,
          left: 88,
          right: 88,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          borderBottom: `1px solid ${tickColor}`,
          paddingBottom: 14,
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 14,
            fontFamily: FONT_MONO,
            fontSize: 20,
            letterSpacing: 1.5,
            color: labelColor,
          }}
        >
          <span
            style={{
              width: 10,
              height: 10,
              borderRadius: '50%',
              backgroundColor: dark ? FOCUS_AMBER : HUMAN_TEAL,
              display: 'inline-block',
            }}
          />
          <span>声学微节奏实验室</span>
        </div>
        <div
          style={{
            fontFamily: FONT_SANS,
            fontSize: 20,
            fontWeight: 600,
            color: labelColor,
            letterSpacing: 1,
          }}
        >
          {sectionLabel}
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// Scene 1: 99% Similar Timbre -> Hard Cut @ 1.35s Red Loupe Catches Mechanical Teeth
// ---------------------------------------------------------------------------
const Scene1HookEar: React.FC<{localT: number; fps: number; segDur: number}> = ({
  localT,
  fps,
  segDur,
}) => {
  // Hard cut at 1.35s guarantees first_cut_t ~ 1.35s!
  const isLoupeCut = localT >= 1.4;
  const isBreathCut = localT >= 6.16;

  if (!isLoupeCut) {
    // Shot 1A (0 - 1.35s): Two nearly identical waveforms side-by-side in light studio
    const drawProg = interpolate(localT, [0, 1.1], [0, 1], {extrapolateRight: 'clamp'});
    const ptsHuman: string[] = [];
    const ptsAi: string[] = [];
    const samples = 110;
    for (let i = 0; i <= samples; i++) {
      const u = i / samples;
      if (u > drawProg) break;
      const x = 180 + u * 1560;
      const env = Math.sin(u * Math.PI);
      const yBase =
        Math.sin(u * 26 + localT * 6) * 62 * env +
        Math.sin(u * 59 - localT * 3) * 26 * env;
      ptsHuman.push(`${x.toFixed(1)},${(380 + yBase).toFixed(1)}`);
      ptsAi.push(`${x.toFixed(1)},${(620 + yBase * 0.94).toFixed(1)}`);
    }

    return (
      <AbsoluteFill>
        <AcousticBackdrop t={localT} sectionLabel="01 // 音色相似度实测" />
        <div
          style={{
            position: 'absolute',
            top: 120,
            left: 180,
            right: 180,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'baseline',
          }}
        >
          <div style={{fontFamily: FONT_SANS, fontSize: 38, fontWeight: 700, color: INK}}>
            音色频谱对照
          </div>
          <div style={{fontFamily: FONT_MONO, fontSize: 44, fontWeight: 800, color: HUMAN_TEAL}}>
            99.2% 相似
          </div>
        </div>

        <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
          <line x1="180" y1="380" x2="1740" y2="380" stroke="rgba(22,24,29,0.14)" strokeWidth="2" />
          <line x1="180" y1="620" x2="1740" y2="620" stroke="rgba(22,24,29,0.14)" strokeWidth="2" />
          <text x="180" y="285" fill={HUMAN_TEAL} fontSize="26" fontWeight="700" fontFamily={FONT_SANS}>
            真人原声
          </text>
          <text x="180" y="525" fill={INK} fontSize="26" fontWeight="700" fontFamily={FONT_SANS}>
            AI 克隆音色
          </text>
          {ptsHuman.length > 1 && (
            <polyline
              points={ptsHuman.join(' ')}
              fill="none"
              stroke={HUMAN_TEAL}
              strokeWidth="6"
              strokeLinecap="round"
            />
          )}
          {ptsAi.length > 1 && (
            <polyline
              points={ptsAi.join(' ')}
              fill="none"
              stroke={INK}
              strokeWidth="6"
              strokeLinecap="round"
            />
          )}
        </svg>
      </AbsoluteFill>
    );
  }

  if (!isBreathCut) {
    // Shot 1B (1.35s - 5.2s): Dark optical macro loupe hard cut exposing rigid red teeth!
    const tIn = localT - 1.4;
    const zoom = spring({frame: Math.round(tIn * fps), fps, config: {damping: 16, stiffness: 150}});
    const scale = interpolate(zoom, [0, 1], [0.88, 1.0]);
    const scanX = interpolate(tIn, [0, 3.2], [220, 1660], {extrapolateRight: 'clamp'});

    return (
      <AbsoluteFill>
        <AcousticBackdrop dark t={localT} sectionLabel="01 // 放大包络 · 1 秒抓包" />
        <div
          style={{
            position: 'absolute',
            inset: 0,
            transform: `scale(${scale})`,
            transformOrigin: 'center center',
          }}
        >
          <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
            {/* Optical magnifying frame */}
            <rect
              x="160"
              y="180"
              width="1600"
              height="620"
              rx="28"
              fill={SURFACE_DARK}
              stroke={ROBOT_RED}
              strokeWidth="4"
            />
            <text x="210" y="248" fill={ROBOT_RED} fontSize="30" fontWeight="700" fontFamily={FONT_SANS}>
              包络显微镜 × 10 — 机械等距节拍暴露
            </text>

            {/* Rigid identical red sawtooth syllable blocks */}
            {Array.from({length: 14}, (_, i) => {
              const bx = 220 + i * 106;
              const revealed = bx < scanX;
              const h = 190 + (i % 2) * 14; // eerily uniform
              return (
                <g key={i} opacity={revealed ? 1 : 0.22}>
                  <rect
                    x={bx}
                    y={520 - h / 2}
                    width="82"
                    height={h}
                    rx="8"
                    fill={revealed ? ROBOT_RED : '#475569'}
                  />
                  {/* Equal spacing tick below */}
                  <line
                    x1={bx + 41}
                    y1="665"
                    x2={bx + 41}
                    y2="700"
                    stroke={FOCUS_AMBER}
                    strokeWidth="3"
                  />
                  <text
                    x={bx + 41}
                    y="735"
                    textAnchor="middle"
                    fill="rgba(255,255,255,0.68)"
                    fontSize="20"
                    fontFamily={FONT_MONO}
                  >
                    0.16s
                  </text>
                </g>
              );
            })}

            {/* Moving red laser probe */}
            <line
              x1={scanX}
              y1="210"
              x2={scanX}
              y2="770"
              stroke={FOCUS_AMBER}
              strokeWidth="4"
            />
          </svg>
        </div>
      </AbsoluteFill>
    );
  }

  // Shot 1C (5.2s - end): Breath clone check vs Ear radar catch
  const tIn = localT - 6.16;
  const pop = spring({frame: Math.round(tIn * fps), fps, config: {damping: 16, stiffness: 130}});
  const pulseR = 120 + Math.sin(tIn * 7) * 26;

  return (
    <AbsoluteFill>
      <AcousticBackdrop t={localT} sectionLabel="01 // 听觉抓包机制" />
      <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
        {/* Left: Cloned breath icon (passed) */}
        <g transform={`translate(490, 470) scale(${interpolate(pop, [0, 1], [0.85, 1])})`}>
          <circle cx="0" cy="0" r="155" fill={SURFACE_LIGHT} stroke={HUMAN_TEAL} strokeWidth="6" />
          <path
            d="M -75 10 Q -25 -65 20 5 T 85 -15"
            fill="none"
            stroke={HUMAN_TEAL}
            strokeWidth="8"
            strokeLinecap="round"
          />
          <text x="0" y="215" textAnchor="middle" fill={INK} fontSize="34" fontWeight="700" fontFamily={FONT_SANS}>
            换气声克隆 · 已通过
          </text>
        </g>

        {/* Center arrow */}
        <line x1="720" y1="470" x2="1120" y2="470" stroke={INK} strokeWidth="5" strokeDasharray="14 12" />
        <polygon points="1135,470 1100,450 1100,490" fill={INK} />

        {/* Right: Human ear timing radar (red alert) */}
        <g transform="translate(1410, 470)">
          <circle cx="0" cy="0" r={pulseR + 40} fill="none" stroke={ROBOT_RED} strokeWidth="3" opacity={0.3} />
          <circle cx="0" cy="0" r="155" fill="#FEE2E2" stroke={ROBOT_RED} strokeWidth="7" />
          <text x="0" y="18" textAnchor="middle" fill={ROBOT_RED} fontSize="82" fontWeight="900" fontFamily={FONT_MONO}>
            1.0s
          </text>
          <text x="0" y="215" textAnchor="middle" fill={ROBOT_RED} fontSize="34" fontWeight="800" fontFamily={FONT_SANS}>
            人耳瞬间抓包 · 节奏失真
          </text>
        </g>
      </svg>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// Scene 2: Futile Studio Knobs -> Hard Cut to 12 Top Creators Acoustic Strips
// ---------------------------------------------------------------------------
const TOP12_STRIPS = [
  {name: '毕导', spread: 2.17, rate: 4.81, pauses: 4.69},
  {name: '小Lin说', spread: 1.73, rate: 6.06, pauses: 5.34},
  {name: '差评君', spread: 1.78, rate: 6.22, pauses: 4.70},
  {name: '影视飓风', spread: 1.69, rate: 5.30, pauses: 9.48},
  {name: '大象放映室', spread: 1.57, rate: 4.89, pauses: 4.70},
  {name: '回形针', spread: 1.46, rate: 5.19, pauses: 2.69},
  {name: 'Vox', spread: 1.51, rate: 3.10, pauses: 11.41},
];

const Scene2KnobTrap: React.FC<{localT: number; fps: number; segDur: number}> = ({
  localT,
  fps,
  segDur,
}) => {
  const showEvidence = localT >= 4.13;

  if (!showEvidence) {
    // Shot 2A: 3 Large physical knobs cranked to 100%, flat red line below refuses to move
    const angle = interpolate(localT, [0, 3.2], [-125, 130], {extrapolateRight: 'clamp'});
    const knobs = [
      {label: '音色克隆度', val: '100%', cx: 480},
      {label: '空间混响', val: '100%', cx: 960},
      {label: '采样清晰度', val: '48kHz', cx: 1440},
    ];

    return (
      <AbsoluteFill>
        <AcousticBackdrop t={localT} sectionLabel="02 // 常见误区 · 死磕音色参数" />
        <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
          {knobs.map((k, idx) => {
            const kAngle = angle - idx * 14;
            const rad = ((kAngle - 90) * Math.PI) / 180;
            const px = k.cx + Math.cos(rad) * 76;
            const py = 390 + Math.sin(rad) * 76;
            return (
              <g key={k.label}>
                <circle cx={k.cx} cy="390" r="118" fill={SURFACE_LIGHT} stroke={INK} strokeWidth="5" />
                <circle cx={k.cx} cy="390" r="92" fill={BG_LIGHT} stroke="rgba(22,24,29,0.18)" strokeWidth="3" />
                <line x1={k.cx} y1="390" x2={px} y2={py} stroke={ROBOT_RED} strokeWidth="8" strokeLinecap="round" />
                <circle cx={k.cx} cy="390" r="14" fill={INK} />
                <text x={k.cx} y="560" textAnchor="middle" fill={INK} fontSize="30" fontWeight="700" fontFamily={FONT_SANS}>
                  {k.label}
                </text>
                <text x={k.cx} y="605" textAnchor="middle" fill={ROBOT_RED} fontSize="26" fontWeight="700" fontFamily={FONT_MONO}>
                  {k.val}
                </text>
              </g>
            );
          })}

          {/* Flat stubborn red wave at bottom */}
          <line x1="220" y1="745" x2="1700" y2="745" stroke={ROBOT_RED} strokeWidth="8" strokeLinecap="round" />
          <text x="960" y="798" textAnchor="middle" fill={MUTED} fontSize="26" fontWeight="600" fontFamily={FONT_SANS}>
            参数拉满，节奏依旧是一条死直线
          </text>
        </svg>
      </AbsoluteFill>
    );
  }

  // Shot 2B: Hard cut to dark acoustic filmstrips of 12 top creators vs flat AI bar
  const tIn = localT - 4.13;
  return (
    <AbsoluteFill>
      <AcousticBackdrop dark t={localT} sectionLabel="02 // 12 位千万播原声实测对照" />
      <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
        <text x="160" y="168" fill="#FFFFFF" fontSize="38" fontWeight="800" fontFamily={FONT_SANS}>
          千万播原声动态张力 vs 普通 AI 配音
        </text>
        {TOP12_STRIPS.map((row, idx) => {
          const delay = idx * 0.14;
          const p = spring({
            frame: Math.max(0, Math.round((tIn - delay) * fps)),
            fps,
            config: {damping: 18, stiffness: 140},
          });
          const y = 230 + idx * 78;
          const barW = interpolate(p, [0, 1], [0, row.spread * 480]);
          return (
            <g key={row.name}>
              <text x="160" y={y + 30} fill="rgba(255,255,255,0.88)" fontSize="28" fontWeight="700" fontFamily={FONT_SANS}>
                {row.name}
              </text>
              <rect x="350" y={y} width={barW} height="44" rx="10" fill={HUMAN_TEAL} opacity={0.92} />
              <text
                x={372 + barW}
                y={y + 31}
                fill={FOCUS_AMBER}
                fontSize="26"
                fontWeight="800"
                fontFamily={FONT_MONO}
              >
                {row.spread.toFixed(2)}× 快慢差
              </text>
            </g>
          );
        })}

        {/* Bottom red AI baseline */}
        <g transform="translate(0, 790)">
          <text x="160" y="32" fill={ROBOT_RED} fontSize="28" fontWeight="800" fontFamily={FONT_SANS}>
            普通 AI
          </text>
          <rect x="350" y="2" width="230" height="44" rx="10" fill={ROBOT_RED} />
          <text x="605" y="33" fill={ROBOT_RED} fontSize="26" fontWeight="800" fontFamily={FONT_MONO}>
            1.13× 几乎匀速
          </text>
        </g>
      </svg>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// Scene 3: Rigid Metronome Pendulum -> Hard Cut to 2.17x Elastic Velocity Curve
// ---------------------------------------------------------------------------
const Scene3Metronome: React.FC<{localT: number; fps: number; segDur: number}> = ({
  localT,
  fps,
  segDur,
}) => {
  const showElastic = localT >= 7.92;

  if (!showElastic) {
    // Shot 3A: Giant rigid mechanical metronome ticking in light lab
    const swing = Math.sin(localT * Math.PI * 2.4) * 32;
    const tickCount = Math.min(12, Math.floor(localT * 2.4) + 1);

    return (
      <AbsoluteFill>
        <AcousticBackdrop t={localT} sectionLabel="03 // 机械节拍器效应" />
        <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
          {/* Metronome wooden/graphite body */}
          <polygon points="810,690 1110,690 1035,230 885,230" fill={SURFACE_LIGHT} stroke={INK} strokeWidth="6" />
          {/* Pendulum rod */}
          <g transform={`translate(960, 640) rotate(${swing})`}>
            <line x1="0" y1="0" x2="0" y2="-450" stroke={ROBOT_RED} strokeWidth="10" strokeLinecap="round" />
            <rect x="-26" y="-340" width="52" height="40" rx="8" fill={INK} />
          </g>
          <circle cx="960" cy="640" r="18" fill={INK} />

          {/* Dead-straight red dotted rhythm track below */}
          <line x1="220" y1="790" x2="1700" y2="790" stroke={ROBOT_RED} strokeWidth="5" />
          {Array.from({length: tickCount}, (_, i) => (
            <circle key={i} cx={260 + i * 124} cy="790" r="13" fill={ROBOT_RED} />
          ))}
        </svg>
      </AbsoluteFill>
    );
  }

  // Shot 3B: Elastic 2.17x Bidao velocity curve (fast push -> slow punch)
  const tIn = localT - 7.92;
  const progress = interpolate(tIn, [0, 3.6], [0, 1], {extrapolateRight: 'clamp'});
  const pts: string[] = [];
  for (let i = 0; i <= 100; i++) {
    const u = i / 100;
    if (u > progress) break;
    const x = 190 + u * 1540;
    // Fast buildup peak (~6.8 cps) -> deep slow punch trough (~3.1 cps) -> rise
    const speedVal =
      4.8 +
      Math.sin(u * Math.PI * 2.2) * 1.85 +
      Math.cos(u * Math.PI * 4.4) * 0.45;
    const y = 760 - ((speedVal - 2.0) / 5.5) * 480;
    pts.push(`${x.toFixed(1)},${y.toFixed(1)}`);
  }

  return (
    <AbsoluteFill>
      <AcousticBackdrop t={localT} sectionLabel="03 // 毕导实测 · 2.17 倍快慢弹性" />
      <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
        {/* Horizontal dashed reference lines */}
        <line x1="190" y1="300" x2="1730" y2="300" stroke="rgba(22,24,29,0.14)" strokeDasharray="10 10" strokeWidth="2" />
        <line x1="190" y1="660" x2="1730" y2="660" stroke="rgba(22,24,29,0.14)" strokeDasharray="10 10" strokeWidth="2" />
        <text x="190" y="280" fill={HUMAN_TEAL} fontSize="26" fontWeight="700" fontFamily={FONT_SANS}>
          快推铺垫 · 6.8 字/秒
        </text>
        <text x="190" y="705" fill={FOCUS_AMBER} fontSize="26" fontWeight="700" fontFamily={FONT_SANS}>
          慢砸金句 · 3.1 字/秒
        </text>

        {/* Flat AI comparison line */}
        <line x1="190" y1="450" x2="1730" y2="450" stroke={ROBOT_RED} strokeWidth="4" strokeDasharray="14 10" opacity={0.65} />

        {/* Elastic human curve */}
        {pts.length > 1 && (
          <polyline
            points={pts.join(' ')}
            fill="none"
            stroke={HUMAN_TEAL}
            strokeWidth="10"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        )}

        {/* 2.17x Callout badge */}
        <g transform="translate(1410, 170)">
          <rect x="0" y="0" width="320" height="110" rx="20" fill={INK} />
          <text x="160" y="72" textAnchor="middle" fill={FOCUS_AMBER} fontSize="54" fontWeight="900" fontFamily={FONT_MONO}>
            2.17×
          </text>
        </g>
      </svg>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// Scene 4: Zero-Gap High-Speed Syllable Train Track (Relentless Rush)
// ---------------------------------------------------------------------------
const Scene4TrainRush: React.FC<{localT: number}> = ({localT}) => {
  const scroll = (localT * 620) % 160;
  const jitter = Math.sin(localT * 42) * 3;
  const blocks = Array.from({length: 16}, (_, i) => i);

  return (
    <AbsoluteFill>
      <AcousticBackdrop dark t={localT} sectionLabel="04 // 零间隙赶火车压迫感" />
      <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
        {/* Speedometer needle pinned at 6.5 redline */}
        <g transform={`translate(960, 310)`}>
          <path d="M -180 40 A 180 180 0 0 1 180 40" fill="none" stroke="rgba(255,255,255,0.18)" strokeWidth="22" strokeLinecap="round" />
          <path d="M 85 -115 A 180 180 0 0 1 180 40" fill="none" stroke={ROBOT_RED} strokeWidth="22" strokeLinecap="round" />
          <g transform={`rotate(${66 + jitter})`}>
            <line x1="0" y1="20" x2="0" y2="-155" stroke={ROBOT_RED} strokeWidth="10" strokeLinecap="round" />
          </g>
          <circle cx="0" cy="20" r="18" fill="#FFFFFF" />
          <text x="0" y="95" textAnchor="middle" fill={ROBOT_RED} fontSize="46" fontWeight="900" fontFamily={FONT_MONO}>
            6.5 字/秒 · 锁死红区
          </text>
        </g>

        {/* Railway track */}
        <line x1="0" y1="705" x2="1920" y2="705" stroke="rgba(255,255,255,0.35)" strokeWidth="6" />
        {/* Tightly packed red syllable train cars with zero gap */}
        {blocks.map((i) => {
          const x = -160 + i * 154 - scroll;
          return (
            <g key={i} transform={`translate(${x}, 555)`}>
              <rect x="0" y="0" width="146" height="132" rx="14" fill={ROBOT_RED} />
              <rect x="18" y="24" width="110" height="22" rx="6" fill="rgba(255,255,255,0.28)" />
              <circle cx="34" cy="136" r="12" fill="#FFFFFF" />
              <circle cx="112" cy="136" r="12" fill="#FFFFFF" />
            </g>
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// Scene 5: THE HERO MOMENT — Dark Anechoic 0.8s Amber Breath -> Red Scissors Cut!
// ---------------------------------------------------------------------------
const Scene5BreathGap: React.FC<{localT: number; fps: number; segDur: number}> = ({
  localT,
  fps,
  segDur,
}) => {
  // Split into 2 strong visual chapters:
  // Part A (0 - ~62%): Deep Graphite Darkroom with glowing 0.8s Amber Silence Gap + Teal Brain Ripples
  // Part B (~62% - end): Hard cut back to Light Lab where giant Red Scissors SNAP the gap shut!
  const cutToScissorsT = 14.38;

  if (localT < cutToScissorsT) {
    const gapWidth = interpolate(localT, [0.4, 2.4], [40, 540], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
    const gapLeft = 960 - gapWidth / 2;
    const gapRight = 960 + gapWidth / 2;
    const cursorX = interpolate(localT, [2.4, cutToScissorsT - 0.5], [gapLeft + 16, gapRight - 16], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
    const rippleProgress = Math.max(0, (localT - 3.6) / 3.5);

    return (
      <AbsoluteFill>
        <AcousticBackdrop dark t={localT} sectionLabel="05 // 0.8 秒静音呼吸气口" />
        <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
          {/* Left incoming teal waveform */}
          {Array.from({length: 14}, (_, i) => {
            const x = 140 + i * 38;
            if (x > gapLeft - 24) return null;
            const h = 70 + Math.abs(Math.sin(i * 1.3 + localT * 2)) * 160;
            return (
              <rect
                key={`l${i}`}
                x={x}
                y={500 - h / 2}
                width="18"
                height={h}
                rx="9"
                fill={HUMAN_TEAL}
              />
            );
          })}

          {/* Right outgoing teal waveform */}
          {Array.from({length: 14}, (_, i) => {
            const x = gapRight + 24 + i * 38;
            if (x > 1780) return null;
            const h = 70 + Math.abs(Math.cos(i * 1.1 + localT * 2)) * 160;
            return (
              <rect
                key={`r${i}`}
                x={x}
                y={500 - h / 2}
                width="18"
                height={h}
                rx="9"
                fill={HUMAN_TEAL}
                opacity={0.78}
              />
            );
          })}

          {/* Glowing Amber 0.8s Silence Pocket */}
          <rect
            x={gapLeft}
            y="280"
            width={gapWidth}
            height="440"
            rx="24"
            fill="rgba(217, 119, 6, 0.14)"
            stroke={FOCUS_AMBER}
            strokeWidth="4"
            strokeDasharray="14 10"
          />

          {/* Cognitive ripples blooming inside the silence pocket */}
          {rippleProgress > 0 && (
            <g>
              {[0, 0.33, 0.66].map((offset) => {
                const r = ((rippleProgress + offset) % 1) * 190;
                const op = 1 - ((rippleProgress + offset) % 1);
                return (
                  <circle
                    key={offset}
                    cx="960"
                    cy="500"
                    r={r}
                    fill="none"
                    stroke={HUMAN_TEAL}
                    strokeWidth="4"
                    opacity={op * 0.8}
                  />
                );
              })}
            </g>
          )}

          {/* Quiet amber playhead gliding across the silence */}
          <line x1={cursorX} y1="260" x2={cursorX} y2="740" stroke={FOCUS_AMBER} strokeWidth="5" />

          {/* Ruler measurement above */}
          <text
            x="960"
            y="235"
            textAnchor="middle"
            fill={FOCUS_AMBER}
            fontSize="54"
            fontWeight="900"
            fontFamily={FONT_MONO}
          >
            0.82 秒 · 留白呼吸
          </text>
          <text
            x="960"
            y="785"
            textAnchor="middle"
            fill="rgba(255,255,255,0.72)"
            fontSize="28"
            fontWeight="600"
            fontFamily={FONT_SANS}
          >
            影视飓风 / 小Lin说 · 每 12 秒一次安静停顿
          </text>
        </svg>
      </AbsoluteFill>
    );
  }

  // Part B: Hard cut to Light Lab — Giant Red Industrial Scissors SNAP the silence gap shut!
  const tIn = localT - cutToScissorsT;
  const snap = spring({frame: Math.round(tIn * fps), fps, config: {damping: 12, stiffness: 180}});
  const bladeAngle = interpolate(snap, [0, 1], [34, 4]);
  const collapsedGap = interpolate(snap, [0, 1], [440, 16]);
  const waveColor = snap > 0.65 ? '#64748B' : HUMAN_TEAL;

  return (
    <AbsoluteFill>
      <AcousticBackdrop t={localT} sectionLabel="05 // 自动裁静音 · 呼吸被剪断" />
      <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
        {/* Compressed waveform colliding inward */}
        {Array.from({length: 12}, (_, i) => {
          const lx = 960 - collapsedGap / 2 - 36 - i * 44;
          const rx = 960 + collapsedGap / 2 + 18 + i * 44;
          const h = interpolate(snap, [0, 1], [180, 95]);
          return (
            <g key={i}>
              <rect x={lx} y={540 - h / 2} width="24" height={h} rx="8" fill={waveColor} />
              <rect x={rx} y={540 - h / 2} width="24" height={h} rx="8" fill={waveColor} />
            </g>
          );
        })}

        {/* Giant Red Industrial Scissors centered over the cut */}
        <g transform="translate(960, 480)">
          {/* Upper blade */}
          <g transform={`rotate(${-bladeAngle})`}>
            <polygon points="-14,-10 210,-28 235,0 -14,14" fill={ROBOT_RED} />
            <circle cx="-68" cy="-42" r="36" fill="none" stroke={INK} strokeWidth="14" />
          </g>
          {/* Lower blade */}
          <g transform={`rotate(${bladeAngle})`}>
            <polygon points="-14,10 210,28 235,0 -14,-14" fill="#991B1B" />
            <circle cx="-68" cy="42" r="36" fill="none" stroke={INK} strokeWidth="14" />
          </g>
          <circle cx="0" cy="0" r="14" fill="#FFFFFF" stroke={INK} strokeWidth="5" />
        </g>

        <text
          x="960"
          y="760"
          textAnchor="middle"
          fill={ROBOT_RED}
          fontSize="38"
          fontWeight="800"
          fontFamily={FONT_SANS}
        >
          长停顿被一刀切平 · 呼吸彻底消失
        </text>
      </svg>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// Scene 6: Dual Pitch Tension Strings (Flat 2.1st Red vs Expressive 5.1st Teal)
// ---------------------------------------------------------------------------
const Scene6PitchWire: React.FC<{localT: number}> = ({localT}) => {
  const redPts: string[] = [];
  const tealPts: string[] = [];
  for (let i = 0; i <= 120; i++) {
    const u = i / 120;
    const x = 180 + u * 1560;
    const redY = 340 + Math.sin(u * 16 + localT * 4) * 14;
    // Expressive rise on question, deep drop on punch
    const tealY =
      620 -
      Math.sin(u * Math.PI * 2.1 - localT * 1.8) * 135 -
      Math.sin(u * Math.PI * 5.2 + localT * 2.5) * 38;
    redPts.push(`${x.toFixed(1)},${redY.toFixed(1)}`);
    tealPts.push(`${x.toFixed(1)},${tealY.toFixed(1)}`);
  }

  return (
    <AbsoluteFill>
      <AcousticBackdrop t={localT} sectionLabel="06 // 音高张力琴弦对照" />
      <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
        {/* Clamped flat red wire */}
        <rect x="160" y="306" width="24" height="68" rx="6" fill={INK} />
        <rect x="1736" y="306" width="24" height="68" rx="6" fill={INK} />
        <polyline points={redPts.join(' ')} fill="none" stroke={ROBOT_RED} strokeWidth="8" strokeLinecap="round" />
        <text x="190" y="275" fill={ROBOT_RED} fontSize="30" fontWeight="800" fontFamily={FONT_SANS}>
          普通 AI 音高被压扁 · ±2.1 半音
        </text>

        {/* Expressive vibrating teal wire */}
        <rect x="160" y="586" width="24" height="68" rx="6" fill={HUMAN_TEAL} />
        <rect x="1736" y="586" width="24" height="68" rx="6" fill={HUMAN_TEAL} />
        <polyline points={tealPts.join(' ')} fill="none" stroke={HUMAN_TEAL} strokeWidth="10" strokeLinecap="round" />
        <text x="190" y="490" fill={HUMAN_TEAL} fontSize="30" fontWeight="800" fontFamily={FONT_SANS}>
          真人抑扬顿挫 · ±5.1 半音起伏
        </text>
      </svg>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// Scene 7: Payoff Loop — Same Oscilloscope Rebuilt from Rigid Red to Breathing Teal
// ---------------------------------------------------------------------------
const Scene7LiveRebuild: React.FC<{localT: number; fps: number; segDur: number}> = ({
  localT,
  fps,
  segDur,
}) => {
  const morph = interpolate(localT, [0.5, 3.6], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const showSilentPill = localT >= segDur * 0.55;
  const pillSpring = spring({
    frame: Math.max(0, Math.round((localT - segDur * 0.55) * fps)),
    fps,
    config: {damping: 18, stiffness: 120},
  });

  // 3 short-beat groups separated by visible amber breath pockets
  const groups = [
    {label: '铺垫加速', xStart: 200, count: 6, step: 42, speedTag: '1.06×'},
    {label: '反转留白', xStart: 690, count: 5, step: 54, speedTag: '0.82s 气口'},
    {label: '金句降速', xStart: 1230, count: 5, step: 68, speedTag: '0.88×'},
  ];

  return (
    <AbsoluteFill>
      <AcousticBackdrop t={localT} sectionLabel="07 // 拆拍重塑 · 同音色复活" />
      <svg width="1920" height="1080" style={{position: 'absolute', inset: 0}}>
        {/* Glowing amber silence gaps between reshaped beats */}
        <rect
          x="510"
          y="290"
          width={interpolate(morph, [0, 1], [10, 140])}
          height="360"
          rx="16"
          fill="rgba(217, 119, 6, 0.16)"
          stroke={FOCUS_AMBER}
          strokeWidth="3"
          opacity={morph}
        />
        <rect
          x="1030"
          y="290"
          width={interpolate(morph, [0, 1], [10, 160])}
          height="360"
          rx="16"
          fill="rgba(217, 119, 6, 0.16)"
          stroke={FOCUS_AMBER}
          strokeWidth="3"
          opacity={morph}
        />

        {groups.map((g, gi) => (
          <g key={g.label}>
            {Array.from({length: g.count}, (_, i) => {
              const x = g.xStart + i * g.step;
              const hBase = 110 + Math.abs(Math.sin(i * 1.4 + gi + localT * 2.2)) * 165 * (0.4 + 0.6 * morph);
              const barColor = morph > 0.45 ? HUMAN_TEAL : ROBOT_RED;
              return (
                <rect
                  key={i}
                  x={x}
                  y={470 - hBase / 2}
                  width={26}
                  height={hBase}
                  rx="10"
                  fill={barColor}
                />
              );
            })}
            <text
              x={g.xStart + (g.count * g.step) / 2 - 12}
              y="700"
              textAnchor="middle"
              fill={INK}
              fontSize="30"
              fontWeight="800"
              fontFamily={FONT_SANS}
            >
              {g.label}
            </text>
            <text
              x={g.xStart + (g.count * g.step) / 2 - 12}
              y="742"
              textAnchor="middle"
              fill={gi === 1 ? FOCUS_AMBER : HUMAN_TEAL}
              fontSize="24"
              fontWeight="700"
              fontFamily={FONT_MONO}
            >
              {g.speedTag}
            </text>
          </g>
        ))}
      </svg>

      {/* Subtle silent CTA pill in bottom-right above subtitle */}
      {showSilentPill && (
        <div
          style={{
            position: 'absolute',
            right: 88,
            bottom: 158,
            backgroundColor: INK,
            color: '#FFFFFF',
            padding: '12px 24px',
            borderRadius: 999,
            fontFamily: FONT_SANS,
            fontSize: 22,
            fontWeight: 600,
            opacity: pillSpring,
            transform: `translateY(${interpolate(pillSpring, [0, 1], [16, 0])}px)`,
          }}
        >
          12 位实测节奏参数表 · 见评论区
        </div>
      )}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// High-Contrast Minimal Subtitle Bar
// ---------------------------------------------------------------------------
const SubtitleBar: React.FC<{t: number; dark: boolean}> = ({t, dark}) => {
  const subs = (timeline.cues || []) as Subtitle[];
  const active = subs.find((s) => {
    const a = s.start ?? s.t0 ?? 0;
    const b = s.end ?? s.t1 ?? 0;
    return t >= a && t <= b + 0.08;
  });
  if (!active) return null;

  const kws = active.keywords || [];
  let parts: Array<{text: string; hi: boolean}> = [{text: active.text, hi: false}];
  for (const kw of kws) {
    if (!kw) continue;
    const next: Array<{text: string; hi: boolean}> = [];
    for (const p of parts) {
      if (p.hi) {
        next.push(p);
        continue;
      }
      const chunks = p.text.split(kw);
      chunks.forEach((c, idx) => {
        if (c) next.push({text: c, hi: false});
        if (idx < chunks.length - 1) next.push({text: kw, hi: true});
      });
    }
    parts = next;
  }

  return (
    <div
      style={{
        position: 'absolute',
        left: 96,
        right: 96,
        bottom: 44,
        display: 'flex',
        justifyContent: 'center',
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          backgroundColor: dark ? 'rgba(12, 15, 20, 0.90)' : 'rgba(22, 24, 29, 0.92)',
          border: dark ? '1px solid rgba(255,255,255,0.16)' : 'none',
          color: '#FFFFFF',
          padding: '16px 34px',
          borderRadius: 16,
          fontFamily: FONT_SANS,
          fontSize: 38,
          fontWeight: 700,
          lineHeight: 1.35,
          letterSpacing: 0.6,
          textAlign: 'center',
          maxWidth: 1620,
          boxShadow: '0 10px 30px rgba(0,0,0,0.22)',
        }}
      >
        {parts.map((p, idx) => (
          <span key={idx} style={{color: p.hi ? '#FBBF24' : '#FFFFFF'}}>
            {p.text}
          </span>
        ))}
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Main Composition
// ---------------------------------------------------------------------------
export const WhyAiVoiceSoundsRobotic016: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const segments = (timeline.segments || []) as Segment[];
  const {seg, localT, segDur} = getActiveSegment(t, segments);

  const isDarkMoment =
    (seg.scene === 's1_hook_ear' && localT >= 1.4 && localT < 6.16) ||
    (seg.scene === 's2_knob_trap' && localT >= 4.13) ||
    seg.scene === 's4_train_rush' ||
    (seg.scene === 's5_breath_gap' && localT < 14.38);

  return (
    <AbsoluteFill style={{backgroundColor: BG_LIGHT}}>
      {timeline.hasAudio && timeline.audioFile && (
        <Audio src={staticFile(timeline.audioFile)} />
      )}

      {seg.scene === 's1_hook_ear' && (
        <Scene1HookEar localT={localT} fps={fps} segDur={segDur} />
      )}
      {seg.scene === 's2_knob_trap' && (
        <Scene2KnobTrap localT={localT} fps={fps} segDur={segDur} />
      )}
      {seg.scene === 's3_metronome' && (
        <Scene3Metronome localT={localT} fps={fps} segDur={segDur} />
      )}
      {seg.scene === 's4_train_rush' && <Scene4TrainRush localT={localT} />}
      {seg.scene === 's5_breath_gap' && (
        <Scene5BreathGap localT={localT} fps={fps} segDur={segDur} />
      )}
      {seg.scene === 's6_pitch_wire' && <Scene6PitchWire localT={localT} />}
      {seg.scene === 's7_live_rebuild' && (
        <Scene7LiveRebuild localT={localT} fps={fps} segDur={segDur} />
      )}

      <SubtitleBar t={t} dark={isDarkMoment} />
    </AbsoluteFill>
  );
};
