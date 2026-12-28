import React from 'react';
import {
  CharacterPaddle,
  ComicBall,
  ComicBrick,
  ComicBurst,
  HalftoneLayer,
  MangaSweatDrop,
  RansomTiles,
  SpeedLinesBurst,
  TelopTag,
} from '../ComicAtoms';
import { MISS_FAIL_TIME, getBeatPulse } from '../physicsEvents';
import { C, FONT_NUM, clamp, popScale } from '../theme';

/**
 * SHOT 02 (2.8125 - 5.625s):
 * Layout: Dramatic bottom-heavy EXTREME CLOSE-UP (ECU)!
 * Hard-cut to full-bleed crimson-orange & cream jagged horizontal lightning split.
 * Giant sweating panicked paddle dominates lower screen; at 4.667s ball slips past corner
 * -> huge '!?' starburst & smoking cracked '8.3' slam across frame!
 */
export const Shot02OverheatMiss: React.FC<{ t: number }> = ({ t }) => {
  const lt = t - 2.8125;
  const beat = getBeatPulse(t, 4.5);
  const missed = t >= MISS_FAIL_TIME;
  const missDt = t - MISS_FAIL_TIME;
  const missShake = missed ? Math.exp(-missDt * 7.0) * 28 : 0;
  const sx = Math.sin(t * 110) * missShake;
  const sy = Math.cos(t * 97) * missShake;

  // Paddle panics left-right; ball slips off right edge at miss!
  const paddleCx = missed
    ? clamp(470 - missDt * 110, 320, 480)
    : 490 + Math.sin(lt * 7.2) * 190;
  const ballX = missed ? 835 + missDt * 140 : 620 + Math.sin(lt * 6.5) * 220;
  const ballY = missed ? 980 + missDt * 580 : 620 + Math.sin(lt * 8.2) * 190;

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        backgroundColor: missed ? C.RED_STAMP : C.INK,
        overflow: 'hidden',
        transform: `translate(${sx.toFixed(1)}px, ${sy.toFixed(1)}px)`,
      }}
    >
      {/* Top intense comic cream + crimson looming bricks towering overhead */}
      <div
        style={{
          position: 'absolute',
          left: -80,
          top: -60,
          width: 1240,
          height: 820,
          backgroundColor: missed ? C.YELLOW : C.CREAM,
          clipPath: 'polygon(0% 0%, 100% 0%, 100% 78%, 74% 92%, 52% 81%, 28% 96%, 0% 80%)',
          overflow: 'hidden',
        }}
      >
        <HalftoneLayer
          id="s2-top-ht"
          dotColor={missed ? C.RED_STAMP : C.TANGERINE}
          spacing={18}
          radius={4.8}
          opacity={0.32}
        />
        <SpeedLinesBurst
          cx={540}
          cy={380}
          count={46}
          color={missed ? C.RED_STAMP : C.INK}
          innerR={190}
          outerR={950}
          seed={19}
          wobble={t * 14}
          opacity={0.28}
        />

        {/* Giant looming perspective bricks pressing down from top! */}
        {[0, 1].map((row) =>
          [0, 1, 2, 3].map((col) => (
            <ComicBrick
              key={`${row}-${col}`}
              x={38 + col * 268 + (row ? -70 : 0)}
              y={110 + row * 165}
              w={246}
              h={130}
              color={row === 0 ? C.INK : col % 2 ? C.TANGERINE : C.PAPER}
              cracks={row === 1 && col === 2 ? 2 : 0}
              rotDeg={row === 0 ? -4 : 3}
              shadowOffset={12}
            />
          ))
        )}

        {/* Huge crooked smoking 8.3 locked dead-center in upper crush zone */}
        <div
          style={{
            position: 'absolute',
            left: 265,
            top: 392,
            transform: `rotate(${missed ? -9 : -4}deg) scale(${(1 + (missed ? 0.14 * Math.exp(-missDt * 6) : beat * 0.05)).toFixed(3)})`,
          }}
        >
          <RansomTiles
            text="8.3"
            size={172}
            seed={83}
            fontFamily={FONT_NUM}
            gap={16}
            tiltRange={10}
            shadowOffset={14}
            jitter={missed ? 2.5 : 0.6}
            palette={[
              { bg: C.PAPER, fg: C.INK },
              { bg: missed ? C.RED_STAMP : C.TANGERINE, fg: C.PAPER },
              { bg: C.INK, fg: C.YELLOW },
            ]}
          />
        </div>
      </div>

      {/* Bottom dark-ink dramatic halftone stage magnifying the panicked paddle! */}
      <HalftoneLayer id="s2-bot-ht" dotColor={C.TANGERINE} spacing={22} radius={5.2} opacity={missed ? 0.25 : 0.35} />
      <SpeedLinesBurst
        cx={paddleCx}
        cy={1150}
        count={38}
        color={missed ? C.INK : C.TANGERINE}
        innerR={240}
        outerR={1150}
        seed={27}
        wobble={t * 20}
        opacity={0.45}
      />

      {/* Giant horizontal jagged slash strip separating top & ECU bottom */}
      <div
        style={{
          position: 'absolute',
          left: -120,
          top: 720,
          width: 1340,
          height: 112,
          backgroundColor: missed ? C.INK : C.YELLOW,
          transform: 'rotate(3.5deg)',
          borderTop: `9px solid ${C.INK}`,
          borderBottom: `9px solid ${C.INK}`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 30,
        }}
      >
        <span
          style={{
            color: missed ? C.YELLOW : C.INK,
            fontSize: 58,
            fontWeight: 900,
            letterSpacing: 14,
            transform: 'skewX(-10deg)',
          }}
        >
          {missed ? '又漏了!! 还是 8.3 !!' : '追不上!! 手速拉满!!'}
        </span>
      </div>

      {/* Slipping comic ball zooming off corner — bright paper fill pops hard off crimson! */}
      <ComicBall
        cx={ballX}
        cy={ballY}
        r={58}
        fill={missed ? C.PAPER : C.YELLOW}
        stretchX={1.28}
        stretchY={0.78}
        rotDeg={missed ? 62 : -22}
      />

      {/* MASSIVE ECU HERO PADDLE */}
      <CharacterPaddle
        cx={paddleCx}
        cy={1165}
        width={540}
        height={172}
        mood={missed ? 'shocked' : 'panicked'}
        bodyColor={missed ? C.YELLOW : C.TANGERINE}
        t={t}
        rotDeg={missed ? -14 : Math.sin(lt * 22) * 8}
        squashX={1 + beat * 0.06}
        squashY={1 - beat * 0.06}
      />

      {/* Oversized dramatic anime sweat drops bursting around paddle! */}
      <MangaSweatDrop
        x={paddleCx + 275}
        y={1040 - ((lt * 120) % 60)}
        size={72}
        rotDeg={26}
        scale={1.0}
      />
      <MangaSweatDrop
        x={paddleCx - 285}
        y={1060 - (((lt + 0.3) * 105) % 55)}
        size={64}
        rotDeg={-28}
        scale={1.0}
      />
      <MangaSweatDrop
        x={paddleCx + 190}
        y={975 - (((lt + 0.15) * 90) % 50)}
        size={48}
        rotDeg={14}
        scale={missed ? 1.15 : 0.85}
      />

      {/* Telop pop reactions anchored near action & inside safe zone */}
      {!missed && (
        <TelopTag
          text="累冒烟了!"
          x={280}
          y={965}
          bg={C.PAPER}
          rotDeg={-8}
          fontSize={56}
          scale={popScale(lt - 0.18, 0.25)}
        />
      )}
      {missed && (
        <>
          <ComicBurst
            text="!?"
            cx={780}
            cy={960}
            radius={118}
            fill={C.YELLOW}
            textColor={C.RED_STAMP}
            rotDeg={14}
            fontSize={106}
            fontFamily={FONT_NUM}
            scale={popScale(missDt, 0.22)}
            seed={44}
          />
          <ComicBurst
            text="卡死!"
            subText="8.3"
            cx={255}
            cy={1385}
            radius={105}
            fill={C.PAPER}
            textColor={C.INK}
            rotDeg={-10}
            fontSize={52}
            scale={popScale(missDt - 0.14, 0.26)}
            seed={51}
          />
        </>
      )}
    </div>
  );
};
