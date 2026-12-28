/**
 * VoxCxy017V43 — V4.3 Cinema-Grade Editing & Motion Craft Showcase Composition.
 *
 * Upgrades over V4.2 (while keeping V4.2 `VoxCxy017.tsx` 100% untouched):
 * 1. True 8-12f Overlap Transition Architecture (adjacent shots composite simultaneously):
 *    - PaperRipWipe (12fps quantized jagged deckle-edge tear + cast shadow)
 *    - WhipPanLayer (velocity-driven directional blur + overshoot settle + 2px RGB split)
 *    - ZAxisFlyThrough (2.5D perspective fly-past outgoing + defocus-to-crisp incoming)
 *    - IrisFocusWipe (circular optical aperture match-cut)
 * 2. Full-film Cinema Coating Stack: CameraImpactRig + FilmAtmosphereOverlay (12fps grain + vignette).
 * 3. Complete film-grade rebuild of all 4 weak/wireframe shots:
 *    - s3/s4/s5: KineticWordSlam + darkened 10fps ghost footage + polarity flash cut
 *    - s7: Precision Brass Laboratory Balance Scale with gravity-vertical pans & vernier arc
 *    - s10: Tektronix CRT AnalogMeterFrame (dual phosphor persistence) + machined metal GPU turbine
 *    - s13: Darkroom Archival Lock-Frame (3-track optical relay + crimson rubber ink stamp + 1.5s hold)
 * 4. CinemaMicroSubtitle calibrated to 16:9 [0.74H..0.90H] probe band (v_sub_contrast >= 0.40).
 */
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
import {
  AnalogMeterFrame,
  CameraImpactRig,
  FilmAtmosphereOverlay,
  IrisFocusWipe,
  KineticWordSlam,
  PaperRipWipe,
  ThermalReceiptProp,
  WhipPanLayer,
  ZAxisFlyThrough,
  dampedSettle,
  lagged,
  quantizeFrame,
} from '../../_lib/src';
import timelineV43Data from './timeline_v43.json';

type TransitionKind =
  | 'cut'
  | 'paper_rip'
  | 'whip_left'
  | 'whip_right'
  | 'whip_down'
  | 'whip_up'
  | 'z_flythrough'
  | 'match_iris'
  | 'kinetic_slam';

type ShotSpecV43 = {
  id: string;
  surface: 'dark' | 'paper';
  t0: number;
  t1: number;
  transitionIn: TransitionKind;
  transitionDir?: string;
  transitionFrames: number;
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

type TimelineV43 = {
  id: string;
  version: string;
  audioFile: string;
  fps: number;
  durationSec: number;
  durationFrames: number;
  impactFrames: number[];
  shots: ShotSpecV43[];
  subtitles: Array<{cueId: string; t0: number; t1: number; text: string}>;
};

const TL = timelineV43Data as unknown as TimelineV43;

const FONT_ZH = '"Noto Sans SC", "Noto Sans CJK SC", "PingFang SC", sans-serif';
const FONT_SERIF = '"Noto Serif SC", "Songti SC", Georgia, serif';
const FONT_MONO = '"JetBrains Mono", "Liberation Mono", monospace';

// 90/8/2 restrained documentary palette (HSV saturation comfortably within [0.14, 0.25])
const PAL = {
  darkBg: '#111419',
  darkPanel: '#191D24',
  darkBorder: 'rgba(235, 232, 224, 0.14)',
  paperBg: '#F2EEE5',
  paperAlt: '#E6E0D3',
  paperInk: '#1A1C20',
  paperMuted: '#636871',
  textLight: '#EFECE5',
  textMuted: '#9AA1AC',
  crimson: '#C43B34',
  amber: '#D4A138',
  teal: '#3B8A80',
  phosphor: '#4ADE80',
};

/**
 * CinemaMicroSubtitle — Frameless editorial white bold micro-subtitles over a soft full-width
 * bottom cinema scrim (ZERO clunky floating black pill).
 * - Suppresses duplicate subtitles when giant kinetic text / ink stamps already display the exact phrase.
 * - Gently fades in after transition seam (first 6 frames) so it never cuts dirty across transitions.
 * - Positioned inside 16:9 [0.74H, 0.90H] probe band (y≈900..960px) for v_sub_contrast >= 0.35.
 */
const CinemaMicroSubtitle: React.FC<{currentShot: ShotSpecV43}> = ({currentShot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;

  // Suppress redundant subtitles on kinetic word slams & stamped lock-frames
  if (currentShot.id === 's3_montage_crawl' || currentShot.id === 's4_montage_typo') {
    return null;
  }
  if (
    currentShot.id === 's10_lane2_gpu_scope' &&
    t >= (currentShot.zeroStampT ?? 39.372) - 0.05
  ) {
    return null;
  }
  if (
    currentShot.id === 's13_closing_stamp' &&
    t >= (currentShot.stampT ?? 51.273) - 0.05
  ) {
    return null;
  }

  const active = TL.subtitles.find((s) => t >= s.t0 - 0.03 && t <= s.t1 + 0.09);
  if (!active) return null;

  // Fade gently across active shot transition seam (first 6 frames) to avoid dirty transition patch
  const shotLocalF = (t - currentShot.t0) * fps;
  const trFade =
    currentShot.transitionFrames > 0 && currentShot.transitionIn !== 'cut'
      ? interpolate(shotLocalF, [2, 8], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})
      : 1;

  const localF = Math.max(0, (t - active.t0) * fps);
  const op = interpolate(localF, [0, 3], [0, 1], {extrapolateRight: 'clamp'}) * trFade;
  if (op <= 0.02) return null;
  const dy = interpolate(localF, [0, 4], [5, 0], {extrapolateRight: 'clamp'});

  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        right: 0,
        bottom: 0,
        height: 236,
        display: 'flex',
        alignItems: 'flex-end',
        justifyContent: 'center',
        paddingBottom: 118,
        pointerEvents: 'none',
        zIndex: 95,
        opacity: op,
        background:
          'linear-gradient(to top, rgba(8, 10, 14, 0.80) 0%, rgba(8, 10, 14, 0.48) 52%, rgba(8, 10, 14, 0) 100%)',
      }}
    >
      <div
        style={{
          color: '#FFFFFF',
          fontFamily: FONT_ZH,
          fontSize: 48,
          fontWeight: 900,
          letterSpacing: '0.045em',
          lineHeight: 1.16,
          textAlign: 'center',
          maxWidth: 1560,
          transform: `translateY(${dy.toFixed(1)}px)`,
          textShadow: [
            '-2px -2px 0 #07090C',
            '2px -2px 0 #07090C',
            '-2px 2px 0 #07090C',
            '2px 2px 0 #07090C',
            '0 4px 16px rgba(0, 0, 0, 0.96)',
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
  const ink = isPaper ? 'rgba(26, 28, 32, 0.50)' : 'rgba(239, 236, 229, 0.46)';

  return (
    <AbsoluteFill style={{pointerEvents: 'none', zIndex: 85}}>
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
            backgroundColor: frame % 30 < 18 ? PAL.crimson : 'rgba(196,59,52,0.22)',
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
        FIELD LOG // 017-V4.3
      </div>
    </AbsoluteFill>
  );
};

/** Archival editorial paper surface with drafting grid & warm overhead lamp lighting */
const PaperCanvas: React.FC<{children: React.ReactNode; drift?: number}> = ({
  children,
  drift = 0.028,
}) => {
  const frame = useCurrentFrame();
  const scale = 1 + Math.min(drift, frame * 0.00024);
  return (
    <AbsoluteFill
      style={{
        background:
          'radial-gradient(ellipse 80% 70% at 48% 36%, #F6F2E9 0%, #EFEAE0 58%, #E4DDD0 100%)',
        overflow: 'hidden',
      }}
    >
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundImage:
            'linear-gradient(rgba(26,28,32,0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(26,28,32,0.045) 1px, transparent 1px)',
          backgroundSize: '48px 48px',
        }}
      />
      <AbsoluteFill style={{transform: `scale(${scale.toFixed(4)})`, transformOrigin: '50% 48%'}}>
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/** Dark tactile documentary surface with desaturated B-roll & overhead studio lighting */
const DarkCanvas: React.FC<{
  children: React.ReactNode;
  videoSrc?: string;
  imageSrc?: string;
  dim?: number;
  drift?: number;
}> = ({children, videoSrc, imageSrc, dim = 0.78, drift = 0.03}) => {
  const frame = useCurrentFrame();
  const scale = 1 + Math.min(drift, frame * 0.00026);
  return (
    <AbsoluteFill
      style={{
        background: 'radial-gradient(ellipse at 50% 24%, #1C212A 0%, #111419 64%, #090B0F 100%)',
        overflow: 'hidden',
      }}
    >
      {videoSrc && (
        <div
          style={{
            position: 'absolute',
            inset: -40,
            transform: `scale(${(1.08 + Math.sin(frame * 0.015) * 0.02).toFixed(4)})`,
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
            transform: `scale(${(1.05 + frame * 0.00035).toFixed(4)})`,
            filter: 'blur(3px) saturate(0.28) contrast(1.05)',
          }}
        >
          <Img src={staticFile(imageSrc)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
        </div>
      )}
      <AbsoluteFill style={{backgroundColor: `rgba(12, 15, 21, ${dim})`}} />
      <AbsoluteFill style={{transform: `scale(${scale.toFixed(4)})`, transformOrigin: '50% 48%'}}>
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* ==========================================================================
 * SHOT 0 (0.00 -> 6.76s, DARK): Live Quota Desk + Thermal Receipt + 16:00 Stamp
 * ========================================================================== */
const Shot0QuotaDesk: React.FC<{shot: ShotSpecV43}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const durF = Math.round((shot.t1 - shot.t0) * fps);

  const pct = Math.round(
    interpolate(t, [0.4, 4.3], [38, 100], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
  );
  const isRed = pct >= 95;
  const stampT = shot.stampT ?? 5.294;
  const camZoom = interpolate(frame, [0, durF], [1.0, 1.065], {extrapolateRight: 'clamp'});

  return (
    <DarkCanvas videoSrc="assets/single.mp4" dim={0.78} drift={0}>
      <AbsoluteFill style={{transform: `scale(${camZoom.toFixed(4)})`, transformOrigin: '42% 48%'}}>
        <div style={{position: 'absolute', left: 108, top: 128, width: 860}}>
          <div style={{fontFamily: FONT_MONO, fontSize: 17, letterSpacing: '0.16em', color: PAL.amber}}>
            INCIDENT // 16:00 LOCAL
          </div>
          <div
            style={{
              fontFamily: FONT_ZH,
              fontSize: 64,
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

          <div
            style={{
              marginTop: 30,
              height: 36,
              backgroundColor: 'rgba(255,255,255,0.06)',
              border: `2px solid ${isRed ? PAL.crimson : 'rgba(255,255,255,0.2)'}`,
              boxShadow: 'inset 0 2px 8px rgba(0,0,0,0.65), 0 8px 20px rgba(0,0,0,0.35)',
              position: 'relative',
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                width: `${pct}%`,
                height: '100%',
                background: isRed
                  ? 'linear-gradient(90deg, #9E2A24 0%, #D9463E 100%)'
                  : 'linear-gradient(90deg, #B58626 0%, #E6B344 100%)',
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

          <div
            style={{
              marginTop: 28,
              width: 720,
              height: 224,
              border: `1px solid ${PAL.darkBorder}`,
              boxShadow: '0 2px 6px rgba(0,0,0,0.5), 0 18px 40px rgba(0,0,0,0.42)',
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

        <div style={{position: 'absolute', right: 112, top: 96, transform: 'rotate(1.2deg)'}}>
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
const Shot1BackupDispatch: React.FC<{shot: ShotSpecV43}> = ({shot}) => {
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
      <div style={{position: 'absolute', left: 112, top: 104, right: 112}}>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end'}}>
          <div>
            <div style={{fontFamily: FONT_MONO, fontSize: 16, letterSpacing: '0.16em', color: PAL.teal, fontWeight: 700}}>
              FAILOVER DISPATCH // BACKUP LINE B
            </div>
            <div style={{fontFamily: FONT_ZH, fontSize: 56, fontWeight: 900, color: PAL.paperInk, marginTop: 8}}>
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
              boxShadow: '0 6px 16px rgba(59,138,128,0.28)',
            }}
          >
            LINE B · ACTIVE
          </div>
        </div>

        <div style={{display: 'flex', gap: 36, marginTop: 52}}>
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
                  background: 'linear-gradient(165deg, #FCF9F2 0%, #F4EFE4 100%)',
                  border: '1px solid rgba(26,28,32,0.16)',
                  borderTop: '4px solid #3B8A80',
                  padding: '34px 30px',
                  boxShadow:
                    '0 2px 5px rgba(26,28,32,0.14), 0 18px 36px rgba(26,28,32,0.11), inset 0 1px 0 rgba(255,255,255,0.85)',
                  transform: `translateY(${((1 - slide) * 42).toFixed(1)}px) rotate(${idx === 1 ? -0.8 : idx === 2 ? 0.9 : 0.4}deg)`,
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
                      transform: `rotate(-8deg) scale(${(0.6 + stScale * 0.4).toFixed(3)})`,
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
const Shot2ReasoningDial: React.FC<{shot: ShotSpecV43}> = ({shot}) => {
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
          paddingBottom: 60,
        }}
      >
        <svg width={440} height={440} viewBox="0 0 440 440">
          <defs>
            <radialGradient id="dialMetal" cx="38%" cy="32%" r="68%">
              <stop offset="0%" stopColor="#3B414D" />
              <stop offset="55%" stopColor="#1D2129" />
              <stop offset="100%" stopColor="#0E1116" />
            </radialGradient>
          </defs>
          <circle cx={220} cy={220} r={198} fill="rgba(0,0,0,0.42)" />
          <circle cx={220} cy={220} r={185} fill="none" stroke="rgba(239,236,229,0.14)" strokeWidth={14} />
          <path
            d="M 88 352 A 185 185 0 1 1 352 352"
            fill="none"
            stroke={isMax ? PAL.crimson : PAL.amber}
            strokeWidth={14}
            strokeDasharray="880"
            strokeDashoffset={880 * (1 - p)}
          />
          <circle cx={220} cy={220} r={136} fill="url(#dialMetal)" stroke="rgba(239,236,229,0.24)" strokeWidth={4} />
          <g transform={`rotate(${angle.toFixed(2)} 220 220)`}>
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
          <div style={{fontFamily: FONT_ZH, fontSize: 64, fontWeight: 900, color: PAL.textLight, lineHeight: 1.18, marginTop: 14}}>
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
 * REBUILT SHOT 3 (13.83 -> 14.83s, DARK): KineticWordSlam — 扫网页 + Clean Ghost Log Wall
 * ========================================================================== */
const Shot3MontageCrawlV43: React.FC = () => {
  const frame = useCurrentFrame();
  const qF = quantizeFrame(frame, 3); // 10fps ghost footage cadence
  const scrollY = -qF * 18;

  const logLines = [
    'GET /jobs/backend?page=1   200 OK   42 DOM NODES   [FLAGSHIP 4.2x]',
    'GET /jobs/ai-eng?page=2    200 OK   38 DOM NODES   [FLAGSHIP 4.2x]',
    'GET /rss/hn-whoishiring    200 OK   91 ITEMS       [OVERKILL BURN]',
    'PARSE HTML TABLE -> JSON   8,420 TOKENS CONSUMED   [WASTE ALERT]',
    'GET /inbox/unread?limit=50 200 OK   18 THREADS     [FLAGSHIP 4.2x]',
    'GET /jobs/systems?page=3   200 OK   54 DOM NODES   [OVERKILL BURN]',
    'EXTRACT SALARY REGEX       6,110 TOKENS CONSUMED   [WASTE ALERT]',
    'GET /jobs/infra?page=4     200 OK   47 DOM NODES   [FLAGSHIP 4.2x]',
    'PARSE HTML DOM TREE        9,240 TOKENS CONSUMED   [OVERKILL BURN]',
  ];

  return (
    <DarkCanvas dim={0.0} drift={0}>
      {/* Background 10fps ghost terminal waterfall (low opacity <= 0.16, zero B-roll text bleed) */}
      <AbsoluteFill
        style={{
          transform: 'rotate(-2.0deg) scale(1.06)',
          opacity: 0.15,
          filter: 'blur(1.4px)',
          padding: '80px 90px',
          pointerEvents: 'none',
        }}
      >
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 28,
            lineHeight: 2.15,
            color: PAL.amber,
            transform: `translateY(${scrollY}px)`,
            whiteSpace: 'nowrap',
          }}
        >
          {[...logLines, ...logLines].map((line, i) => (
            <div key={i} style={{opacity: i % 3 === 0 ? 0.9 : 0.5}}>
              {line}
            </div>
          ))}
        </div>
      </AbsoluteFill>

      {/* Strong central radial dark spotlight mask so hero typography owns 100% focus */}
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          background:
            'radial-gradient(ellipse 56% 48% at 50% 49%, rgba(12, 15, 20, 0.90) 0%, rgba(12, 15, 20, 0.52) 58%, rgba(12, 15, 20, 0.14) 100%)',
        }}
      />

      {/* Crisp bottom-right editorial waste stamp */}
      <div
        style={{
          position: 'absolute',
          right: 92,
          bottom: 132,
          fontFamily: FONT_MONO,
          fontSize: 20,
          fontWeight: 700,
          color: PAL.crimson,
          padding: '9px 20px',
          border: `2px solid ${PAL.crimson}`,
          backgroundColor: 'rgba(14, 17, 22, 0.94)',
          boxShadow: '0 10px 26px rgba(0,0,0,0.55)',
          transform: 'rotate(-2deg)',
        }}
      >
        8,420 TOKENS / PAGE
      </div>

      {/* Hero KineticWordSlam with solid opaque kicker plate & lagged shadow echo */}
      <KineticWordSlam
        text="扫网页"
        subtext="01 // WEB CRAWL · HIGH-COST ENGINE"
        accentColor={PAL.amber}
        textColor="#F4F1EA"
        fontSize={168}
        enterDirection="up"
        invertFlashFrames={2}
        echoTrail
        impactIntensity={1.15}
      />
    </DarkCanvas>
  );
};

/* ==========================================================================
 * REBUILT SHOT 4 (14.83 -> 15.67s, DARK): KineticWordSlam — 改错字 + Darkroom Proof Markup
 * ========================================================================== */
const Shot4MontageTypoV43: React.FC = () => {
  const frame = useCurrentFrame();
  const qF = quantizeFrame(frame, 2);
  const strikeP = interpolate(qF, [1, 10], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

  return (
    <DarkCanvas dim={0.0} drift={0}>
      {/* Background subdued darkroom proof text with crimson strike-through */}
      <AbsoluteFill
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          transform: 'rotate(-2.8deg) scale(1.06)',
          opacity: 0.14,
          filter: 'blur(1.2px)',
          pointerEvents: 'none',
        }}
      >
        <div
          style={{
            fontFamily: FONT_SERIF,
            fontSize: 96,
            fontWeight: 900,
            color: PAL.textLight,
            lineHeight: 1.45,
            whiteSpace: 'nowrap',
            userSelect: 'none',
          }}
        >
          <div>系统按需自动分流至备用线路</div>
          <div>
            模型按
            <span style={{color: PAL.crimson, position: 'relative'}}>
              照需
              <span
                style={{
                  position: 'absolute',
                  left: -10,
                  top: '48%',
                  width: `${(strikeP * 116).toFixed(1)}%`,
                  height: 12,
                  backgroundColor: PAL.crimson,
                  transform: 'rotate(-4deg)',
                }}
              />
            </span>
            求执行常规校对任务
          </div>
          <div>旗舰高推理档位每小时消耗配额</div>
        </div>
      </AbsoluteFill>

      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          background:
            'radial-gradient(ellipse 56% 48% at 50% 49%, rgba(12, 15, 20, 0.88) 0%, rgba(12, 15, 20, 0.45) 60%, rgba(12, 15, 20, 0.12) 100%)',
        }}
      />

      <div
        style={{
          position: 'absolute',
          right: 92,
          bottom: 132,
          padding: '9px 20px',
          border: `2px solid ${PAL.crimson}`,
          color: PAL.crimson,
          fontFamily: FONT_MONO,
          fontSize: 19,
          fontWeight: 900,
          letterSpacing: '0.12em',
          transform: 'rotate(2.0deg)',
          backgroundColor: 'rgba(14, 17, 22, 0.94)',
          boxShadow: '0 10px 26px rgba(0,0,0,0.55)',
        }}
      >
        2-CHAR TYPO // 4.2× OVERKILL
      </div>

      <KineticWordSlam
        text="改错字"
        subtext="02 // TRIVIAL PROOFREAD · FLAGSHIP WASTE"
        accentColor={PAL.crimson}
        textColor="#F4F1EA"
        fontSize={168}
        enterDirection="left"
        invertFlashFrames={1}
        echoTrail
        impactIntensity={1.05}
      />
    </DarkCanvas>
  );
};

/* ==========================================================================
 * REBUILT SHOT 5 (15.67 -> 17.81s): KineticWordSlam — 审架构 · 全塞一个窗口 Bottleneck
 * ========================================================================== */
const Shot5MontageChokeV43: React.FC<{shot: ShotSpecV43}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const slamT = shot.slamT ?? shot.t0 + 0.64;
  const slamLocalF = Math.max(0, Math.round((t - slamT) * fps));
  const slamDone = t >= slamT;
  const queuePct = Math.round(
    interpolate(t, [shot.t0, slamT + 0.45], [64, 100], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
  );

  return (
    <DarkCanvas videoSrc="assets/single.mp4" dim={0.88} drift={0}>
      {/* Converging pressurized conduit SVG behind kinetic typography */}
      <svg
        width={1920}
        height={1080}
        viewBox="0 0 1920 1080"
        style={{position: 'absolute', inset: 0, pointerEvents: 'none', opacity: 0.48}}
      >
        {[240, 540, 840].map((sy, idx) => (
          <g key={sy}>
            <path
              d={`M 0 ${sy} C 420 ${sy}, 520 540, 960 540`}
              fill="none"
              stroke={idx === 2 ? PAL.crimson : PAL.amber}
              strokeWidth={idx === 2 ? 6 : 4}
              strokeDasharray="18 12"
              strokeDashoffset={-frame * 16}
            />
            <path
              d={`M 1920 ${sy} C 1500 ${sy}, 1400 540, 960 540`}
              fill="none"
              stroke={PAL.crimson}
              strokeWidth={4}
              strokeDasharray="14 10"
              strokeDashoffset={frame * 16}
              opacity={slamDone ? 0.85 : 0.25}
            />
          </g>
        ))}
      </svg>

      {/* Main kinetic typography switching at slamT ("审架构" -> "全塞一个窗口") */}
      {!slamDone ? (
        <KineticWordSlam
          text="审架构"
          subtext="03 // CRITICAL ARCHITECTURE REVIEW"
          accentColor={PAL.amber}
          textColor="#F4F1EA"
          fontSize={160}
          enterDirection="down"
          invertFlashFrames={1}
          echoTrail
          impactIntensity={1.1}
        />
      ) : (
        <KineticWordSlam
          text="全塞一个窗口"
          subtext="QUEUE OVERFLOW // 扫网页 + 改错字 + 审架构"
          accentColor={PAL.crimson}
          textColor="#FFFFFF"
          fontSize={124}
          enterDirection="down"
          invertFlashFrames={2}
          echoTrail
          impactIntensity={1.35}
          frameOverride={slamLocalF}
        />
      )}

      {/* Physical recessed bottleneck saturation bar */}
      <div
        style={{
          position: 'absolute',
          left: '50%',
          bottom: 224,
          transform: 'translateX(-50%)',
          width: 780,
          backgroundColor: 'rgba(14, 17, 22, 0.9)',
          border: `1px solid ${slamDone ? PAL.crimson : 'rgba(235,232,224,0.2)'}`,
          padding: '14px 22px',
          boxShadow: '0 14px 36px rgba(0,0,0,0.65), inset 0 1px 0 rgba(255,255,255,0.08)',
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            fontFamily: FONT_MONO,
            fontSize: 15,
            color: slamDone ? PAL.crimson : PAL.amber,
            letterSpacing: '0.14em',
            marginBottom: 8,
          }}
        >
          <span>SINGLE FLAGSHIP INTAKE // SATURATION</span>
          <span>{queuePct}% {queuePct >= 98 ? 'CHOKED' : 'LOAD'}</span>
        </div>
        <div style={{height: 14, backgroundColor: 'rgba(255,255,255,0.08)', overflow: 'hidden'}}>
          <div
            style={{
              width: `${queuePct}%`,
              height: '100%',
              background:
                queuePct >= 95
                  ? 'repeating-linear-gradient(-45deg, #C43B34 0px, #C43B34 12px, #8F241F 12px, #8F241F 24px)'
                  : PAL.amber,
            }}
          />
        </div>
      </div>
    </DarkCanvas>
  );
};

/* ==========================================================================
 * SHOT 6 (17.81 -> 21.37s, PAPER): Archival Clipping + Highlighter + 50% Drain
 * ========================================================================== */
const Shot6ClippingBurn: React.FC<{shot: ShotSpecV43}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const hiT = shot.highlightT ?? shot.t0 + 0.9;
  const hiP = interpolate(t, [hiT, hiT + 1.1], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const batt = Math.round(
    interpolate(t, [shot.t0 + 0.3, shot.t1 - 0.5], [100, 48], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
  );

  return (
    <PaperCanvas>
      <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 84, paddingBottom: 56}}>
        <div
          style={{
            width: 880,
            background: 'linear-gradient(160deg, #FCF9F2 0%, #F2ECE0 100%)',
            border: '1px solid rgba(26,28,32,0.2)',
            padding: '50px 56px',
            boxShadow: '0 2px 6px rgba(26,28,32,0.16), 0 24px 48px rgba(26,28,32,0.14)',
            transform: 'rotate(-1.2deg)',
            position: 'relative',
          }}
        >
          <div
            style={{
              position: 'absolute',
              top: -18,
              left: 340,
              width: 180,
              height: 36,
              backgroundColor: 'rgba(212, 161, 56, 0.36)',
              boxShadow: '0 2px 4px rgba(0,0,0,0.08)',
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
                  width: `${(hiP * 100).toFixed(1)}%`,
                  height: '58%',
                  backgroundColor: 'rgba(212, 161, 56, 0.56)',
                  mixBlendMode: 'multiply',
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

        <div style={{width: 240, display: 'flex', flexDirection: 'column', alignItems: 'center'}}>
          <div style={{width: 72, height: 18, background: 'linear-gradient(90deg, #2A2E35, #4B525E, #1F2329)'}} />
          <div
            style={{
              width: 190,
              height: 330,
              border: '6px solid #23272E',
              padding: 10,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'flex-end',
              backgroundColor: '#FAF7F0',
              boxShadow: '0 16px 34px rgba(26,28,32,0.18), inset 0 4px 12px rgba(0,0,0,0.12)',
            }}
          >
            <div
              style={{
                width: '100%',
                height: `${batt}%`,
                background:
                  batt <= 55
                    ? 'linear-gradient(180deg, #D94840 0%, #A92D26 100%)'
                    : 'linear-gradient(180deg, #E2B147 0%, #B88624 100%)',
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
 * REBUILT SHOT 7 (21.37 -> 26.19s, PAPER): Precision Brass Laboratory Balance Scale
 * Zero stick-figure black triangle! Brushed brass beam, vernier arc, gravity pans & ledger slips.
 * ========================================================================== */
const Shot7ArchitectScaleV43: React.FC<{shot: ShotSpecV43}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const tipT = shot.tipT ?? shot.t0 + 2.68;

  // Smooth tilt + physical dampedSettle wobble when the heavy cost tips the scale
  const baseTilt = interpolate(t, [shot.t0 + 0.35, tipT + 0.75], [-1.5, -13.5], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const wobbleT = Math.max(0, t - (tipT + 0.65));
  const tilt = baseTilt + dampedSettle(wobbleT, 2.2, 3.2) * 2.4;

  const budget = Math.round(
    interpolate(t, [tipT - 0.35, tipT + 1.05], [100, 0], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    }),
  );

  // Beam endpoints in SVG coords (pivot at 840, 238; arm length = 430px each side)
  const pivotX = 840;
  const pivotY = 238;
  const arm = 430;
  const rad = (tilt * Math.PI) / 180;
  const leftHookX = pivotX - Math.cos(rad) * arm;
  const leftHookY = pivotY - Math.sin(rad) * arm;
  const rightHookX = pivotX + Math.cos(rad) * arm;
  const rightHookY = pivotY + Math.sin(rad) * arm;

  return (
    <PaperCanvas>
      <div style={{position: 'absolute', left: 108, right: 108, top: 84}}>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end'}}>
          <div>
            <div style={{fontFamily: FONT_MONO, fontSize: 16, color: PAL.crimson, letterSpacing: '0.18em', fontWeight: 700}}>
              COST MISMATCH // PRECISION BALANCE LEDGER
            </div>
            <div style={{fontFamily: FONT_ZH, fontSize: 54, fontWeight: 900, color: PAL.paperInk, marginTop: 6}}>
              让总设计师天天去抄表，预算必然见底
            </div>
          </div>

          {/* Physical archival budget dial readout */}
          <div
            style={{
              background: 'linear-gradient(165deg, #252931 0%, #16191F 100%)',
              border: `2px solid ${budget < 25 ? PAL.crimson : '#6D5B37'}`,
              padding: '12px 26px',
              boxShadow: '0 2px 6px rgba(0,0,0,0.3), 0 14px 30px rgba(26,28,32,0.22)',
              display: 'flex',
              alignItems: 'center',
              gap: 18,
            }}
          >
            <div>
              <div style={{fontFamily: FONT_MONO, fontSize: 12, color: PAL.textMuted, letterSpacing: '0.16em'}}>
                REMAINING BUDGET
              </div>
              <div
                style={{
                  fontFamily: FONT_MONO,
                  fontSize: 38,
                  fontWeight: 900,
                  color: budget < 25 ? PAL.crimson : PAL.amber,
                  lineHeight: 1.05,
                }}
              >
                {budget}%
              </div>
            </div>
            <div style={{width: 12, height: 46, backgroundColor: 'rgba(255,255,255,0.1)', position: 'relative'}}>
              <div
                style={{
                  position: 'absolute',
                  bottom: 0,
                  left: 0,
                  right: 0,
                  height: `${budget}%`,
                  backgroundColor: budget < 25 ? PAL.crimson : PAL.amber,
                }}
              />
            </div>
          </div>
        </div>

        {/* Precision Brass Laboratory Balance Scale SVG */}
        <svg width={1704} height={630} viewBox="0 0 1704 630" style={{marginTop: 8, overflow: 'visible'}}>
          <defs>
            <linearGradient id="brassBeam" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="#E6C987" />
              <stop offset="32%" stopColor="#C49A45" />
              <stop offset="68%" stopColor="#8F6B24" />
              <stop offset="100%" stopColor="#5C4315" />
            </linearGradient>
            <linearGradient id="brassPillar" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#6B501C" />
              <stop offset="30%" stopColor="#DFBE74" />
              <stop offset="55%" stopColor="#B88E3B" />
              <stop offset="100%" stopColor="#4F3A13" />
            </linearGradient>
            <linearGradient id="ironBase" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="#3B4049" />
              <stop offset="45%" stopColor="#23272F" />
              <stop offset="100%" stopColor="#14171C" />
            </linearGradient>
            <linearGradient id="heavyWeight" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#363B45" />
              <stop offset="48%" stopColor="#1C2027" />
              <stop offset="100%" stopColor="#0E1014" />
            </linearGradient>
            <filter id="scaleShadow" filterUnits="objectBoundingBox" x="-25%" y="-25%" width="150%" height="150%">
              <feDropShadow dx="0" dy="12" stdDeviation="10" floodColor="#181410" floodOpacity="0.26" />
            </filter>
          </defs>

          {/* Ground contact shadow under cast-iron pedestal */}
          <ellipse cx={pivotX} cy={556} rx={228} ry={22} fill="rgba(24,20,14,0.22)" />
          <ellipse cx={pivotX} cy={552} rx={176} ry={11} fill="rgba(24,20,14,0.34)" />

          {/* Cast-iron tiered pedestal base + brass engraved nameplate + recessed bolts */}
          <path
            d={`M ${pivotX - 208} 548 L ${pivotX + 208} 548 L ${pivotX + 178} 508 L ${pivotX - 178} 508 Z`}
            fill="url(#ironBase)"
            stroke="#59606D"
            strokeWidth={1.5}
          />
          <rect x={pivotX - 122} y={488} width={244} height={22} rx={3} fill="url(#ironBase)" stroke="rgba(255,255,255,0.14)" strokeWidth={1} />
          {/* Engraved brass nameplate on pedestal — zero pointer collision! */}
          <rect x={pivotX - 88} y={518} width={176} height={22} rx={2} fill="url(#brassBeam)" stroke="#4F3A13" strokeWidth={1} />
          <text x={pivotX} y={533} textAnchor="middle" fill="#1C1508" fontFamily={FONT_MONO} fontSize={12} fontWeight={900} letterSpacing="0.14em">
            LOAD RATIO // V4
          </text>
          {[-158, 158].map((bx) => (
            <g key={bx}>
              <circle cx={pivotX + bx} cy={530} r={6} fill="#7B828E" stroke="#14171C" strokeWidth={1.5} />
              <line x1={pivotX + bx - 4} y1={528} x2={pivotX + bx + 4} y2={532} stroke="#14171C" strokeWidth={1.4} />
            </g>
          ))}

          {/* Central turned brass pillar */}
          <rect x={pivotX - 20} y={248} width={40} height={242} fill="url(#brassPillar)" />
          <rect x={pivotX - 30} y={472} width={60} height={18} rx={3} fill="url(#brassBeam)" />
          <rect x={pivotX - 28} y={328} width={56} height={14} rx={2} fill="url(#brassBeam)" />

          {/* Graduated Vernier Degree Arc with Crimson Redline Zone (clean, no overlapping text) */}
          <g transform={`translate(${pivotX}, 398)`}>
            <path
              d="M -112 -18 A 116 116 0 0 0 112 -18"
              fill="rgba(250,247,240,0.94)"
              stroke="#7A5D24"
              strokeWidth={4}
            />
            <path
              d="M -105 -20 A 108 108 0 0 0 -46 38"
              fill="none"
              stroke={PAL.crimson}
              strokeWidth={9}
              opacity={0.82}
            />
            {Array.from({length: 13}, (_, i) => {
              const deg = -60 + i * 10;
              const r1 = 88;
              const r2 = i % 3 === 0 ? 105 : 98;
              const a = ((deg + 90) * Math.PI) / 180;
              return (
                <line
                  key={i}
                  x1={Math.cos(a) * r1}
                  y1={Math.sin(a) * r1 - 56}
                  x2={Math.cos(a) * r2}
                  y2={Math.sin(a) * r2 - 56}
                  stroke={i <= 3 ? PAL.crimson : '#3B3222'}
                  strokeWidth={i % 3 === 0 ? 2.4 : 1.2}
                />
              );
            })}
          </g>

          {/* Rotating Brass Balance Beam + Plumb Needle */}
          <g transform={`rotate(${tilt.toFixed(2)} ${pivotX} ${pivotY})`} filter="url(#scaleShadow)">
            <polygon
              points={`${pivotX - 5},${pivotY + 12} ${pivotX + 5},${pivotY + 12} ${pivotX},${pivotY + 186}`}
              fill={tilt < -9 ? PAL.crimson : '#262A32'}
            />
            <path
              d={`M ${pivotX - arm - 18} ${pivotY - 7} L ${pivotX - 58} ${pivotY - 18} L ${pivotX + 58} ${pivotY - 18} L ${pivotX + arm + 18} ${pivotY - 7} L ${pivotX + arm + 18} ${pivotY + 7} L ${pivotX + 58} ${pivotY + 16} L ${pivotX - 58} ${pivotY + 16} L ${pivotX - arm - 18} ${pivotY + 7} Z`}
              fill="url(#brassBeam)"
              stroke="#5A4013"
              strokeWidth={1.6}
            />
            <line
              x1={pivotX - arm}
              y1={pivotY - 5}
              x2={pivotX + arm}
              y2={pivotY - 5}
              stroke="rgba(255,248,224,0.55)"
              strokeWidth={2}
            />
            <circle cx={pivotX - arm} cy={pivotY} r={11} fill="url(#brassPillar)" stroke="#4F3A13" strokeWidth={2} />
            <circle cx={pivotX + arm} cy={pivotY} r={11} fill="url(#brassPillar)" stroke="#4F3A13" strokeWidth={2} />
          </g>

          {/* Central Machined Steel Bearing Hub */}
          <circle cx={pivotX} cy={pivotY} r={28} fill="url(#ironBase)" stroke="#C49A45" strokeWidth={3.5} />
          <circle cx={pivotX} cy={pivotY} r={11} fill="#E6C987" stroke="#3A2A0E" strokeWidth={2} />

          {/* LEFT HANGING PAN (Gravity-Vertical, Closed Physical Rigging!): Heavy 3D Cast-Iron Weight */}
          <g transform={`translate(${leftHookX.toFixed(1)}, ${leftHookY.toFixed(1)})`} filter="url(#scaleShadow)">
            {/* Twin brass chains cleanly spanning from beam hook to OUTER brass pan rims (zero clipping!) */}
            <line x1={0} y1={10} x2={-194} y2={208} stroke="#8F6B24" strokeWidth={3.6} />
            <line x1={0} y1={10} x2={194} y2={208} stroke="#8F6B24" strokeWidth={3.6} />
            {/* Brass stirrup hook & pan rim eyelets */}
            <circle cx={0} cy={12} r={5} fill="#DFBE74" stroke="#4F3A13" strokeWidth={1.5} />
            <circle cx={-194} cy={208} r={5} fill="#DFBE74" stroke="#4F3A13" strokeWidth={1.5} />
            <circle cx={194} cy={208} r={5} fill="#DFBE74" stroke="#4F3A13" strokeWidth={1.5} />

            {/* Heavy 3D Beveled Cast-Iron Weight Block (sits cleanly INSIDE chains on pan!) */}
            {/* Top lifting handle ring */}
            <path d="M -26 60 A 26 22 0 0 1 26 60" fill="none" stroke="#6B7382" strokeWidth={7} />
            <rect x={-36} y={58} width={72} height={10} rx={2} fill="#4D5461" />
            {/* 3D chamfered top face of cast-iron counterweight */}
            <polygon points="-132,68 132,68 152,86 -152,86" fill="#464D59" stroke="#636B7A" strokeWidth={1.2} />
            {/* Heavy main cast-iron body */}
            <rect
              x={-152}
              y={86}
              width={304}
              height={118}
              fill="url(#heavyWeight)"
              stroke="#4D5461"
              strokeWidth={1.8}
            />
            {/* Crimson overload calibration band */}
            <rect x={-152} y={86} width={304} height={7} fill={PAL.crimson} />
            {/* Heavy contact shadow pressing into brass pan */}
            <ellipse cx={0} cy={205} rx={154} ry={7} fill="rgba(0,0,0,0.58)" />
            <text x={0} y={134} textAnchor="middle" fill="#F4F1EA" fontFamily={FONT_ZH} fontSize={34} fontWeight={900}>
              旗舰总设计师
            </text>
            <text x={0} y={168} textAnchor="middle" fill={PAL.amber} fontFamily={FONT_MONO} fontSize={18} fontWeight={700}>
              4.2× REASONING COST
            </text>
            <text x={0} y={192} textAnchor="middle" fill="#9AA1AC" fontFamily={FONT_MONO} fontSize={13}>
              CAST IRON · 920g
            </text>

            {/* Curved brushed-brass weighing pan */}
            <path d="M -204 206 L 204 206 L 180 230 L -180 230 Z" fill="url(#brassBeam)" stroke="#5A4013" strokeWidth={1.8} />
          </g>

          {/* RIGHT HANGING PAN (Gravity-Vertical, Closed Physical Rigging!): Featherlight Paper Slip */}
          <g transform={`translate(${rightHookX.toFixed(1)}, ${rightHookY.toFixed(1)})`} filter="url(#scaleShadow)">
            <line x1={0} y1={10} x2={-172} y2={176} stroke="#8F6B24" strokeWidth={3.6} />
            <line x1={0} y1={10} x2={172} y2={176} stroke="#8F6B24" strokeWidth={3.6} />
            <circle cx={0} cy={12} r={5} fill="#DFBE74" stroke="#4F3A13" strokeWidth={1.5} />
            <circle cx={-172} cy={176} r={5} fill="#DFBE74" stroke="#4F3A13" strokeWidth={1.5} />
            <circle cx={172} cy={176} r={5} fill="#DFBE74" stroke="#4F3A13" strokeWidth={1.5} />

            {/* Featherlight cream paper utility slip with curled dog-ear corner (sits cleanly inside chains!) */}
            <g transform="rotate(2.4 0 132)">
              {/* Curled paper body */}
              <path
                d="M -126 92 L 106 92 L 126 112 L 126 168 L -126 168 Z"
                fill="#FDFBF5"
                stroke="rgba(26,28,32,0.28)"
                strokeWidth={1.6}
              />
              {/* Folded/curled paper corner */}
              <path d="M 106 92 L 106 112 L 126 112 Z" fill="#E6DFCE" stroke="rgba(26,28,32,0.22)" strokeWidth={1} />
              <line x1={-114} y1={112} x2={98} y2={112} stroke="rgba(26,28,32,0.14)" strokeWidth={1.2} strokeDasharray="4 4" />
              <text x={0} y={140} textAnchor="middle" fill={PAL.paperInk} fontFamily={FONT_ZH} fontSize={28} fontWeight={900}>
                天天抄表杂活
              </text>
              <text x={0} y={160} textAnchor="middle" fill={PAL.paperMuted} fontFamily={FONT_MONO} fontSize={13} fontWeight={700}>
                PAPER SLIP · 12g
              </text>
            </g>

            {/* Curved brushed-brass weighing pan */}
            <path d="M -182 174 L 182 174 L 160 196 L -160 196 Z" fill="url(#brassBeam)" stroke="#5A4013" strokeWidth={1.8} />
          </g>
        </svg>
      </div>
    </PaperCanvas>
  );
};

/* ==========================================================================
 * SHOT 8 (26.19 -> 31.81s, DARK): Audio-Drop Pivot — 1 Line Splits into 3 Tracks
 * ========================================================================== */
const Shot8SwitchboardSplit: React.FC<{shot: ShotSpecV43}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const splitT = shot.splitT ?? shot.t0 + 3.4;

  const drawMain = interpolate(t, [shot.t0 + 0.1, splitT - 0.3], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const drawSplit = interpolate(t, [splitT - 0.1, splitT + 1.1], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const pulse = (frame * 6) % 420;

  return (
    <DarkCanvas imageSrc="assets/broll_server.jpg" dim={0.84}>
      <div style={{position: 'absolute', left: 108, right: 108, top: 96}}>
        <div style={{fontFamily: FONT_MONO, fontSize: 17, color: PAL.amber, letterSpacing: '0.18em'}}>
          ARCHITECTURE PIVOT // 3-TRACK DISPATCH
        </div>
        <div style={{fontFamily: FONT_ZH, fontSize: 54, fontWeight: 900, color: PAL.textLight, marginTop: 10}}>
          不断电的工作台，不靠押注一个神仙模型
        </div>

        <svg width={1704} height={540} viewBox="0 0 1704 540" style={{marginTop: 24}}>
          <line x1={40} y1={270} x2={40 + drawMain * 470} y2={270} stroke={PAL.crimson} strokeWidth={10} />
          <rect x={510} y={210} width={220} height={120} rx={4} fill={PAL.darkPanel} stroke={PAL.amber} strokeWidth={4} />
          <text x={620} y={264} textAnchor="middle" fill={PAL.textLight} fontFamily={FONT_ZH} fontSize={30} fontWeight={900}>
            任务分流阀
          </text>
          <text x={620} y={300} textAnchor="middle" fill={PAL.amber} fontFamily={FONT_MONO} fontSize={18}>
            3-LANE ROUTER
          </text>

          {[
            {y: 95, color: PAL.teal, code: 'TRACK 01', name: '轻量哨兵 · 定时巡检', desc: '扫网页 / 筛邮箱'},
            {y: 270, color: PAL.amber, code: 'TRACK 02', name: '家里 6G 显卡 · 重算力', desc: '配音 / 700+ 打标'},
            {y: 445, color: PAL.crimson, code: 'TRACK 03', name: '旗舰模型 · 最后 5%', desc: '核心架构 / 硬骨头'},
          ].map((tr, i) => {
            const pathD = `M 730 270 C 860 270, 880 ${tr.y}, 1030 ${tr.y} L 1120 ${tr.y}`;
            return (
              <g key={tr.code} opacity={drawSplit}>
                <path d={pathD} fill="none" stroke={tr.color} strokeWidth={7} strokeDasharray="600" strokeDashoffset={600 * (1 - drawSplit)} />
                <circle cx={730 + ((pulse + i * 110) % 380)} cy={tr.y} r={5} fill={tr.color} opacity={drawSplit > 0.8 ? 0.85 : 0} />
                <rect x={1120} y={tr.y - 54} width={540} height={108} rx={4} fill={PAL.darkPanel} stroke={tr.color} strokeWidth={3} />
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
      <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 96, paddingBottom: 60}}>
        <svg width={380} height={380} viewBox="0 0 380 380">
          <circle cx={190} cy={190} r={168} fill="rgba(26,28,32,0.08)" />
          <circle cx={190} cy={190} r={162} fill="#FAF7F0" stroke={PAL.paperInk} strokeWidth={5} />
          <circle cx={190} cy={190} r={108} fill="none" stroke="rgba(26,28,32,0.16)" strokeWidth={2} strokeDasharray="6 6" />
          <circle cx={190} cy={190} r={54} fill="none" stroke="rgba(59,138,128,0.22)" strokeWidth={1.5} />
          <line x1={190} y1={190} x2={190 + Math.cos((angle * Math.PI) / 180) * 140} y2={190 + Math.sin((angle * Math.PI) / 180) * 140} stroke={PAL.teal} strokeWidth={6} strokeLinecap="round" />
          <circle cx={190} cy={190} r={12} fill={PAL.teal} />
          <text x={190} y={326} textAnchor="middle" fill={PAL.teal} fontFamily={FONT_MONO} fontSize={24} fontWeight={900}>
            EVERY 2H
          </text>
        </svg>

        <div style={{width: 820}}>
          <div style={{fontFamily: FONT_MONO, fontSize: 17, color: PAL.teal, fontWeight: 700, letterSpacing: '0.16em'}}>
            TRACK 01 // LIGHTWEIGHT SENTINEL
          </div>
          <div style={{fontFamily: FONT_ZH, fontSize: 54, fontWeight: 900, color: PAL.paperInk, marginTop: 10}}>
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
                  background: 'linear-gradient(165deg, #FCF9F2 0%, #F4EFE4 100%)',
                  borderLeft: `6px solid ${PAL.teal}`,
                  borderTop: '1px solid rgba(26,28,32,0.12)',
                  borderRight: '1px solid rgba(26,28,32,0.12)',
                  borderBottom: '1px solid rgba(26,28,32,0.12)',
                  boxShadow: '0 8px 20px rgba(26,28,32,0.07)',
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
 * REBUILT SHOT 10 (35.27 -> 40.53s, DARK): Tektronix CRT AnalogMeterFrame + Machined Turbine
 * Zero flat black box / single yellow polyline / stick-figure fan!
 * ========================================================================== */
const buildScopePath = (f: number, amp: number, freq: number, phaseOffset: number, baseY: number): string => {
  const pts: string[] = [];
  for (let i = 0; i <= 72; i++) {
    const x = 18 + i * 12.6;
    const env = 0.65 + 0.35 * Math.sin(i * 0.14 + f * 0.08);
    const y =
      baseY +
      Math.sin(i * freq + f * 0.34 + phaseOffset) * amp * env +
      Math.cos(i * (freq * 1.9) - f * 0.22) * (amp * 0.28);
    pts.push(`${x.toFixed(1)},${y.toFixed(1)}`);
  }
  return pts.join(' ');
};

const Shot10Lane2GpuScopeV43: React.FC<{shot: ShotSpecV43}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const zeroT = shot.zeroStampT ?? shot.t1 - 1.16;

  const count = Math.round(
    interpolate(t, [shot.t0 + 0.3, zeroT - 0.1], [12, 700], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    }),
  );
  const fanRot = frame * 18;
  const vramPct = Math.round(interpolate(t, [shot.t0, shot.t0 + 1.5], [42, 90], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}));

  // Heavy archival stamp slam at zeroStampT
  const stampLocalF = Math.max(0, (t - zeroT) * fps);
  const stampScale =
    t < zeroT
      ? 0
      : stampLocalF <= 4
        ? interpolate(stampLocalF, [0, 4], [1.68, 0.97], {extrapolateRight: 'clamp'})
        : 1.0 + dampedSettle((stampLocalF - 4) / fps, 14, 15) * 0.08;

  // Dual-channel CRT phosphor trails using `lagged()`
  const ch1Now = buildScopePath(frame, 48, 0.36, 0, 142);
  const ch1Lag1 = lagged((f) => buildScopePath(f, 48, 0.36, 0, 142), frame, 1);
  const ch1Lag2 = lagged((f) => buildScopePath(f, 48, 0.36, 0, 142), frame, 2.5);
  const ch2Now = buildScopePath(frame, 30, 0.52, 1.9, 250);
  const ch2Lag1 = lagged((f) => buildScopePath(f, 30, 0.52, 1.9, 250), frame, 1.5);

  return (
    <DarkCanvas imageSrc="assets/broll_server.jpg" dim={0.86}>
      <div style={{position: 'absolute', left: 96, right: 96, top: 82}}>
        {/* Top editorial kicker & headline */}
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end'}}>
          <div>
            <div style={{fontFamily: FONT_MONO, fontSize: 16, color: PAL.phosphor, letterSpacing: '0.18em'}}>
              TRACK 02 // LOCAL RTX 3060 · 6GB GDDR6 BUS
            </div>
            <div style={{fontFamily: FONT_ZH, fontSize: 52, fontWeight: 900, color: PAL.textLight, marginTop: 6}}>
              配音与 <span style={{fontFamily: FONT_MONO, color: PAL.amber}}>{count}+</span> 条打标，叫醒家里 6G 显卡自己干
            </div>
          </div>
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 18,
              color: PAL.phosphor,
              padding: '8px 16px',
              backgroundColor: 'rgba(74, 222, 128, 0.08)',
              border: '1px solid rgba(74, 222, 128, 0.32)',
            }}
          >
            CLOUD QUOTA: $0.00
          </div>
        </div>

        {/* Main instrument row: Left Tektronix AnalogMeterFrame + Right Machined GPU Turbine */}
        <div style={{display: 'flex', gap: 44, marginTop: 28, alignItems: 'stretch'}}>
          {/* Left: Precision Analog Oscilloscope Frame */}
          <div style={{width: 1090, height: 520}}>
            <AnalogMeterFrame
              title="TEK-485 // LOCAL GPU TELEMETRY"
              modelCode="CH1: CUDA WAVE · CH2: COSYVOICE3"
              statusLabel="LOCAL LOCKED"
              statusColor={PAL.phosphor}
              theme="oscilloscope"
              phosphorColor={PAL.phosphor}
              gridCols={10}
              gridRows={6}
              showScanline
            >
              {/* Inner telemetry bar */}
              <div
                style={{
                  position: 'absolute',
                  left: 24,
                  right: 24,
                  top: 16,
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  fontFamily: FONT_MONO,
                  fontSize: 15,
                  color: 'rgba(205, 248, 220, 0.85)',
                }}
              >
                <span>VRAM: 5.4 / 6.0 GB ({vramPct}%)</span>
                <span style={{color: PAL.amber}}>BATCH: {count} / 700 TAGS</span>
                <span>CORE: 68°C · 1785 MHz</span>
              </div>

              {/* Dual-channel phosphor waveforms with 3-tier persistence */}
              <svg width="100%" height="100%" viewBox="0 0 940 420" style={{position: 'absolute', inset: 0}}>
                {/* CH1 Phosphor persistence trails (lagged 2.5f & 1f) */}
                <polyline points={ch1Lag2} fill="none" stroke={PAL.phosphor} strokeWidth={5} opacity={0.14} />
                <polyline points={ch1Lag1} fill="none" stroke={PAL.phosphor} strokeWidth={4} opacity={0.34} />
                <polyline
                  points={ch1Now}
                  fill="none"
                  stroke="#9BF7BC"
                  strokeWidth={2.8}
                  style={{filter: 'drop-shadow(0 0 6px #4ADE80)'}}
                />

                {/* CH2 Amber secondary throughput trace */}
                <polyline points={ch2Lag1} fill="none" stroke={PAL.amber} strokeWidth={4} opacity={0.22} />
                <polyline
                  points={ch2Now}
                  fill="none"
                  stroke="#F5C765"
                  strokeWidth={2.4}
                  style={{filter: 'drop-shadow(0 0 5px #D4A138)'}}
                />

                {/* Channel tags parked in dedicated safe margin badges clear of waveforms */}
                <rect x={16} y={48} width={54} height={22} rx={3} fill="rgba(8, 16, 12, 0.88)" stroke="rgba(74,222,128,0.45)" strokeWidth={1} />
                <text x={43} y={63} textAnchor="middle" fill={PAL.phosphor} fontFamily={FONT_MONO} fontSize={12} fontWeight={700}>
                  CH1
                </text>
                <rect x={16} y={330} width={54} height={22} rx={3} fill="rgba(16, 13, 8, 0.88)" stroke="rgba(212,161,56,0.45)" strokeWidth={1} />
                <text x={43} y={345} textAnchor="middle" fill={PAL.amber} fontFamily={FONT_MONO} fontSize={12} fontWeight={700}>
                  CH2
                </text>
              </svg>

              {/* Bottom segmented LED VRAM meter */}
              <div
                style={{
                  position: 'absolute',
                  left: 24,
                  right: 24,
                  bottom: 18,
                  display: 'flex',
                  alignItems: 'center',
                  gap: 14,
                }}
              >
                <span style={{fontFamily: FONT_MONO, fontSize: 13, color: 'rgba(205,248,220,0.72)'}}>
                  VRAM BUS
                </span>
                <div style={{flex: 1, display: 'flex', gap: 4}}>
                  {Array.from({length: 24}, (_, i) => {
                    const active = (i + 1) / 24 <= vramPct / 100;
                    const segCol = i >= 20 ? PAL.amber : PAL.phosphor;
                    return (
                      <div
                        key={i}
                        style={{
                          flex: 1,
                          height: 12,
                          backgroundColor: active ? segCol : 'rgba(74, 222, 128, 0.12)',
                          boxShadow: active ? `0 0 6px ${segCol}66` : 'none',
                        }}
                      />
                    );
                  })}
                </div>
                <span style={{fontFamily: FONT_MONO, fontSize: 13, color: PAL.phosphor}}>
                  OFFLINE OK
                </span>
              </div>
            </AnalogMeterFrame>
          </div>

          {/* Right: Machined Metallic GPU Turbine Shroud + Distressed Ink Stamp */}
          <div
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '12px 0',
            }}
          >
            {/* Precision Machined Metal Shroud with 2400 RPM Rotational Motion Blur & Hex Bolts */}
            <div
              style={{
                width: 364,
                height: 364,
                borderRadius: 14,
                background: 'linear-gradient(155deg, #323842 0%, #1D2129 48%, #101318 100%)',
                border: '1px solid rgba(255,255,255,0.16)',
                boxShadow:
                  '0 22px 48px rgba(0,0,0,0.68), inset 0 1px 0 rgba(255,255,255,0.2), inset 0 -2px 6px rgba(0,0,0,0.75)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                position: 'relative',
              }}
            >
              {/* Brushed-metal housing micro-striations */}
              <div
                style={{
                  position: 'absolute',
                  inset: 0,
                  borderRadius: 14,
                  opacity: 0.08,
                  pointerEvents: 'none',
                  backgroundImage:
                    'repeating-linear-gradient(0deg, rgba(255,255,255,0.5) 0px, transparent 1px, transparent 3px)',
                }}
              />
              <svg width={344} height={344} viewBox="0 0 344 344">
                <defs>
                  <linearGradient id="bladeMetalV43" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#727B8A" />
                    <stop offset="45%" stopColor="#383F4B" />
                    <stop offset="100%" stopColor="#191D24" />
                  </linearGradient>
                  <radialGradient id="hubSteelV43" cx="35%" cy="30%" r="68%">
                    <stop offset="0%" stopColor="#9AA3B2" />
                    <stop offset="48%" stopColor="#3C4350" />
                    <stop offset="100%" stopColor="#15181E" />
                  </radialGradient>
                  <radialGradient id="spinMotionDisc" cx="50%" cy="50%" r="50%">
                    <stop offset="28%" stopColor="rgba(18,22,28,0.0)" />
                    <stop offset="56%" stopColor="rgba(120,132,150,0.22)" />
                    <stop offset="82%" stopColor="rgba(212,161,56,0.16)" />
                    <stop offset="96%" stopColor="rgba(80,88,100,0.34)" />
                    <stop offset="100%" stopColor="rgba(10,12,16,0.0)" />
                  </radialGradient>
                </defs>

                {/* 4 corner recessed hex socket screws */}
                {[
                  [22, 22],
                  [322, 22],
                  [22, 322],
                  [322, 322],
                ].map(([sx, sy], idx) => (
                  <g key={idx}>
                    <circle cx={sx} cy={sy} r={9} fill="#14171D" stroke="rgba(255,255,255,0.16)" strokeWidth={1} />
                    <polygon
                      points={`${sx - 4},${sy - 2.3} ${sx},${sy - 4.6} ${sx + 4},${sy - 2.3} ${sx + 4},${sy + 2.3} ${sx},${sy + 4.6} ${sx - 4},${sy + 2.3}`}
                      fill="#545C69"
                      stroke="#0A0C0F"
                      strokeWidth={1}
                    />
                  </g>
                ))}

                {/* Deep recessed machined intake housing & chamfered bevel */}
                <circle cx={172} cy={172} r={146} fill="#090B0E" stroke="#525A68" strokeWidth={6} />
                <circle cx={172} cy={172} r={140} fill="url(#spinMotionDisc)" />

                {/* 2400 RPM High-Speed Rotational Motion Blur: 3-tier lagged blade ghost rings */}
                {[
                  {lag: 22, op: 0.16, blur: 1},
                  {lag: 12, op: 0.28, blur: 0},
                  {lag: 5, op: 0.48, blur: 0},
                  {lag: 0, op: 0.88, blur: 0},
                ].map((tier, tIdx) => (
                  <g
                    key={tIdx}
                    transform={`rotate(${(fanRot - tier.lag).toFixed(1)} 172 172)`}
                    opacity={tier.op}
                  >
                    {Array.from({length: 11}, (_, i) => (
                      <path
                        key={i}
                        d="M 172 172 C 192 120, 228 76, 266 64 C 242 106, 218 142, 180 172 Z"
                        fill="url(#bladeMetalV43)"
                        transform={`rotate(${(i * 360) / 11} 172 172)`}
                      />
                    ))}
                  </g>
                ))}

                {/* High-speed radial specular sweep arcs (unmistakable 2400 RPM rotational sheen) */}
                <g transform={`rotate(${(fanRot * 0.7).toFixed(1)} 172 172)`}>
                  <circle cx={172} cy={172} r={116} fill="none" stroke="rgba(239,236,229,0.22)" strokeWidth={14} strokeDasharray="65 110 38 140" />
                  <circle cx={172} cy={172} r={86} fill="none" stroke="rgba(212,161,56,0.26)" strokeWidth={8} strokeDasharray="48 90 28 110" />
                  <circle cx={172} cy={172} r={130} fill="none" stroke="rgba(212,161,56,0.34)" strokeWidth={3} strokeDasharray="32 24" />
                </g>

                {/* Fine stationary metallic protective intake grille rings & struts */}
                <circle cx={172} cy={172} r={136} fill="none" stroke="rgba(180,188,200,0.24)" strokeWidth={1.5} />
                <circle cx={172} cy={172} r={96} fill="none" stroke="rgba(180,188,200,0.16)" strokeWidth={1.2} />
                {[30, 150, 270].map((deg) => (
                  <line
                    key={deg}
                    x1={172}
                    y1={172}
                    x2={172 + Math.cos((deg * Math.PI) / 180) * 144}
                    y2={172 + Math.sin((deg * Math.PI) / 180) * 144}
                    stroke="rgba(30, 34, 42, 0.75)"
                    strokeWidth={3.5}
                  />
                ))}

                {/* Brushed-aluminum center rotor hub */}
                <circle cx={172} cy={172} r={46} fill="url(#hubSteelV43)" stroke="rgba(255,255,255,0.26)" strokeWidth={2} />
                <circle cx={172} cy={172} r={34} fill="none" stroke="rgba(212,161,56,0.62)" strokeWidth={1.6} />

                <text x={172} y={168} textAnchor="middle" fill="#EFECE5" fontFamily={FONT_MONO} fontSize={13} fontWeight={900}>
                  RTX 3060
                </text>
                <text x={172} y={185} textAnchor="middle" fill={PAL.amber} fontFamily={FONT_MONO} fontSize={11} fontWeight={700}>
                  2400 RPM
                </text>
              </svg>
            </div>

            {/* Physical Archival Ink Stamp */}
            {t >= zeroT ? (
              <div
                style={{
                  border: `5px solid ${PAL.amber}`,
                  outline: `2px solid ${PAL.amber}`,
                  outlineOffset: 4,
                  color: PAL.amber,
                  backgroundColor: 'rgba(212, 161, 56, 0.1)',
                  padding: '12px 34px',
                  fontFamily: FONT_ZH,
                  fontSize: 38,
                  fontWeight: 900,
                  letterSpacing: '0.12em',
                  boxShadow: '0 10px 28px rgba(0,0,0,0.45)',
                  transform: `rotate(-3.5deg) scale(${stampScale.toFixed(4)})`,
                }}
              >
                零云端额度
              </div>
            ) : (
              <div style={{fontFamily: FONT_MONO, fontSize: 16, color: PAL.textMuted, letterSpacing: '0.16em'}}>
                LOCAL ENGINE RUNNING · 0 API CALLS
              </div>
            )}
          </div>
        </div>
      </div>
    </DarkCanvas>
  );
};

/* ==========================================================================
 * SHOT 11 (40.53 -> 43.99s, PAPER): Track 03 — 95% Muted vs Final 5% Flagship
 * ========================================================================== */
const Shot11Lane3Flagship: React.FC<{shot: ShotSpecV43}> = ({shot}) => {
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
      <div style={{position: 'absolute', left: 120, right: 120, top: 108}}>
        <div style={{fontFamily: FONT_MONO, fontSize: 17, color: PAL.crimson, fontWeight: 700, letterSpacing: '0.16em'}}>
          TRACK 03 // PRECISION FLAGSHIP ALLOCATION
        </div>
        <div style={{fontFamily: FONT_ZH, fontSize: 56, fontWeight: 900, color: PAL.paperInk, marginTop: 10}}>
          只有最后 <span style={{color: PAL.crimson, fontFamily: FONT_MONO}}>5%</span> 的硬骨头，才请旗舰出山
        </div>

        <div style={{display: 'grid', gridTemplateColumns: 'repeat(10, 1fr)', gap: 18, marginTop: 48}}>
          {Array.from({length: 20}).map((_, i) => {
            const isLast = i === 19;
            return (
              <div
                key={i}
                style={{
                  height: 124,
                  background: isLast
                    ? 'linear-gradient(155deg, #D84840 0%, #A92D26 100%)'
                    : 'linear-gradient(165deg, #ECE7DC 0%, #DFD9CA 100%)',
                  border: isLast ? `3px solid ${PAL.paperInk}` : '1px solid rgba(26,28,32,0.14)',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  transform: isLast ? `scale(${(1 + pop * 0.14).toFixed(3)})` : 'scale(1)',
                  boxShadow: isLast
                    ? '0 18px 36px rgba(196,59,52,0.34), inset 0 1px 0 rgba(255,255,255,0.35)'
                    : 'inset 0 1px 0 rgba(255,255,255,0.65)',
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
const Shot12OvernightRelay: React.FC<{shot: ShotSpecV43}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const prog = interpolate(t, [shot.t0 + 0.15, shot.t1 - 0.35], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

  return (
    <DarkCanvas videoSrc="assets/relay.mp4" dim={0.82}>
      <div style={{position: 'absolute', left: 108, right: 108, top: 96}}>
        <div style={{display: 'flex', gap: 64, alignItems: 'center'}}>
          <div
            style={{
              width: 820,
              height: 376,
              border: `2px solid ${PAL.amber}`,
              boxShadow: '0 18px 42px rgba(0,0,0,0.58)',
              overflow: 'hidden',
              position: 'relative',
              backgroundColor: '#0A0D12',
            }}
          >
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
            <div style={{fontFamily: FONT_ZH, fontSize: 94, fontWeight: 900, color: PAL.textLight, lineHeight: 1.05, marginTop: 12}}>
              0 中断
            </div>
            <div style={{fontFamily: FONT_ZH, fontSize: 28, color: PAL.textMuted, marginTop: 18, lineHeight: 1.55}}>
              撞上限流，毫秒自动切备用号
              <br />
              一路稳跑至次日 06:00 完赛
            </div>
          </div>
        </div>

        <svg width={1704} height={210} viewBox="0 0 1704 210" style={{marginTop: 28}}>
          <line x1={40} y1={105} x2={1664} y2={105} stroke="rgba(239,236,229,0.2)" strokeWidth={5} />
          <line x1={40} y1={105} x2={40 + Math.min(0.3, prog) * 1624} y2={105} stroke={PAL.crimson} strokeWidth={9} />
          <circle cx={527} cy={105} r={11} fill={PAL.crimson} stroke={PAL.textLight} strokeWidth={3} />
          <text x={527} y={152} textAnchor="middle" fill={PAL.crimson} fontFamily={FONT_MONO} fontSize={20} fontWeight={700}>
            16:57 撞限流
          </text>
          {prog > 0.3 && (
            <>
              <path d="M 527 105 Q 575 46 624 105" fill="none" stroke={PAL.amber} strokeWidth={5} />
              <line x1={624} y1={105} x2={624 + ((prog - 0.3) / 0.7) * 1040} y2={105} stroke={PAL.amber} strokeWidth={9} />
            </>
          )}
          <text x={40} y={152} fill={PAL.textMuted} fontFamily={FONT_MONO} fontSize={19}>12:00 START</text>
          <text x={1664} y={152} textAnchor="end" fill={PAL.amber} fontFamily={FONT_MONO} fontSize={20} fontWeight={700}>06:00 DONE ✓</text>
        </svg>
      </div>
    </DarkCanvas>
  );
};

/* ==========================================================================
 * REBUILT SHOT 13 (47.69 -> 54.02s, DARK): Darkroom Archival Plaque Array + Weathered Crimson Seal
 * ZERO SaaS rounded container box / ZERO Bezier flowchart / ZERO neon glow!
 * ========================================================================== */
const Shot13ClosingStampV43: React.FC<{shot: ShotSpecV43}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = shot.t0 + frame / fps;
  const stampT = shot.stampT ?? 51.273;

  // Intentional zero-drift Cinema Hold after stamp settles
  const isHold = t >= stampT + 0.4;
  const stampLocalF = Math.max(0, (t - stampT) * fps);
  const stampScale =
    t < stampT
      ? 0
      : stampLocalF <= 4
        ? interpolate(stampLocalF, [0, 4], [1.78, 0.96], {extrapolateRight: 'clamp'})
        : 1.0 + dampedSettle((stampLocalF - 4) / fps, 14, 16) * 0.09;
  const stampOpacity = t < stampT ? 0 : Math.min(1, stampLocalF / 2.2);

  const pulsePos = isHold ? 0.72 : ((frame * 0.016) % 1);

  const plaques = [
    {
      code: 'TRACK 01',
      title: '轻量哨兵',
      role: '每 2 小时自动巡检 · 扫网页 / 筛邮箱',
      metric: '24/7 CRON',
      color: PAL.teal,
    },
    {
      code: 'TRACK 02',
      title: '本地 6G 显卡',
      role: '配音 + 700+ 条打标全离线接管',
      metric: '$0 CLOUD',
      color: PAL.amber,
    },
    {
      code: 'TRACK 03',
      title: '旗舰 5% 硬骨头',
      role: '仅攻坚核心架构 · 撞限流自动接力',
      metric: '0 INTERRUPT',
      color: PAL.crimson,
    },
  ];

  return (
    <AbsoluteFill
      style={{
        background:
          'radial-gradient(ellipse 62% 58% at 50% 34%, #1B2028 0%, #0E1116 54%, #06070A 100%)',
        overflow: 'hidden',
      }}
    >
      {/* Subtle darkroom architectural drafting hairlines fading into deep shadow */}
      <AbsoluteFill
        style={{
          opacity: 0.16,
          backgroundImage:
            'linear-gradient(rgba(239,236,229,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(239,236,229,0.06) 1px, transparent 1px)',
          backgroundSize: '64px 64px',
          maskImage: 'radial-gradient(ellipse 66% 62% at 50% 42%, black 18%, transparent 88%)',
        }}
      />

      <div
        style={{
          position: 'absolute',
          left: 140,
          right: 140,
          top: 96,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
        }}
      >
        <div style={{fontFamily: FONT_MONO, fontSize: 15, color: PAL.amber, letterSpacing: '0.28em'}}>
          ARCHIVE DOSSIER // 017-V4.3 · MULTI-TRACK RELAY
        </div>
        <div
          style={{
            fontFamily: FONT_ZH,
            fontSize: 68,
            fontWeight: 900,
            color: PAL.textLight,
            marginTop: 12,
            letterSpacing: '0.025em',
            textShadow: '0 10px 30px rgba(0,0,0,0.75)',
          }}
        >
          下次撞红墙，别再当场熄火了
        </div>

        {/* 3 Heavy Physical Anodized-Metal Archival Plaques (ZERO SaaS rounded box!) */}
        <div style={{display: 'flex', gap: 34, width: 1540, marginTop: 48}}>
          {plaques.map((pl) => (
            <div
              key={pl.code}
              style={{
                flex: 1,
                position: 'relative',
                background: 'linear-gradient(168deg, #21262F 0%, #14181F 58%, #0E1116 100%)',
                borderLeft: `8px solid ${pl.color}`,
                borderTop: '1px solid rgba(255,255,255,0.14)',
                borderRight: '1px solid rgba(255,255,255,0.06)',
                borderBottom: '1px solid rgba(0,0,0,0.85)',
                padding: '28px 30px 26px 30px',
                boxShadow:
                  '0 3px 6px rgba(0,0,0,0.65), 0 24px 48px rgba(0,0,0,0.58), inset 0 1px 0 rgba(255,255,255,0.1)',
              }}
            >
              <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
                <span style={{fontFamily: FONT_MONO, fontSize: 15, fontWeight: 700, color: pl.color, letterSpacing: '0.16em'}}>
                  {pl.code}
                </span>
                <span
                  style={{
                    fontFamily: FONT_MONO,
                    fontSize: 13,
                    fontWeight: 700,
                    color: PAL.textMuted,
                    letterSpacing: '0.12em',
                    padding: '2px 8px',
                    backgroundColor: 'rgba(0,0,0,0.42)',
                    border: '1px solid rgba(255,255,255,0.08)',
                  }}
                >
                  {pl.metric}
                </span>
              </div>
              <div style={{fontFamily: FONT_ZH, fontSize: 36, fontWeight: 900, color: PAL.textLight, marginTop: 16}}>
                {pl.title}
              </div>
              <div style={{fontFamily: FONT_ZH, fontSize: 19, color: PAL.textMuted, marginTop: 12, lineHeight: 1.45}}>
                {pl.role}
              </div>
            </div>
          ))}
        </div>

        {/* Minimalist Engraved Optical Relay Bus Line under the 3 plaques */}
        <svg width={1540} height={44} viewBox="0 0 1540 44" style={{marginTop: 18}}>
          <line x1={24} y1={22} x2={1516} y2={22} stroke="rgba(239,236,229,0.14)" strokeWidth={2} />
          <line x1={24} y1={22} x2={514} y2={22} stroke={PAL.teal} strokeWidth={3} opacity={0.75} />
          <line x1={514} y1={22} x2={1026} y2={22} stroke={PAL.amber} strokeWidth={3} opacity={0.75} />
          <line x1={1026} y1={22} x2={1516} y2={22} stroke={PAL.crimson} strokeWidth={3} opacity={0.75} />
          <circle cx={24 + pulsePos * 1492} cy={22} r={5} fill="#F4F1EA" opacity={0.92} />
          {[24, 514, 1026, 1516].map((nx, idx) => (
            <circle key={idx} cx={nx} cy={22} r={5} fill="#14181F" stroke={idx === 3 ? PAL.amber : '#8C94A2'} strokeWidth={2} />
          ))}
        </svg>

        {/* Authoritative Weathered Physical Crimson Archival Rubber Stamp (ZERO neon glow!) */}
        {t >= stampT && (
          <div style={{marginTop: 26, position: 'relative'}}>
            <svg
              width={760}
              height={150}
              viewBox="0 0 760 150"
              style={{
                overflow: 'visible',
                transform: `rotate(-2.6deg) scale(${stampScale.toFixed(4)})`,
                opacity: stampOpacity,
              }}
            >
              <defs>
                <filter id="inkDistress" filterUnits="objectBoundingBox" x="-5%" y="-10%" width="110%" height="120%">
                  <feTurbulence type="fractalNoise" baseFrequency="0.14" numOctaves={3} seed={71} result="noise" />
                  <feDisplacementMap in="SourceGraphic" in2="noise" scale={2.4} xChannelSelector="R" yChannelSelector="G" />
                </filter>
              </defs>
              <g filter="url(#inkDistress)">
                {/* Outer heavy archival seal frame */}
                <rect x={14} y={14} width={732} height={122} fill="rgba(184, 50, 43, 0.08)" stroke="#C83E37" strokeWidth={7} />
                {/* Inner fine seal frame */}
                <rect x={26} y={26} width={708} height={98} fill="none" stroke="#C83E37" strokeWidth={2.2} strokeOpacity={0.86} />
                {/* Corner archival registration stars/notches */}
                <circle cx={48} cy={75} r={5} fill="#C83E37" opacity={0.88} />
                <circle cx={712} cy={75} r={5} fill="#C83E37" opacity={0.88} />
                <text
                  x={380}
                  y={92}
                  textAnchor="middle"
                  fill="#D64840"
                  fontFamily={FONT_ZH}
                  fontSize={52}
                  fontWeight={900}
                  letterSpacing="0.16em"
                >
                  拆开三条轨 · 错峰接力
                </text>
              </g>
            </svg>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

/* ==========================================================================
 * SHOT ROUTER & OVERLAP TRANSITION ENGINE
 * ========================================================================== */
const renderShotContent = (shot: ShotSpecV43): React.ReactNode => {
  switch (shot.id) {
    case 's0_quota_desk':
      return <Shot0QuotaDesk shot={shot} />;
    case 's1_backup_dispatch':
      return <Shot1BackupDispatch shot={shot} />;
    case 's2_reasoning_dial':
      return <Shot2ReasoningDial shot={shot} />;
    case 's3_montage_crawl':
      return <Shot3MontageCrawlV43 />;
    case 's4_montage_typo':
      return <Shot4MontageTypoV43 />;
    case 's5_montage_choke':
      return <Shot5MontageChokeV43 shot={shot} />;
    case 's6_clipping_burn':
      return <Shot6ClippingBurn shot={shot} />;
    case 's7_architect_scale':
      return <Shot7ArchitectScaleV43 shot={shot} />;
    case 's8_switchboard_split':
      return <Shot8SwitchboardSplit shot={shot} />;
    case 's9_lane1_sentinel':
      return <Shot9Lane1Sentinel />;
    case 's10_lane2_gpu_scope':
      return <Shot10Lane2GpuScopeV43 shot={shot} />;
    case 's11_lane3_flagship_5pct':
      return <Shot11Lane3Flagship shot={shot} />;
    case 's12_overnight_relay':
      return <Shot12OvernightRelay shot={shot} />;
    case 's13_closing_stamp':
    default:
      return <Shot13ClosingStampV43 shot={shot} />;
  }
};

/** Wraps each shot with its incoming V4.3 cinema transition (and outgoing motion when overlapped). */
const TransitionShotWrapper: React.FC<{
  shot: ShotSpecV43;
  shotIndex: number;
  nextShot?: ShotSpecV43;
  baseDurFrames: number;
  children: React.ReactNode;
}> = ({shot, shotIndex, nextShot, baseDurFrames, children}) => {
  const localFrame = useCurrentFrame();
  const trDur = Math.max(0, shot.transitionFrames || 0);

  // Outgoing fly-past / whip-out during the overlap tail when nextShot is z_flythrough or whip
  let node = children;
  if (nextShot && nextShot.transitionFrames > 0) {
    const outDur = nextShot.transitionFrames;
    const outLocalF = localFrame - baseDurFrames;
    if (outLocalF >= 0 && outLocalF <= outDur) {
      if (nextShot.transitionIn === 'z_flythrough') {
        node = (
          <ZAxisFlyThrough mode="out" durationFrames={outDur} outMaxScale={2.65} maxBlurPx={14} frameOverride={outLocalF}>
            {node}
          </ZAxisFlyThrough>
        );
      } else if (
        nextShot.transitionIn === 'whip_left' ||
        nextShot.transitionIn === 'whip_right' ||
        nextShot.transitionIn === 'whip_down' ||
        nextShot.transitionIn === 'whip_up'
      ) {
        const dir =
          nextShot.transitionIn === 'whip_right'
            ? 'right'
            : nextShot.transitionIn === 'whip_down'
              ? 'down'
              : nextShot.transitionIn === 'whip_up'
                ? 'up'
                : 'left';
        node = (
          <WhipPanLayer
            direction={dir}
            inDurationFrames={0}
            outDurationFrames={outDur}
            totalDurationFrames={baseDurFrames + outDur}
            maxBlurPx={26}
            rgbSplitPx={2.4}
            settleOvershootPx={0}
            frameOverride={localFrame}
          >
            {node}
          </WhipPanLayer>
        );
      }
    }
  }

  // Incoming transition wrapper (zero overhead once localFrame >= trDur)
  if (trDur <= 0 || shot.transitionIn === 'cut' || shot.transitionIn === 'kinetic_slam') {
    return <AbsoluteFill>{node}</AbsoluteFill>;
  }

  if (shot.transitionIn === 'paper_rip') {
    const dir =
      shot.transitionDir === 'top-to-bottom'
        ? 'top-to-bottom'
        : shot.transitionDir === 'diagonal'
          ? 'diagonal'
          : 'left-to-right';
    return (
      <PaperRipWipe
        direction={dir}
        durationFrames={trDur}
        seed={137 + shotIndex * 29}
        deckleWidthPx={18}
        shadowOpacity={0.56}
      >
        {node}
      </PaperRipWipe>
    );
  }

  if (
    shot.transitionIn === 'whip_left' ||
    shot.transitionIn === 'whip_right' ||
    shot.transitionIn === 'whip_down' ||
    shot.transitionIn === 'whip_up'
  ) {
    const dir =
      shot.transitionIn === 'whip_right'
        ? 'right'
        : shot.transitionIn === 'whip_down'
          ? 'down'
          : shot.transitionIn === 'whip_up'
            ? 'up'
            : 'left';
    return (
      <WhipPanLayer direction={dir} inDurationFrames={trDur} maxBlurPx={26} rgbSplitPx={2.4} settleOvershootPx={20}>
        {node}
      </WhipPanLayer>
    );
  }

  if (shot.transitionIn === 'z_flythrough') {
    return (
      <ZAxisFlyThrough mode="in" durationFrames={trDur} inStartScale={1.42} maxBlurPx={15}>
        {node}
      </ZAxisFlyThrough>
    );
  }

  if (shot.transitionIn === 'match_iris') {
    // Locked to exact geometric center of s9_lane1_sentinel's left radar dial (502/1920, 510/1080)
    return (
      <IrisFocusWipe
        centerX={0.2615}
        centerY={0.4722}
        durationFrames={trDur}
        ringColor="rgba(212, 161, 56, 0.46)"
      >
        {node}
      </IrisFocusWipe>
    );
  }

  return <AbsoluteFill>{node}</AbsoluteFill>;
};

export const VoxCxy017V43: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;

  const currentShot = TL.shots.find((s) => t >= s.t0 && t < s.t1) ?? TL.shots[TL.shots.length - 1];

  return (
    <AbsoluteFill style={{backgroundColor: PAL.darkBg}}>
      <Audio src={staticFile(TL.audioFile || 'mix_017_vox_v43.wav')} />

      {/* Global physical camera impact recoil rig driven by timeline_v43 impactFrames */}
      <CameraImpactRig
        impactFrames={TL.impactFrames}
        intensity={1.05}
        durationFrames={6}
        flashOpacity={0.1}
        chromaticPulsePx={1.8}
      >
        {/* True 8-12f Overlap Sequence Stack: shot i-1 extends under shot i during transition window */}
        {TL.shots.map((shot, idx) => {
          const from = Math.max(0, Math.round(shot.t0 * fps));
          const end = Math.round(shot.t1 * fps);
          const baseDur = Math.max(1, end - from);
          const nextShot = TL.shots[idx + 1];
          const outOverlap =
            nextShot && nextShot.transitionIn !== 'cut' && nextShot.transitionIn !== 'kinetic_slam'
              ? Math.max(0, nextShot.transitionFrames || 0)
              : 0;
          const totalDur = baseDur + outOverlap;

          return (
            <Sequence key={shot.id} from={from} durationInFrames={totalDur}>
              <TransitionShotWrapper shot={shot} shotIndex={idx} nextShot={nextShot} baseDurFrames={baseDur}>
                {renderShotContent(shot)}
              </TransitionShotWrapper>
            </Sequence>
          );
        })}
      </CameraImpactRig>

      {/* Global 12fps quantized film grain + optical vignette + surface lighting */}
      <FilmAtmosphereOverlay surface={currentShot.surface} cadenceStep={3} />
      <DocumentaryChrome surface={currentShot.surface} />
      <CinemaMicroSubtitle currentShot={currentShot} />
    </AbsoluteFill>
  );
};
