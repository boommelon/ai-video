import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import '../fonts.css';
import {
  CharacterPaddle,
  ComicBall,
  ComicBurst,
  ComicShardsField,
  HalftoneLayer,
  MangaSweatDrop,
  PrintGrainOverlay,
  RansomTiles,
  SlicedScore83,
  SpeedLinesBurst,
  TapeStrip,
} from '../ComicAtoms';
import { C, FONT_CJK, FONT_NUM, clamp, hash01, lerp, popScale, smoothstep } from '../theme';
import simDataRaw from './simData.json';

type SimEvent = {
  t: number;
  type: string;
  score?: number;
  x?: number;
  y?: number;
  color?: string;
  bid?: number;
  combo?: number;
};

type BrickInit = {
  id: number;
  row: number;
  col: number;
  x: number;
  y: number;
  w: number;
  h: number;
  color: string;
  iron: boolean;
};

const sim = simDataRaw as {
  fps: number;
  board_w: number;
  board_h: number;
  ball_r: number;
  paddle_y: number;
  paddle_w: number;
  paddle_h: number;
  bricks_init: BrickInit[];
  missed_t: number;
  iron_collapsed_t: number;
  events: SimEvent[];
  frames: Array<[number, number, number, number, number, string, string]>;
};

const BRICK_HEX: Record<string, string> = {
  yellow: C.YELLOW,
  cobalt: C.COBALT,
  tangerine: C.TANGERINE,
  iron: '#2C2D34',
};

/** Chunky iron-riveted armored brick (unmistakably unbreakable from below!) */
const IronOrSoftBrick: React.FC<{
  b: BrickInit;
  cracks: number;
  shakeY?: number;
  collapseDt?: number; // >=0 when falling down after support bricks vanish!
}> = ({ b, cracks, shakeY = 0, collapseDt = -1 }) => {
  let tx = 0;
  let ty = shakeY;
  let rot = 0;
  let opacity = 1;
  if (collapseDt >= 0) {
    const dir = (b.col - 2) * 1.1;
    tx = dir * collapseDt * 180;
    ty = collapseDt * collapseDt * 1450 - collapseDt * 180;
    rot = dir * collapseDt * 210 + (b.col % 2 ? 1 : -1) * collapseDt * 90;
    opacity = clamp(1 - collapseDt * 0.9, 0, 1);
  }
  const fill = BRICK_HEX[b.color] ?? C.PAPER;
  return (
    <svg
      width={b.w + 18}
      height={b.h + 18}
      style={{
        position: 'absolute',
        left: b.x - 6,
        top: b.y - 6,
        transform: `translate(${tx.toFixed(1)}px, ${ty.toFixed(1)}px) rotate(${rot.toFixed(1)}deg)`,
        transformOrigin: 'center center',
        opacity,
        overflow: 'visible',
      }}
    >
      <rect x={11} y={12} width={b.w} height={b.h} rx={5} fill={C.INK} />
      <rect x={6} y={6} width={b.w} height={b.h} rx={5} fill={fill} stroke={C.INK} strokeWidth={5} />
      {b.iron ? (
        <g>
          {/* Metallic brushed gleam + 4 steel corner rivets = unmistakably armored wall */}
          <polygon
            points={`14,10 ${b.w * 0.34},10 ${b.w * 0.2},58 10,58`}
            fill="#565967"
            opacity={0.55}
          />
          <circle cx={17} cy={17} r={4} fill="#AEB4C2" stroke={C.INK} strokeWidth={2} />
          <circle cx={b.w - 5} cy={17} r={4} fill="#AEB4C2" stroke={C.INK} strokeWidth={2} />
          <circle cx={17} cy={b.h - 5} r={4} fill="#AEB4C2" stroke={C.INK} strokeWidth={2} />
          <circle cx={b.w - 5} cy={b.h - 5} r={4} fill="#AEB4C2" stroke={C.INK} strokeWidth={2} />
          {/* Bold horizontal armor rib */}
          <line x1={26} y1={b.h * 0.5 + 6} x2={b.w - 14} y2={b.h * 0.5 + 6} stroke="#7A7F90" strokeWidth={4} />
        </g>
      ) : (
        <g>
          <rect x={12} y={11} width={b.w - 12} height={13} rx={3} fill={C.WHITE} opacity={0.42} />
          <rect x={9} y={6 + b.h * 0.68} width={b.w - 6} height={b.h * 0.26} fill={C.INK} opacity={0.18} />
        </g>
      )}
      {cracks >= 1 && (
        <path
          d={`M ${6 + b.w * 0.34} ${6 + b.h} L ${6 + b.w * 0.45} ${6 + b.h * 0.46} L ${6 + b.w * 0.36} ${6 + b.h * 0.14}`}
          fill="none"
          stroke={b.iron ? C.YELLOW : C.INK}
          strokeWidth={4}
          strokeLinecap="round"
        />
      )}
      {cracks >= 2 && (
        <path
          d={`M ${6 + b.w * 0.68} ${6 + b.h} L ${6 + b.w * 0.58} ${6 + b.h * 0.44} L ${6 + b.w * 0.74} 10`}
          fill="none"
          stroke={b.iron ? C.YELLOW : C.INK}
          strokeWidth={3.5}
          strokeLinecap="round"
        />
      )}
    </svg>
  );
};

export const B004ClearStory: React.FC = () => {
  const frameIdx = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frameIdx / fps;
  const EPILOGUE_T = 14.3;

  // ---- EPILOGUE (14.30 - 17.50s): Clean, spacious, high-contrast closing poster ----
  if (t >= EPILOGUE_T) {
    const dt = t - EPILOGUE_T;
    const pCard = popScale(dt, 0.32);
    const pL1 = clamp((dt - 0.28) / 0.4, 0, 1.3);
    const pL2 = clamp((dt - 0.85) / 0.45, 0, 1.3);
    const pStamp = popScale(dt - 1.45, 0.28);
    return (
      <AbsoluteFill style={{ backgroundColor: C.CREAM, overflow: 'hidden' }}>
        <HalftoneLayer id="v4-ep-ht" dotColor={C.INK} spacing={28} radius={2.8} opacity={0.08} />
        <div
          style={{
            position: 'absolute',
            right: -120,
            top: -90,
            width: 680,
            height: 540,
            backgroundColor: C.COBALT,
            clipPath: 'polygon(100% 0%, 100% 100%, 0% 52%, 40% 0%)',
          }}
        >
          <HalftoneLayer id="v4-ep-rt" dotColor={C.CYAN} spacing={18} radius={4.5} opacity={0.28} />
        </div>

        {/* Clean taped polaroid: shades paddle chilling above defeated iron rubble */}
        <div
          style={{
            position: 'absolute',
            left: 84,
            top: 235,
            width: 560,
            height: 430,
            backgroundColor: C.PAPER,
            border: `10px solid ${C.INK}`,
            boxShadow: `16px 18px 0 ${C.INK}`,
            transform: `rotate(-4deg) scale(${pCard.toFixed(3)})`,
            padding: 20,
          }}
        >
          <div
            style={{
              position: 'relative',
              width: '100%',
              height: 300,
              backgroundColor: C.YELLOW,
              border: `7px solid ${C.INK}`,
              overflow: 'hidden',
            }}
          >
            <HalftoneLayer id="v4-ep-pol" dotColor={C.TANGERINE} spacing={18} radius={4} opacity={0.22} />
            <div style={{ position: 'absolute', left: 32, top: 215, width: 92, height: 42, backgroundColor: '#2C2D34', border: `5px solid ${C.INK}`, transform: 'rotate(-16deg)' }} />
            <div style={{ position: 'absolute', left: 382, top: 205, width: 96, height: 42, backgroundColor: C.COBALT, border: `5px solid ${C.INK}`, transform: 'rotate(18deg)' }} />
            <div style={{ position: 'absolute', left: 218, top: 232, width: 82, height: 34, backgroundColor: C.TANGERINE, border: `5px solid ${C.INK}`, transform: 'rotate(-6deg)' }} />
            <CharacterPaddle
              cx={260}
              cy={150}
              width={295}
              height={96}
              mood="cool"
              bodyColor={C.PAPER}
              shadesDrop={1}
              t={t}
              rotDeg={-3 + Math.sin(dt * 3) * 1.5}
            />
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 18, padding: '0 6px' }}>
            <span style={{ fontFamily: FONT_CJK, fontWeight: 900, fontSize: 34, color: C.INK }}>挡板：提前收工</span>
            <span style={{ backgroundColor: C.INK, color: C.YELLOW, fontFamily: FONT_NUM, fontWeight: 900, fontSize: 32, padding: '4px 14px' }}>672.6</span>
          </div>
        </div>
        <TapeStrip x={150} y={238} w={145} h={40} rotDeg={-28} />
        <TapeStrip x={590} y={210} w={135} h={38} rotDeg={25} />

        {/* Crossed-out 8.3 scrap */}
        <div style={{ position: 'absolute', left: 695, top: 385, transform: 'rotate(10deg)' }}>
          <span
            style={{
              backgroundColor: C.GREY_SHADOW,
              color: C.INK,
              fontFamily: FONT_NUM,
              fontSize: 64,
              fontWeight: 900,
              padding: '8px 20px',
              border: `7px solid ${C.INK}`,
              boxShadow: `8px 8px 0 ${C.INK}`,
              textDecoration: 'line-through',
              textDecorationThickness: '10px',
              textDecorationColor: C.RED_STAMP,
            }}
          >
            8.3
          </span>
        </div>

        {/* Clean crystal-clear 2-line punchline inside 9:16 safe zone */}
        <div style={{ position: 'absolute', left: 64, top: 790, transform: 'rotate(-1.8deg)' }}>
          <RansomTiles
            text="硬撞一百次"
            size={84}
            seed={19}
            gap={10}
            tiltRange={5}
            shadowOffset={10}
            enterProgress={pL1}
            palette={[
              { bg: C.PAPER, fg: C.INK },
              { bg: C.PAPER, fg: C.INK },
              { bg: C.INK, fg: C.PAPER },
              { bg: C.PAPER, fg: C.INK },
              { bg: C.PAPER, fg: C.INK },
            ]}
          />
        </div>
        <div style={{ position: 'absolute', left: 225, top: 922, transform: 'rotate(1.8deg)' }}>
          <RansomTiles
            text="拿个 8.3"
            size={86}
            seed={29}
            gap={11}
            tiltRange={6}
            shadowOffset={10}
            enterProgress={clamp(pL1 - 0.25, 0, 1.3)}
            palette={[
              { bg: C.GREY_SHADOW, fg: C.INK },
              { bg: C.GREY_SHADOW, fg: C.INK },
              { bg: C.TANGERINE, fg: C.PAPER },
              { bg: C.INK, fg: C.YELLOW },
              { bg: C.TANGERINE, fg: C.PAPER },
            ]}
          />
        </div>

        <svg width={1080} height={80} style={{ position: 'absolute', left: 0, top: 1052, pointerEvents: 'none' }}>
          <line x1={68} y1={42} x2={845} y2={20} stroke={C.INK} strokeWidth={11} strokeDasharray="34 18" />
        </svg>

        <div style={{ position: 'absolute', left: 62, top: 1130, transform: 'rotate(-1.4deg)' }}>
          <RansomTiles
            text="找准一条缝"
            size={88}
            seed={39}
            gap={10}
            tiltRange={5}
            shadowOffset={11}
            enterProgress={pL2}
            palette={[
              { bg: C.YELLOW, fg: C.INK },
              { bg: C.YELLOW, fg: C.INK },
              { bg: C.COBALT, fg: C.PAPER },
              { bg: C.YELLOW, fg: C.INK },
              { bg: C.COBALT, fg: C.PAPER },
            ]}
          />
        </div>
        <div style={{ position: 'absolute', left: 106, top: 1268, transform: 'rotate(1.6deg)' }}>
          <RansomTiles
            text="墙会自己塌"
            size={90}
            seed={49}
            gap={10}
            tiltRange={5}
            shadowOffset={11}
            enterProgress={clamp(pL2 - 0.22, 0, 1.3)}
            palette={[
              { bg: C.TANGERINE, fg: C.PAPER },
              { bg: C.INK, fg: C.YELLOW },
              { bg: C.TANGERINE, fg: C.PAPER },
              { bg: C.INK, fg: C.YELLOW },
              { bg: C.TANGERINE, fg: C.PAPER },
            ]}
          />
        </div>

        <div
          style={{
            position: 'absolute',
            left: 655,
            top: 1398,
            transform: `rotate(-10deg) scale(${(pStamp * (1 + Math.max(0, 1 - pStamp) * 0.55)).toFixed(3)})`,
            opacity: pStamp > 0.02 ? 1 : 0,
            backgroundColor: C.PAPER,
            border: `8px solid ${C.RED_STAMP}`,
            boxShadow: `8px 8px 0 ${C.INK}`,
            padding: '8px 20px',
            textAlign: 'center',
          }}
        >
          <div style={{ fontFamily: FONT_CJK, fontWeight: 900, fontSize: 42, color: C.RED_STAMP, lineHeight: 1.0 }}>收工!</div>
          <div style={{ fontFamily: FONT_CJK, fontWeight: 900, fontSize: 22, color: C.INK, marginTop: 4 }}>别贴墙打</div>
        </div>
        <PrintGrainOverlay opacity={0.07} />
      </AbsoluteFill>
    );
  }

  // ---- MAIN UNIFIED, CRYSTAL-CLEAR, REAL-PHYSICS BREAKOUT STAGE (0.00 - 14.30s) ----
  const safeF = Math.min(frameIdx, sim.frames.length - 1);
  const [bx, by, px, score, phase, aliveMask, cracksStr] = sim.frames[safeF];
  const collapsed = sim.iron_collapsed_t !== null && t >= sim.iron_collapsed_t;
  const collapseDt = collapsed ? t - sim.iron_collapsed_t : -1;

  // Recent iron clang / brick pop impulses for tactile comic feedback
  let recentClang: SimEvent | null = null;
  let recentPop: SimEvent | null = null;
  const activePops: Array<{ ev: SimEvent; dt: number }> = [];
  for (const ev of sim.events) {
    const d = t - ev.t;
    if (d < 0 || d > 0.75) continue;
    if (ev.type === 'iron_clang' && d < 0.28) recentClang = ev;
    if (ev.type === 'brick_pop') {
      activePops.push({ ev, dt: d });
      if (!recentPop || ev.t > recentPop.t) recentPop = ev;
    }
  }
  const clangAmt = recentClang ? Math.exp(-(t - recentClang.t) * 14) : 0;
  const popAmt = recentPop ? Math.exp(-(t - recentPop.t) * 12) : 0;
  const boomAmt = collapsed ? Math.exp(-collapseDt * 5.0) : 0;
  const shakeX = Math.sin(t * 110) * (clangAmt * 8 + boomAmt * 16);
  const shakeY = Math.cos(t * 95) * (clangAmt * 7 + boomAmt * 14);

  // Brief graphic negative flash on key story turns (5.20s freeze & 7.20s drop!)
  const slashFlash = Math.abs(t - 5.2) < 0.035 || Math.abs(t - 7.2) < 0.035;

  // Mood transitions strictly driven by real story act!
  const paddleMood: 'panicked' | 'shocked' | 'cool' =
    phase === 1
      ? t >= (sim.missed_t ?? 5.1)
        ? 'shocked'
        : 'panicked'
      : phase === 2
        ? 'shocked'
        : 'cool';
  const shadesDrop = phase === 3 ? smoothstep(7.2, 7.62, t) : 0;

  // ONE clean calm narrative caption at a time (NO cluttered sticker storm!)
  let caption = '正面硬撞，死磕底墙';
  let capBg = C.TANGERINE;
  let capFg = C.PAPER;
  if (t >= 2.5 && t < 5.2) {
    caption = '累冒烟了，还是 8.3';
    capBg = C.RED_STAMP;
  } else if (t >= 5.2 && t < 7.2) {
    caption = '停！看旁边那条缝 →';
    capBg = C.YELLOW;
    capFg = C.INK;
  } else if (t >= 7.2 && t < 10.2) {
    caption = '绕到墙后，它自己开拆';
    capBg = C.COBALT;
  } else if (t >= 10.2 && t < 12.4) {
    caption = '挡板躺平，连击清屏！';
    capBg = C.COBALT;
  } else if (t >= 12.4) {
    caption = '整面硬墙，自己塌了！';
    capBg = C.YELLOW;
    capFg = C.INK;
  }

  // Board backdrop shifts mood cleanly per act while staying the EXACT same unmistakable room!
  const roomBg = phase === 1 ? C.CREAM : phase === 2 ? '#1E1A22' : C.COBALT;
  const pageBg = phase === 1 ? '#FFE4D8' : phase === 2 ? C.INK : phase === 3 && collapsed ? C.YELLOW : '#FFF2B8';
  const boardX = 86;
  const boardY = 305;
  const arrowDraw = phase === 2 ? clamp((t - 5.55) / 0.85, 0, 1) : 0;
  const sliceSplit = phase === 2 ? clamp((t - 5.35) / 0.65, 0, 1) : 0;

  // Motion trail from real past frames!
  const trail: Array<{ x: number; y: number }> = [];
  if (phase !== 2) {
    for (let k = 1; k <= 5; k++) {
      const pf = sim.frames[Math.max(0, safeF - k * 2)];
      if (pf && pf[4] === phase) trail.push({ x: pf[0], y: pf[1] });
    }
  }

  return (
    <AbsoluteFill
      style={{
        backgroundColor: pageBg,
        overflow: 'hidden',
        filter: slashFlash ? 'invert(1)' : undefined,
      }}
    >
      <HalftoneLayer
        id="v4-page-ht"
        dotColor={phase === 1 ? C.TANGERINE : phase === 2 ? C.YELLOW : C.COBALT}
        spacing={24}
        radius={4.0}
        opacity={phase === 2 ? 0.14 : 0.22}
      />

      {/* 1. ONE CLEAN SINGLE-LINE STORY CAPTION (top safe lane, zero dashboard jargon!) */}
      <div
        style={{
          position: 'absolute',
          left: 86,
          top: 146,
          width: 820,
          display: 'flex',
          justifyContent: 'center',
          transform: `rotate(${phase === 2 ? -2.2 : phase === 3 ? 1.4 : -1.2}deg)`,
        }}
      >
        <div
          style={{
            backgroundColor: capBg,
            color: capFg,
            fontFamily: FONT_CJK,
            fontWeight: 900,
            fontSize: 54,
            letterSpacing: 3,
            padding: '18px 40px',
            border: `8px solid ${C.INK}`,
            boxShadow: `11px 11px 0 ${C.INK}`,
            whiteSpace: 'nowrap',
          }}
        >
          {caption}
        </div>
      </div>

      {/* 2. THE ONE UNMISTAKABLE, REAL-PHYSICS BREAKOUT BOARD (820x980) */}
      <div
        style={{
          position: 'absolute',
          left: boardX + shakeX,
          top: boardY + shakeY,
          width: sim.board_w,
          height: sim.board_h,
          backgroundColor: roomBg,
          border: `11px solid ${C.INK}`,
          boxShadow: `18px 18px 0 ${C.INK}`,
          overflow: 'hidden',
        }}
      >
        <HalftoneLayer
          id="v4-room-ht"
          dotColor={phase === 1 ? C.INK : phase === 2 ? C.YELLOW : C.CYAN}
          spacing={24}
          radius={3.2}
          opacity={phase === 1 ? 0.08 : phase === 2 ? 0.07 : 0.18}
        />

        {/* Radiating speedlines during climax collapse only (keeps Act 1/2 super readable!) */}
        {collapsed && (
          <SpeedLinesBurst cx={328} cy={364} count={40} color={C.YELLOW} innerR={160} outerR={950} seed={81} wobble={t * 22} opacity={0.45} />
        )}

        {/* RIGHT OPEN GAP ('缝') — unmistakable vertical lane! */}
        <div
          style={{
            position: 'absolute',
            left: 634,
            top: 16,
            width: 170,
            height: 540,
            backgroundColor: phase === 2 ? C.YELLOW : phase === 3 ? '#FFE45E' : C.YELLOW,
            opacity: phase === 2 ? 0.36 + Math.sin(t * 14) * 0.12 : phase === 3 ? 0.24 : 0.14,
            border: `5px dashed ${phase === 2 ? C.YELLOW : C.INK}`,
          }}
        />
        {/* Clean vertical chevron label inside the gap (z-indexed crisp above dashed arrow!) */}
        <div
          style={{
            position: 'absolute',
            left: 690,
            top: 230,
            zIndex: 5,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: 10,
            opacity: phase === 2 ? 1 : phase === 3 ? 0.78 : 0.45,
          }}
        >
          <span style={{ fontFamily: FONT_CJK, fontWeight: 900, fontSize: 44, color: phase === 2 ? C.YELLOW : C.INK }}>↑</span>
          <span
            style={{
              backgroundColor: phase === 2 ? C.YELLOW : C.PAPER,
              color: C.INK,
              border: `5px solid ${C.INK}`,
              padding: '6px 12px',
              fontFamily: FONT_CJK,
              fontWeight: 900,
              fontSize: 38,
            }}
          >
            缝
          </span>
          <span style={{ fontFamily: FONT_CJK, fontWeight: 900, fontSize: 44, color: phase === 2 ? C.YELLOW : C.INK }}>↑</span>
        </div>

        {/* Clean '硬墙 · 正面砸不开' badge positioned clearly BELOW clang sparks during Act 1 ONLY! */}
        {phase === 1 && !collapsed && (
          <div
            style={{
              position: 'absolute',
              left: 34,
              top: 525,
              backgroundColor: '#2C2D34',
              color: C.YELLOW,
              border: `4px solid ${C.INK}`,
              padding: '5px 14px',
              fontSize: 28,
              fontWeight: 900,
              zIndex: 2,
            }}
          >
            硬墙 · 正面砸不开
          </div>
        )}

        {/* All 20 bricks (real alive/cracked state from simData.json!) */}
        {sim.bricks_init.map((b) => {
          const isAlive = aliveMask[b.id] === '1';
          const cr = parseInt(cracksStr[b.id] || '0', 10);
          if (!isAlive) {
            // Render falling iron blocks during collapse boom!
            if (b.iron && collapsed && collapseDt < 1.35) {
              return <IronOrSoftBrick key={b.id} b={b} cracks={2} collapseDt={collapseDt} />;
            }
            return null;
          }
          const shY = b.iron && recentClang && recentClang.bid === b.id ? clangAmt * -10 : 0;
          return <IronOrSoftBrick key={b.id} b={b} cracks={cr} shakeY={shY} />;
        })}

        {/* Active brick-shatter shards + crisp floating +40 pops right where each brick broke! */}
        {activePops.map(({ ev, dt: pdt }, idx) => (
          <React.Fragment key={`${ev.bid}-${idx}`}>
            <svg width={sim.board_w} height={sim.board_h} style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}>
              {[0, 1, 2, 3, 4, 5].map((k) => {
                const a = hash01((ev.bid ?? 0) * 19 + k * 5.1) * Math.PI * 2;
                const d = (45 + hash01(k * 7.3) * 105) * Math.pow(pdt * 1.4, 0.7);
                const sx = (ev.x ?? 0) + Math.cos(a) * d;
                const sy = (ev.y ?? 0) + Math.sin(a) * d + pdt * pdt * 260;
                const sz = 16 + (k % 3) * 6;
                return (
                  <polygon
                    key={k}
                    points={`${sx},${sy - sz} ${sx + sz},${sy + sz * 0.6} ${sx - sz},${sy + sz * 0.4}`}
                    fill={BRICK_HEX[ev.color ?? 'yellow'] ?? C.YELLOW}
                    stroke={C.INK}
                    strokeWidth={3.5}
                    opacity={clamp(1 - pdt * 1.45, 0, 1)}
                  />
                );
              })}
            </svg>
            <div
              style={{
                position: 'absolute',
                left: (ev.x ?? 0) - 42,
                top: (ev.y ?? 0) - 34 - pdt * 68,
                fontFamily: FONT_NUM,
                fontSize: 38,
                fontWeight: 900,
                color: C.YELLOW,
                textShadow: `3px 3px 0 ${C.INK}, -2px -2px 0 ${C.INK}`,
                opacity: clamp(1 - pdt * 1.3, 0, 1),
              }}
            >
              +40
            </div>
          </React.Fragment>
        ))}

        {/* Act 1 exact metallic clang spark at contact point! */}
        {recentClang && (
          <ComicBurst
            text="铛!"
            cx={clamp(recentClang.x ?? 300, 95, 620)}
            cy={clamp((recentClang.y ?? 430) + 28, 390, 560)}
            radius={62}
            fill={C.YELLOW}
            rotDeg={-10}
            fontSize={36}
            scale={popScale(t - recentClang.t, 0.16)}
            seed={Math.round(recentClang.t * 10)}
            strokeWidth={5}
          />
        )}

        {/* ACT 2 SPOTLIGHT: Clean animated curved arrow shooting straight up the RIGHT GAP! */}
        {phase === 2 && (
          <svg width={sim.board_w} height={sim.board_h} style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}>
            <path
              d="M 410 830 Q 670 810 718 600 L 718 92 L 320 92"
              fill="none"
              stroke={C.INK}
              strokeWidth={22}
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeDasharray="34 20"
              strokeDashoffset={1500 * (1 - arrowDraw)}
            />
            <path
              d="M 410 830 Q 670 810 718 600 L 718 92 L 320 92"
              fill="none"
              stroke={C.YELLOW}
              strokeWidth={11}
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeDasharray="34 20"
              strokeDashoffset={1500 * (1 - arrowDraw)}
            />
            {arrowDraw > 0.88 && (
              <polygon points="295,92 342,66 342,118" fill={C.YELLOW} stroke={C.INK} strokeWidth={6} />
            )}
          </svg>
        )}

        {/* Act 2: Clean cleaved 8.3 inside spotlight — crisp dark backdrop, zero overlap */}
        {phase === 2 && (
          <div style={{ position: 'absolute', left: 10, top: 470, transform: 'scale(0.76)', transformOrigin: 'left top', zIndex: 4 }}>
            <SlicedScore83 cx={330} cy={175} splitProgress={sliceSplit * 0.65} size={220} />
          </div>
        )}

        {/* Real motion trail dots behind the ball */}
        {trail.map((pt, i) => (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: pt.x - (16 - i * 2.5),
              top: pt.y - (16 - i * 2.5),
              width: (16 - i * 2.5) * 2,
              height: (16 - i * 2.5) * 2,
              borderRadius: '50%',
              backgroundColor: phase === 3 ? C.YELLOW : C.TANGERINE,
              border: `3px solid ${C.INK}`,
              opacity: 0.65 - i * 0.11,
            }}
          />
        ))}

        {/* The ONE real comic ball! */}
        <ComicBall
          cx={bx}
          cy={by}
          r={sim.ball_r + 4}
          fill={phase === 3 ? C.YELLOW : C.PAPER}
          stretchX={1 + (clangAmt + popAmt) * 0.25}
          stretchY={1 - (clangAmt + popAmt) * 0.18}
        />

        {/* Hero expressive Character Paddle! */}
        <CharacterPaddle
          cx={px}
          cy={sim.paddle_y}
          width={sim.paddle_w + 18}
          height={sim.paddle_h + 18}
          mood={paddleMood}
          shadesDrop={shadesDrop}
          t={t}
          rotDeg={phase === 1 ? Math.sin(t * 15) * 3.5 : 0}
        />

        {/* Sweat drops ONLY during Act 1 blind grind */}
        {phase === 1 && (
          <>
            <MangaSweatDrop x={clamp(px + 108, 40, 780)} y={sim.paddle_y - 45 - ((t * 95) % 34)} size={32} rotDeg={22} />
            <MangaSweatDrop x={clamp(px - 108, 40, 780)} y={sim.paddle_y - 38 - (((t + 0.2) * 85) % 30)} size={28} rotDeg={-24} />
          </>
        )}

        {/* Miss-fail '!?' */}
        {phase === 1 && t >= (sim.missed_t ?? 5.1) && (
          <ComicBurst
            text="!?"
            cx={clamp(px + 90, 140, 680)}
            cy={sim.paddle_y - 115}
            radius={82}
            fill={C.YELLOW}
            textColor={C.RED_STAMP}
            rotDeg={12}
            fontSize={72}
            fontFamily={FONT_NUM}
            scale={popScale(t - sim.missed_t, 0.18)}
            seed={44}
          />
        )}

        {/* Grand BOOM! + confetti when unsupported iron row finally collapses! */}
        {collapsed && (
          <>
            <ComicShardsField cx={330} cy={360} progress={clamp(collapseDt * 1.1, 0.1, 1.2)} count={26} seed={909} spread={500} />
            <ComicBurst
              text="BOOM!"
              subText="全自动清屏"
              cx={410}
              cy={515}
              radius={142}
              fill={C.YELLOW}
              textColor={C.INK}
              rotDeg={-7}
              fontSize={72}
              fontFamily={FONT_NUM}
              scale={popScale(collapseDt, 0.25)}
              seed={777}
            />
          </>
        )}
      </div>

      {/* 3. ONE CLEAN BOTTOM SCORE READOUT (inside 9:16 safe zone, ZERO 'SCORE PTS' jargon!) */}
      <div
        style={{
          position: 'absolute',
          left: 86,
          top: 1338,
          width: 820,
          height: 158,
          backgroundColor: C.PAPER,
          border: `9px solid ${C.INK}`,
          boxShadow: `14px 14px 0 ${C.INK}`,
          transform: `rotate(${phase === 3 ? -1.4 : 1.6}deg) scale(${(1 + popAmt * 0.05 + boomAmt * 0.09).toFixed(3)})`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '0 40px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
          <span
            style={{
              backgroundColor: phase <= 2 && score >= 8.3 ? C.RED_STAMP : phase === 3 ? C.COBALT : C.INK,
              color: C.PAPER,
              fontFamily: FONT_CJK,
              fontWeight: 900,
              fontSize: 38,
              padding: '8px 20px',
              border: `5px solid ${C.INK}`,
            }}
          >
            {phase <= 2 && score >= 8.3 ? '卡死' : phase === 3 ? (collapsed ? '通关!' : score > 8.4 ? '飙升' : '起飞!') : '得分'}
          </span>
          {phase === 3 && score > 8.4 && (
            <span style={{ fontFamily: FONT_NUM, fontWeight: 900, fontSize: 40, color: C.TANGERINE }}>
              ×{(score / 8.3).toFixed(0)}
            </span>
          )}
        </div>

        <RansomTiles
          text={score.toFixed(1)}
          size={92}
          seed={60}
          fontFamily={FONT_NUM}
          gap={8}
          tiltRange={5}
          shadowOffset={8}
          palette={
            phase === 3
              ? [
                  { bg: C.COBALT, fg: C.PAPER },
                  { bg: C.YELLOW, fg: C.INK },
                  { bg: C.TANGERINE, fg: C.PAPER },
                  { bg: C.INK, fg: C.YELLOW },
                ]
              : [
                  { bg: C.TANGERINE, fg: C.PAPER },
                  { bg: C.PAPER, fg: C.INK },
                  { bg: C.INK, fg: C.YELLOW },
                ]
          }
        />
      </div>

      <PrintGrainOverlay opacity={0.07} />
    </AbsoluteFill>
  );
};
