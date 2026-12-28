import React from 'react';
import {
  CharacterPaddle,
  ComicBall,
  ComicBrick,
  ComicBurst,
  HalftoneLayer,
  RansomTiles,
  TelopTag,
} from '../ComicAtoms';
import { DROP_TIME, getBeatPulse, getScoreAt } from '../physicsEvents';
import { C, FONT_NUM, clamp, lerp, popScale, smoothstep } from '../theme';

/**
 * SHOT 04 (6.5625 - 10.3125s):
 * Layout: Asymmetric RIGHT-SHIFTED cobalt comic arena tilted +4.2deg!
 * On the LEFT sits a bold vertical cream/yellow manga gutter strip with a giant
 * hand-drawn arrow pointing straight UP into the open RIGHT seam ('缝在这↗').
 * Shades drop smoothly onto the cool paddle at 6.65-7.15s! ZERO header bar!
 */
export const Shot04GapForesight: React.FC<{ t: number }> = ({ t }) => {
  const dt = t - DROP_TIME;
  const beat = getBeatPulse(t, 4.5);
  const shadesDrop = smoothstep(6.62, 7.12, t);
  const score = getScoreAt(t);
  const flash = dt >= 0 && dt < 0.04;

  // Ball traces the clever 3-bounce curve UP through the RIGHT side seam!
  const u = clamp(dt / 3.45, 0, 1);
  let bx = 260;
  let by = 780;
  if (u < 0.34) {
    const k = u / 0.34;
    bx = lerp(240, 620, k);
    by = lerp(740, 860, k);
  } else if (u < 0.7) {
    const k = (u - 0.34) / 0.36;
    bx = lerp(620, 665, k);
    by = lerp(860, 120, k);
  } else {
    const k = (u - 0.7) / 0.3;
    bx = lerp(665, 290, k);
    by = lerp(120, 155, k);
  }
  const enteredRoof = u >= 0.62;
  const dashDraw = clamp(dt / 0.9, 0, 1);

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        backgroundColor: C.YELLOW,
        overflow: 'hidden',
        filter: flash ? 'invert(1)' : undefined,
      }}
    >
      {/* Yellow pop-print Ben-Day background */}
      <HalftoneLayer id="s4-bg-ht" dotColor={C.TANGERINE} spacing={24} radius={4} opacity={0.22} />

      {/* LEFT VERTICAL MANGA GUTTER STRIP (totally breaks symmetry!) */}
      <div
        style={{
          position: 'absolute',
          left: 26,
          top: 150,
          width: 170,
          height: 1290,
          backgroundColor: C.PAPER,
          border: `9px solid ${C.INK}`,
          boxShadow: `12px 12px 0 ${C.INK}`,
          transform: 'rotate(-1.8deg)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '40px 0',
        }}
      >
        <div
          style={{
            writingMode: 'vertical-rl',
            color: C.INK,
            fontSize: 64,
            fontWeight: 900,
            letterSpacing: 16,
          }}
        >
          缝在这
        </div>
        {/* Tilted live counter tag embedded in vertical gutter */}
        <div
          style={{
            backgroundColor: C.COBALT,
            color: C.YELLOW,
            border: `6px solid ${C.INK}`,
            boxShadow: `6px 6px 0 ${C.INK}`,
            padding: '16px 14px',
            minWidth: 122,
            textAlign: 'center',
            transform: `rotate(-8deg) scale(${(1 + beat * 0.08).toFixed(3)})`,
            fontFamily: FONT_NUM,
            fontSize: 52,
            fontWeight: 900,
          }}
        >
          {score.toFixed(0)}
        </div>
        <div
          style={{
            writingMode: 'vertical-rl',
            color: C.TANGERINE,
            fontSize: 40,
            fontWeight: 900,
            letterSpacing: 10,
          }}
        >
          绕到墙后
        </div>
      </div>

      {/* RIGHT-SHIFTED TILTED +4.2deg COBALT ARENA PANEL */}
      <div
        style={{
          position: 'absolute',
          left: 215,
          top: 230,
          width: 785,
          height: 1085,
          backgroundColor: C.COBALT,
          border: `11px solid ${C.INK}`,
          boxShadow: `18px 20px 0 ${C.INK}`,
          transform: 'rotate(3.6deg)',
          overflow: 'hidden',
        }}
      >
        <HalftoneLayer id="s4-arena-ht" dotColor={C.CYAN} spacing={24} radius={4.2} opacity={0.22} />

        {/* Subtle blueprint comic grid lines (stylized print rules, NOT SaaS CAD header!) */}
        <svg width={785} height={1085} style={{ position: 'absolute', inset: 0, opacity: 0.2 }}>
          {Array.from({ length: 10 }).map((_, i) => (
            <line key={`v${i}`} x1={i * 86} y1={0} x2={i * 86} y2={1085} stroke={C.PAPER} strokeWidth={3} />
          ))}
          {Array.from({ length: 14 }).map((_, i) => (
            <line key={`h${i}`} x1={0} y1={i * 86} x2={785} y2={i * 86} stroke={C.PAPER} strokeWidth={3} />
          ))}
        </svg>

        {/* Highlighted GOLDEN OPEN CORRIDOR along right side seam! */}
        <div
          style={{
            position: 'absolute',
            left: 605,
            top: 22,
            width: 148,
            height: 600,
            backgroundColor: C.YELLOW,
            opacity: 0.28 + Math.sin(t * 10) * 0.1,
            border: `5px dashed ${C.YELLOW}`,
          }}
        />

        {/* Bricks intentionally leaving a CLEAR WIDE RIGHT GAP — top-right corner shatters once ball breaks through! */}
        {[0, 1, 2, 3].map((row) =>
          [0, 1, 2, 3].map((col) => {
            if (enteredRoof && row === 0 && col === 3) return null;
            const color = row === 0 ? C.YELLOW : row === 1 ? C.PAPER : row === 2 ? C.CYAN : C.TANGERINE;
            const bw = 132;
            const bh = 68;
            return (
              <ComicBrick
                key={`${row}-${col}`}
                x={28 + col * 144}
                y={220 + row * 82}
                w={bw}
                h={bh}
                color={color}
                cracks={enteredRoof && row === 0 && col === 2 ? 2 : 0}
                shadowOffset={6}
              />
            );
          })
        )}

        {/* Hand-drawn curving comic arrow pointing straight into the secret right gap! */}
        <svg width={785} height={1085} style={{ position: 'absolute', inset: 0, overflow: 'visible', pointerEvents: 'none' }}>
          <path
            d="M -25 560 Q 420 580 650 475"
            fill="none"
            stroke={C.INK}
            strokeWidth={14}
            strokeDasharray="18 14"
            opacity={enteredRoof ? 0.25 : 0.85}
          />
          <polygon
            points="655,472 622,462 630,498"
            fill={C.YELLOW}
            stroke={C.INK}
            strokeWidth={5}
            opacity={enteredRoof ? 0.25 : 0.95}
          />
        </svg>

        {/* Crisp dashed comic trajectory path shooting UP through the right gap! */}
        <svg width={785} height={1085} style={{ position: 'absolute', inset: 0, overflow: 'visible' }}>
          <path
            d="M 240 740 L 620 860 L 665 120 L 245 155"
            fill="none"
            stroke={C.INK}
            strokeWidth={18}
            strokeDasharray="28 18"
            strokeDashoffset={1600 * (1 - dashDraw)}
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M 240 740 L 620 860 L 665 120 L 245 155"
            fill="none"
            stroke={C.YELLOW}
            strokeWidth={9}
            strokeDasharray="28 18"
            strokeDashoffset={1600 * (1 - dashDraw)}
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          {/* Target landing dot on paddle plane */}
          <circle cx={615} cy={880} r={22 + beat * 8} fill={C.YELLOW} stroke={C.INK} strokeWidth={6} />
          <circle cx={615} cy={880} r={8} fill={C.INK} />
        </svg>

        {/* Bouncing yellow ball flying into the secret upper corridor */}
        <ComicBall cx={bx} cy={by} r={32} fill={C.YELLOW} stretchX={1.18} stretchY={0.86} rotDeg={-62} />

        {/* Cool shades-wearing hero paddle gliding calmly to meet landing dot! */}
        <CharacterPaddle
          cx={lerp(360, 560, smoothstep(6.7, 7.6, t))}
          cy={955}
          width={255}
          height={82}
          mood="cool"
          bodyColor={C.PAPER}
          shadesDrop={shadesDrop}
          t={t}
          rotDeg={-2}
        />

        {/* Dynamic Telop callouts reacting to shades drop & gap punch! */}
        {!enteredRoof && (
          <TelopTag
            text="站着等~"
            x={330}
            y={825}
            bg={C.PAPER}
            rotDeg={-7}
            fontSize={46}
            scale={popScale(dt - 0.52, 0.28)}
          />
        )}
        {enteredRoof && (
          <TelopTag
            text="墙后是空的!"
            x={335}
            y={125}
            bg={C.YELLOW}
            rotDeg={-4}
            fontSize={46}
            scale={popScale(u - 0.62, 0.22)}
          />
        )}
      </div>

      {/* Big diagonal cut-paper arrow sticker bridging gutter into the gap! */}
      <ComicBurst
        text="×8!"
        cx={780}
        cy={1410}
        radius={112}
        fill={C.TANGERINE}
        textColor={C.PAPER}
        rotDeg={-11}
        fontSize={72}
        fontFamily={FONT_NUM}
        scale={popScale(dt - 1.5, 0.28)}
        seed={91}
      />

      {/* Playful bottom-left punch strip (stays above safe bottom!) */}
      <div style={{ position: 'absolute', left: 215, top: 1358, transform: 'rotate(-2deg)' }}>
        <RansomTiles
          text="绕开正门"
          size={62}
          seed={42}
          gap={9}
          tiltRange={6}
          shadowOffset={8}
          enterProgress={clamp((dt - 0.3) / 0.35, 0, 1.2)}
          palette={[
            { bg: C.INK, fg: C.YELLOW },
            { bg: C.PAPER, fg: C.INK },
            { bg: C.COBALT, fg: C.PAPER },
            { bg: C.TANGERINE, fg: C.PAPER },
          ]}
        />
      </div>
    </div>
  );
};
