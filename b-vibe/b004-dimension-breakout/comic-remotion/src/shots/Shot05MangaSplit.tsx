import React from 'react';
import {
  CharacterPaddle,
  ComicBall,
  ComicBrick,
  ComicBurst,
  ComicShardsField,
  HalftoneLayer,
  RansomTiles,
  SpeedLinesBurst,
  TelopTag,
} from '../ComicAtoms';
import { SHATTER_TIMES, getBeatPulse, getRecentImpulse, getScoreAt } from '../physicsEvents';
import { C, FONT_NUM, clamp, popScale } from '../theme';

/**
 * SHOT 05 (10.3125 - 12.65625s):
 * Layout: Wild 3-PANEL STAGGERED DIAGONAL MANGA SPREAD!
 * Top panel: tight zoom on roof tunnel shattering bricks automatically.
 * Middle narrow slash strip: cool shades-wearing hero paddle lounging effortlessly.
 * Bottom panel: score rockets upward + torn old '8.3' kicked out!
 */
export const Shot05MangaSplit: React.FC<{ t: number }> = ({ t }) => {
  const dt = t - 10.3125;
  const beat = getBeatPulse(t, 4.5);
  const hit = getRecentImpulse(t, SHATTER_TIMES, 10.0);
  const score = getScoreAt(t);

  // Rapid roof ping-pong ball position synced to combo!
  const ballX = 480 + Math.sin(dt * 11.5) * 320;
  const ballY = 175 + Math.abs(Math.sin(dt * 17.5)) * 125;

  return (
    <div style={{ position: 'absolute', inset: 0, backgroundColor: C.INK, overflow: 'hidden' }}>
      {/* PANEL 1 (TOP): Cobalt roof tunnel bounce chaos (-4.5deg diagonal bottom cut) */}
      <div
        style={{
          position: 'absolute',
          left: -40,
          top: -30,
          width: 1160,
          height: 670,
          backgroundColor: C.COBALT,
          clipPath: 'polygon(0% 0%, 100% 0%, 100% 82%, 0% 98%)',
          overflow: 'hidden',
        }}
      >
        <HalftoneLayer id="s5-p1-ht" dotColor={C.CYAN} spacing={20} radius={4.5} opacity={0.28} />
        <SpeedLinesBurst
          cx={ballX}
          cy={ballY}
          count={32}
          color={C.YELLOW}
          innerR={110}
          outerR={760}
          seed={12}
          wobble={t * 26}
          opacity={0.32}
        />

        {/* Top row bricks shattering dynamically as time advances */}
        {[0, 1, 2, 3, 4, 5].map((col) => {
          const alive = dt < col * 0.34 + 0.55;
          if (!alive) return null;
          return (
            <ComicBrick
              key={col}
              x={85 + col * 165}
              y={355}
              w={146}
              h={82}
              color={col % 2 ? C.YELLOW : C.TANGERINE}
              cracks={dt > col * 0.34 + 0.25 ? 2 : 0}
              shadowOffset={8}
            />
          );
        })}
        {/* Lower surviving blocks fading out behind */}
        {[0, 1, 2, 3, 4].map((col) => (
          <ComicBrick
            key={`l${col}`}
            x={110 + col * 176}
            y={462}
            w={154}
            h={76}
            color={C.PAPER}
            shadowOffset={7}
          />
        ))}

        {/* Shards flying inside roof tunnel */}
        <ComicShardsField
          cx={ballX}
          cy={ballY + 95}
          progress={clamp((dt * 1.6) % 1, 0.1, 1.0)}
          count={14}
          seed={55 + Math.floor(dt * 3)}
          colors={[C.YELLOW, C.TANGERINE, C.PAPER, C.CYAN]}
          spread={340}
        />

        {/* Blazing yellow comic ball smashing roof corridor */}
        <ComicBall
          cx={ballX}
          cy={ballY}
          r={46}
          fill={C.YELLOW}
          stretchX={1 + hit * 0.34}
          stretchY={1 - hit * 0.24}
          rotDeg={Math.cos(dt * 11.5) * 32}
        />

        <TelopTag
          text={Math.floor(dt * 3) % 2 === 0 ? '咔嚓!' : '啪啪啪!'}
          x={clamp(ballX + 120, 210, 780)}
          y={205}
          bg={C.PAPER}
          rotDeg={-9}
          fontSize={52}
          scale={1 + hit * 0.16}
        />
      </div>

      {/* PANEL 2 (MIDDLE SLASH STRIP): Acid-yellow ECU of cool shades-wearing paddle chilling! */}
      <div
        style={{
          position: 'absolute',
          left: -50,
          top: 560,
          width: 1180,
          height: 410,
          backgroundColor: C.YELLOW,
          clipPath: 'polygon(0% 18%, 100% 0%, 100% 82%, 0% 100%)',
          overflow: 'hidden',
        }}
      >
        <HalftoneLayer id="s5-p2-ht" dotColor={C.TANGERINE} spacing={18} radius={4.2} opacity={0.25} />
        <div
          style={{
            position: 'absolute',
            left: 88,
            top: 96,
            transform: `rotate(-3deg) scale(${(1 + beat * 0.05).toFixed(3)})`,
          }}
        >
          <RansomTiles
            text="全自动"
            size={68}
            seed={15}
            gap={9}
            tiltRange={6}
            shadowOffset={8}
            palette={[
              { bg: C.INK, fg: C.YELLOW },
              { bg: C.PAPER, fg: C.INK },
              { bg: C.TANGERINE, fg: C.PAPER },
            ]}
          />
        </div>
        <CharacterPaddle
          cx={660}
          cy={205}
          width={395}
          height={128}
          mood="cool"
          bodyColor={C.PAPER}
          shadesDrop={1}
          t={t}
          rotDeg={-4 + Math.sin(t * 5) * 2}
        />
        <TelopTag
          text="我歇会儿~"
          x={245}
          y={278}
          bg={C.PAPER}
          rotDeg={-5}
          fontSize={44}
          scale={popScale(dt - 0.16, 0.25)}
        />
      </div>

      {/* PANEL 3 (BOTTOM): Cream & coral explosion panel with live skyrocketing ransom counter */}
      <div
        style={{
          position: 'absolute',
          left: -40,
          top: 925,
          width: 1160,
          height: 1020,
          backgroundColor: C.CREAM,
          clipPath: 'polygon(0% 10%, 100% 0%, 100% 100%, 0% 100%)',
          overflow: 'hidden',
        }}
      >
        <HalftoneLayer id="s5-p3-ht" dotColor={C.CORAL} spacing={24} radius={4.5} opacity={0.22} />
        <SpeedLinesBurst
          cx={480}
          cy={330}
          count={38}
          color={C.TANGERINE}
          innerR={180}
          outerR={950}
          seed={73}
          opacity={0.22}
        />

        {/* Giant soaring score inside bottom manga panel */}
        <div
          style={{
            position: 'absolute',
            left: 86,
            top: 196,
            transform: `rotate(-3deg) scale(${(1 + hit * 0.12).toFixed(3)})`,
          }}
        >
          <RansomTiles
            text={score.toFixed(1)}
            size={156}
            seed={51}
            fontFamily={FONT_NUM}
            gap={14}
            tiltRange={9}
            shadowOffset={14}
            palette={[
              { bg: C.COBALT, fg: C.PAPER },
              { bg: C.YELLOW, fg: C.INK },
              { bg: C.TANGERINE, fg: C.PAPER },
              { bg: C.INK, fg: C.YELLOW },
            ]}
          />
        </div>

        {/* Multiplier starburst cleanly BELOW score inside safe zone */}
        <ComicBurst
          text="×41!"
          cx={725}
          cy={505}
          radius={112}
          fill={C.TANGERINE}
          textColor={C.PAPER}
          rotDeg={12}
          fontSize={68}
          fontFamily={FONT_NUM}
          scale={popScale(dt - 0.25, 0.26)}
          seed={66}
        />

        {/* Tiny crumpled old 8.3 tumbling out bottom-left */}
        <div
          style={{
            position: 'absolute',
            left: 110 - dt * 28,
            top: 495 + dt * 16,
            transform: `rotate(${-18 - dt * 24}deg)`,
            opacity: 0.72,
          }}
        >
          <span
            style={{
              backgroundColor: C.GREY_SHADOW,
              color: C.INK,
              fontFamily: FONT_NUM,
              fontSize: 64,
              fontWeight: 900,
              padding: '8px 20px',
              border: `6px solid ${C.INK}`,
              textDecoration: 'line-through',
              textDecorationThickness: '8px',
              textDecorationColor: C.RED_STAMP,
            }}
          >
            8.3
          </span>
        </div>
      </div>

      {/* Crisp black comic panel gutter dividers */}
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}>
        <line x1={-20} y1={635} x2={1100} y2={525} stroke={C.INK} strokeWidth={22} />
        <line x1={-20} y1={985} x2={1100} y2={885} stroke={C.INK} strokeWidth={22} />
      </svg>
    </div>
  );
};
