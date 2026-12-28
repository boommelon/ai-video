import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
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

const FONT_SANS =
  '"Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", -apple-system, sans-serif';
const FONT_MONO =
  '"JetBrains Mono", "Fira Code", "SFMono-Regular", Consolas, monospace';

const PAPER = '#F7F3E9';
const PAPER_INK = '#1A1815';
const CRIMSON = '#D92D20';
const EMERALD = '#15803D';
const HIGHLIGHT_Y = 'rgba(250, 204, 21, 0.55)';
const HIGHLIGHT_G = 'rgba(74, 222, 128, 0.42)';

const TOP8 = [
  {name: 'Vox', tag: '证据动效', img: 'assets/BV1Zs411i7Vr.jpg', firstCut: '0.9s', listicle: '0.00', zero: true},
  {name: '回形针', tag: '信息图动画', img: 'assets/BV1gc411572G.jpg', firstCut: '1.0s', listicle: '0.20', zero: false},
  {name: 'Fireship', tag: '纯代码快切', img: 'assets/BV14t4y1E7Zr.jpg', firstCut: '1.5s', listicle: '0.00', zero: true},
  {name: '半佛仙人', tag: '纯图文快切', img: 'assets/BV1T7411W7ca.jpg', firstCut: '2.4s', listicle: '0.00', zero: true},
  {name: 'Veritasium', tag: '反直觉实验', img: 'assets/BV1DP3vzoEFW.jpg', firstCut: '5.4s', listicle: '0.00', zero: true},
  {name: '小Lin说', tag: '财经图表', img: 'assets/BV19EEizDEc4.jpg', firstCut: '8.7s', listicle: '0.00', zero: true},
  {name: '影视飓风', tag: '技术视觉', img: 'assets/BV1hZ421g7xC.jpg', firstCut: '9.5s', listicle: '0.20', zero: false},
  {name: '3Blue1Brown', tag: '数学可视化', img: 'assets/BV1pW411J7s8.jpg', firstCut: '长镜', listicle: '0.20', zero: false},
];

const FEED_IMAGES = [
  'assets/BV1Zs411i7Vr.jpg',
  'assets/ref_014.jpg',
  'assets/BV14t4y1E7Zr.jpg',
  'assets/BV1hZ421g7xC.jpg',
  'assets/ref_013.jpg',
  'assets/BV19EEizDEc4.jpg',
  'assets/BV1gc411572G.jpg',
  'assets/BV1T7411W7ca.jpg',
  'assets/BV1DP3vzoEFW.jpg',
  'assets/ref_014_a.jpg',
  'assets/BV1pW411J7s8.jpg',
  'assets/ref_013_a.jpg',
];

const SCATTER_POINTS = Array.from({length: 68}, (_, i) => {
  const s1 = Math.sin(i * 12.9898 + 78.233) * 43758.5453;
  const r1 = s1 - Math.floor(s1);
  const s2 = Math.sin(i * 93.9898 + 11.133) * 24634.6345;
  const r2 = s2 - Math.floor(s2);
  const isHigh = i % 2 === 0;
  return {
    id: i,
    x: isHigh ? 10 + r1 * 38 : 48 + r1 * 45,
    y: isHigh ? 12 + r2 * 38 : 48 + r2 * 40,
    isHigh,
    r: isHigh ? 6.5 : 5,
  };
});

function getActiveSegment(t: number, segments: Segment[]) {
  let idx = 0;
  for (let i = 0; i < segments.length; i++) {
    if (t >= segments[i].t) idx = i;
  }
  const seg = segments[idx];
  const nextT = idx + 1 < segments.length ? segments[idx + 1].t : timeline.durationSec || 68.3;
  return {
    idx,
    seg,
    localT: Math.max(0, t - seg.t),
    segDur: Math.max(0.1, nextT - seg.t),
  };
}

// ---------------------------------------------------------------------------
// Shared Physical Desk & Documentary Chrome
// ---------------------------------------------------------------------------

const DeskBackdrop: React.FC<{t: number}> = ({t}) => {
  const scale = 1.02 + Math.sin(t * 0.25) * 0.015;
  const tx = Math.sin(t * 0.18) * 10;
  return (
    <AbsoluteFill style={{overflow: 'hidden', backgroundColor: '#1B130E'}}>
      <Img
        src={staticFile('assets/desk_bg.jpg')}
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          transform: `translateX(${tx}px) scale(${scale})`,
        }}
      />
      {/* Warm editorial lamp vignette */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background:
            'radial-gradient(ellipse at 50% 42%, rgba(255,228,181,0.06) 0%, rgba(12,8,5,0.52) 100%)',
        }}
      />
    </AbsoluteFill>
  );
};

const MaskingTape: React.FC<{style?: React.CSSProperties}> = ({style}) => (
  <div
    style={{
      position: 'absolute',
      width: 112,
      height: 30,
      backgroundColor: 'rgba(235, 220, 185, 0.78)',
      boxShadow: '0 2px 6px rgba(0,0,0,0.22)',
      borderLeft: '1px dashed rgba(0,0,0,0.12)',
      borderRight: '1px dashed rgba(0,0,0,0.12)',
      zIndex: 8,
      ...style,
    }}
  />
);

const RedPin: React.FC<{style?: React.CSSProperties}> = ({style}) => (
  <div
    style={{
      position: 'absolute',
      width: 18,
      height: 18,
      borderRadius: '50%',
      background: 'radial-gradient(circle at 35% 35%, #FF6B6B, #B91C1C)',
      boxShadow: '2px 4px 8px rgba(0,0,0,0.55)',
      border: '1.5px solid #7F1D1D',
      zIndex: 10,
      ...style,
    }}
  />
);

const DocumentarySubtitle: React.FC<{t: number; subtitles: Subtitle[]}> = ({t, subtitles}) => {
  const active = subtitles.find((s) => {
    const s0 = s.t0 ?? s.start ?? 0;
    const s1 = s.t1 ?? s.end ?? 0;
    return t >= s0 && t <= s1;
  });
  if (!active) return null;
  return (
    <>
      {/* Soft bottom cinema scrim for guaranteed contrast */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          bottom: 0,
          height: 165,
          background:
            'linear-gradient(to top, rgba(10,8,6,0.90) 0%, rgba(10,8,6,0.55) 55%, transparent 100%)',
          pointerEvents: 'none',
          zIndex: 25,
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: 90,
          right: 90,
          bottom: 34,
          textAlign: 'center',
          fontFamily: FONT_SANS,
          fontSize: 39,
          fontWeight: 800,
          color: '#FFFDF7',
          letterSpacing: '0.02em',
          lineHeight: 1.25,
          textShadow: '0 3px 14px rgba(0,0,0,0.92), 0 1px 3px rgba(0,0,0,0.95)',
          zIndex: 30,
        }}
      >
        {active.text}
      </div>
    </>
  );
};

// ---------------------------------------------------------------------------
// B1 (0-10.5s): 1.2s First-Cut from Fullscreen 4K Frame -> Rich Feed Wall + Phone + Retention Cliff
// ---------------------------------------------------------------------------

const SceneB1Hook: React.FC<{localT: number; fps: number}> = ({localT, fps}) => {
  // 0.0 - 1.2s: Fullscreen deceptive polished 4K frame (real 014 frame)
  if (localT < 1.2) {
    const sc = interpolate(localT, [0, 1.2], [1.0, 1.08]);
    return (
      <AbsoluteFill style={{backgroundColor: '#000', overflow: 'hidden'}}>
        <Img
          src={staticFile('assets/ref_014.jpg')}
          style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${sc})`}}
        />
        <div
          style={{
            position: 'absolute',
            top: 42,
            left: 52,
            backgroundColor: 'rgba(15,23,42,0.84)',
            color: '#FFF',
            padding: '10px 22px',
            fontFamily: FONT_MONO,
            fontSize: 24,
            fontWeight: 800,
            borderLeft: '4px solid #3B82F6',
          }}
        >
          4K 60FPS · STUDIO AUDIO · 00:0{localT.toFixed(1)}s
        </div>
      </AbsoluteFill>
    );
  }

  // 1.2 - 10.5s: HARD CUT to Full Investigative Desk — Video Feed Wall + Realistic Phone + Retention Cliff Dossier
  const dt = localT - 1.2;
  const pop = spring({frame: Math.round(dt * fps), fps, config: {damping: 14, stiffness: 180}});
  const feedScroll = dt * 42;
  const swipeY = interpolate(dt % 1.5, [0, 1.5], [130, -160]);
  const swipeOp = interpolate(dt % 1.5, [0, 0.2, 1.15, 1.5], [0, 1, 1, 0]);
  const curveDraw = interpolate(dt, [0.2, 1.6], [420, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

  return (
    <AbsoluteFill style={{padding: '46px 56px 130px 56px', display: 'flex', flexDirection: 'row', gap: 38, alignItems: 'center'}}>
      {/* LEFT: Angled Real Video Feed Waterfall (High visual density!) */}
      <div
        style={{
          width: 490,
          height: 820,
          overflow: 'hidden',
          position: 'relative',
          transform: 'rotate(-2deg)',
          border: '6px solid #26201B',
          boxShadow: '0 24px 55px rgba(0,0,0,0.65)',
          backgroundColor: '#12100E',
        }}
      >
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '1fr 1fr',
            gap: 10,
            padding: 10,
            transform: `translateY(${-(feedScroll % 320)}px)`,
          }}
        >
          {FEED_IMAGES.concat(FEED_IMAGES.slice(0, 4)).map((src, idx) => (
            <div key={idx} style={{position: 'relative', height: 155, overflow: 'hidden', borderRadius: 4}}>
              <Img src={staticFile(src)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
              <div
                style={{
                  position: 'absolute',
                  bottom: 6,
                  right: 6,
                  backgroundColor: 'rgba(0,0,0,0.78)',
                  color: '#FFF',
                  fontFamily: FONT_MONO,
                  fontSize: 13,
                  padding: '2px 6px',
                }}
              >
                01:{10 + (idx * 7) % 45}
              </div>
            </div>
          ))}
        </div>
        {/* Tag overlay */}
        <div
          style={{
            position: 'absolute',
            top: 14,
            left: 14,
            backgroundColor: 'rgba(217,45,32,0.92)',
            color: '#FFF',
            fontFamily: FONT_SANS,
            fontSize: 18,
            fontWeight: 800,
            padding: '5px 12px',
          }}
        >
          推荐信息流 · 3秒生死线
        </div>
      </div>

      {/* CENTER: Realistic Smartphone Playing Real 014 Frame + Red Swipe-Up Gesture */}
      <div
        style={{
          width: 390,
          height: 760,
          borderRadius: 42,
          backgroundColor: '#141416',
          border: '10px solid #2E2A26',
          boxShadow: '0 32px 70px rgba(0,0,0,0.75)',
          position: 'relative',
          overflow: 'hidden',
          transform: `scale(${interpolate(pop, [0, 1], [1.14, 1.0])})`,
          flexShrink: 0,
        }}
      >
        {/* Top notch */}
        <div
          style={{
            position: 'absolute',
            top: 12,
            left: '50%',
            transform: 'translateX(-50%)',
            width: 110,
            height: 22,
            borderRadius: 12,
            backgroundColor: '#000',
            zIndex: 10,
          }}
        />
        {/* Real video frame inside phone */}
        <div style={{position: 'absolute', inset: 0, backgroundColor: '#111'}}>
          <Img
            src={staticFile('assets/ref_014_a.jpg')}
            style={{width: '100%', height: '58%', objectFit: 'cover', marginTop: 120}}
          />
          {/* Simulated video UI icons on right */}
          <div
            style={{
              position: 'absolute',
              right: 16,
              bottom: 130,
              display: 'flex',
              flexDirection: 'column',
              gap: 18,
              alignItems: 'center',
              color: '#FFF',
              fontFamily: FONT_MONO,
              fontSize: 14,
            }}
          >
            {['♥ 12', '💬 2', '★ 5', '↗'].map((ic) => (
              <div
                key={ic}
                style={{
                  backgroundColor: 'rgba(0,0,0,0.55)',
                  padding: '6px 10px',
                  borderRadius: 20,
                }}
              >
                {ic}
              </div>
            ))}
          </div>
          {/* Bottom progress stuck at 00:02.8 */}
          <div style={{position: 'absolute', left: 20, right: 20, bottom: 52}}>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                fontFamily: FONT_MONO,
                fontSize: 16,
                color: '#FCA5A5',
                fontWeight: 800,
                marginBottom: 8,
              }}
            >
              <span>00:02.8</span>
              <span>SWIPED OUT ↑</span>
            </div>
            <div style={{height: 6, backgroundColor: 'rgba(255,255,255,0.2)', borderRadius: 3}}>
              <div style={{width: '14%', height: '100%', backgroundColor: CRIMSON, borderRadius: 3}} />
            </div>
          </div>
        </div>

        {/* Red Swipe-up finger gesture trail */}
        <div
          style={{
            position: 'absolute',
            left: '50%',
            top: '55%',
            transform: `translate(-50%, ${swipeY}px)`,
            opacity: swipeOp,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            zIndex: 12,
          }}
        >
          <div
            style={{
              width: 52,
              height: 52,
              borderRadius: '50%',
              border: `5px solid ${CRIMSON}`,
              backgroundColor: 'rgba(217,45,32,0.35)',
              boxShadow: '0 0 24px rgba(217,45,32,0.8)',
            }}
          />
          <div
            style={{
              width: 8,
              height: 150,
              background: `linear-gradient(to bottom, ${CRIMSON}, transparent)`,
            }}
          />
        </div>
      </div>

      {/* RIGHT: Archival Paper Retention Cliff Dossier pinned with masking tape */}
      <div
        style={{
          flex: 1,
          height: 760,
          backgroundColor: PAPER,
          color: PAPER_INK,
          padding: '38px 42px',
          position: 'relative',
          transform: 'rotate(1.4deg)',
          boxShadow: '0 28px 65px rgba(0,0,0,0.65)',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
        }}
      >
        <MaskingTape style={{top: -14, left: 46, transform: 'rotate(-4deg)'}} />
        <MaskingTape style={{top: -14, right: 46, transform: 'rotate(5deg)'}} />

        <div>
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              borderBottom: '3px solid #1A1815',
              paddingBottom: 12,
              fontFamily: FONT_MONO,
              fontSize: 19,
              fontWeight: 800,
            }}
          >
            <span>观众留存实测报告 // 3S DROP</span>
            <span style={{color: CRIMSON}}>CRITICAL DROP</span>
          </div>

          <div style={{fontFamily: FONT_SANS, fontSize: 56, fontWeight: 900, marginTop: 22, lineHeight: 1.15}}>
            不到 <span style={{color: CRIMSON, textDecoration: 'underline'}}>3 秒</span>，
            <br />
            手指就想划走
          </div>

          {/* Real SVG Retention Cliff Chart */}
          <div
            style={{
              marginTop: 28,
              backgroundColor: '#EFE9DB',
              border: '1.5px solid #C8BFA8',
              padding: '20px 24px',
            }}
          >
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                fontFamily: FONT_MONO,
                fontSize: 17,
                fontWeight: 700,
                color: '#57534E',
                marginBottom: 8,
              }}
            >
              <span>AUDIENCE RETENTION (%)</span>
              <span style={{color: CRIMSON}}>3.0s 留存跌至 28%</span>
            </div>
            <svg width="100%" height="210" viewBox="0 0 640 210">
              {/* Grid lines */}
              {[30, 85, 140, 195].map((y) => (
                <line key={y} x1="40" y1={y} x2="620" y2={y} stroke="#D6CEBC" strokeWidth="1.5" strokeDasharray="4 4" />
              ))}
              {/* 3s vertical marker */}
              <line x1="175" y1="15" x2="175" y2="195" stroke={CRIMSON} strokeWidth="2.5" strokeDasharray="6 4" />
              <text x="184" y="34" fill={CRIMSON} fontSize="18" fontWeight="800" fontFamily={FONT_MONO}>
                3.0s 划走断崖
              </text>
              {/* Benchmark green line */}
              <path
                d="M 40 32 Q 175 45, 340 62 T 610 85"
                fill="none"
                stroke={EMERALD}
                strokeWidth="4"
                strokeDasharray="8 6"
                opacity="0.7"
              />
              {/* Falling red retention cliff */}
              <path
                d="M 40 30 C 95 36, 130 125, 175 152 C 250 178, 420 185, 610 190"
                fill="none"
                stroke={CRIMSON}
                strokeWidth="7"
                strokeDasharray="420"
                strokeDashoffset={curveDraw}
                strokeLinecap="round"
              />
              <circle cx="175" cy="152" r="9" fill={CRIMSON} />
            </svg>
          </div>
        </div>

        {/* 3 Diagnostic Stamps */}
        <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 14}}>
          {[
            {k: '画质清晰度', v: '4K 精致 ✓', bg: '#DCFCE7', col: EMERALD},
            {k: '口播音质', v: '清晰无噪 ✓', bg: '#DCFCE7', col: EMERALD},
            {k: '3秒留存率', v: '断崖崩盘 ✗', bg: '#FEE2E2', col: CRIMSON},
          ].map((s) => (
            <div
              key={s.k}
              style={{
                backgroundColor: s.bg,
                border: `2px solid ${s.col}`,
                padding: '12px 14px',
                fontFamily: FONT_SANS,
              }}
            >
              <div style={{fontSize: 16, color: '#44403C', fontWeight: 700}}>{s.k}</div>
              <div style={{fontSize: 22, color: s.col, fontWeight: 900, marginTop: 4}}>{s.v}</div>
            </div>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// B2 (10.5-22.1s): Paper Assumptions Slashed -> Detective Red-String Photo Wall (278 + Top 8)
// ---------------------------------------------------------------------------

const SceneB2Debunk: React.FC<{localT: number; segDur: number; fps: number}> = ({localT, segDur, fps}) => {
  const split = segDur * 0.42;

  if (localT < split) {
    const s1 = spring({frame: Math.round(Math.max(0, localT - 0.9) * fps), fps, config: {damping: 11, stiffness: 210}});
    const s2 = spring({frame: Math.round(Math.max(0, localT - 2.2) * fps), fps, config: {damping: 11, stiffness: 210}});
    return (
      <AbsoluteFill
        style={{padding: '70px 90px 145px 90px', display: 'flex', flexDirection: 'row', gap: 60, alignItems: 'center', justifyContent: 'center'}}
      >
        {[
          {no: '误区 #01', title: '画面不够炫？', img: 'assets/ref_013.jpg', desc: '拼命卷 4K 特效与精修封面', st: s1, rot: -1.8},
          {no: '误区 #02', title: '语速不够快？', img: 'assets/ref_014_b.jpg', desc: '全程飙到 5.0 字/秒不喘气', st: s2, rot: 1.6},
        ].map((c) => (
          <div
            key={c.no}
            style={{
              width: 780,
              height: 680,
              backgroundColor: PAPER,
              color: PAPER_INK,
              padding: '32px 36px',
              position: 'relative',
              transform: `rotate(${c.rot}deg)`,
              boxShadow: '0 30px 65px rgba(0,0,0,0.68)',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
            }}
          >
            <RedPin style={{top: 16, left: '50%', transform: 'translateX(-50%)'}} />
            <div>
              <div style={{fontFamily: FONT_MONO, fontSize: 20, fontWeight: 800, color: '#78716C'}}>
                INTUITION_CHECK // {c.no}
              </div>
              <div style={{fontFamily: FONT_SANS, fontSize: 58, fontWeight: 900, marginTop: 8}}>
                {c.title}
              </div>
            </div>
            <div style={{height: 360, overflow: 'hidden', border: '3px solid #1A1815', position: 'relative'}}>
              <Img src={staticFile(c.img)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
            </div>
            <div style={{fontFamily: FONT_SANS, fontSize: 28, fontWeight: 700, color: '#44403C'}}>
              {c.desc}
            </div>

            {/* Hand-drawn crimson X slash */}
            {c.st > 0.02 && (
              <svg
                width="100%"
                height="100%"
                viewBox="0 0 780 680"
                style={{position: 'absolute', inset: 0, pointerEvents: 'none'}}
              >
                <line
                  x1="120"
                  y1="140"
                  x2={120 + 540 * Math.min(1, c.st * 1.4)}
                  y2={140 + 400 * Math.min(1, c.st * 1.4)}
                  stroke={CRIMSON}
                  strokeWidth="22"
                  strokeLinecap="round"
                  opacity="0.92"
                />
                <line
                  x1="660"
                  y1="140"
                  x2={660 - 540 * Math.max(0, Math.min(1, (c.st - 0.25) * 1.5))}
                  y2={140 + 400 * Math.max(0, Math.min(1, (c.st - 0.25) * 1.5))}
                  stroke={CRIMSON}
                  strokeWidth="22"
                  strokeLinecap="round"
                  opacity="0.92"
                />
              </svg>
            )}
          </div>
        ))}
      </AbsoluteFill>
    );
  }

  // Sub-shot 2B: Full Detective Evidence Board — Left 278 Graph Paper + Right 8 Real Polaroid Photos
  const dt = localT - split;
  return (
    <AbsoluteFill style={{padding: '44px 52px 135px 52px', display: 'flex', flexDirection: 'row', gap: 36, alignItems: 'stretch'}}>
      {/* Left: Graph Paper 278 Paired Scatter */}
      <div
        style={{
          width: 640,
          backgroundColor: PAPER,
          backgroundImage:
            'linear-gradient(to right, rgba(26,24,21,0.08) 1px, transparent 1px), linear-gradient(to bottom, rgba(26,24,21,0.08) 1px, transparent 1px)',
          backgroundSize: '28px 28px',
          padding: '28px 30px',
          boxShadow: '0 24px 60px rgba(0,0,0,0.65)',
          position: 'relative',
          transform: 'rotate(-1deg)',
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        <MaskingTape style={{top: -12, left: 240}} />
        <div style={{fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: PAPER_INK}}>
          55 账号 × 278 条配对样本
        </div>
        <div style={{fontFamily: FONT_MONO, fontSize: 18, color: '#57534E', marginTop: 4, marginBottom: 16}}>
          <span style={{color: EMERALD, fontWeight: 800}}>● 高播组 (146)</span> &nbsp;vs&nbsp;{' '}
          <span style={{color: CRIMSON, fontWeight: 800}}>● 低播组 (132)</span>
        </div>
        <svg width="100%" height="100%" viewBox="0 0 560 560" style={{flex: 1}}>
          <line x1="40" y1="520" x2="540" y2="520" stroke="#1A1815" strokeWidth="3" />
          <line x1="40" y1="30" x2="40" y2="520" stroke="#1A1815" strokeWidth="3" />
          {SCATTER_POINTS.map((p) => {
            const op = interpolate(dt, [(p.id % 10) * 0.05, (p.id % 10) * 0.05 + 0.25], [0, 1], {
              extrapolateLeft: 'clamp',
              extrapolateRight: 'clamp',
            });
            return (
              <circle
                key={p.id}
                cx={40 + p.x * 4.9}
                cy={30 + p.y * 4.8}
                r={p.r}
                fill={p.isHigh ? EMERALD : CRIMSON}
                opacity={op * 0.88}
              />
            );
          })}
          <text x="54" y="54" fill={EMERALD} fontSize="19" fontWeight="800" fontFamily={FONT_SANS}>
            ↑ 开篇好奇心张力 (p=0.0011)
          </text>
          <text x="345" y="505" fill={CRIMSON} fontSize="19" fontWeight="800" fontFamily={FONT_SANS}>
            说明书清单密度 →
          </text>
        </svg>
      </div>

      {/* Right: 8 Top Creators Real Video Polaroid Wall */}
      <div
        style={{
          flex: 1,
          display: 'grid',
          gridTemplateColumns: 'repeat(4, 1fr)',
          gridTemplateRows: 'repeat(2, 1fr)',
          gap: 20,
          alignContent: 'center',
        }}
      >
        {TOP8.map((item, i) => {
          const rot = ((i % 3) - 1) * 2.2;
          const active = Math.floor(dt * 2.6) % 8 === i;
          return (
            <div
              key={item.name}
              style={{
                backgroundColor: '#FFFDF9',
                padding: '12px 12px 18px 12px',
                boxShadow: active
                  ? `0 0 0 4px #FACC15, 0 22px 45px rgba(0,0,0,0.75)`
                  : '0 18px 40px rgba(0,0,0,0.65)',
                transform: `rotate(${rot}deg) scale(${active ? 1.05 : 1.0})`,
                position: 'relative',
                display: 'flex',
                flexDirection: 'column',
              }}
            >
              <RedPin style={{top: -8, left: '50%', transform: 'translateX(-50%)'}} />
              <div style={{height: 220, overflow: 'hidden', backgroundColor: '#111'}}>
                <Img src={staticFile(item.img)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
              </div>
              <div
                style={{
                  marginTop: 12,
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'baseline',
                  fontFamily: FONT_SANS,
                }}
              >
                <span style={{fontSize: 22, fontWeight: 900, color: PAPER_INK}}>{item.name}</span>
                <span style={{fontSize: 15, fontWeight: 700, color: '#78716C'}}>{item.tag}</span>
              </div>
              <div
                style={{
                  marginTop: 6,
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontFamily: FONT_MONO,
                  fontSize: 15,
                  fontWeight: 800,
                }}
              >
                <span style={{color: '#2563EB'}}>首切 {item.firstCut}</span>
                <span style={{color: item.zero ? EMERALD : '#57534E', backgroundColor: item.zero ? HIGHLIGHT_G : 'transparent', padding: '0 5px'}}>
                  清单 {item.listicle}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// B3 (22.1-39.2s): Vox Newsprint Evidence Sheet with Real Thumbs + Marker Highlight -> 970x Clipping
// ---------------------------------------------------------------------------

const SceneB3Evidence: React.FC<{localT: number; segDur: number}> = ({localT, segDur}) => {
  const split = segDur * 0.56;

  if (localT < split) {
    const zoom = interpolate(localT, [0, 1.4, split], [0.98, 1.02, 1.05], {extrapolateRight: 'clamp'});
    const hlWidth = interpolate(localT, [0.3, 1.3], [0, 100], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const rows = [
      TOP8[0], // Vox 0.00
      TOP8[2], // Fireship 0.00
      TOP8[3], // 半佛 0.00
      TOP8[4], // Veritasium 0.00
      TOP8[5], // 小Lin说 0.00
    ];
    return (
      <AbsoluteFill style={{display: 'flex', alignItems: 'center', justifyContent: 'center', paddingBottom: 92}}>
        <div
          style={{
            width: 1620,
            backgroundColor: PAPER,
            color: PAPER_INK,
            padding: '32px 46px 36px 46px',
            boxShadow: '0 32px 80px rgba(0,0,0,0.75)',
            position: 'relative',
            transform: `rotate(-0.6deg) scale(${zoom})`,
          }}
        >
          <MaskingTape style={{top: -15, left: 110, transform: 'rotate(-3deg)'}} />
          <MaskingTape style={{top: -15, right: 110, transform: 'rotate(4deg)'}} />

          {/* Header */}
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              borderBottom: '4px solid #1A1815',
              paddingBottom: 14,
              marginBottom: 16,
            }}
          >
            <div>
              <div style={{fontFamily: FONT_MONO, fontSize: 17, fontWeight: 800, color: '#78716C'}}>
                EXHIBIT A // 顶流真实逐字稿法医取证
              </div>
              <div style={{fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, marginTop: 2}}>
                8 位顶流里有 5 位，「说明书清单密度」直接归零
              </div>
            </div>
            {/* Yellow sticky note callout */}
            <div
              style={{
                backgroundColor: '#FEF08A',
                padding: '12px 22px',
                transform: 'rotate(3deg)',
                boxShadow: '4px 6px 14px rgba(0,0,0,0.22)',
                fontFamily: FONT_MONO,
                fontSize: 26,
                fontWeight: 900,
                color: '#854D0E',
              }}
            >
              5/8 = 0.00 / min
            </div>
          </div>

          {/* 5 Top Creators with REAL video thumbnails + Marker Highlight */}
          <div style={{display: 'flex', flexDirection: 'column', gap: 10}}>
            {rows.map((r) => (
              <div
                key={r.name}
                style={{
                  display: 'grid',
                  gridTemplateColumns: '165px 240px 210px 1fr 220px',
                  alignItems: 'center',
                  gap: 20,
                  padding: '8px 14px',
                  backgroundColor: '#FFFDF8',
                  border: '1.5px solid #D6CEBC',
                }}
              >
                <div style={{height: 82, overflow: 'hidden', border: '1.5px solid #1A1815'}}>
                  <Img src={staticFile(r.img)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
                </div>
                <span style={{fontFamily: FONT_SANS, fontSize: 28, fontWeight: 900}}>{r.name}</span>
                <span style={{fontFamily: FONT_SANS, fontSize: 22, color: '#57534E', fontWeight: 700}}>{r.tag}</span>
                <div style={{position: 'relative', display: 'inline-flex', alignItems: 'center'}}>
                  <div
                    style={{
                      position: 'absolute',
                      left: -8,
                      top: 2,
                      bottom: 2,
                      width: `${hlWidth * 0.72}%`,
                      backgroundColor: HIGHLIGHT_Y,
                      zIndex: 0,
                    }}
                  />
                  <span style={{fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: EMERALD, zIndex: 1}}>
                    0.00 / min
                  </span>
                </div>
                <span style={{fontFamily: FONT_SANS, fontSize: 22, fontWeight: 900, color: EMERALD}}>
                  ✓ 零报菜名味
                </span>
              </div>
            ))}

            {/* Bottom Red Contrast Strip: Our real 014 frame */}
            <div
              style={{
                marginTop: 6,
                display: 'grid',
                gridTemplateColumns: '165px 240px 210px 1fr 220px',
                alignItems: 'center',
                gap: 20,
                padding: '10px 14px',
                backgroundColor: '#FEE2E2',
                border: `3px solid ${CRIMSON}`,
              }}
            >
              <div style={{height: 82, overflow: 'hidden', border: `2px solid ${CRIMSON}`}}>
                <Img src={staticFile('assets/ref_014.jpg')} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
              </div>
              <span style={{fontFamily: FONT_SANS, fontSize: 28, fontWeight: 900, color: '#991B1B'}}>常见低播视频</span>
              <span style={{fontFamily: FONT_SANS, fontSize: 22, color: '#991B1B', fontWeight: 700}}>模板清单体</span>
              <span style={{fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: CRIMSON}}>
                2.13 / min
              </span>
              <span style={{fontFamily: FONT_SANS, fontSize: 22, fontWeight: 900, color: CRIMSON}}>
                ✗ 高出 30 倍！
              </span>
            </div>
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  // Sub-shot 3B: Newspaper Clippings 970x Controlled Play Comparison
  const dt = localT - split;
  const grow = interpolate(dt, [0, 1.0], [0, 1], {extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{padding: '60px 80px 140px 80px', display: 'flex', flexDirection: 'row', gap: 48, alignItems: 'center'}}>
      <div
        style={{
          flex: 1,
          backgroundColor: PAPER,
          color: PAPER_INK,
          padding: '40px 46px',
          boxShadow: '0 28px 70px rgba(0,0,0,0.72)',
          transform: 'rotate(-0.8deg)',
          position: 'relative',
        }}
      >
        <MaskingTape style={{top: -14, left: 60}} />
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 30}}>
          <div>
            <div style={{fontFamily: FONT_MONO, fontSize: 19, color: '#78716C', fontWeight: 800}}>
              SAME CREATOR // B站同号控制变量实测
            </div>
            <div style={{fontFamily: FONT_SANS, fontSize: 54, fontWeight: 900, marginTop: 6}}>
              故事冲突 vs 报菜名清单
            </div>
          </div>
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 96,
              fontWeight: 900,
              color: CRIMSON,
              backgroundColor: HIGHLIGHT_Y,
              padding: '0 20px',
            }}
          >
            {Math.round(grow * 970)}×
          </div>
        </div>

        {/* High Play */}
        <div style={{marginBottom: 34}}>
          <div style={{display: 'flex', justifyContent: 'space-between', fontSize: 28, fontWeight: 800, marginBottom: 10}}>
            <span>✓ 具体崩溃场景切入（领导拍的丑照非要放PPT…）</span>
            <span style={{fontFamily: FONT_MONO, color: EMERALD}}>2,360,000 播放</span>
          </div>
          <div style={{height: 58, backgroundColor: '#E7E1D3', border: '2px solid #1A1815'}}>
            <div style={{width: `${grow * 96}%`, height: '100%', backgroundColor: EMERALD}} />
          </div>
        </div>

        {/* Low Play */}
        <div>
          <div style={{display: 'flex', justifyContent: 'space-between', fontSize: 28, fontWeight: 800, marginBottom: 10}}>
            <span>✗ 第一步 / 第二步 / 第三步 速通清单体</span>
            <span style={{fontFamily: FONT_MONO, color: CRIMSON}}>2,440 播放</span>
          </div>
          <div style={{height: 58, backgroundColor: '#E7E1D3', border: '2px solid #1A1815'}}>
            <div style={{width: `${Math.max(2, grow * 4)}%`, height: '100%', backgroundColor: CRIMSON}} />
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// B4 (39.2-56.5s): REAL PRO NLE TIMELINE WORKSPACE (Dual Monitor + Filmstrip Cuts + 0.45s Audio Drop!)
// ---------------------------------------------------------------------------

const SceneB4Timeline: React.FC<{localT: number; segDur: number}> = ({localT, segDur}) => {
  const playheadPct = interpolate(localT, [0, segDur], [8, 92], {extrapolateRight: 'clamp'});
  const topFrames = [TOP8[0], TOP8[1], TOP8[2], TOP8[3], TOP8[4], TOP8[5]];
  const activeRightIdx = Math.floor(localT / 1.4) % topFrames.length;
  const activeRight = topFrames[activeRightIdx];

  const filmstrip = [
    {img: TOP8[0].img, label: '0.9s CUT · Vox', w: 15},
    {img: TOP8[1].img, label: '2.0s CUT · 回形针', w: 18},
    {img: TOP8[2].img, label: '5.0s CUT · Fireship', w: 20},
    {img: TOP8[3].img, label: '10.0s CUT · 半佛', w: 22},
    {img: TOP8[6].img, label: '15.0s CUT · 影视飓风', w: 25},
  ];

  const waveBars = 76;
  const dropStart = 35;
  const dropEnd = 45;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#16171B',
        padding: '26px 36px 136px 36px',
        display: 'flex',
        flexDirection: 'column',
        gap: 18,
        fontFamily: FONT_MONO,
        color: '#E4E4E7',
      }}
    >
      {/* Top NLE Toolbar */}
      <div
        style={{
          height: 44,
          backgroundColor: '#202228',
          border: '1px solid #32353F',
          padding: '0 20px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          fontSize: 17,
        }}
      >
        <div style={{display: 'flex', gap: 18, alignItems: 'center'}}>
          <span style={{color: '#38BDF8', fontWeight: 900}}>● TIMELINE_FORENSICS.prproj</span>
          <span style={{color: '#A1A1AA'}}>SEQUENCE: 1920×1080 · 30FPS</span>
        </div>
        <div style={{display: 'flex', gap: 22}}>
          <span style={{color: '#22C55E', fontWeight: 800}}>FIRST_CUT &lt;= 2.0s</span>
          <span style={{color: '#F59E0B', fontWeight: 800}}>BGM_DROP = 0.45s</span>
        </div>
      </div>

      {/* Dual Video Monitors (Old Static 014 vs Top-8 Rapid Focus Cuts) */}
      <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 22, height: 390}}>
        {/* Left Monitor: Old 014 Static Trap */}
        <div
          style={{
            backgroundColor: '#0D0E11',
            border: `2px solid ${CRIMSON}`,
            padding: 14,
            display: 'flex',
            flexDirection: 'column',
          }}
        >
          <div style={{display: 'flex', justifyContent: 'space-between', fontSize: 16, marginBottom: 8}}>
            <span style={{color: '#FCA5A5', fontWeight: 800}}>SOURCE A // 常见静态模板视频 (静态占比 91%)</span>
            <span style={{color: CRIMSON, fontWeight: 800}}>10.0s 无切镜</span>
          </div>
          <div style={{flex: 1, overflow: 'hidden', position: 'relative'}}>
            <Img src={staticFile('assets/ref_014_a.jpg')} style={{width: '100%', height: '100%', objectFit: 'cover', filter: 'saturate(0.7)'}} />
            <div
              style={{
                position: 'absolute',
                inset: 0,
                backgroundColor: 'rgba(217,45,32,0.16)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <span
                style={{
                  backgroundColor: 'rgba(217,45,32,0.92)',
                  color: '#FFF',
                  fontFamily: FONT_SANS,
                  fontSize: 30,
                  fontWeight: 900,
                  padding: '8px 22px',
                }}
              >
                ✗ 静态卡片硬挂 10 秒 + 匀速念经
              </span>
            </div>
          </div>
        </div>

        {/* Right Monitor: Live Switching Top-8 Real Frames */}
        <div
          style={{
            backgroundColor: '#0D0E11',
            border: '2px solid #22C55E',
            padding: 14,
            display: 'flex',
            flexDirection: 'column',
          }}
        >
          <div style={{display: 'flex', justifyContent: 'space-between', fontSize: 16, marginBottom: 8}}>
            <span style={{color: '#86EFAC', fontWeight: 800}}>
              PROGRAM // 顶流实测：{activeRight.name} ({activeRight.tag})
            </span>
            <span style={{color: '#22C55E', fontWeight: 800}}>首切 {activeRight.firstCut} · 每5s换焦点</span>
          </div>
          <div style={{flex: 1, overflow: 'hidden', position: 'relative'}}>
            <Img src={staticFile(activeRight.img)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
            <div
              style={{
                position: 'absolute',
                top: 14,
                right: 14,
                backgroundColor: 'rgba(21,128,61,0.92)',
                color: '#FFF',
                fontFamily: FONT_SANS,
                fontSize: 22,
                fontWeight: 900,
                padding: '6px 16px',
              }}
            >
              ✓ 焦点动态切换中
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Pro Multi-Track Timeline (V1 Filmstrip Cuts + A1 Voice + A2 BGM with 0.45s Cutout!) */}
      <div
        style={{
          flex: 1,
          backgroundColor: '#1C1E24',
          border: '1px solid #32353F',
          padding: '12px 18px',
          position: 'relative',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
        }}
      >
        {/* Timecode Ruler */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            paddingLeft: 110,
            fontSize: 14,
            color: '#94A3B8',
            borderBottom: '1px solid #32353F',
            paddingBottom: 6,
          }}
        >
          {['00:00', '00:02 (红线)', '00:05', '00:08', '00:10 (反转气口)', '00:14', '00:18'].map((tc) => (
            <span key={tc} style={{color: tc.includes('红线') || tc.includes('气口') ? '#F59E0B' : '#94A3B8', fontWeight: 700}}>
              {tc}
            </span>
          ))}
        </div>

        {/* V1 Video Filmstrip Track with Red Razor Cut Markers */}
        <div style={{display: 'flex', alignItems: 'center', height: 112, gap: 12}}>
          <div style={{width: 98, fontSize: 16, fontWeight: 800, color: '#38BDF8'}}>V1 画面轨</div>
          <div style={{flex: 1, height: '100%', display: 'flex', gap: 4, position: 'relative'}}>
            {filmstrip.map((clip, idx) => (
              <div
                key={idx}
                style={{
                  width: `${clip.w}%`,
                  height: '100%',
                  position: 'relative',
                  overflow: 'hidden',
                  border: '2px solid #38BDF8',
                  borderLeft: idx > 0 ? `4px solid ${CRIMSON}` : '2px solid #38BDF8',
                }}
              >
                <Img src={staticFile(clip.img)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
                <div
                  style={{
                    position: 'absolute',
                    left: 6,
                    bottom: 6,
                    backgroundColor: 'rgba(9,9,11,0.86)',
                    color: '#FFF',
                    fontSize: 13,
                    fontWeight: 800,
                    padding: '2px 8px',
                  }}
                >
                  {clip.label}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* A1 Voice Track */}
        <div style={{display: 'flex', alignItems: 'center', height: 82, gap: 12}}>
          <div style={{width: 98, fontSize: 16, fontWeight: 800, color: '#22C55E'}}>A1 口播轨</div>
          <div
            style={{
              flex: 1,
              height: '100%',
              backgroundColor: '#12261B',
              border: '1.5px solid #22C55E',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '0 10px',
            }}
          >
            {Array.from({length: waveBars}, (_, i) => {
              const inPause = i >= dropStart + 1 && i <= dropEnd - 2;
              const h = inPause ? 4 : 18 + Math.abs(Math.sin(i * 0.9 + localT * 4)) * 52;
              return <div key={i} style={{width: 9, height: h, backgroundColor: '#22C55E', opacity: inPause ? 0.3 : 0.9}} />;
            })}
          </div>
        </div>

        {/* A2 BGM Track with Explicit 0.45s Cutout Gap! */}
        <div style={{display: 'flex', alignItems: 'center', height: 96, gap: 12}}>
          <div style={{width: 98, fontSize: 16, fontWeight: 800, color: '#F59E0B'}}>A2 音乐轨</div>
          <div style={{flex: 1, height: '100%', display: 'flex', alignItems: 'stretch', position: 'relative'}}>
            {/* Left BGM clip */}
            <div
              style={{
                width: `${(dropStart / waveBars) * 100}%`,
                backgroundColor: '#2A2112',
                border: '1.5px solid #F59E0B',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-around',
                padding: '0 6px',
              }}
            >
              {Array.from({length: 26}, (_, i) => (
                <div key={i} style={{width: 9, height: 18 + Math.abs(Math.cos(i * 0.7)) * 44, backgroundColor: '#F59E0B', opacity: 0.85}} />
              ))}
            </div>

            {/* 0.45s SILENCE GAP CUTOUT */}
            <div
              style={{
                width: `${((dropEnd - dropStart) / waveBars) * 100}%`,
                backgroundColor: 'rgba(217,45,32,0.16)',
                borderTop: `2.5px dashed ${CRIMSON}`,
                borderBottom: `2.5px dashed ${CRIMSON}`,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <span style={{color: '#FACC15', fontSize: 19, fontWeight: 900}}>✂ 0.45s</span>
              <span style={{fontFamily: FONT_SANS, color: '#FFF', fontSize: 16, fontWeight: 800}}>音乐抽空气口</span>
            </div>

            {/* Right BGM clip (Heavy Drop Re-entry) */}
            <div
              style={{
                flex: 1,
                backgroundColor: '#2A2112',
                border: '1.5px solid #F59E0B',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-around',
                padding: '0 6px',
              }}
            >
              {Array.from({length: 28}, (_, i) => (
                <div
                  key={i}
                  style={{
                    width: 9,
                    height: i < 3 ? 74 : 20 + Math.abs(Math.sin(i * 0.8 + localT * 3)) * 48,
                    backgroundColor: i < 3 ? CRIMSON : '#F59E0B',
                    opacity: 0.9,
                  }}
                />
              ))}
            </div>
          </div>
        </div>

        {/* Moving Red Playhead Line across all tracks */}
        <div
          style={{
            position: 'absolute',
            top: 10,
            bottom: 10,
            left: `calc(110px + (100% - 128px) * ${playheadPct / 100})`,
            width: 3,
            backgroundColor: CRIMSON,
            boxShadow: '0 0 12px rgba(217,45,32,0.9)',
            zIndex: 15,
          }}
        />
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// B5 (56.5-68.3s): Stamped Checklist -> Payoff Loop (Echo B1 Phone + Green Flat Retention + Sticky Note CTA)
// ---------------------------------------------------------------------------

const SceneB5Closure: React.FC<{localT: number; segDur: number}> = ({localT, segDur}) => {
  const split = segDur * 0.45;
  const showStickyCta = localT >= segDur - 4.0;

  if (localT < split) {
    const items = [
      {k: '去说明书化 (listicle_per_min)', v: '0.00 / min', delay: 0.1},
      {k: '前 15 秒零黑话 (jargon_15s)', v: '0 terms', delay: 0.4},
      {k: '语义认知反转 (cognitive_turns)', v: '1.76 / min', delay: 0.7},
      {k: '黄金首切与气口 (first_cut + drop)', v: '1.2s + 0.45s', delay: 1.0},
      {k: '结尾零口播硬广 (spoken_cta)', v: '0.0 %', delay: 1.3},
    ];
    return (
      <AbsoluteFill style={{display: 'flex', alignItems: 'center', justifyContent: 'center', paddingBottom: 95}}>
        <div
          style={{
            width: 1420,
            backgroundColor: PAPER,
            color: PAPER_INK,
            padding: '40px 54px',
            boxShadow: '0 32px 80px rgba(0,0,0,0.72)',
            position: 'relative',
            transform: 'rotate(0.6deg)',
          }}
        >
          <MaskingTape style={{top: -14, left: 100}} />
          <MaskingTape style={{top: -14, right: 100}} />
          <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '4px solid #1A1815', paddingBottom: 16, marginBottom: 18}}>
            <div style={{fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900}}>
              高完播视频 · 开拍前 5 项自查清单
            </div>
            <div
              style={{
                border: `4px solid ${EMERALD}`,
                color: EMERALD,
                fontFamily: FONT_MONO,
                fontSize: 28,
                fontWeight: 900,
                padding: '6px 20px',
                transform: 'rotate(-6deg)',
              }}
            >
              ALL PASS ✓
            </div>
          </div>

          {items.map((it) => {
            const op = interpolate(localT - it.delay, [0, 0.25], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
            return (
              <div
                key={it.k}
                style={{
                  opacity: op,
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  padding: '18px 0',
                  borderBottom: '1.5px solid #D6CEBC',
                  fontFamily: FONT_SANS,
                }}
              >
                <span style={{fontSize: 28, fontWeight: 800}}>{it.k}</span>
                <div style={{display: 'flex', alignItems: 'center', gap: 26}}>
                  <span style={{fontFamily: FONT_MONO, fontSize: 28, fontWeight: 800, color: '#334155'}}>{it.v}</span>
                  <span
                    style={{
                      fontFamily: FONT_MONO,
                      fontSize: 22,
                      fontWeight: 900,
                      color: EMERALD,
                      backgroundColor: '#DCFCE7',
                      border: `2px solid ${EMERALD}`,
                      padding: '4px 16px',
                    }}
                  >
                    PASS ✓
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </AbsoluteFill>
    );
  }

  // Sub-shot 5B: G9 Visual Payoff Loop — Echoing B1's Desk + Phone + Green Locked Retention Curve + Sticky Note
  const dt = localT - split;
  const greenDraw = interpolate(dt, [0, 1.2], [440, 0], {extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{padding: '46px 56px 130px 56px', display: 'flex', flexDirection: 'row', gap: 44, alignItems: 'center'}}>
      {/* Left: Same Smartphone Silhouette from B1, now showing GREEN LOCKED state */}
      <div
        style={{
          width: 390,
          height: 760,
          borderRadius: 42,
          backgroundColor: '#141416',
          border: `10px solid ${EMERALD}`,
          boxShadow: '0 32px 70px rgba(0,0,0,0.75)',
          position: 'relative',
          overflow: 'hidden',
          flexShrink: 0,
        }}
      >
        <Img
          src={staticFile('assets/BV1Zs411i7Vr.jpg')}
          style={{width: '100%', height: '58%', objectFit: 'cover', marginTop: 120}}
        />
        <div
          style={{
            position: 'absolute',
            top: 42,
            left: 24,
            right: 24,
            backgroundColor: 'rgba(21,128,61,0.94)',
            color: '#FFF',
            padding: '12px 18px',
            fontFamily: FONT_SANS,
            fontSize: 26,
            fontWeight: 900,
            textAlign: 'center',
          }}
        >
          ✓ 3 秒留存锁死 · 一路看完
        </div>
        <div style={{position: 'absolute', left: 22, right: 22, bottom: 54}}>
          <div style={{display: 'flex', justifyContent: 'space-between', fontFamily: FONT_MONO, fontSize: 16, color: '#86EFAC', fontWeight: 800, marginBottom: 8}}>
            <span>01:08.0</span>
            <span>COMPLETED 100%</span>
          </div>
          <div style={{height: 8, backgroundColor: 'rgba(255,255,255,0.2)', borderRadius: 4}}>
            <div style={{width: '100%', height: '100%', backgroundColor: '#22C55E', borderRadius: 4}} />
          </div>
        </div>
      </div>

      {/* Right: Paper Payoff Card with Green Retention Curve + Takeaway */}
      <div
        style={{
          flex: 1,
          height: 760,
          backgroundColor: PAPER,
          color: PAPER_INK,
          padding: '44px 52px',
          boxShadow: '0 30px 75px rgba(0,0,0,0.7)',
          position: 'relative',
          transform: 'rotate(-0.8deg)',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
        }}
      >
        <MaskingTape style={{top: -14, left: 70, transform: 'rotate(-3deg)'}} />
        <MaskingTape style={{top: -14, right: 70, transform: 'rotate(3deg)'}} />

        <div>
          <div style={{fontFamily: FONT_MONO, fontSize: 20, fontWeight: 800, color: EMERALD}}>
            RETENTION PLAYBOOK // CONCLUSION VERIFIED
          </div>
          <div style={{fontFamily: FONT_SANS, fontSize: 66, fontWeight: 900, lineHeight: 1.18, marginTop: 14}}>
            下次觉得一条视频莫名想划走，
            <br />
            <span style={{backgroundColor: HIGHLIGHT_Y, padding: '0 10px'}}>别怪画质，先听它是不是在念说明书</span>
          </div>
        </div>

        {/* Before (dashed red) vs After (solid green) Retention Curve */}
        <div style={{backgroundColor: '#EFE9DB', border: '1.5px solid #C8BFA8', padding: '18px 26px'}}>
          <div style={{display: 'flex', justifyContent: 'space-between', fontFamily: FONT_MONO, fontSize: 18, fontWeight: 800, marginBottom: 6}}>
            <span style={{color: EMERALD}}>● 高完播节奏曲线：2s 首切 + 零清单 + 0.45s 气口</span>
            <span style={{color: CRIMSON}}>--- 常见 3s 划走断崖</span>
          </div>
          <svg width="100%" height="205" viewBox="0 0 880 205">
            <path d="M 30 28 C 110 34, 150 130, 210 156 C 340 182, 600 188, 850 192" fill="none" stroke={CRIMSON} strokeWidth="4" strokeDasharray="8 6" opacity="0.65" />
            <path
              d="M 30 28 Q 220 42, 460 56 T 850 74"
              fill="none"
              stroke={EMERALD}
              strokeWidth="8"
              strokeDasharray="440"
              strokeDashoffset={greenDraw}
              strokeLinecap="round"
            />
          </svg>
        </div>

        {/* G10 Silent Sticky Note CTA (last 4s) */}
        {showStickyCta && (
          <div
            style={{
              position: 'absolute',
              right: 34,
              bottom: 28,
              backgroundColor: '#FEF08A',
              color: '#713F12',
              padding: '14px 24px',
              boxShadow: '4px 8px 18px rgba(0,0,0,0.28)',
              transform: 'rotate(-2deg)',
              fontFamily: FONT_SANS,
              fontSize: 22,
              fontWeight: 900,
              borderLeft: '5px solid #CA8A04',
            }}
          >
            📌 完整 8 顶流实测表与自查清单见置顶评论
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// Main Composition
// ---------------------------------------------------------------------------

export const WhyAiVideosFeelWeird015: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;

  const segments = (timeline.segments || []) as Segment[];
  const tlAny = timeline as unknown as {cues?: Subtitle[]; subtitles?: Subtitle[]; hasAudio?: boolean};
  const subtitles = (tlAny.cues || tlAny.subtitles || []) as Subtitle[];
  const {seg, localT, segDur} = getActiveSegment(t, segments);

  const isNleMode = seg.scene === 'b4_rhythm_scope';

  return (
    <AbsoluteFill style={{backgroundColor: '#1B130E'}}>
      {(timeline as {hasAudio?: boolean}).hasAudio && timeline.audioFile ? (
        <Audio src={staticFile(timeline.audioFile)} />
      ) : null}

      {!isNleMode && <DeskBackdrop t={t} />}

      {seg.scene === 'b1_hook_swipe' && <SceneB1Hook localT={localT} fps={fps} />}
      {seg.scene === 'b2_data_debunk' && (
        <SceneB2Debunk localT={localT} segDur={segDur} fps={fps} />
      )}
      {seg.scene === 'b3_top8_evidence' && (
        <SceneB3Evidence localT={localT} segDur={segDur} />
      )}
      {seg.scene === 'b4_rhythm_scope' && (
        <SceneB4Timeline localT={localT} segDur={segDur} />
      )}
      {(seg.scene === 'b5_gate_closure' || seg.scene === 'b5_payoff_loop') && (
        <SceneB5Closure localT={localT} segDur={segDur} />
      )}

      <DocumentarySubtitle t={t} subtitles={subtitles} />
    </AbsoluteFill>
  );
};
