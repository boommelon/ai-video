import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
  Loop,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {ThermalReceiptProp} from '../../_lib/src';
import timelineData from './timeline.json';

type ShotSpec = {
  id: string;
  surface: 'dark' | 'paper';
  t0: number;
  t1: number;
  stampT?: number;
  mailT?: number;
  crankT?: number;
  slamT?: number;
  highlightT?: number;
  tipT?: number;
  splitT?: number;
  zeroStampT?: number;
  unlockT?: number;
  switchT?: number;
};

type TimelineV42 = {
  id: string;
  audioFile: string;
  fps: number;
  durationSec: number;
  durationFrames: number;
  shots: ShotSpec[];
  subtitles: Array<{cueId: string; t0: number; t1: number; text: string}>;
};

const TL = timelineData as unknown as TimelineV42;

const FONT_ZH = '"Noto Sans SC", "Noto Sans CJK SC", "PingFang SC", sans-serif';
const FONT_SERIF = '"Noto Serif SC", "Songti SC", Georgia, serif';
const FONT_MONO = '"JetBrains Mono", "Liberation Mono", monospace';

// 90/8/2 restrained documentary palette (keeps HSV saturation comfortably in [0.14, 0.25])
const PAL = {
  darkBg: '#12151A',
  darkPanel: '#191D24',
  darkBorder: 'rgba(235, 232, 224, 0.14)',
  paperBg: '#F2EEE5',
  paperAlt: '#E6E0D3',
  paperInk: '#1A1C20',
  paperMuted: '#636871',
  textLight: '#EFECE5',
  textMuted: '#9AA1AC',
  crimson: '#C23B34',
  amber: '#CFA03B',
  teal: '#3B8A80',
};

/** Soft cinema bottom scrim + crisp frameless documentary micro-subtitles (v_sub_contrast >= 0.30) */
const CinemaMicroSubtitle: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;

  const active = TL.subtitles.find((s) => t >= s.t0 - 0.03 && t <= s.t1 + 0.09);
  if (!active) return null;

  const localF = Math.max(0, (t - active.t0) * fps);
  const op = interpolate(localF, [0, 3], [0, 1], {extrapolateRight: 'clamp'});
  const dy = interpolate(localF, [0, 4], [5, 0], {extrapolateRight: 'clamp'});

  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        right: 0,
        bottom: 0,
        height: 158,
        display: 'flex',
        alignItems: 'flex-end',
        justifyContent: 'center',
        paddingBottom: 40,
        pointerEvents: 'none',
        zIndex: 90,
        background:
          'linear-gradient(to top, rgba(10, 12, 16, 0.78) 0%, rgba(10, 12, 16, 0.36) 58%, rgba(10, 12, 16, 0) 100%)',
      }}
    >
      <div
        style={{
          color: '#FFFFFF',
          fontFamily: FONT_ZH,
          fontSize: 50,
          fontWeight: 900,
          letterSpacing: '0.04em',
          lineHeight: 1.2,
          textAlign: 'center',
          maxWidth: 1620,
          opacity: op,
          transform: `translateY(${dy}px)`,
          textShadow: [
            '-2px -2px 0 #090B0E',
            '2px -2px 0 #090B0E',
            '-2px 2px 0 #090B0E',
            '2px 2px 0 #090B0E',
            '0 4px 18px rgba(0, 0, 0, 0.96)',
          ].join(', '),
        }}
      >
        {active.text}
      </div>
    </div>
  );
};

/** Subtle documentary camera chrome (adapts ink to dark/paper surface, zero PPT navbar) */
const DocumentaryChrome: React.FC<{surface: 'dark' | 'paper'}> = ({surface}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const mm = String(Math.floor(t / 60)).padStart(2, '0');
  const ss = String(Math.floor(t % 60)).padStart(2, '0');
  const ff = String(frame % fps).padStart(2, '0');
  const isPaper = surface === 'paper';
  const ink = isPaper ? 'rgba(26, 28, 32, 0.48)' : 'rgba(239, 236, 229, 0.44)';

  return (
    <AbsoluteFill style={{pointerEvents: 'none', zIndex: 80}}>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background: isPaper
            ? 'radial-gradient(ellipse at 50% 50%, rgba(0,0,0,0) 64%, rgba(28,24,18,0.16) 100%)'
            : 'radial-gradient(ellipse at 50% 48%, rgba(0,0,0,0) 56%, rgba(6,8,11,0.58) 100%)',
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: 44,
          top: 28,
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          fontFamily: FONT_MONO,
          fontSize: 15,
          letterSpacing: '0.12em',
          color: ink,
        }}
      >
        <span
          style={{
            width: 8,
            height: 8,
            borderRadius: '50%',
            backgroundColor: frame % 30 < 18 ? PAL.crimson : 'rgba(194,59,52,0.22)',
          }}
        />
        <span>REC // 00:{mm}:{ss}:{ff}</span>
      </div>
      <div
        style={{
          position: 'absolute',
          right: 44,
          top: 28,
          fontFamily: FONT_MONO,
          fontSize: 14,
          letterSpacing: '0.1em',
          color: ink,
        }}
      >
        FIELD LOG // 017-V4.2
      </div>
    </AbsoluteFill>
  );
};

/** Archival editorial paper surface with subtle drafting grid */
const PaperCanvas: React.FC<{children: React.ReactNode; drift?: number}> = ({children, drift = 0.032}) => {
  const frame = useCurrentFrame();
  const scale = 1 + Math.min(drift, frame * 0.00028);
  return (
    <AbsoluteFill style={{backgroundColor: PAL.paperBg, overflow: 'hidden'}}>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundImage:
            'linear-gradient(rgba(26,28,32,0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(26,28,32,0.045) 1px, transparent 1px)',
          backgroundSize: '48px 48px',
        }}
      />
      <AbsoluteFill style={{transform: `scale(${scale})`, transformOrigin: '50% 48%'}}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

/** Dark tactile documentary surface with subtle desaturated B-roll */
const DarkCanvas: React.FC<{
  children: React.ReactNode;
  videoSrc?: string;
  imageSrc?: string;
  dim?: number;
  drift?: number;
}> = ({children, videoSrc, imageSrc, dim = 0.76, drift = 0.035}) => {
  const frame = useCurrentFrame();
  const scale = 1 + Math.min(drift, frame * 0.0003);
  return (
    <AbsoluteFill style={{backgroundColor: PAL.darkBg, overflow: 'hidden'}}>
      {videoSrc && (
        <div
          style={{
            position: 'absolute',
            inset: -40,
            transform: `scale(${1.08 + Math.sin(frame * 0.015) * 0.02})`,
            filter: 'blur(5px) saturate(0.32) contrast(1.06)',
          }}
        >
          <Loop durationInFrames={120}>
            <OffthreadVideo
              src={staticFile(videoSrc)}
              muted
              style={{width: '100%', height: '100%', objectFit: 'cover'}}
            />
          </Loop>
        </div>
      )}
      {!videoSrc && imageSrc && (
        <div
          style={{
            position: 'absolute',
            inset: -30,
            transform: `scale(${1.05 + frame * 0.00035})`,
            filter: 'blur(3px) saturate(0.28) contrast(1.05)',
          }}
        >
          <Img src={staticFile(imageSrc)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
        </div>
      )}
      <AbsoluteFill style={{backgroundColor: `rgba(14, 17, 23, ${dim})`}} />
      <AbsoluteFill style={{transform: `scale(${scale})`, transformOrigin: '50% 48%'}}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

/* ==========================================================================
 * SHOT 0 (0.00 -> 6.76s, DARK): Live Quota Desk + Thermal Receipt + 16:00 Stamp
 * ========================================================================== */
const Shot0QuotaDesk: React.FC<{shot: ShotSpec}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const durF = Math.round((shot.t1 - shot.t0) * fps);

  const pct = Math.round(interpolate(t, [0.4, 4.3], [38, 100], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}));
  const isRed = pct >= 95;
  const stampT = shot.stampT ?? 5.4;
  const stampSpring = spring({
    frame: Math.max(0, Math.round((t - stampT) * fps)),
    fps,
    config: {damping: 12, stiffness: 260, mass: 0.65},
  });
  const camZoom = interpolate(frame, [0, durF], [1.0, 1.07], {extrapolateRight: 'clamp'});

  return (
    <DarkCanvas videoSrc="assets/single.mp4" dim={0.78} drift={0}>
      <AbsoluteFill style={{transform: `scale(${camZoom})`, transformOrigin: '42% 48%'}}>
        {/* Left: Live quota pressure gauge + terminal evidence */}
        <div style={{position: 'absolute', left: 108, top: 148, width: 860}}>
          <div style={{fontFamily: FONT_MONO, fontSize: 17, letterSpacing: '0.16em', color: PAL.amber}}>
            INCIDENT // 16:00 LOCAL
          </div>
          <div
            style={{
              fontFamily: FONT_ZH,
              fontSize: 66,
              fontWeight: 900,
              color: PAL.textLight,
              lineHeight: 1.15,
              marginTop: 14,
            }}
          >
            活干到一半
            <br />
            主力额度直接飙到{' '}
            <span style={{color: isRed ? PAL.crimson : PAL.amber, fontFamily: FONT_MONO}}>{pct}%</span>
          </div>

          {/* Physical bar meter */}
          <div
            style={{
              marginTop: 34,
              height: 36,
              backgroundColor: 'rgba(255,255,255,0.08)',
              border: `2px solid ${isRed ? PAL.crimson : 'rgba(255,255,255,0.2)'}`,
              position: 'relative',
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                width: `${pct}%`,
                height: '100%',
                backgroundColor: isRed ? PAL.crimson : PAL.amber,
                opacity: 0.9,
              }}
            />
            <div
              style={{
                position: 'absolute',
                right: 16,
                top: 6,
                fontFamily: FONT_MONO,
                fontSize: 18,
                fontWeight: 700,
                color: '#FFFFFF',
              }}
            >
              {isRed ? '429 RATE LIMITED' : `USAGE ${pct}%`}
            </div>
          </div>

          {/* Real terminal window snippet */}
          <div
            style={{
              marginTop: 30,
              width: 720,
              height: 230,
              border: `1px solid ${PAL.darkBorder}`,
              overflow: 'hidden',
              position: 'relative',
              backgroundColor: '#0B0E12',
            }}
          >
            <Loop durationInFrames={120}>
              <OffthreadVideo
                src={staticFile('assets/single.mp4')}
                muted
                style={{width: '100%', height: '100%', objectFit: 'cover', filter: 'saturate(0.55) contrast(1.08)'}}
              />
            </Loop>
            <div
              style={{
                position: 'absolute',
                left: 14,
                top: 10,
                padding: '3px 10px',
                backgroundColor: 'rgba(18,21,26,0.88)',
                fontFamily: FONT_MONO,
                fontSize: 13,
                color: PAL.textMuted,
              }}
            >
              LIVE SESSION LOG
            </div>
          </div>
        </div>

        {/* Right: Thermal receipt prop printing out */}
        <div style={{position: 'absolute', right: 112, top: 108, transform: 'rotate(1.2deg)'}}>
          <ThermalReceiptProp
            title="QUOTA RECEIPT"
            subtitle="MAIN ACCOUNT // 16:00"
            width={580}
            lines={[
              {label: 'WEB CRAWL', value: '38%', revealFrame: 8},
              {label: 'DOC PROOF', value: '29%', revealFrame: 32},
              {label: 'ARCH REVIEW', value: '33%', revealFrame: 58, highlight: true},
              {label: 'STATUS', value: '100% FULL', revealFrame: 86, highlight: true},
            ]}
            totalLabel="REMAINING"
            totalValue="0.0%"
            totalRevealFrame={110}
            stampText="16:00 撞红墙"
            stampFrame={Math.round((stampT - shot.t0) * fps)}
          />
        </div>
      </AbsoluteFill>
    </DarkCanvas>
  );
};

/* ==========================================================================
 * SHOT 1 (6.76 -> 11.37s, PAPER): Twist — 3 Dispatch Envelopes SENT via Backup
 * ========================================================================== */
const Shot1BackupDispatch: React.FC<{shot: ShotSpec}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const mailT = shot.mailT ?? shot.t0 + 1.1;

  const mails = [
    {id: 'MAIL #01', role: '岗位投递 · 后端架构', time: '16:02'},
    {id: 'MAIL #02', role: '岗位投递 · AI 工程化', time: '16:04'},
    {id: 'MAIL #03', role: '岗位投递 · 自动化系统', time: '16:06'},
  ];

  return (
    <PaperCanvas>
      <div style={{position: 'absolute', left: 112, top: 108, right: 112}}>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end'}}>
          <div>
            <div style={{fontFamily: FONT_MONO, fontSize: 16, letterSpacing: '0.16em', color: PAL.teal, fontWeight: 700}}>
              FAILOVER DISPATCH // BACKUP LINE B
            </div>
            <div style={{fontFamily: FONT_ZH, fontSize: 58, fontWeight: 900, color: PAL.paperInk, marginTop: 8}}>
              没停手，三封邮件照常发出
            </div>
          </div>
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 20,
              fontWeight: 700,
              color: PAL.paperBg,
              backgroundColor: PAL.teal,
              padding: '10px 22px',
              letterSpacing: '0.08em',
            }}
          >
            LINE B · ACTIVE
          </div>
        </div>

        {/* 3 crisp physical dispatch envelopes stamping in sequence */}
        <div style={{display: 'flex', gap: 36, marginTop: 58}}>
          {mails.map((m, idx) => {
            const trigF = Math.max(0, Math.round((t - (mailT + idx * 0.42)) * fps));
            const slide = spring({frame: Math.max(0, frame - idx * 8), fps, config: {damping: 18, stiffness: 160}});
            const stamped = t >= mailT + idx * 0.42;
            const stScale = spring({frame: trigF, fps, config: {damping: 13, stiffness: 260}});
            return (
              <div
                key={m.id}
                style={{
                  flex: 1,
                  backgroundColor: '#FAF7F0',
                  border: '2px solid rgba(26,28,32,0.18)',
                  padding: '34px 30px',
                  boxShadow: '0 14px 30px rgba(26,28,32,0.08)',
                  transform: `translateY(${(1 - slide) * 42}px) rotate(${idx === 1 ? -0.8 : idx === 2 ? 0.9 : 0.4}deg)`,
                  opacity: slide,
                  position: 'relative',
                }}
              >
                <div style={{fontFamily: FONT_MONO, fontSize: 16, color: PAL.paperMuted, letterSpacing: '0.12em'}}>
                  {m.id} · {m.time}
                </div>
                <div style={{fontFamily: FONT_ZH, fontSize: 30, fontWeight: 800, color: PAL.paperInk, marginTop: 18}}>
                  {m.role}
                </div>
                <div style={{height: 2, backgroundColor: 'rgba(26,28,32,0.1)', margin: '24px 0'}} />
                <div style={{fontFamily: FONT_MONO, fontSize: 16, color: PAL.paperMuted}}>
                  ROUTE: BACKUP_LINE_B
                </div>
                {stamped && (
                  <div
                    style={{
                      position: 'absolute',
                      right: 22,
                      bottom: 24,
                      border: `4px solid ${PAL.teal}`,
                      color: PAL.teal,
                      padding: '5px 14px',
                      fontFamily: FONT_MONO,
                      fontSize: 22,
                      fontWeight: 900,
                      transform: `rotate(-8deg) scale(${0.6 + stScale * 0.4})`,
                    }}
                  >
                    SENT ✓
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </PaperCanvas>
  );
};

/* ==========================================================================
 * SHOT 2 (11.37 -> 13.83s, DARK): Hardware Reasoning Dial Cranking to MAX
 * ========================================================================== */
const Shot2ReasoningDial: React.FC<{shot: ShotSpec}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const crankT = shot.crankT ?? shot.t0 + 1.2;

  const p = spring({
    frame: Math.max(0, Math.round((t - crankT) * fps)),
    fps,
    config: {damping: 14, stiffness: 210},
  });
  const angle = interpolate(p, [0, 1], [-115, 118]);
  const isMax = p > 0.72;

  return (
    <DarkCanvas imageSrc="assets/broll_desk.jpg" dim={0.82}>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 110,
        }}
      >
        {/* Rotary dial SVG */}
        <svg width={440} height={440} viewBox="0 0 440 440">
          <circle cx={220} cy={220} r={185} fill="none" stroke="rgba(239,236,229,0.14)" strokeWidth={14} />
          <path
            d="M 88 352 A 185 185 0 1 1 352 352"
            fill="none"
            stroke={isMax ? PAL.crimson : PAL.amber}
            strokeWidth={14}
            strokeDasharray="880"
            strokeDashoffset={880 * (1 - p)}
          />
          <circle cx={220} cy={220} r={136} fill="#1B1F27" stroke="rgba(239,236,229,0.24)" strokeWidth={4} />
          <g transform={`rotate(${angle} 220 220)`}>
            <line x1={220} y1={220} x2={220} y2={104} stroke={isMax ? PAL.crimson : PAL.amber} strokeWidth={10} strokeLinecap="round" />
            <circle cx={220} cy={220} r={18} fill={PAL.textLight} />
          </g>
          <text x={58} y={392} fill={PAL.textMuted} fontFamily={FONT_MONO} fontSize={20}>AUTO</text>
          <text x={324} y={392} fill={isMax ? PAL.crimson : PAL.textMuted} fontFamily={FONT_MONO} fontSize={22} fontWeight={900}>MAX</text>
        </svg>

        <div style={{width: 640}}>
          <div style={{fontFamily: FONT_MONO, fontSize: 18, color: PAL.amber, letterSpacing: '0.16em'}}>
            DEFAULT HABIT // OVERKILL
          </div>
          <div style={{fontFamily: FONT_ZH, fontSize: 66, fontWeight: 900, color: PAL.textLight, lineHeight: 1.18, marginTop: 14}}>
            一开新模型
            <br />
            就把推理<span style={{color: isMax ? PAL.crimson : PAL.amber}}>直接拉满</span>
          </div>
          <div style={{fontFamily: FONT_MONO, fontSize: 22, color: PAL.textMuted, marginTop: 22}}>
            REASONING EFFORT: {isMax ? 'HIGH (4.2× TOKEN BURN)' : 'STANDARD'}
          </div>
        </div>
      </div>
    </DarkCanvas>
  );
};

/* ==========================================================================
 * SHOTS 3-5 (13.83 -> 17.81s): Fast Earned 3-Beat Montage (1.0s / 0.84s / 2.14s)
 * ========================================================================== */
const Shot3MontageCrawl: React.FC = () => {
  const frame = useCurrentFrame();
  const scrollY = -frame * 14;
  return (
    <PaperCanvas drift={0.05}>
      <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 90}}>
        <div style={{fontFamily: FONT_ZH, fontSize: 112, fontWeight: 900, color: PAL.paperInk, letterSpacing: '-0.02em'}}>
          扫网页
        </div>
        <div
          style={{
            width: 640,
            height: 340,
            backgroundColor: '#FAF7F0',
            border: '3px solid #1A1C20',
            overflow: 'hidden',
            padding: 28,
            fontFamily: FONT_MONO,
            fontSize: 22,
            color: PAL.paperInk,
            lineHeight: 1.9,
          }}
        >
          <div style={{transform: `translateY(${scrollY}px)`}}>
            <div>GET /jobs/page=1 ... 200 OK</div>
            <div>GET /jobs/page=2 ... 200 OK</div>
            <div>GET /rss/feeds   ... 200 OK</div>
            <div>PARSE HTML DOM   ... 42 NODES</div>
            <div>GET /jobs/page=3 ... 200 OK</div>
            <div>GET /inbox/list  ... 18 ITEMS</div>
          </div>
        </div>
      </div>
    </PaperCanvas>
  );
};

const Shot4MontageTypo: React.FC = () => {
  const frame = useCurrentFrame();
  const strikeP = interpolate(frame, [2, 12], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <PaperCanvas drift={0.05}>
      <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 90}}>
        <div style={{fontFamily: FONT_ZH, fontSize: 112, fontWeight: 900, color: PAL.paperInk}}>
          改错字
        </div>
        <div
          style={{
            width: 640,
            backgroundColor: '#FAF7F0',
            border: '3px solid #1A1C20',
            padding: '44px 48px',
            fontFamily: FONT_SERIF,
            fontSize: 44,
            color: PAL.paperInk,
            position: 'relative',
          }}
        >
          <span>“模型按</span>
          <span style={{position: 'relative', color: PAL.crimson, fontWeight: 900}}>
            照需
            <span
              style={{
                position: 'absolute',
                left: -6,
                top: '52%',
                width: `${strikeP * 112}%`,
                height: 6,
                backgroundColor: PAL.crimson,
              }}
            />
          </span>
          <span>求自动分流”</span>
          <div
            style={{
              marginTop: 18,
              fontFamily: FONT_MONO,
              fontSize: 22,
              color: PAL.crimson,
              fontWeight: 700,
              opacity: strikeP,
            }}
          >
            ▲ FIX TYPO · 2 CHARS (FLAGSHIP OVERKILL)
          </div>
        </div>
      </div>
    </PaperCanvas>
  );
};

const Shot5MontageChoke: React.FC<{shot: ShotSpec}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const slamT = shot.slamT ?? shot.t0 + 0.7;
  const slam = spring({
    frame: Math.max(0, Math.round((t - slamT) * fps)),
    fps,
    config: {damping: 12, stiffness: 280},
  });

  return (
    <DarkCanvas dim={0.9}>
      <div style={{position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center'}}>
        <div style={{display: 'flex', gap: 22, marginBottom: 30}}>
          {['扫网页', '改错字', '审架构'].map((tag, i) => (
            <div
              key={tag}
              style={{
                padding: '12px 28px',
                border: `2px solid ${PAL.amber}`,
                color: PAL.amber,
                fontFamily: FONT_ZH,
                fontSize: 28,
                fontWeight: 800,
                transform: `translateY(${slam * 36}px) scale(${1 - slam * 0.08})`,
                opacity: 1 - slam * 0.25 + (i === 2 ? 0.25 : 0),
              }}
            >
              {tag}
            </div>
          ))}
        </div>

        {/* Single choked chat window */}
        <div
          style={{
            width: 820,
            padding: '40px 52px',
            backgroundColor: '#1B1F27',
            border: `4px solid ${slam > 0.3 ? PAL.crimson : PAL.textMuted}`,
            transform: `scale(${0.92 + slam * 0.1})`,
          }}
        >
          <div style={{fontFamily: FONT_MONO, fontSize: 18, color: PAL.crimson, letterSpacing: '0.14em'}}>
            SINGLE FLAGSHIP WINDOW // QUEUE OVERFLOW
          </div>
          <div style={{fontFamily: FONT_ZH, fontSize: 64, fontWeight: 900, color: PAL.textLight, marginTop: 10}}>
            全塞进同一个窗口
          </div>
        </div>
      </div>
    </DarkCanvas>
  );
};

/* ==========================================================================
 * SHOT 6 (17.81 -> 21.37s, PAPER): Archival Clipping + Highlighter + 50% Drain
 * ========================================================================== */
const Shot6ClippingBurn: React.FC<{shot: ShotSpec}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const hiT = shot.highlightT ?? shot.t0 + 0.9;
  const hiP = interpolate(t, [hiT, hiT + 1.2], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const batt = Math.round(interpolate(t, [shot.t0 + 0.3, shot.t1 - 0.5], [100, 48], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}));

  return (
    <PaperCanvas>
      <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 84}}>
        {/* Archival taped newspaper clipping */}
        <div
          style={{
            width: 880,
            backgroundColor: '#FAF7F0',
            border: '2px solid rgba(26,28,32,0.22)',
            padding: '50px 56px',
            boxShadow: '0 22px 44px rgba(26,28,32,0.12)',
            transform: 'rotate(-1.2deg)',
            position: 'relative',
          }}
        >
          {/* Masking tape strip */}
          <div
            style={{
              position: 'absolute',
              top: -18,
              left: 340,
              width: 180,
              height: 36,
              backgroundColor: 'rgba(207, 160, 59, 0.34)',
              transform: 'rotate(2deg)',
            }}
          />
          <div style={{fontFamily: FONT_MONO, fontSize: 16, color: PAL.paperMuted, letterSpacing: '0.16em'}}>
            COMMUNITY BENCHMARK // ARCHIVE CLIPPING
          </div>
          <div style={{fontFamily: FONT_SERIF, fontSize: 54, fontWeight: 900, color: PAL.paperInk, lineHeight: 1.38, marginTop: 22}}>
            高强度单口混跑实测：
            <br />
            才跑{' '}
            <span style={{position: 'relative', display: 'inline-block', padding: '0 8px'}}>
              <span
                style={{
                  position: 'absolute',
                  left: 0,
                  bottom: 4,
                  width: `${hiP * 100}%`,
                  height: '58%',
                  backgroundColor: 'rgba(207, 160, 59, 0.52)',
                  zIndex: 0,
                }}
              />
              <span style={{position: 'relative', zIndex: 1}}>5 小时烧空 50%</span>
            </span>
          </div>
          <div style={{fontFamily: FONT_ZH, fontSize: 24, color: PAL.paperMuted, marginTop: 24}}>
            来源：开发者社区实测日志 · 全量旗舰高推理档位
          </div>
        </div>

        {/* Vertical quota battery draining */}
        <div style={{width: 240, display: 'flex', flexDirection: 'column', alignItems: 'center'}}>
          <div style={{width: 72, height: 18, backgroundColor: PAL.paperInk}} />
          <div
            style={{
              width: 190,
              height: 330,
              border: `6px solid ${PAL.paperInk}`,
              padding: 10,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'flex-end',
              backgroundColor: '#FAF7F0',
            }}
          >
            <div
              style={{
                width: '100%',
                height: `${batt}%`,
                backgroundColor: batt <= 55 ? PAL.crimson : PAL.amber,
              }}
            />
          </div>
          <div style={{fontFamily: FONT_MONO, fontSize: 46, fontWeight: 900, color: PAL.crimson, marginTop: 18}}>
            {batt}%
          </div>
        </div>
      </div>
    </PaperCanvas>
  );
};

/* ==========================================================================
 * SHOT 7 (21.37 -> 26.19s, PAPER): Vox Metaphor — Chief Architect vs Meter Reader
 * ========================================================================== */
const Shot7ArchitectScale: React.FC<{shot: ShotSpec}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const tipT = shot.tipT ?? shot.t0 + 2.2;
  const tilt = interpolate(t, [shot.t0 + 0.4, tipT + 0.9], [0, -14], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const budget = Math.round(interpolate(t, [tipT - 0.3, tipT + 1.1], [100, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}));

  return (
    <PaperCanvas>
      <div style={{position: 'absolute', left: 120, right: 120, top: 105}}>
        <div style={{fontFamily: FONT_MONO, fontSize: 16, color: PAL.crimson, letterSpacing: '0.16em', fontWeight: 700}}>
          COST MISMATCH // ANALOGY
        </div>
        <div style={{fontFamily: FONT_ZH, fontSize: 56, fontWeight: 900, color: PAL.paperInk, marginTop: 10}}>
          让总设计师天天去抄表，预算必然见底
        </div>

        {/* Balance beam SVG */}
        <svg width={1680} height={470} viewBox="0 0 1680 470" style={{marginTop: 26}}>
          {/* Fulcrum */}
          <polygon points="840,380 795,445 885,445" fill={PAL.paperInk} />
          <g transform={`rotate(${tilt} 840 375)`}>
            <line x1={260} y1={375} x2={1420} y2={375} stroke={PAL.paperInk} strokeWidth={10} />
            {/* Left weight: Chief Architect (Heavy cost) */}
            <rect x={280} y={185} width={380} height={175} fill={PAL.paperInk} />
            <text x={470} y={258} textAnchor="middle" fill={PAL.paperBg} fontFamily={FONT_ZH} fontSize={40} fontWeight={900}>
              旗舰总设计师
            </text>
            <text x={470} y={316} textAnchor="middle" fill={PAL.amber} fontFamily={FONT_MONO} fontSize={24} fontWeight={700}>
              HIGH REASONING COST
            </text>

            {/* Right weight: Meter reading chore */}
            <rect x={1040} y={255} width={340} height={105} fill="#FAF7F0" stroke={PAL.paperInk} strokeWidth={4} />
            <text x={1210} y={302} textAnchor="middle" fill={PAL.paperInk} fontFamily={FONT_ZH} fontSize={34} fontWeight={800}>
              天天抄表杂活
            </text>
            <text x={1210} y={340} textAnchor="middle" fill={PAL.paperMuted} fontFamily={FONT_MONO} fontSize={19}>
              LOW-VALUE CHORES
            </text>
          </g>

          {/* Budget gauge bottom right */}
          <text x={1480} y={438} textAnchor="end" fill={budget < 20 ? PAL.crimson : PAL.paperInk} fontFamily={FONT_MONO} fontSize={44} fontWeight={900}>
            BUDGET: {budget}%
          </text>
        </svg>
      </div>
    </PaperCanvas>
  );
};

/* ==========================================================================
 * SHOT 8 (26.19 -> 31.81s, DARK): Audio-Drop Pivot — 1 Line Splits into 3 Tracks
 * ========================================================================== */
const Shot8SwitchboardSplit: React.FC<{shot: ShotSpec}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const splitT = shot.splitT ?? shot.t0 + 3.4;

  const drawMain = interpolate(t, [shot.t0 + 0.1, splitT - 0.3], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const drawSplit = interpolate(t, [splitT - 0.1, splitT + 1.1], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const pulse = (frame * 6) % 420;

  return (
    <DarkCanvas imageSrc="assets/broll_server.jpg" dim={0.84}>
      <div style={{position: 'absolute', left: 108, right: 108, top: 102}}>
        <div style={{fontFamily: FONT_MONO, fontSize: 17, color: PAL.amber, letterSpacing: '0.18em'}}>
          ARCHITECTURE PIVOT // 3-TRACK DISPATCH
        </div>
        <div style={{fontFamily: FONT_ZH, fontSize: 56, fontWeight: 900, color: PAL.textLight, marginTop: 10}}>
          不断电的工作台，不靠押注一个神仙模型
        </div>

        <svg width={1704} height={540} viewBox="0 0 1704 540" style={{marginTop: 30}}>
          {/* Incoming overloaded single bus */}
          <line x1={40} y1={270} x2={40 + drawMain * 470} y2={270} stroke={PAL.crimson} strokeWidth={10} />
          <rect x={510} y={210} width={220} height={120} fill={PAL.darkPanel} stroke={PAL.amber} strokeWidth={4} />
          <text x={620} y={264} textAnchor="middle" fill={PAL.textLight} fontFamily={FONT_ZH} fontSize={30} fontWeight={900}>
            任务分流阀
          </text>
          <text x={620} y={300} textAnchor="middle" fill={PAL.amber} fontFamily={FONT_MONO} fontSize={18}>
            3-LANE ROUTER
          </text>

          {/* 3 Split Tracks */}
          {[
            {y: 95, color: PAL.teal, code: 'TRACK 01', name: '轻量哨兵 · 定时巡检', desc: '扫网页 / 筛邮箱'},
            {y: 270, color: PAL.amber, code: 'TRACK 02', name: '家里 6G 显卡 · 重算力', desc: '配音 / 700+ 打标'},
            {y: 445, color: PAL.crimson, code: 'TRACK 03', name: '旗舰模型 · 最后 5%', desc: '核心架构 / 硬骨头'},
          ].map((tr, i) => {
            const pathD = `M 730 270 C 860 270, 880 ${tr.y}, 1030 ${tr.y} L 1120 ${tr.y}`;
            return (
              <g key={tr.code} opacity={drawSplit}>
                <path d={pathD} fill="none" stroke={tr.color} strokeWidth={7} strokeDasharray="600" strokeDashoffset={600 * (1 - drawSplit)} />
                <circle cx={730 + ((pulse + i * 110) % 380)} cy={tr.y} r={5} fill={tr.color} opacity={drawSplit > 0.8 ? 0.8 : 0} />
                <rect x={1120} y={tr.y - 54} width={540} height={108} fill={PAL.darkPanel} stroke={tr.color} strokeWidth={3} />
                <text x={1152} y={tr.y - 12} fill={tr.color} fontFamily={FONT_MONO} fontSize={17} fontWeight={700}>
                  {tr.code}
                </text>
                <text x={1152} y={tr.y + 26} fill={PAL.textLight} fontFamily={FONT_ZH} fontSize={30} fontWeight={900}>
                  {tr.name}
                </text>
                <text x={1636} y={tr.y + 24} textAnchor="end" fill={PAL.textMuted} fontFamily={FONT_ZH} fontSize={20}>
                  {tr.desc}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </DarkCanvas>
  );
};

/* ==========================================================================
 * SHOT 9 (31.81 -> 35.27s, PAPER): Track 01 — Lightweight Sentinel 2h Patrol
 * ========================================================================== */
const Shot9Lane1Sentinel: React.FC = () => {
  const frame = useCurrentFrame();
  const angle = (frame * 5.2) % 360;
  const rows = [
    {t: '08:00', task: '全网岗位抓取 · 32 条', st: 'DONE'},
    {t: '10:00', task: '收件箱自动筛选 · 14 封', st: 'DONE'},
    {t: '12:00', task: '高匹配线索摘要推送', st: 'ACTIVE'},
  ];

  return (
    <PaperCanvas>
      <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 96}}>
        {/* 2h Radar Clock */}
        <svg width={380} height={380} viewBox="0 0 380 380">
          <circle cx={190} cy={190} r={162} fill="#FAF7F0" stroke={PAL.paperInk} strokeWidth={5} />
          <circle cx={190} cy={190} r={108} fill="none" stroke="rgba(26,28,32,0.14)" strokeWidth={2} strokeDasharray="6 6" />
          <line x1={190} y1={190} x2={190 + Math.cos((angle * Math.PI) / 180) * 140} y2={190 + Math.sin((angle * Math.PI) / 180) * 140} stroke={PAL.teal} strokeWidth={6} />
          <circle cx={190} cy={190} r={12} fill={PAL.teal} />
          <text x={190} y={326} textAnchor="middle" fill={PAL.teal} fontFamily={FONT_MONO} fontSize={24} fontWeight={900}>
            EVERY 2H
          </text>
        </svg>

        <div style={{width: 820}}>
          <div style={{fontFamily: FONT_MONO, fontSize: 17, color: PAL.teal, fontWeight: 700, letterSpacing: '0.16em'}}>
            TRACK 01 // LIGHTWEIGHT SENTINEL
          </div>
          <div style={{fontFamily: FONT_ZH, fontSize: 56, fontWeight: 900, color: PAL.paperInk, marginTop: 10}}>
            每两小时巡检，交给轻量哨兵
          </div>
          <div style={{marginTop: 32, display: 'flex', flexDirection: 'column', gap: 16}}>
            {rows.map((r, i) => (
              <div
                key={r.t}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  padding: '20px 26px',
                  backgroundColor: '#FAF7F0',
                  borderLeft: `6px solid ${PAL.teal}`,
                  borderTop: '1px solid rgba(26,28,32,0.12)',
                  borderRight: '1px solid rgba(26,28,32,0.12)',
                  borderBottom: '1px solid rgba(26,28,32,0.12)',
                  opacity: interpolate(frame, [i * 6, i * 6 + 10], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
                }}
              >
                <span style={{fontFamily: FONT_MONO, fontSize: 22, color: PAL.paperMuted}}>{r.t}</span>
                <span style={{fontFamily: FONT_ZH, fontSize: 28, fontWeight: 800, color: PAL.paperInk}}>{r.task}</span>
                <span style={{fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, color: PAL.teal}}>{r.st}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </PaperCanvas>
  );
};

/* ==========================================================================
 * SHOT 10 (35.27 -> 40.53s, DARK): Track 02 — Local 6G GPU Oscilloscope + 700+
 * ========================================================================== */
const Shot10Lane2GpuScope: React.FC<{shot: ShotSpec}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const zeroT = shot.zeroStampT ?? shot.t1 - 1.2;

  const count = Math.round(interpolate(t, [shot.t0 + 0.3, zeroT - 0.1], [12, 700], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}));
  const fanRot = frame * 16;
  const stampS = spring({
    frame: Math.max(0, Math.round((t - zeroT) * fps)),
    fps,
    config: {damping: 12, stiffness: 260},
  });

  // Live oscilloscope wave path
  const pts: string[] = [];
  for (let i = 0; i <= 48; i++) {
    const x = 24 + i * 16;
    const y = 96 + Math.sin(i * 0.45 + frame * 0.35) * 44 * Math.cos(i * 0.13);
    pts.push(`${x.toFixed(1)},${y.toFixed(1)}`);
  }

  return (
    <DarkCanvas imageSrc="assets/broll_server.jpg" dim={0.85}>
      <div style={{position: 'absolute', left: 112, right: 112, top: 126, display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
        <div style={{width: 920}}>
          <div style={{fontFamily: FONT_MONO, fontSize: 17, color: PAL.amber, letterSpacing: '0.16em'}}>
            TRACK 02 // LOCAL RTX 3060 · 6GB VRAM
          </div>
          <div style={{fontFamily: FONT_ZH, fontSize: 56, fontWeight: 900, color: PAL.textLight, marginTop: 10, lineHeight: 1.18}}>
            配音与 <span style={{fontFamily: FONT_MONO, color: PAL.amber}}>{count}+</span> 条打标
            <br />
            叫醒家里 6G 显卡自己干
          </div>

          {/* Oscilloscope panel */}
          <div
            style={{
              marginTop: 34,
              backgroundColor: PAL.darkPanel,
              border: `2px solid ${PAL.darkBorder}`,
              padding: '22px 26px',
            }}
          >
            <div style={{display: 'flex', justifyContent: 'space-between', fontFamily: FONT_MONO, fontSize: 16, color: PAL.textMuted}}>
              <span>LOCAL GPU LOAD // COSYVOICE3 + WHISPER + TAGGER</span>
              <span style={{color: PAL.amber}}>VRAM 5.4 / 6.0 GB</span>
            </div>
            <svg width={820} height={190} viewBox="0 0 820 190" style={{marginTop: 10}}>
              <line x1={0} y1={96} x2={820} y2={96} stroke="rgba(239,236,229,0.12)" strokeWidth={2} />
              <polyline points={pts.join(' ')} fill="none" stroke={PAL.amber} strokeWidth={4} />
            </svg>
          </div>
        </div>

        {/* Right: GPU fan + 0 Cloud Quota stamp */}
        <div style={{width: 480, display: 'flex', flexDirection: 'column', alignItems: 'center'}}>
          <svg width={270} height={270} viewBox="0 0 270 270">
            <circle cx={135} cy={135} r={122} fill={PAL.darkPanel} stroke={PAL.amber} strokeWidth={4} />
            <g transform={`rotate(${fanRot} 135 135)`}>
              {[0, 60, 120, 180, 240, 300].map((deg) => (
                <path
                  key={deg}
                  d="M 135 135 Q 165 65 190 42 Q 145 48 135 135"
                  fill="rgba(207, 160, 59, 0.72)"
                  transform={`rotate(${deg} 135 135)`}
                />
              ))}
              <circle cx={135} cy={135} r={24} fill={PAL.textLight} />
            </g>
          </svg>

          {t >= zeroT && (
            <div
              style={{
                marginTop: 34,
                border: `5px solid ${PAL.amber}`,
                color: PAL.amber,
                padding: '12px 28px',
                fontFamily: FONT_ZH,
                fontSize: 38,
                fontWeight: 900,
                letterSpacing: '0.1em',
                transform: `rotate(-4deg) scale(${0.65 + stampS * 0.35})`,
              }}
            >
              零云端额度
            </div>
          )}
        </div>
      </div>
    </DarkCanvas>
  );
};

/* ==========================================================================
 * SHOT 11 (40.53 -> 43.99s, PAPER): Track 03 — 95% Muted vs Final 5% Flagship
 * ========================================================================== */
const Shot11Lane3Flagship: React.FC<{shot: ShotSpec}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const unlockT = shot.unlockT ?? shot.t0 + 1.9;
  const pop = spring({
    frame: Math.max(0, Math.round((t - unlockT) * fps)),
    fps,
    config: {damping: 13, stiffness: 240},
  });

  return (
    <PaperCanvas>
      <div style={{position: 'absolute', left: 120, right: 120, top: 120}}>
        <div style={{fontFamily: FONT_MONO, fontSize: 17, color: PAL.crimson, fontWeight: 700, letterSpacing: '0.16em'}}>
          TRACK 03 // PRECISION FLAGSHIP ALLOCATION
        </div>
        <div style={{fontFamily: FONT_ZH, fontSize: 60, fontWeight: 900, color: PAL.paperInk, marginTop: 12}}>
          只有最后 <span style={{color: PAL.crimson, fontFamily: FONT_MONO}}>5%</span> 的硬骨头，才请旗舰出山
        </div>

        {/* 20-block workload grid: 19 muted, 1 crimson flagship */}
        <div style={{display: 'grid', gridTemplateColumns: 'repeat(10, 1fr)', gap: 18, marginTop: 58}}>
          {Array.from({length: 20}).map((_, i) => {
            const isLast = i === 19;
            return (
              <div
                key={i}
                style={{
                  height: 128,
                  backgroundColor: isLast ? PAL.crimson : '#E4DED0',
                  border: isLast ? `4px solid ${PAL.paperInk}` : '1px solid rgba(26,28,32,0.14)',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  transform: isLast ? `scale(${1 + pop * 0.14})` : 'scale(1)',
                  boxShadow: isLast ? '0 18px 36px rgba(194,59,52,0.28)' : 'none',
                }}
              >
                <div
                  style={{
                    fontFamily: FONT_MONO,
                    fontSize: isLast ? 34 : 20,
                    fontWeight: 900,
                    color: isLast ? '#FFFFFF' : PAL.paperMuted,
                  }}
                >
                  {isLast ? '5%' : 'AUTO'}
                </div>
                {isLast && (
                  <div style={{fontFamily: FONT_ZH, fontSize: 18, fontWeight: 800, color: '#FFFFFF', marginTop: 4}}>
                    旗舰出山
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </PaperCanvas>
  );
};

/* ==========================================================================
 * SHOT 12 (43.99 -> 47.69s, DARK): Real Relay Terminal + Overnight Timeline
 * ========================================================================== */
const Shot12OvernightRelay: React.FC<{shot: ShotSpec}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const prog = interpolate(t, [shot.t0 + 0.15, shot.t1 - 0.35], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

  return (
    <DarkCanvas videoSrc="assets/relay.mp4" dim={0.82}>
      <div style={{position: 'absolute', left: 108, right: 108, top: 104}}>
        <div style={{display: 'flex', gap: 64, alignItems: 'center'}}>
          {/* Real relay terminal */}
          <div style={{width: 820, height: 390, border: `2px solid ${PAL.amber}`, overflow: 'hidden', position: 'relative', backgroundColor: '#0A0D12'}}>
            <Loop durationInFrames={120}>
              <OffthreadVideo
                src={staticFile('assets/relay.mp4')}
                muted
                style={{width: '100%', height: '100%', objectFit: 'cover', filter: 'saturate(0.55) contrast(1.06)'}}
              />
            </Loop>
            <div style={{position: 'absolute', left: 14, top: 12, padding: '4px 12px', backgroundColor: 'rgba(18,21,26,0.88)', fontFamily: FONT_MONO, fontSize: 14, color: PAL.amber}}>
              AUTO-FAILOVER // REAL LOG
            </div>
          </div>

          <div style={{flex: 1}}>
            <div style={{fontFamily: FONT_MONO, fontSize: 17, color: PAL.amber, letterSpacing: '0.16em'}}>
              OVERNIGHT PROOF
            </div>
            <div style={{fontFamily: FONT_ZH, fontSize: 96, fontWeight: 900, color: PAL.textLight, lineHeight: 1.05, marginTop: 12}}>
              0 中断
            </div>
            <div style={{fontFamily: FONT_ZH, fontSize: 28, color: PAL.textMuted, marginTop: 18, lineHeight: 1.55}}>
              撞上限流，毫秒自动切备用号
              <br />
              一路稳跑至次日 06:00 完赛
            </div>
          </div>
        </div>

        {/* Continuous overnight timeline */}
        <svg width={1704} height={220} viewBox="0 0 1704 220" style={{marginTop: 34}}>
          <line x1={40} y1={115} x2={1664} y2={115} stroke="rgba(239,236,229,0.2)" strokeWidth={5} />
          <line x1={40} y1={115} x2={40 + Math.min(0.3, prog) * 1624} y2={115} stroke={PAL.crimson} strokeWidth={9} />
          <circle cx={527} cy={115} r={11} fill={PAL.crimson} stroke={PAL.textLight} strokeWidth={3} />
          <text x={527} y={162} textAnchor="middle" fill={PAL.crimson} fontFamily={FONT_MONO} fontSize={20} fontWeight={700}>
            16:57 撞限流
          </text>
          {prog > 0.3 && (
            <>
              <path d="M 527 115 Q 575 56 624 115" fill="none" stroke={PAL.amber} strokeWidth={5} />
              <line x1={624} y1={115} x2={624 + ((prog - 0.3) / 0.7) * 1040} y2={115} stroke={PAL.amber} strokeWidth={9} />
            </>
          )}
          <text x={40} y={162} fill={PAL.textMuted} fontFamily={FONT_MONO} fontSize={19}>12:00 START</text>
          <text x={1664} y={162} textAnchor="end" fill={PAL.amber} fontFamily={FONT_MONO} fontSize={20} fontWeight={700}>06:00 DONE ✓</text>
        </svg>
      </div>
    </DarkCanvas>
  );
};

/* ==========================================================================
 * SHOT 13 (47.69 -> 54.02s, DARK): Closing Emblem + Mechanical Stamp + Hold
 * ========================================================================== */
const Shot13ClosingStamp: React.FC<{shot: ShotSpec}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const stampT = shot.stampT ?? shot.t0 + 2.8;
  // Intentional pause-lock hold after stamp settles (zero drift!)
  const stampS = spring({
    frame: Math.max(0, Math.round((t - stampT) * fps)),
    fps,
    config: {damping: 13, stiffness: 220},
  });

  return (
    <DarkCanvas dim={0.92} drift={0}>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          paddingBottom: 64,
        }}
      >
        <div style={{fontFamily: FONT_MONO, fontSize: 18, color: PAL.amber, letterSpacing: '0.22em'}}>
          TAKEAWAY // MULTI-TRACK RELAY
        </div>
        <div
          style={{
            fontFamily: FONT_ZH,
            fontSize: 72,
            fontWeight: 900,
            color: PAL.textLight,
            marginTop: 18,
            textAlign: 'center',
          }}
        >
          别再当场熄火了
        </div>

        {/* 3 concise horizontal tracks */}
        <div style={{display: 'flex', gap: 28, marginTop: 42}}>
          {[
            {k: '01', v: '轻量哨兵', c: PAL.teal},
            {k: '02', v: '本地 6G 显卡', c: PAL.amber},
            {k: '03', v: '旗舰 5% 硬骨头', c: PAL.crimson},
          ].map((item) => (
            <div
              key={item.k}
              style={{
                padding: '18px 34px',
                backgroundColor: PAL.darkPanel,
                borderTop: `5px solid ${item.c}`,
                fontFamily: FONT_ZH,
                fontSize: 28,
                fontWeight: 800,
                color: PAL.textLight,
              }}
            >
              <span style={{fontFamily: FONT_MONO, color: item.c, marginRight: 12}}>{item.k}</span>
              {item.v}
            </div>
          ))}
        </div>

        {t >= stampT && (
          <div
            style={{
              marginTop: 46,
              padding: '14px 40px',
              border: `5px solid ${PAL.amber}`,
              color: PAL.amber,
              fontFamily: FONT_ZH,
              fontSize: 40,
              fontWeight: 900,
              letterSpacing: '0.16em',
              transform: `rotate(-2.5deg) scale(${0.7 + stampS * 0.3})`,
              opacity: Math.min(1, stampS * 1.4),
            }}
          >
            拆开三条轨 · 错峰接力
          </div>
        )}
      </div>
    </DarkCanvas>
  );
};

export const VoxCxy017: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;

  const currentShot = TL.shots.find((s) => t >= s.t0 && t < s.t1) ?? TL.shots[TL.shots.length - 1];

  const renderShot = (shot: ShotSpec) => {
    switch (shot.id) {
      case 's0_quota_desk':
        return <Shot0QuotaDesk shot={shot} />;
      case 's1_backup_dispatch':
        return <Shot1BackupDispatch shot={shot} />;
      case 's2_reasoning_dial':
        return <Shot2ReasoningDial shot={shot} />;
      case 's3_montage_crawl':
        return <Shot3MontageCrawl />;
      case 's4_montage_typo':
        return <Shot4MontageTypo />;
      case 's5_montage_choke':
        return <Shot5MontageChoke shot={shot} />;
      case 's6_clipping_burn':
        return <Shot6ClippingBurn shot={shot} />;
      case 's7_architect_scale':
        return <Shot7ArchitectScale shot={shot} />;
      case 's8_switchboard_split':
        return <Shot8SwitchboardSplit shot={shot} />;
      case 's9_lane1_sentinel':
        return <Shot9Lane1Sentinel />;
      case 's10_lane2_gpu_scope':
        return <Shot10Lane2GpuScope shot={shot} />;
      case 's11_lane3_flagship_5pct':
        return <Shot11Lane3Flagship shot={shot} />;
      case 's12_overnight_relay':
        return <Shot12OvernightRelay shot={shot} />;
      case 's13_closing_stamp':
      default:
        return <Shot13ClosingStamp shot={shot} />;
    }
  };

  return (
    <AbsoluteFill style={{backgroundColor: PAL.darkBg}}>
      <Audio src={staticFile(TL.audioFile || 'mix_017_vox_v42.wav')} />

      {TL.shots.map((shot) => {
        const from = Math.max(0, Math.round(shot.t0 * fps));
        const end = Math.round(shot.t1 * fps);
        const dur = Math.max(1, end - from);
        return (
          <Sequence key={shot.id} from={from} durationInFrames={dur}>
            {renderShot(shot)}
          </Sequence>
        );
      })}

      <DocumentaryChrome surface={currentShot.surface} />
      <CinemaMicroSubtitle />
    </AbsoluteFill>
  );
};
