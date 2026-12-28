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
import {StageTimeline, resolveStageFrame} from '../../_lib/src/DirectorDsl';
import {clamp01, easeOutExpo, easeInOutCubic} from '../../_lib/src/AcousticTimeline';
import rawTimeline from './timeline.json';

const timeline = rawTimeline as unknown as StageTimeline;

const FONT_SANS = '"Noto Sans CJK SC", "Noto Sans SC", "PingFang SC", sans-serif';
const FONT_MONO = '"JetBrains Mono", "DejaVu Sans Mono", monospace';

const GLASS_CARD = {
  backgroundColor: 'rgba(255, 255, 255, 0.94)',
};

type IconName =
  | 'off'
  | 'zap'
  | 'cloud'
  | 'shield'
  | 'cpu'
  | 'phone'
  | 'terminal'
  | 'check'
  | 'clock'
  | 'film'
  | 'lock'
  | 'arrowRight'
  | 'sparkles';

const VectorIcon: React.FC<{name: IconName; size?: number; color?: string; strokeWidth?: number}> = ({
  name,
  size = 24,
  color = 'currentColor',
  strokeWidth = 2.2,
}) => {
  const common = {
    width: size,
    height: size,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: color,
    strokeWidth,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    style: {flexShrink: 0, display: 'block'},
  };
  switch (name) {
    case 'off':
      return (
        <svg {...common}>
          <path d="M18.36 6.64a9 9 0 1 1-12.73 0" />
          <line x1="12" y1="2" x2="12" y2="12" />
        </svg>
      );
    case 'zap':
      return (
        <svg {...common}>
          <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
        </svg>
      );
    case 'cloud':
      return (
        <svg {...common}>
          <path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z" />
        </svg>
      );
    case 'shield':
      return (
        <svg {...common}>
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
          <path d="m9 12 2 2 4-4" />
        </svg>
      );
    case 'cpu':
      return (
        <svg {...common}>
          <rect x="4" y="4" width="16" height="16" rx="2" />
          <rect x="9" y="9" width="6" height="6" />
          <path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3" />
        </svg>
      );
    case 'phone':
      return (
        <svg {...common}>
          <rect x="5" y="2" width="14" height="20" rx="3" />
          <line x1="12" y1="18" x2="12.01" y2="18" />
        </svg>
      );
    case 'terminal':
      return (
        <svg {...common}>
          <rect x="2" y="4" width="20" height="16" rx="2" />
          <path d="m6 9 4 3-4 3" />
          <line x1="12" y1="15" x2="18" y2="15" />
        </svg>
      );
    case 'check':
      return (
        <svg {...common}>
          <path d="M20 6 9 17l-5-5" />
        </svg>
      );
    case 'clock':
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="9" />
          <path d="M12 7v5l3 2" />
        </svg>
      );
    case 'film':
      return (
        <svg {...common}>
          <rect x="2" y="4" width="20" height="16" rx="2" />
          <path d="M7 4v16M17 4v16M2 12h20" />
        </svg>
      );
    case 'lock':
      return (
        <svg {...common}>
          <rect x="4" y="11" width="16" height="10" rx="2" />
          <path d="M8 11V7a4 4 0 0 1 8 0v4" />
        </svg>
      );
    case 'arrowRight':
      return (
        <svg {...common}>
          <line x1="5" y1="12" x2="19" y2="12" />
          <polyline points="12 5 19 12 12 19" />
        </svg>
      );
    case 'sparkles':
      return (
        <svg {...common}>
          <path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z" />
        </svg>
      );
  }
};

function renderSubtitleText(text: string, keywords: string[]) {
  if (!keywords.length) return <span>{text}</span>;
  const escaped = keywords.map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const re = new RegExp(`(${escaped.join('|')})`, 'g');
  const parts = text.split(re);
  return (
    <>
      {parts.map((p, idx) =>
        keywords.includes(p) ? (
          <span key={idx} style={{color: '#34D399', fontWeight: 900}}>
            {p}
          </span>
        ) : (
          <span key={idx}>{p}</span>
        ),
      )}
    </>
  );
}

function cubicBezierPt(
  u: number,
  p0: [number, number],
  p1: [number, number],
  p2: [number, number],
  p3: [number, number],
): [number, number] {
  const m = 1 - u;
  const x = m * m * m * p0[0] + 3 * m * m * u * p1[0] + 3 * m * u * u * p2[0] + u * u * u * p3[0];
  const y = m * m * m * p0[1] + 3 * m * m * u * p1[1] + 3 * m * u * u * p2[1] + u * u * u * p3[1];
  return [x, y];
}

/* ================= 3D SPATIAL STUDIO ENVIRONMENT (NO PPT CHROME!) ================= */
const PARTICLES = Array.from({length: 16}, (_, i) => ({
  x: (i * 137.5) % 100,
  yBase: (i * 63.2) % 100,
  size: 6 + (i % 4) * 5,
  speed: 4.5 + (i % 5) * 1.8,
  phase: i * 1.1,
  color: i % 3 === 0 ? '#10B981' : i % 3 === 1 ? '#3B82F6' : '#8B5CF6',
}));

const SpatialStudioBackdrop: React.FC<{t: number; segIdx: number}> = ({t, segIdx}) => {
  const orb1X = 22 + Math.sin(t * 0.55) * 12;
  const orb1Y = 26 + Math.cos(t * 0.42) * 10;
  const orb2X = 78 + Math.cos(t * 0.48) * 11;
  const orb2Y = 68 + Math.sin(t * 0.38) * 12;
  const gridShiftY = (t * 72) % 64;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#EEF3FA',
        backgroundImage: [
          `radial-gradient(circle at ${orb1X}% ${orb1Y}%, rgba(16, 185, 129, 0.18) 0%, transparent 45%)`,
          `radial-gradient(circle at ${orb2X}% ${orb2Y}%, rgba(59, 130, 246, 0.17) 0%, transparent 48%)`,
          `radial-gradient(circle at 52% 42%, rgba(255, 255, 255, 0.92) 0%, rgba(238, 243, 250, 0.4) 68%)`,
        ].join(','),
        overflow: 'hidden',
      }}
    >
      {/* Moving 3D Perspective Infinity Floor Grid */}
      <div
        style={{
          position: 'absolute',
          left: '-25%',
          right: '-25%',
          bottom: '-28%',
          height: '82%',
          transform: 'perspective(680px) rotateX(66deg)',
          transformOrigin: '50% 100%',
          backgroundImage: [
            'linear-gradient(to right, rgba(37, 99, 235, 0.11) 1.5px, transparent 1.5px)',
            'linear-gradient(to bottom, rgba(16, 185, 129, 0.12) 1.5px, transparent 1.5px)',
          ].join(','),
          backgroundSize: '64px 64px',
          backgroundPosition: `0px ${gridShiftY}px`,
          maskImage: 'linear-gradient(to bottom, transparent 0%, rgba(0,0,0,0.85) 45%, rgba(0,0,0,0.25) 100%)',
          WebkitMaskImage: 'linear-gradient(to bottom, transparent 0%, rgba(0,0,0,0.85) 45%, rgba(0,0,0,0.25) 100%)',
        }}
      />

      {/* Floating 3D Parallax Bokeh Motes */}
      {PARTICLES.map((p, idx) => {
        const y = (p.yBase - t * p.speed * 0.85 + 1000) % 105;
        const x = p.x + Math.sin(t * 0.9 + p.phase) * 2.2;
        return (
          <div
            key={idx}
            style={{
              position: 'absolute',
              left: `${x}%`,
              top: `${y}%`,
              width: p.size,
              height: p.size,
              borderRadius: '50%',
              backgroundColor: p.color,
              opacity: 0.18 + (idx % 3) * 0.06,
              filter: idx % 2 === 0 ? 'blur(2px)' : 'none',
            }}
          />
        );
      })}

      {/* Minimalist Corner Film Pill (Zero Boxy Header Bar) */}
      <div
        style={{
          position: 'absolute',
          top: 28,
          right: 40,
          display: 'flex',
          alignItems: 'center',
          gap: 7,
          padding: '6px 14px',
          borderRadius: 999,
          backgroundColor: 'rgba(255,255,255,0.72)',
          border: '1px solid rgba(148,163,184,0.28)',
          boxShadow: '0 4px 14px rgba(15,23,42,0.04)',
        }}
      >
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <div
            key={i}
            style={{
              width: i === segIdx ? 22 : 7,
              height: 6,
              borderRadius: 99,
              backgroundColor: i === segIdx ? '#059669' : i < segIdx ? '#6EE7B7' : '#CBD5E1',
            }}
          />
        ))}
      </div>
    </AbsoluteFill>
  );
};

/* ================= KINETIC WHIP-ZOOM CAMERA TRANSITION ================= */
const WhipCameraStage: React.FC<{
  enterEase: number;
  exitEase: number;
  segIdx: number;
  children: React.ReactNode;
}> = ({enterEase, exitEase, segIdx, children}) => {
  const dir = segIdx % 2 === 0 ? 1 : -1;
  const enterScale = 0.86 + 0.14 * enterEase;
  const exitScale = 1 + 0.16 * exitEase;
  const slideX = (1 - enterEase) * 95 * dir - exitEase * 110 * dir;
  const tiltY = (1 - enterEase) * -7 * dir + exitEase * 6 * dir;
  const opacity = clamp01(enterEase * 1.35) * clamp01(1 - exitEase * 1.15);
  const flarePos = interpolate(enterEase, [0, 1], [-40, 140]);

  return (
    <AbsoluteFill
      style={{
        perspective: 1600,
        overflow: 'hidden',
      }}
    >
      <AbsoluteFill
        style={{
          transform: `translateX(${slideX}px) scale(${enterScale * exitScale}) rotateY(${tiltY}deg)`,
          opacity,
          transformStyle: 'preserve-3d',
        }}
      >
        {children}
      </AbsoluteFill>

      {/* Optical Anamorphic Light Sweep during Cut */}
      {enterEase < 0.96 && (
        <div
          style={{
            position: 'absolute',
            top: -120,
            bottom: -120,
            left: `${flarePos}%`,
            width: 280,
            transform: 'rotate(22deg)',
            background:
              'linear-gradient(90deg, transparent, rgba(52, 211, 153, 0.25), rgba(255, 255, 255, 0.72), rgba(59, 130, 246, 0.22), transparent)',
            pointerEvents: 'none',
            opacity: 1 - enterEase,
          }}
        />
      )}
    </AbsoluteFill>
  );
};

/* ================= SHOT 1: KINETIC COLLISION — DEAD WINDOW VS 3D DUAL-CORE REACTOR ================= */
const Shot1KineticCollision: React.FC<{localSec: number; t: number; fps: number}> = ({localSec, t, fps}) => {
  const localFrame = localSec * fps;
  const slamIn = spring({frame: localFrame, fps, config: {damping: 13, stiffness: 150, mass: 0.8}});
  // At 2.5s, the Dual-Core Reactor erupts forward and pushes the dead laptop back into Z-depth!
  const shiftPhase = spring({
    frame: Math.max(0, localFrame - 2.4 * fps),
    fps,
    config: {damping: 14, stiffness: 110, mass: 0.9},
  });

  const deadX = interpolate(shiftPhase, [0, 1], [310, -470]);
  const deadY = interpolate(shiftPhase, [0, 1], [30, 55]);
  const deadScale = interpolate(shiftPhase, [0, 1], [1.04, 0.72]);
  const deadRotY = interpolate(shiftPhase, [0, 1], [-14, 24]);
  const deadOpacity = interpolate(shiftPhase, [0, 1], [1, 0.46]);

  const heroScale = interpolate(shiftPhase, [0, 1], [0.35, 1]);
  const heroOpacity = clamp01(shiftPhase * 1.6);

  const gpuDrop = Math.max(0, Math.round(interpolate(clamp01((localSec - 0.35) / 0.9), [0, 1], [76, 0])));
  const pulseGlow = 0.85 + 0.15 * Math.sin(t * 5.2);

  return (
    <AbsoluteFill>
      {/* Dynamic Top-Left Kinetic Typography (Switches headline smoothly at Phase B!) */}
      <div
        style={{
          position: 'absolute',
          top: 56,
          left: 88,
          zIndex: 20,
          transform: `translateY(${(1 - slamIn) * -45}px)`,
          opacity: slamIn,
        }}
      >
        {shiftPhase < 0.55 ? (
          <div>
            <div
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 8,
                padding: '6px 16px',
                borderRadius: 999,
                backgroundColor: '#FFE4E6',
                border: '1.5px solid #FDA4AF',
                color: '#BE123C',
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 900,
                marginBottom: 14,
              }}
            >
              <VectorIcon name="off" size={16} color="#E11D48" />
              PAIN POINT // 单机 AI 的致命短板
            </div>
            <div style={{fontSize: 66, fontWeight: 900, color: '#0F172A', lineHeight: 1.14, letterSpacing: -1}}>
              电脑一锁屏，
              <br />
              你的 AI 就<span style={{color: '#E11D48'}}>当场罢工？</span>
            </div>
          </div>
        ) : (
          <div style={{transform: `scale(${0.92 + 0.08 * shiftPhase})`, transformOrigin: 'left top'}}>
            <div
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 8,
                padding: '6px 16px',
                borderRadius: 999,
                backgroundColor: '#DCFCE7',
                border: '1.5px solid #6EE7B7',
                color: '#047857',
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 900,
                marginBottom: 12,
              }}
            >
              <VectorIcon name="zap" size={16} color="#059669" />
              DUAL-ENGINE // 云脑 × 本地显卡破局
            </div>
            <div style={{fontSize: 58, fontWeight: 900, color: '#0F172A', lineHeight: 1.15, letterSpacing: -0.8}}>
              进化成 <span style={{color: '#059669'}}>24h 在线数字员工</span>
            </div>
          </div>
        )}
      </div>

      {/* 3D Floating Stage */}
      <AbsoluteFill style={{display: 'flex', alignItems: 'center', justifyContent: 'center', perspective: 1500}}>
        {/* 3D Tilted Dead Offline Laptop Window */}
        <div
          style={{
            position: 'absolute',
            width: 650,
            padding: '28px 32px',
            borderRadius: 28,
            backgroundColor: 'rgba(255, 250, 251, 0.94)',
            border: '2.5px solid #FDA4AF',
            boxShadow: '0 34px 80px rgba(225, 29, 72, 0.16), 0 8px 24px rgba(15, 23, 42, 0.08)',
            transform: `translate3d(${deadX}px, ${deadY}px, 0px) scale(${deadScale * slamIn}) rotateY(${deadRotY}deg) rotateX(6deg)`,
            opacity: deadOpacity,
            filter: shiftPhase > 0.3 ? `blur(${shiftPhase * 1.6}px)` : 'none',
          }}
        >
          {/* Window traffic lights + Offline badge */}
          <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 22}}>
            <div style={{display: 'flex', gap: 8, alignItems: 'center'}}>
              <span style={{width: 13, height: 13, borderRadius: '50%', backgroundColor: '#F43F5E'}} />
              <span style={{width: 13, height: 13, borderRadius: '50%', backgroundColor: '#CBD5E1'}} />
              <span style={{width: 13, height: 13, borderRadius: '50%', backgroundColor: '#CBD5E1'}} />
              <span style={{marginLeft: 8, fontSize: 18, fontWeight: 800, color: '#475569'}}>单机网页聊天框</span>
            </div>
            <span
              style={{
                padding: '6px 14px',
                borderRadius: 99,
                backgroundColor: '#FFE4E6',
                color: '#E11D48',
                fontFamily: FONT_MONO,
                fontSize: 14,
                fontWeight: 900,
              }}
            >
              ● OFFLINE 断联
            </span>
          </div>

          {/* Animated Flatline Waveform SVG */}
          <div
            style={{
              borderRadius: 20,
              padding: '22px 24px',
              backgroundColor: '#FFF1F2',
              border: '1.5px solid #FECDD3',
              marginBottom: 18,
            }}
          >
            <svg width="100%" height="76" viewBox="0 0 540 76">
              <path
                d="M 0 42 L 95 42 L 118 14 L 140 66 L 162 26 L 182 42 L 540 42"
                fill="none"
                stroke="#F43F5E"
                strokeWidth="4.5"
                strokeLinecap="round"
                strokeDasharray="600"
                strokeDashoffset={interpolate(clamp01(localSec / 1.1), [0, 1], [600, 0])}
              />
              <circle cx="520" cy="42" r="7" fill="#E11D48" opacity={Math.sin(t * 9) > 0 ? 1 : 0.25} />
            </svg>
            <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginTop: 8}}>
              <span style={{fontFamily: FONT_MONO, fontSize: 32, fontWeight: 900, color: '#E11D48'}}>
                ERR_HOST_ASLEEP
              </span>
              <span style={{fontFamily: FONT_MONO, fontSize: 28, fontWeight: 900, color: '#94A3B8'}}>
                GPU {gpuDrop}% IDLE
              </span>
            </div>
          </div>

          <div style={{display: 'flex', gap: 12}}>
            {['合盖即停工', '外网连不回家', '6G 显卡吃灰'].map((txt, i) => (
              <div
                key={i}
                style={{
                  flex: 1,
                  padding: '12px 10px',
                  borderRadius: 12,
                  backgroundColor: '#FFFFFF',
                  border: '1px solid #FECDD3',
                  textAlign: 'center',
                  fontSize: 18,
                  fontWeight: 800,
                  color: '#BE123C',
                }}
              >
                ✕ {txt}
              </div>
            ))}
          </div>
        </div>

        {/* HERO FOREGROUND: 3D Orbital Dual-Machine Reactor + Levitating Spatial Pills */}
        {shiftPhase > 0.02 && (
          <div
            style={{
              position: 'absolute',
              transform: `translate3d(210px, 38px, 80px) scale(${heroScale})`,
              opacity: heroOpacity,
              width: 960,
              height: 640,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            {/* Spinning Concentric SVG Energy Halo */}
            <svg
              width="600"
              height="600"
              viewBox="0 0 600 600"
              style={{position: 'absolute', overflow: 'visible'}}
            >
              <defs>
                <linearGradient id="orbGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stopColor="#10B981" />
                  <stop offset="50%" stopColor="#3B82F6" />
                  <stop offset="100%" stopColor="#8B5CF6" />
                </linearGradient>
              </defs>
              <g transform={`translate(300,300) rotate(${t * 28})`}>
                <circle
                  r="235"
                  fill="none"
                  stroke="url(#orbGrad)"
                  strokeWidth="3"
                  strokeDasharray="48 24 12 24"
                  opacity="0.65"
                />
                <circle cx="235" cy="0" r="9" fill="#10B981" />
                <circle cx="-235" cy="0" r="9" fill="#3B82F6" />
              </g>
              <g transform={`translate(300,300) rotate(${-t * 42})`}>
                <circle
                  r="178"
                  fill="none"
                  stroke="#10B981"
                  strokeWidth="2.5"
                  strokeDasharray="90 40"
                  opacity="0.5"
                />
              </g>
              <circle cx="300" cy="300" r={126 * pulseGlow} fill="rgba(16, 185, 129, 0.14)" />
            </svg>

            {/* Center 3D Reactor Core */}
            <div
              style={{
                width: 276,
                height: 276,
                borderRadius: '50%',
                background: 'linear-gradient(145deg, #FFFFFF 0%, #ECFDF5 55%, #DBEAFE 100%)',
                border: '4px solid #10B981',
                boxShadow:
                  '0 28px 70px rgba(5, 150, 105, 0.28), 0 0 0 14px rgba(255, 255, 255, 0.65), inset 0 4px 20px #FFFFFF',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                textAlign: 'center',
                zIndex: 5,
              }}
            >
              <VectorIcon name="zap" size={44} color="#059669" strokeWidth={2.6} />
              <div style={{fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: '#0F172A', marginTop: 6}}>
                7×24H
              </div>
              <div style={{fontSize: 21, fontWeight: 900, color: '#059669', marginTop: 2}}>双机联动员工</div>
              <div
                style={{
                  marginTop: 8,
                  padding: '3px 12px',
                  borderRadius: 99,
                  backgroundColor: '#059669',
                  color: '#FFFFFF',
                  fontFamily: FONT_MONO,
                  fontSize: 13,
                  fontWeight: 800,
                }}
              >
                0.4s WAKEUP
              </div>
            </div>

            {/* 3 Levitating Spatial Satellite Cards (Zero Equal-Box Grid!) */}
            {[
              {
                icon: 'cloud' as IconName,
                tag: 'CLOUD BRAIN',
                title: '轻量云机全天挂命',
                sub: '¥30/月 · 手机随时派活',
                x: -315,
                y: -155,
                c: '#2563EB',
                bd: '#93C5FD',
                phase: 0,
              },
              {
                icon: 'shield' as IconName,
                tag: 'ZERO-PORT TUNNEL',
                title: 'Tailscale 零端口穿透',
                sub: 'Ed25519 密钥安全唤醒',
                x: 325,
                y: -135,
                c: '#059669',
                bd: '#6EE7B7',
                phase: 1.8,
              },
              {
                icon: 'cpu' as IconName,
                tag: 'LOCAL RTX 3060',
                title: '家里显卡 94% 满血干活',
                sub: '0 租金跑配音 / 渲染 / 浏览器',
                x: 295,
                y: 165,
                c: '#7C3AED',
                bd: '#C4B5FD',
                phase: 3.4,
              },
            ].map((sat, idx) => {
              const floatY = Math.sin(t * 2.6 + sat.phase) * 9;
              const satPop = spring({
                frame: Math.max(0, localFrame - (2.65 + idx * 0.16) * fps),
                fps,
                config: {damping: 12, stiffness: 140},
              });
              return (
                <div
                  key={idx}
                  style={{
                    position: 'absolute',
                    transform: `translate3d(${sat.x}px, ${sat.y + floatY}px, 110px) scale(${satPop})`,
                    ...GLASS_CARD,
                    padding: '16px 22px',
                    borderRadius: 22,
                    border: `2px solid ${sat.bd}`,
                    boxShadow: '0 20px 48px rgba(15, 23, 42, 0.12)',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 14,
                    zIndex: 8,
                  }}
                >
                  <div
                    style={{
                      width: 48,
                      height: 48,
                      borderRadius: 14,
                      backgroundColor: `${sat.c}16`,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    <VectorIcon name={sat.icon} size={26} color={sat.c} />
                  </div>
                  <div>
                    <div style={{fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, color: sat.c}}>{sat.tag}</div>
                    <div style={{fontSize: 27, fontWeight: 900, color: '#0F172A', marginTop: 2}}>{sat.title}</div>
                    <div style={{fontSize: 19, fontWeight: 700, color: '#475569', marginTop: 3}}>{sat.sub}</div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* ================= SHOT 2: 3D VIRTUAL CAMERA TRACKING — PHONE -> FIBER LASER -> PC GPU POP-OUT ================= */
const Shot2CameraTrackProof: React.FC<{localSec: number; t: number; fps: number}> = ({localSec, t, fps}) => {
  // 3-stage virtual camera:
  // 0..2.6s: Close-up focus on left 3D Phone sending message
  // 2.6..5.2s: Sweeping pan across glowing curved fiber-optic tunnel -> arriving at PC
  // 5.2..11.0s: Dramatic wide-right hero lock showing Phone -> Laser -> 3D PC + Pop-Out GPU Card
  const panToPc = easeInOutCubic(clamp01((localSec - 1.8) / 2.6));
  const wideSettle = easeInOutCubic(clamp01((localSec - 5.2) / 1.8));

  const camX = interpolate(panToPc, [0, 1], [370, -180]) + wideSettle * 180;
  const camScale = interpolate(panToPc, [0, 1], [1.22, 1.08]) - wideSettle * 0.08;
  const camRotY = interpolate(panToPc, [0, 1], [8, -6]) + wideSettle * 6;

  // Animated laser packet position along cubic Bezier (Phone -> PC)
  const p0: [number, number] = [455, 510];
  const p1: [number, number] = [660, 320];
  const p2: [number, number] = [780, 680];
  const p3: [number, number] = [965, 490];
  const packetU = (localSec * 0.78) % 1;
  const [px, py] = cubicBezierPt(packetU, p0, p1, p2, p3);
  const packetU2 = (localSec * 0.78 + 0.5) % 1;
  const [px2, py2] = cubicBezierPt(packetU2, p0, p1, p2, p3);

  const toastPop = spring({
    frame: Math.max(0, (localSec - 3.1) * fps),
    fps,
    config: {damping: 12, stiffness: 135},
  });

  const cudaPct = Math.round(interpolate(clamp01((localSec - 2.6) / 1.5), [0, 1], [12, 94]));

  return (
    <AbsoluteFill style={{perspective: 1700, overflow: 'hidden'}}>
      <AbsoluteFill
        style={{
          transform: `translate3d(${camX}px, -12px, 0px) scale(${camScale}) rotateY(${camRotY}deg)`,
          transformStyle: 'preserve-3d',
        }}
      >
        {/* SVG Curved Fiber-Optic Energy Conduit + Comet Packets */}
        <svg
          width="1920"
          height="1080"
          viewBox="0 0 1920 1080"
          style={{position: 'absolute', inset: 0, pointerEvents: 'none', zIndex: 4}}
        >
          <defs>
            <linearGradient id="beamGrad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#10B981" />
              <stop offset="50%" stopColor="#06B6D4" />
              <stop offset="100%" stopColor="#2563EB" />
            </linearGradient>
            <filter id="beamGlow" x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="7" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          {/* Outer soft halo path */}
          <path
            d={`M ${p0[0]} ${p0[1]} C ${p1[0]} ${p1[1]}, ${p2[0]} ${p2[1]}, ${p3[0]} ${p3[1]}`}
            fill="none"
            stroke="url(#beamGrad)"
            strokeWidth="14"
            opacity="0.18"
          />
          {/* Animated dashed core stream */}
          <path
            d={`M ${p0[0]} ${p0[1]} C ${p1[0]} ${p1[1]}, ${p2[0]} ${p2[1]}, ${p3[0]} ${p3[1]}`}
            fill="none"
            stroke="url(#beamGrad)"
            strokeWidth="5"
            strokeDasharray="22 14"
            strokeDashoffset={-t * 140}
            filter="url(#beamGlow)"
          />
          {/* Comet Orbs */}
          <circle cx={px} cy={py} r="13" fill="#10B981" opacity="0.32" />
          <circle cx={px} cy={py} r="7" fill="#FFFFFF" stroke="#10B981" strokeWidth="4" />
          <circle cx={px2} cy={py2} r="11" fill="#2563EB" opacity="0.28" />
          <circle cx={px2} cy={py2} r="6" fill="#FFFFFF" stroke="#2563EB" strokeWidth="3.5" />
        </svg>

        {/* Center Floating Tunnel Gate Badge in 3D Parallax */}
        <div
          style={{
            position: 'absolute',
            left: 618,
            top: 446 + Math.sin(t * 3) * 8,
            transform: 'translateZ(95px)',
            ...GLASS_CARD,
            padding: '12px 20px',
            borderRadius: 20,
            border: '2px solid #34D399',
            boxShadow: '0 18px 42px rgba(5, 150, 105, 0.18)',
            zIndex: 12,
            textAlign: 'center',
          }}
        >
          <div style={{display: 'flex', alignItems: 'center', gap: 7, justifyContent: 'center'}}>
            <VectorIcon name="lock" size={18} color="#059669" />
            <span style={{fontFamily: FONT_MONO, fontSize: 16, fontWeight: 900, color: '#059669'}}>
              Tailscale · Ed25519
            </span>
          </div>
          <div style={{fontSize: 21, fontWeight: 900, color: '#0F172A', marginTop: 3}}>0.4s 零端口穿透唤醒</div>
        </div>

        {/* LEFT: 3D Titanium Phone Rig */}
        <div
          style={{
            position: 'absolute',
            left: 96,
            top: 96,
            transform: `rotateY(16deg) rotateX(4deg) translateY(${Math.sin(t * 2.2) * 6}px)`,
            transformStyle: 'preserve-3d',
            zIndex: 8,
          }}
        >
          {/* Floating Callout Pill Above Phone */}
          <div
            style={{
              position: 'absolute',
              top: -26,
              left: 28,
              transform: 'translateZ(50px)',
              padding: '8px 18px',
              borderRadius: 999,
              backgroundColor: '#059669',
              color: '#FFFFFF',
              fontSize: 17,
              fontWeight: 900,
              boxShadow: '0 12px 28px rgba(5, 150, 105, 0.32)',
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              whiteSpace: 'nowrap',
            }}
          >
            <VectorIcon name="phone" size={18} color="#FFFFFF" />
            ① 人在外面 · 手机发句话
          </div>

          <div
            style={{
              width: 364,
              height: 720,
              borderRadius: 42,
              padding: 11,
              background: 'linear-gradient(145deg, #FFFFFF 0%, #E2E8F0 52%, #94A3B8 100%)',
              border: '2px solid #FFFFFF',
              boxShadow: '-24px 36px 75px rgba(15, 23, 42, 0.18), 0 0 0 1px rgba(148,163,184,0.4)',
              overflow: 'hidden',
            }}
          >
            <Img
              src={staticFile('assets/proof_mobile_chat.png')}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'contain',
                backgroundColor: '#FFFFFF',
                borderRadius: 32,
              }}
            />
          </div>
        </div>

        {/* RIGHT: 3D Floating Windows Studio Rig + Pop-Out 3D GPU Card */}
        <div
          style={{
            position: 'absolute',
            left: 875,
            top: 148,
            width: 940,
            transform: `rotateY(-13deg) rotateX(4deg) translateY(${Math.cos(t * 2.0) * 6}px)`,
            transformStyle: 'preserve-3d',
            zIndex: 7,
          }}
        >
          <div
            style={{
              position: 'absolute',
              top: -30,
              left: 24,
              transform: 'translateZ(55px)',
              padding: '8px 20px',
              borderRadius: 999,
              backgroundColor: '#2563EB',
              color: '#FFFFFF',
              fontSize: 17,
              fontWeight: 900,
              boxShadow: '0 12px 28px rgba(37, 99, 235, 0.28)',
              display: 'flex',
              alignItems: 'center',
              gap: 8,
            }}
          >
            <VectorIcon name="cpu" size={18} color="#FFFFFF" />
            ② 家里 Win11 自动跑显卡、控浏览器
          </div>

          <div
            style={{
              borderRadius: 26,
              padding: 12,
              backgroundColor: 'rgba(255,255,255,0.94)',
              border: '2px solid #93C5FD',
              boxShadow: '28px 38px 85px rgba(15, 23, 42, 0.18)',
            }}
          >
            <Img
              src={staticFile('assets/proof_pc_terminal.png')}
              style={{width: '100%', height: 'auto', display: 'block', borderRadius: 16}}
            />
          </div>

          {/* 3D POP-OUT FLOATING COMPLETION & LIVE CUDA CARD (Breaks the 2D plane!) */}
          <div
            style={{
              position: 'absolute',
              right: -24,
              bottom: -44,
              transform: `translateZ(110px) scale(${toastPop})`,
              ...GLASS_CARD,
              backgroundColor: 'rgba(15, 23, 42, 0.94)',
              border: '2px solid #34D399',
              borderRadius: 22,
              padding: '16px 24px',
              boxShadow: '0 26px 60px rgba(15, 23, 42, 0.35)',
              display: 'flex',
              alignItems: 'center',
              gap: 20,
              color: '#FFFFFF',
            }}
          >
            <div>
              <div style={{fontFamily: FONT_MONO, fontSize: 14.5, color: '#6EE7B7', fontWeight: 800}}>
                LOCAL RTX 3060 LIVE
              </div>
              <div style={{fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: '#34D399'}}>
                CUDA {cudaPct}%
              </div>
            </div>
            <div style={{width: 1.5, height: 48, backgroundColor: 'rgba(148,163,184,0.3)'}} />
            <div>
              <div style={{fontSize: 23, fontWeight: 900, color: '#FFFFFF'}}>✓ 任务跑通 · 自动发微信汇报</div>
              <div style={{fontSize: 17, fontWeight: 700, color: '#CBD5E1', marginTop: 3}}>
                零公网端口暴露 · 零云端算力费
              </div>
            </div>
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* ================= SHOT 3: 3D ISOMETRIC PRISM MONUMENT & GIANT -90% ODOMETER ================= */
const Shot3IsometricMonument: React.FC<{localSec: number; t: number; fps: number}> = ({localSec, t, fps}) => {
  const f = localSec * fps;
  const redGrow = easeOutExpo(clamp01(localSec / 0.85));
  const greenGrow = spring({frame: Math.max(0, f - 14), fps, config: {damping: 12, stiffness: 130}});
  const stampSlam = spring({frame: Math.max(0, f - 24), fps, config: {damping: 11, stiffness: 155, mass: 0.85}});

  const cloudPrice = Math.round(interpolate(redGrow, [0, 1], [100, 1680]));
  const savePct = Math.round(interpolate(clamp01((localSec - 0.7) / 0.8), [0, 1], [0, 90]));

  const redH = 350 * redGrow;
  const greenH = 58 * greenGrow;

  return (
    <AbsoluteFill style={{display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
      {/* LEFT: 3D Isometric Extruded Cost Pillars on Glowing Platform */}
      <div
        style={{
          position: 'absolute',
          left: 110,
          top: 90,
          width: 840,
          height: 760,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <svg width="820" height="720" viewBox="0 0 820 720" style={{overflow: 'visible'}}>
          <defs>
            <linearGradient id="redFront" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#FB7185" />
              <stop offset="100%" stopColor="#E11D48" />
            </linearGradient>
            <linearGradient id="redSide" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#E11D48" />
              <stop offset="100%" stopColor="#9F1239" />
            </linearGradient>
            <linearGradient id="greenFront" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#34D399" />
              <stop offset="100%" stopColor="#059669" />
            </linearGradient>
            <linearGradient id="greenSide" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#059669" />
              <stop offset="100%" stopColor="#065F46" />
            </linearGradient>
          </defs>

          {/* Isometric Studio Platform Base */}
          <polygon
            points="410,635 760,515 410,405 60,515"
            fill="rgba(255,255,255,0.88)"
            stroke="#CBD5E1"
            strokeWidth="3"
          />
          <polygon points="410,652 760,532 760,515 410,635" fill="#DCE4F0" />
          <polygon points="410,652 60,532 60,515 410,635" fill="#E2E8F0" />

          {/* RED 3D PILLAR: Expensive Cloud GPU (cx=265, baseY=515) */}
          {redH > 2 && (
            <g>
              {/* Left Face */}
              <polygon
                points={`175,${505 - redH} 265,${542 - redH} 265,542 175,505`}
                fill="url(#redFront)"
              />
              {/* Right Face */}
              <polygon
                points={`265,${542 - redH} 355,${505 - redH} 355,505 265,542`}
                fill="url(#redSide)"
              />
              {/* Top Diamond Face */}
              <polygon
                points={`265,${468 - redH} 355,${505 - redH} 265,${542 - redH} 175,${505 - redH}`}
                fill="#FDA4AF"
              />
            </g>
          )}

          {/* GREEN + BLUE DUAL MODULE: ¥30 Cloud Brain + ¥0 Home RTX 3060 (cx=535, baseY=535) */}
          {greenH > 2 && (
            <g>
              {/* Left Face */}
              <polygon
                points={`435,${522 - greenH} 535,${562 - greenH} 535,562 435,522`}
                fill="url(#greenFront)"
              />
              {/* Right Face */}
              <polygon
                points={`535,${562 - greenH} 635,${522 - greenH} 635,522 535,562`}
                fill="url(#greenSide)"
              />
              {/* Top Diamond Face */}
              <polygon
                points={`535,${482 - greenH} 635,${522 - greenH} 535,${562 - greenH} 435,${522 - greenH}`}
                fill="#6EE7B7"
              />
            </g>
          )}

          {/* Animated Laser Cut Line Comparing Heights */}
          {stampSlam > 0.1 && (
            <line
              x1="265"
              y1={505 - redH}
              x2="535"
              y2={515 - greenH}
              stroke="#10B981"
              strokeWidth="3.5"
              strokeDasharray="10 8"
              opacity={stampSlam}
            />
          )}
        </svg>

        {/* Floating Price Callout above Red Pillar */}
        <div
          style={{
            position: 'absolute',
            left: 112,
            top: Math.max(48, 435 - redH),
            ...GLASS_CARD,
            border: '2px solid #FDA4AF',
            borderRadius: 20,
            padding: '12px 20px',
            boxShadow: '0 16px 38px rgba(225, 29, 72, 0.16)',
          }}
        >
          <div style={{fontSize: 18, fontWeight: 900, color: '#BE123C'}}>包月云端 GPU（空转扣费）</div>
          <div style={{fontFamily: FONT_MONO, fontSize: 40, fontWeight: 900, color: '#E11D48'}}>
            ¥{cloudPrice.toLocaleString()}/月
          </div>
        </div>

        {/* Floating Price Callout above Green Pillar */}
        <div
          style={{
            position: 'absolute',
            left: 410,
            top: 332 + Math.sin(t * 3) * 5,
            transform: `scale(${greenGrow})`,
            ...GLASS_CARD,
            border: '2.5px solid #10B981',
            borderRadius: 22,
            padding: '15px 24px',
            boxShadow: '0 20px 46px rgba(5, 150, 105, 0.20)',
          }}
        >
          <div style={{fontSize: 18.5, fontWeight: 900, color: '#047857'}}>轻量云脑 + 家里现成 3060</div>
          <div style={{fontFamily: FONT_MONO, fontSize: 42, fontWeight: 900, color: '#059669'}}>
            ¥30<span style={{fontSize: 24, color: '#2563EB'}}> + 本地 ¥0</span>
          </div>
        </div>
      </div>

      {/* RIGHT: Giant Kinetic Odometer & Bold Split Manifesto (Zero Box Clutter!) */}
      <div
        style={{
          position: 'absolute',
          right: 96,
          top: 135,
          width: 780,
          transform: `translateX(${(1 - stampSlam) * 70}px) scale(${0.9 + 0.1 * stampSlam})`,
          opacity: clamp01(stampSlam * 1.4),
        }}
      >
        <div
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 8,
            padding: '7px 18px',
            borderRadius: 999,
            backgroundColor: '#DCFCE7',
            border: '1.5px solid #6EE7B7',
            color: '#047857',
            fontFamily: FONT_MONO,
            fontSize: 15,
            fontWeight: 900,
          }}
        >
          <VectorIcon name="sparkles" size={16} color="#059669" />
          SMART SPLIT ARCHITECTURE
        </div>

        {/* Giant Gradient -90% Hero Figure */}
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 176,
            fontWeight: 900,
            lineHeight: 0.98,
            marginTop: 12,
            background: 'linear-gradient(120deg, #059669 0%, #10B981 45%, #2563EB 100%)',
            WebkitBackgroundClip: 'text',
            WebkitTextFillColor: 'transparent',
            filter: 'drop-shadow(0 18px 32px rgba(5, 150, 105, 0.22))',
          }}
        >
          -{savePct}%
        </div>

        <div style={{fontSize: 52, fontWeight: 900, color: '#0F172A', lineHeight: 1.2, marginTop: 14}}>
          把<span style={{color: '#2563EB'}}>「大脑」</span>和<span style={{color: '#059669'}}>「肌肉」</span>拆开
        </div>

        <div style={{display: 'flex', gap: 16, marginTop: 28}}>
          {[
            {role: '云端大脑 · ¥30/月', desc: '24h 挂网页接单调度', c: '#2563EB', bd: '#93C5FD'},
            {role: '家里肌肉 · ¥0 租金', desc: 'RTX 3060 满血跑重活', c: '#059669', bd: '#6EE7B7'},
          ].map((pill, i) => (
            <div
              key={i}
              style={{
                flex: 1,
                ...GLASS_CARD,
                padding: '18px 22px',
                borderRadius: 22,
                border: `2px solid ${pill.bd}`,
                boxShadow: '0 16px 36px rgba(15,23,42,0.07)',
              }}
            >
              <div style={{fontSize: 21, fontWeight: 900, color: pill.c}}>{pill.role}</div>
              <div style={{fontSize: 27, fontWeight: 900, color: '#0F172A', marginTop: 6}}>{pill.desc}</div>
            </div>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ================= SHOT 4: 3D S-CURVE HOLOGRAPHIC ISLANDS & CAMERA FLYOVER ================= */
const Shot4SpatialFlyover: React.FC<{localSec: number; t: number; fps: number}> = ({localSec, t, fps}) => {
  // Camera glides from Node 1 -> Node 2 -> Node 3 -> Wide Panoramic View!
  const p12 = easeInOutCubic(clamp01((localSec - 1.6) / 2.2));
  const p23 = easeInOutCubic(clamp01((localSec - 4.8) / 2.2));
  const pWide = easeInOutCubic(clamp01((localSec - 8.2) / 2.2));

  const focusX = interpolate(p12, [0, 1], [340, 0]) + interpolate(p23, [0, 1], [0, -340]);
  const focusY = interpolate(p12, [0, 1], [-80, 20]) + interpolate(p23, [0, 1], [0, 70]);
  const camX = focusX * (1 - pWide);
  const camY = focusY * (1 - pWide);
  const camScale = (1.22 - 0.04 * p12) * (1 - pWide) + 1.0 * pWide;

  // S-Curve Bezier 1 -> 2 and 2 -> 3
  const c10: [number, number] = [545, 595];
  const c11: [number, number] = [690, 595];
  const c12: [number, number] = [690, 415];
  const c13: [number, number] = [805, 415];

  const c20: [number, number] = [1125, 415];
  const c21: [number, number] = [1250, 415];
  const c22: [number, number] = [1250, 255];
  const c23: [number, number] = [1375, 255];

  const uA = (t * 0.85) % 1;
  const uB = (t * 0.85 + 0.5) % 1;
  const [ax1, ay1] = cubicBezierPt(uA, c10, c11, c12, c13);
  const [bx1, by1] = cubicBezierPt(uB, c10, c11, c12, c13);
  const [ax2, ay2] = cubicBezierPt(uA, c20, c21, c22, c23);
  const [bx2, by2] = cubicBezierPt(uB, c20, c21, c22, c23);

  const islands = [
    {
      step: '01 // CLOUD BRAIN',
      title: '轻量云机全天大脑',
      badge: '≈ ¥30 / 月',
      icon: 'cloud' as IconName,
      color: '#2563EB',
      border: '#60A5FA',
      glow: 'rgba(37, 99, 235, 0.18)',
      x: 105,
      y: 445,
      chips: ['手机网页总控台', '每 2h 定时唤醒调度'],
      delay: 0,
    },
    {
      step: '02 // ZERO-PORT TUNNEL',
      title: 'Tailscale 隐形专线',
      badge: '0 公网端口暴露',
      icon: 'shield' as IconName,
      color: '#059669',
      border: '#34D399',
      glow: 'rgba(5, 150, 105, 0.20)',
      x: 740,
      y: 265,
      chips: ['WireGuard 内核穿透', 'Ed25519 单向密钥锁死'],
      delay: 0.2,
    },
    {
      step: '03 // LOCAL GPU MUSCLE',
      title: '家里 RTX 3060 肌肉',
      badge: '算力费 ¥0',
      icon: 'cpu' as IconName,
      color: '#7C3AED',
      border: '#A78BFA',
      glow: 'rgba(124, 58, 237, 0.18)',
      x: 1355,
      y: 115,
      chips: ['满血配音配乐合成', '家宽拟人防风控浏览器'],
      delay: 0.4,
    },
  ];

  return (
    <AbsoluteFill style={{perspective: 1600, overflow: 'hidden'}}>
      {/* Floating Kinetic Section Title Top-Left */}
      <div style={{position: 'absolute', left: 84, top: 54, zIndex: 25}}>
        <div style={{fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, color: '#059669', letterSpacing: 1}}>
          3-STEP ARCHITECTURE // 零公网端口双机拓扑
        </div>
        <div style={{fontSize: 48, fontWeight: 900, color: '#0F172A', marginTop: 4}}>
          三步打通「<span style={{color: '#2563EB'}}>云脑</span> ━ <span style={{color: '#059669'}}>专线</span> ━{' '}
          <span style={{color: '#7C3AED'}}>本地显卡</span>」
        </div>
      </div>

      {/* Camera-Tracked 3D Isometric World */}
      <AbsoluteFill
        style={{
          transform: `translate3d(${camX}px, ${camY}px, 0px) scale(${camScale}) rotateX(8deg) rotateY(-4deg)`,
          transformStyle: 'preserve-3d',
        }}
      >
        {/* S-Curve Glowing Energy Conduits */}
        <svg
          width="1920"
          height="1080"
          viewBox="0 0 1920 1080"
          style={{position: 'absolute', inset: 0, pointerEvents: 'none'}}
        >
          <path
            d={`M ${c10[0]} ${c10[1]} C ${c11[0]} ${c11[1]}, ${c12[0]} ${c12[1]}, ${c13[0]} ${c13[1]}`}
            fill="none"
            stroke="#60A5FA"
            strokeWidth="12"
            opacity="0.22"
          />
          <path
            d={`M ${c10[0]} ${c10[1]} C ${c11[0]} ${c11[1]}, ${c12[0]} ${c12[1]}, ${c13[0]} ${c13[1]}`}
            fill="none"
            stroke="#2563EB"
            strokeWidth="4.5"
            strokeDasharray="18 12"
            strokeDashoffset={-t * 110}
          />
          <circle cx={ax1} cy={ay1} r="8" fill="#FFFFFF" stroke="#2563EB" strokeWidth="4" />
          <circle cx={bx1} cy={by1} r="7" fill="#FFFFFF" stroke="#10B981" strokeWidth="4" />

          <path
            d={`M ${c20[0]} ${c20[1]} C ${c21[0]} ${c21[1]}, ${c22[0]} ${c22[1]}, ${c23[0]} ${c23[1]}`}
            fill="none"
            stroke="#34D399"
            strokeWidth="12"
            opacity="0.22"
          />
          <path
            d={`M ${c20[0]} ${c20[1]} C ${c21[0]} ${c21[1]}, ${c22[0]} ${c22[1]}, ${c23[0]} ${c23[1]}`}
            fill="none"
            stroke="#059669"
            strokeWidth="4.5"
            strokeDasharray="18 12"
            strokeDashoffset={-t * 110}
          />
          <circle cx={ax2} cy={ay2} r="8" fill="#FFFFFF" stroke="#059669" strokeWidth="4" />
          <circle cx={bx2} cy={by2} r="7" fill="#FFFFFF" stroke="#7C3AED" strokeWidth="4" />
        </svg>

        {/* 3 Staggered Floating 3D Holographic Islands */}
        {islands.map((isl, idx) => {
          const pop = spring({
            frame: Math.max(0, (localSec - isl.delay) * fps),
            fps,
            config: {damping: 13, stiffness: 130},
          });
          const hoverY = Math.sin(t * 2.4 + idx * 1.7) * 8;
          return (
            <div
              key={idx}
              style={{
                position: 'absolute',
                left: isl.x,
                top: isl.y + hoverY,
                width: 455,
                transform: `translateZ(${idx * 35}px) scale(${pop})`,
                transformStyle: 'preserve-3d',
              }}
            >
              {/* 3D Extruded Bottom Slab Shadow */}
              <div
                style={{
                  position: 'absolute',
                  inset: 0,
                  transform: 'translateY(14px) translateZ(-20px)',
                  borderRadius: 30,
                  backgroundColor: `${isl.color}22`,
                  border: `2px solid ${isl.border}`,
                }}
              />

              {/* Main Frosted Glass Island */}
              <div
                style={{
                  ...GLASS_CARD,
                  backgroundColor: 'rgba(255, 255, 255, 0.94)',
                  borderRadius: 30,
                  padding: '26px 28px',
                  border: `2.5px solid ${isl.border}`,
                  boxShadow: `0 28px 65px ${isl.glow}, 0 8px 20px rgba(15,23,42,0.06)`,
                }}
              >
                <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
                  <span style={{fontFamily: FONT_MONO, fontSize: 16, fontWeight: 900, color: isl.color}}>
                    {isl.step}
                  </span>
                  <span
                    style={{
                      padding: '5px 14px',
                      borderRadius: 99,
                      backgroundColor: `${isl.color}16`,
                      color: isl.color,
                      fontFamily: FONT_MONO,
                      fontSize: 16,
                      fontWeight: 900,
                    }}
                  >
                    {isl.badge}
                  </span>
                </div>

                {/* Elevated Glowing Core Icon + Title */}
                <div style={{display: 'flex', alignItems: 'center', gap: 16, marginTop: 18, marginBottom: 20}}>
                  <div
                    style={{
                      width: 68,
                      height: 68,
                      borderRadius: 20,
                      background: `linear-gradient(135deg, ${isl.color}, ${isl.border})`,
                      boxShadow: `0 12px 26px ${isl.glow}`,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    <VectorIcon name={isl.icon} size={34} color="#FFFFFF" strokeWidth={2.4} />
                  </div>
                  <div>
                    <div style={{fontSize: 33, fontWeight: 900, color: '#0F172A'}}>{isl.title}</div>
                    {/* Animated Live Signal Equalizer */}
                    <div style={{display: 'flex', gap: 5, marginTop: 8, alignItems: 'center'}}>
                      {[0, 1, 2, 3, 4, 5].map((b) => {
                        const w = 14 + Math.abs(Math.sin(t * 4.5 + b + idx)) * 22;
                        return (
                          <div
                            key={b}
                            style={{
                              width: w,
                              height: 6,
                              borderRadius: 99,
                              backgroundColor: isl.color,
                              opacity: 0.75,
                            }}
                          />
                        );
                      })}
                    </div>
                  </div>
                </div>

                {/* Two Clean Punchy Capability Pills */}
                <div style={{display: 'flex', flexDirection: 'column', gap: 10}}>
                  {isl.chips.map((ch, ci) => (
                    <div
                      key={ci}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 10,
                        padding: '13px 16px',
                        borderRadius: 14,
                        backgroundColor: '#F8FAFC',
                        border: `1.5px solid ${isl.border}66`,
                        fontSize: 23,
                        fontWeight: 800,
                        color: '#0F172A',
                      }}
                    >
                      <VectorIcon name="check" size={22} color={isl.color} strokeWidth={3} />
                      <span>{ch}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          );
        })}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* ================= SHOT 5: 3D DEPTH-OF-FIELD COVERFLOW CAROUSEL & SELF-RENDER ================= */
const Shot5CoverFlowCarousel: React.FC<{localSec: number; t: number}> = ({localSec, t}) => {
  // Smooth continuous CoverFlow index:
  // 0..3.0s -> Card 0 (Cron Patrol)
  // 3.0..6.2s -> Card 1 (Local RTX 3060 TTS)
  // 6.2..12.5s -> Card 2 (Self-Bootstrapped Remotion Video!)
  const step1 = easeInOutCubic(clamp01((localSec - 2.3) / 1.1));
  const step2 = easeInOutCubic(clamp01((localSec - 5.4) / 1.2));
  const activePos = step1 + step2; // 0 -> 1 -> 2

  const cards = [
    {
      badge: '战绩 01 // AUTO PATROL',
      title: '每 2 小时自动巡逻筛机会 · 盯回信',
      img: 'assets/proof_tasks_panel.png',
      accent: '#059669',
      border: '#34D399',
      w: 600,
    },
    {
      badge: '战绩 02 // ZERO-COST GPU',
      title: '零成本压榨本地 3060 跑满血配音配乐',
      img: 'assets/proof_pc_terminal.png',
      accent: '#2563EB',
      border: '#60A5FA',
      w: 880,
    },
    {
      badge: '战绩 03 // SELF-BOOTSTRAPPED 王炸',
      title: '你现在看的这条视频，就是它自己渲染的！',
      img: 'assets/proof_remotion_self.png',
      accent: '#D97706',
      border: '#10B981',
      w: 920,
    },
  ];

  return (
    <AbsoluteFill style={{perspective: 1800, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
      {/* Top Floating Carousel Indicator */}
      <div
        style={{
          position: 'absolute',
          top: 44,
          display: 'flex',
          gap: 14,
          zIndex: 30,
        }}
      >
        {['① 2h 自动巡逻', '② 本地 3060 满血推理', '③ 视频代码自举渲染'].map((lbl, i) => {
          const dist = Math.abs(activePos - i);
          const isFocus = dist < 0.5;
          return (
            <div
              key={i}
              style={{
                padding: '9px 22px',
                borderRadius: 999,
                backgroundColor: isFocus ? '#0F172A' : 'rgba(255,255,255,0.82)',
                color: isFocus ? '#34D399' : '#64748B',
                border: isFocus ? '2px solid #10B981' : '1px solid #CBD5E1',
                fontSize: 17,
                fontWeight: 900,
                boxShadow: isFocus ? '0 10px 26px rgba(15,23,42,0.18)' : 'none',
              }}
            >
              {lbl}
            </div>
          );
        })}
      </div>

      {/* 3D CoverFlow Cards in Z-Space */}
      {cards.map((c, idx) => {
        const offset = idx - activePos; // 0 = center front, -1 = left back, +1 = right back
        const absOff = Math.abs(offset);
        const x = offset * 520;
        const z = -absOff * 340;
        const rotY = clamp01(absOff) * (offset < 0 ? 28 : -28);
        const scale = interpolate(clamp01(absOff / 2), [0, 1], [1.02, 0.68]);
        const blurPx = absOff > 0.2 ? Math.min(2.0, absOff * 1.4) : 0;
        const opacity = interpolate(clamp01(absOff / 2.2), [0, 1], [1, 0.38]);
        const zIndex = Math.round(20 - absOff * 8);
        const floatY = Math.sin(t * 2.4 + idx) * 6;

        return (
          <div
            key={idx}
            style={{
              position: 'absolute',
              top: 118 + floatY,
              width: c.w,
              transform: `translate3d(${x}px, 0px, ${z}px) rotateY(${rotY}deg) scale(${scale})`,
              opacity,
              filter: blurPx > 0.1 ? `blur(${blurPx.toFixed(1)}px)` : 'none',
              zIndex,
              ...GLASS_CARD,
              backgroundColor: '#FFFFFF',
              borderRadius: 28,
              padding: 16,
              border: `3px solid ${c.border}`,
              boxShadow:
                absOff < 0.4
                  ? '0 34px 90px rgba(15, 23, 42, 0.22), 0 0 0 8px rgba(16, 185, 129, 0.10)'
                  : '0 20px 50px rgba(15, 23, 42, 0.10)',
            }}
          >
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                padding: '8px 14px 12px',
              }}
            >
              <span style={{fontSize: 27, fontWeight: 900, color: '#0F172A'}}>{c.title}</span>
              <span
                style={{
                  padding: '6px 15px',
                  borderRadius: 99,
                  backgroundColor: `${c.accent}18`,
                  color: c.accent,
                  fontFamily: FONT_MONO,
                  fontSize: 15.5,
                  fontWeight: 900,
                  whiteSpace: 'nowrap',
                }}
              >
                {c.badge}
              </span>
            </div>

            <div
              style={{
                position: 'relative',
                borderRadius: 18,
                overflow: 'hidden',
                border: '1px solid #E2E8F0',
                backgroundColor: '#F8FAFC',
                maxHeight: 600,
              }}
            >
              <Img
                src={staticFile(c.img)}
                style={{width: '100%', height: 'auto', maxHeight: 590, objectFit: 'contain', display: 'block'}}
              />

              {/* Live Moving Playhead Overlay on Card 3 (Remotion Self-Bootstrap!) */}
              {idx === 2 && absOff < 0.6 && (
                <div
                  style={{
                    position: 'absolute',
                    left: `${28 + ((t * 14) % 62)}%`,
                    top: '72%',
                    bottom: 0,
                    width: 3,
                    backgroundColor: '#10B981',
                    boxShadow: '0 0 14px #10B981',
                  }}
                />
              )}
            </div>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

/* ================= SHOT 6: OPEN KEYNOTE HERO FINALE (ZERO OUTER BOX!) ================= */
const Shot6KeynoteFinale: React.FC<{localSec: number; t: number; fps: number}> = ({localSec, t, fps}) => {
  const f = localSec * fps;
  const heroIn = spring({frame: f, fps, config: {damping: 13, stiffness: 130}});

  return (
    <AbsoluteFill style={{display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center'}}>
      {/* Subtle Giant Rotating Geometric Halo in Open Space */}
      <svg
        width="880"
        height="880"
        viewBox="0 0 880 880"
        style={{position: 'absolute', opacity: 0.35, pointerEvents: 'none'}}
      >
        <g transform={`translate(440,420) rotate(${t * 12})`}>
          <circle r="360" fill="none" stroke="#60A5FA" strokeWidth="2" strokeDasharray="24 18" />
          <circle r="275" fill="none" stroke="#34D399" strokeWidth="2.5" strokeDasharray="60 28" />
        </g>
      </svg>

      {/* Center Keynote Typography */}
      <div
        style={{
          transform: `translateY(${(1 - heroIn) * 35}px) scale(${0.92 + 0.08 * heroIn})`,
          opacity: heroIn,
          textAlign: 'center',
          zIndex: 10,
          marginTop: -55,
        }}
      >
        <div
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 8,
            padding: '8px 22px',
            borderRadius: 999,
            backgroundColor: '#DCFCE7',
            border: '1.5px solid #6EE7B7',
            color: '#047857',
            fontFamily: FONT_MONO,
            fontSize: 16,
            fontWeight: 900,
          }}
        >
          <VectorIcon name="sparkles" size={18} color="#059669" />
          BLUEPRINT READY · 立省 90% 算力费
        </div>

        <div style={{fontSize: 68, fontWeight: 900, color: '#0F172A', lineHeight: 1.18, marginTop: 18}}>
          几十块云机 × 家里闲置电脑
          <br />
          <span
            style={{
              background: 'linear-gradient(90deg, #059669, #2563EB, #7C3AED)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
            }}
          >
            打造你的 24 小时 AI 数字员工
          </span>
        </div>
      </div>

      {/* 3 Staggered Floating Glass Capsules */}
      <div style={{display: 'flex', gap: 24, marginTop: 42, zIndex: 10}}>
        {[
          {num: '01', title: '云端全天大脑', sub: '随时接单 + 2h 巡检', c: '#2563EB', bd: '#93C5FD'},
          {num: '02', title: '零端口隐形专线', sub: 'Tailscale 密钥直连', c: '#059669', bd: '#6EE7B7'},
          {num: '03', title: '家里免费显卡肌肉', sub: '满血配音渲染与实操', c: '#7C3AED', bd: '#C4B5FD'},
        ].map((p, idx) => {
          const pop = spring({
            frame: Math.max(0, f - (8 + idx * 5)),
            fps,
            config: {damping: 12, stiffness: 140},
          });
          return (
            <div
              key={idx}
              style={{
                transform: `translateY(${(1 - pop) * 40 + Math.sin(t * 2.5 + idx) * 5}px) scale(${pop})`,
                ...GLASS_CARD,
                backgroundColor: 'rgba(255,255,255,0.94)',
                padding: '22px 32px',
                borderRadius: 26,
                border: `2.5px solid ${p.bd}`,
                boxShadow: '0 22px 50px rgba(15, 23, 42, 0.09)',
                display: 'flex',
                alignItems: 'center',
                gap: 18,
              }}
            >
              <div
                style={{
                  width: 52,
                  height: 52,
                  borderRadius: 16,
                  backgroundColor: `${p.c}16`,
                  color: p.c,
                  fontFamily: FONT_MONO,
                  fontSize: 22,
                  fontWeight: 900,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                {p.num}
              </div>
              <div>
                <div style={{fontSize: 25, fontWeight: 900, color: '#0F172A'}}>{p.title}</div>
                <div style={{fontSize: 16.5, fontWeight: 700, color: '#64748B', marginTop: 3}}>{p.sub}</div>
              </div>
            </div>
          );
        })}
      </div>

      {/* High-Magnetism Floating CTA Pill */}
      <div
        style={{
          marginTop: 42,
          transform: `scale(${spring({frame: Math.max(0, f - 22), fps, config: {damping: 12, stiffness: 130}})})`,
          padding: '18px 42px',
          borderRadius: 999,
          background: 'linear-gradient(90deg, #059669, #2563EB)',
          color: '#FFFFFF',
          fontSize: 24,
          fontWeight: 900,
          boxShadow: '0 20px 50px rgba(5, 150, 105, 0.30)',
          display: 'flex',
          alignItems: 'center',
          gap: 16,
          zIndex: 10,
        }}
      >
        <span>置顶评论已放：完整双机架构图 & 避坑清单</span>
        <span style={{opacity: 0.5}}>｜</span>
        <span style={{color: '#FEF08A'}}>同款 24h 懒人环境欢迎交流 →</span>
      </div>
    </AbsoluteFill>
  );
};

/* ================= SHARED STAGE RENDERER FOR FULL FILM & 18S VFX REEL ================= */
export const DualMachineStageAtTime: React.FC<{t: number; fps: number; audioSrc?: string}> = ({
  t,
  fps,
  audioSrc,
}) => {
  const rf = resolveStageFrame(timeline, t, 0.38);

  return (
    <AbsoluteFill style={{fontFamily: FONT_SANS}}>
      <SpatialStudioBackdrop t={t} segIdx={rf.segIdx} />

      {audioSrc ? <Audio src={staticFile(audioSrc)} /> : null}

      <WhipCameraStage enterEase={rf.enterEase} exitEase={rf.exitEase} segIdx={rf.segIdx}>
        {rf.seg.scene === 'shot1_pain_contrast' && (
          <Shot1KineticCollision localSec={rf.localSec} t={t} fps={fps} />
        )}
        {rf.seg.scene === 'shot2_live_wakeup' && (
          <Shot2CameraTrackProof localSec={rf.localSec} t={t} fps={fps} />
        )}
        {rf.seg.scene === 'shot3_cost_balance' && (
          <Shot3IsometricMonument localSec={rf.localSec} t={t} fps={fps} />
        )}
        {rf.seg.scene === 'shot4_topology_flow' && (
          <Shot4SpatialFlyover localSec={rf.localSec} t={t} fps={fps} />
        )}
        {rf.seg.scene === 'shot5_triple_showcase' && (
          <Shot5CoverFlowCarousel localSec={rf.localSec} t={t} />
        )}
        {rf.seg.scene === 'shot6_summary_cta' && (
          <Shot6KeynoteFinale localSec={rf.localSec} t={t} fps={fps} />
        )}
      </WhipCameraStage>

      {/* Floating High-Contrast Ink Subtitle Capsule */}
      {rf.cue && (
        <AbsoluteFill style={{pointerEvents: 'none'}}>
          <div
            style={{
              position: 'absolute',
              left: 110,
              right: 110,
              bottom: 28,
              display: 'flex',
              justifyContent: 'center',
              opacity: clamp01(rf.timeInCue / 0.14),
              transform: `translateY(${(1 - clamp01(rf.timeInCue / 0.16)) * 12}px)`,
            }}
          >
            <div
              style={{
                backgroundColor: 'rgba(15, 23, 42, 0.94)',
                border: '2px solid rgba(255, 255, 255, 0.92)',
                boxShadow: '0 14px 36px rgba(15, 23, 42, 0.24)',
                borderRadius: 999,
                padding: '13px 38px',
                fontSize: 38,
                fontWeight: 900,
                letterSpacing: 0.5,
                color: '#FFFFFF',
                textAlign: 'center',
              }}
            >
              {renderSubtitleText(rf.cue.text, rf.cue.keywords)}
            </div>
          </div>
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};

/* Full 70s Master Composition */
export const DualMachineAgent013: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const audioSrc = timeline.hasAudio && timeline.audioFile ? timeline.audioFile : undefined;
  return <DualMachineStageAtTime t={t} fps={fps} audioSrc={audioSrc} />;
};

/* 18s High-Energy Dynamic VFX Reel (Samples all 5 kinetic transitions & camera sweeps!) */
const REEL_SEGMENTS: Array<[number, number]> = [
  [1.4, 6.2],   // 0.0 - 3.6s: Shot 1 Dead Window -> 3D Dual-Core Reactor Eruption
  [9.2, 16.4],  // 3.6 - 7.2s: Shot 2 3D Phone Close-up -> Fiber Laser Pan -> PC CUDA Pop-out
  [19.5, 25.0], // 7.2 - 10.8s: Shot 3Whip-Cut -> 3D Isometric Pillars + -90% Odometer Slam
  [30.5, 41.5], // 10.8 - 14.4s: Shot 4 3D S-Curve Holographic Islands Flyover
  [50.2, 58.2], // 14.4 - 18.0s: Shot 5 3D CoverFlow Carousel Rotation -> Self-Rendered Video!
];

export const DualMachineVfxReel: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const reelSec = frame / fps;
  const slotDur = 3.6;
  const idx = Math.min(REEL_SEGMENTS.length - 1, Math.floor(reelSec / slotDur));
  const localProgress = clamp01((reelSec - idx * slotDur) / slotDur);
  const [tStart, tEnd] = REEL_SEGMENTS[idx];
  const mappedT = tStart + localProgress * (tEnd - tStart);

  // Add extra crisp cut flash between the 5 highlight slots
  const slotEdge = Math.min(localProgress, 1 - localProgress);
  const cutZoom = slotEdge < 0.08 ? 1 + (0.08 - slotEdge) * 0.9 : 1;

  return (
    <AbsoluteFill style={{transform: `scale(${cutZoom})`}}>
      <Audio src={staticFile('assets/vfx_reel_audio.wav')} />
      <DualMachineStageAtTime t={mappedT} fps={fps} />
    </AbsoluteFill>
  );
};
