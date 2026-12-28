import React from 'react';
import {
  CharacterPaddle,
  ComicBurst,
  ComicShardsField,
  HalftoneLayer,
  RansomTiles,
  TapeStrip,
} from '../ComicAtoms';
import { FINAL_CLEAR_TIME } from '../physicsEvents';
import { C, FONT_CJK, FONT_NUM, clamp, popScale } from '../theme';

/**
 * SHOT 07 (15.9375 - 19.50s):
 * Layout: Asymmetric Pop-Zine Closing Poster Spread!
 * Strictly respects 9:16 safe zones (all hero text & stamp inside x:[62, 886], y:[180, 1480]).
 * Upper-left: taped polaroid snapshot of cool shades-wearing paddle chilling over colorful rubble.
 * Upper-right: crossed-out 8.3 scrap + tilted yellow '×81' ticket stub.
 * Lower-center: bold cut-paper ransom headline (ZERO frosted glass box!):
 *   '硬撞一百次，拿个 8.3'
 *   '找准一条缝，墙会自己塌'
 * Bottom-right-of-safe-zone: slamming vermilion stamp '收工! / 别贴墙打'
 */
export const Shot07ZineEpilogue: React.FC<{ t: number }> = ({ t }) => {
  const dt = clamp(t - FINAL_CLEAR_TIME, 0, 4.0);
  const flash = dt < 0.045;
  const pCard = popScale(dt - 0.05, 0.36);
  const pLine1 = clamp((dt - 0.32) / 0.45, 0, 1.3);
  const pLine2 = clamp((dt - 0.85) / 0.5, 0, 1.3);
  const pStamp = popScale(dt - 1.55, 0.28);

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        backgroundColor: C.CREAM,
        overflow: 'hidden',
        filter: flash ? 'invert(1)' : undefined,
      }}
    >
      {/* Clean warm print-paper background with subtle diagonal cobalt band peeking top-right */}
      <HalftoneLayer id="s7-bg-ht" dotColor={C.INK} spacing={28} radius={2.8} opacity={0.09} />
      <div
        style={{
          position: 'absolute',
          right: -120,
          top: -90,
          width: 720,
          height: 620,
          backgroundColor: C.COBALT,
          clipPath: 'polygon(100% 0%, 100% 100%, 0% 48%, 35% 0%)',
        }}
      >
        <HalftoneLayer id="s7-rt-ht" dotColor={C.CYAN} spacing={18} radius={4.5} opacity={0.28} />
      </div>

      {/* Gentle celebratory floating confetti fragments */}
      <ComicShardsField
        cx={490}
        cy={560}
        progress={0.85 + dt * 0.04}
        count={18}
        seed={412}
        colors={[C.TANGERINE, C.YELLOW, C.COBALT, C.CYAN, C.CORAL]}
        spread={540}
      />

      {/* UPPER-LEFT TAPED COMIC POLAROID: Cool shades paddle lounging in victory! */}
      <div
        style={{
          position: 'absolute',
          left: 68,
          top: 235,
          width: 540,
          height: 445,
          backgroundColor: C.PAPER,
          border: `10px solid ${C.INK}`,
          boxShadow: `16px 18px 0 ${C.INK}`,
          transform: `rotate(-5.2deg) scale(${pCard.toFixed(3)})`,
          padding: 20,
        }}
      >
        <div
          style={{
            position: 'relative',
            width: '100%',
            height: 318,
            backgroundColor: C.YELLOW,
            border: `7px solid ${C.INK}`,
            overflow: 'hidden',
          }}
        >
          <HalftoneLayer id="s7-pol-ht" dotColor={C.TANGERINE} spacing={18} radius={4} opacity={0.22} />
          {/* Little colorful scattered brick confetti underneath */}
          <div style={{ position: 'absolute', left: 32, top: 230, width: 88, height: 42, backgroundColor: C.COBALT, border: `5px solid ${C.INK}`, transform: 'rotate(-14deg)' }} />
          <div style={{ position: 'absolute', left: 380, top: 220, width: 92, height: 42, backgroundColor: C.TANGERINE, border: `5px solid ${C.INK}`, transform: 'rotate(18deg)' }} />
          <div style={{ position: 'absolute', left: 215, top: 248, width: 78, height: 34, backgroundColor: C.CORAL, border: `5px solid ${C.INK}`, transform: 'rotate(-6deg)' }} />

          <CharacterPaddle
            cx={245}
            cy={158}
            width={295}
            height={98}
            mood="cool"
            bodyColor={C.PAPER}
            shadesDrop={1}
            t={t}
            rotDeg={-3 + Math.sin(dt * 3) * 1.5}
          />
        </div>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            marginTop: 18,
            padding: '0 6px',
          }}
        >
          <span style={{ fontFamily: FONT_CJK, fontWeight: 900, fontSize: 34, color: C.INK }}>
            挡板：轻松下班
          </span>
          <span
            style={{
              backgroundColor: C.INK,
              color: C.YELLOW,
              fontFamily: FONT_NUM,
              fontWeight: 900,
              fontSize: 32,
              padding: '4px 14px',
            }}
          >
            ×81
          </span>
        </div>
      </div>
      <TapeStrip x={135} y={240} w={150} h={42} rotDeg={-30} />
      <TapeStrip x={555} y={208} w={140} h={40} rotDeg={26} />

      {/* UPPER-RIGHT: Old crossed-out 8.3 vs exploding 672.6 badge */}
      <div
        style={{
          position: 'absolute',
          left: 655,
          top: 300,
          transform: 'rotate(8deg)',
        }}
      >
        <div
          style={{
            backgroundColor: C.GREY_SHADOW,
            color: C.INK,
            fontFamily: FONT_NUM,
            fontSize: 66,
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
        </div>
      </div>

      <ComicBurst
        text="672.6"
        subText="全自动清屏"
        cx={722}
        cy={560}
        radius={108}
        fill={C.TANGERINE}
        textColor={C.PAPER}
        rotDeg={-8}
        fontSize={52}
        fontFamily={FONT_NUM}
        scale={popScale(dt - 0.18, 0.32)}
        seed={515}
      />

      {/* CENTER-LOWER ASYMMETRIC RANSOM-NOTE HEADLINE (100% zero overlap, inside safe zone x<=890, y<=1520!) */}
      <div style={{ position: 'absolute', left: 64, top: 775, transform: 'rotate(-2deg)' }}>
        <RansomTiles
          text="硬撞一百次"
          size={82}
          seed={19}
          gap={10}
          tiltRange={6}
          shadowOffset={10}
          enterProgress={pLine1}
          palette={[
            { bg: C.PAPER, fg: C.INK },
            { bg: C.PAPER, fg: C.INK },
            { bg: C.INK, fg: C.PAPER },
            { bg: C.PAPER, fg: C.INK },
            { bg: C.PAPER, fg: C.INK },
          ]}
        />
      </div>

      <div style={{ position: 'absolute', left: 225, top: 905, transform: 'rotate(2.2deg)' }}>
        <RansomTiles
          text="拿个 8.3"
          size={86}
          seed={29}
          gap={11}
          tiltRange={7}
          shadowOffset={10}
          enterProgress={clamp(pLine1 - 0.25, 0, 1.3)}
          palette={[
            { bg: C.GREY_SHADOW, fg: C.INK },
            { bg: C.GREY_SHADOW, fg: C.INK },
            { bg: C.TANGERINE, fg: C.PAPER },
            { bg: C.INK, fg: C.YELLOW },
            { bg: C.TANGERINE, fg: C.PAPER },
          ]}
        />
      </div>

      {/* Bold jagged divider slash separating setup vs punchline! */}
      <svg width={1080} height={90} style={{ position: 'absolute', left: 0, top: 1030, pointerEvents: 'none' }}>
        <line x1={66} y1={48} x2={845} y2={22} stroke={C.INK} strokeWidth={12} strokeDasharray="34 18" strokeLinecap="square" />
      </svg>

      <div style={{ position: 'absolute', left: 62, top: 1110, transform: 'rotate(-1.5deg)' }}>
        <RansomTiles
          text="找准一条缝"
          size={88}
          seed={39}
          gap={10}
          tiltRange={6}
          shadowOffset={11}
          enterProgress={pLine2}
          palette={[
            { bg: C.YELLOW, fg: C.INK },
            { bg: C.YELLOW, fg: C.INK },
            { bg: C.COBALT, fg: C.PAPER },
            { bg: C.YELLOW, fg: C.INK },
            { bg: C.COBALT, fg: C.PAPER },
          ]}
        />
      </div>

      <div style={{ position: 'absolute', left: 106, top: 1248, transform: 'rotate(1.6deg)' }}>
        <RansomTiles
          text="墙会自己塌"
          size={90}
          seed={49}
          gap={10}
          tiltRange={6}
          shadowOffset={11}
          enterProgress={clamp(pLine2 - 0.22, 0, 1.3)}
          palette={[
            { bg: C.TANGERINE, fg: C.PAPER },
            { bg: C.INK, fg: C.YELLOW },
            { bg: C.TANGERINE, fg: C.PAPER },
            { bg: C.INK, fg: C.YELLOW },
            { bg: C.TANGERINE, fg: C.PAPER },
          ]}
        />
      </div>

      {/* Tactile industrial comic stamp slam — cleanly tucked below '塌' with zero overlap & inside safe zone! */}
      <div
        style={{
          position: 'absolute',
          left: 655,
          top: 1388,
          transform: `rotate(-11deg) scale(${(pStamp * (1 + Math.max(0, 1 - pStamp) * 0.65)).toFixed(3)})`,
          opacity: pStamp > 0.02 ? 1 : 0,
          backgroundColor: C.PAPER,
          border: `8px solid ${C.RED_STAMP}`,
          boxShadow: `8px 8px 0 ${C.INK}`,
          padding: '8px 20px',
          textAlign: 'center',
        }}
      >
        <div style={{ fontFamily: FONT_CJK, fontWeight: 900, fontSize: 42, color: C.RED_STAMP, lineHeight: 1.0 }}>
          收工!
        </div>
        <div style={{ fontFamily: FONT_CJK, fontWeight: 900, fontSize: 22, color: C.INK, marginTop: 4 }}>
          别贴墙打
        </div>
      </div>
    </div>
  );
};
