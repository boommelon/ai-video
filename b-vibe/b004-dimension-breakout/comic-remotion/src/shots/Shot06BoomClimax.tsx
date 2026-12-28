import React from 'react';
import {
  ComicBall,
  ComicBurst,
  ComicShardsField,
  HalftoneLayer,
  RansomTiles,
  SpeedLinesBurst,
} from '../ComicAtoms';
import { FINAL_CLEAR_TIME, SHATTER_TIMES, getBeatPulse, getRecentImpulse, getScoreAt } from '../physicsEvents';
import { C, FONT_NUM, clamp, popScale } from '../theme';

/**
 * SHOT 06 (12.65625 - 15.9375s):
 * Layout: ZERO-BORDER FULL-BLEED KINETIC EXPLOSION!
 * Every panel border shatters! Warm cream/yellow/cobalt/tangerine radial Ben-Day speedline canvas.
 * Giant skewed ransom-note '672.6' layered in Z-space (shards BEHIND & IN FRONT of numbers!).
 * 'BOOM!' & '×81!' telop starbursts hug the blast!
 */
export const Shot06BoomClimax: React.FC<{ t: number }> = ({ t }) => {
  const dt = t - 12.65625;
  const beat = getBeatPulse(t, 4.2);
  const hit = getRecentImpulse(t, SHATTER_TIMES, 9.0);
  const score = getScoreAt(t);
  const finalBlast = t >= FINAL_CLEAR_TIME - 0.15;
  const shakeX = Math.sin(t * 105) * (hit * 14 + (finalBlast ? 10 : 0));
  const shakeY = Math.cos(t * 92) * (hit * 11 + (finalBlast ? 8 : 0));

  const ballX = 640 + Math.sin(dt * 9.2) * 195;
  const ballY = 590 + Math.cos(dt * 11.4) * 130;

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        backgroundColor: C.TANGERINE,
        overflow: 'hidden',
        transform: `translate(${shakeX.toFixed(1)}px, ${shakeY.toFixed(1)}px)`,
      }}
    >
      {/* Dynamic giant color-blocked sunburst wedges (zero borders!) */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundColor: C.COBALT,
          clipPath: 'polygon(0% 0%, 62% 0%, 48% 52%, 0% 42%)',
        }}
      />
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundColor: C.YELLOW,
          clipPath: 'polygon(62% 0%, 100% 0%, 100% 66%, 48% 52%)',
        }}
      />
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundColor: C.CREAM,
          clipPath: 'polygon(0% 42%, 48% 52%, 100% 66%, 100% 100%, 0% 100%)',
        }}
      />

      <HalftoneLayer id="s6-ht" dotColor={C.INK} spacing={22} radius={4.5} opacity={0.18} />

      <SpeedLinesBurst
        cx={520}
        cy={760}
        count={60}
        color={C.INK}
        innerR={185}
        outerR={1420}
        seed={113}
        wobble={t * 18}
        opacity={0.34}
      />

      {/* BACK Z-LAYER: Exploding cel-shaded geometric brick shards */}
      <ComicShardsField
        cx={520}
        cy={720}
        progress={0.4 + clamp(dt / 2.8, 0, 1.0)}
        count={24}
        seed={204}
        colors={[C.COBALT, C.YELLOW, C.TANGERINE, C.CYAN, C.CORAL]}
        spread={640}
      />

      {/* Mid-ground giant hero exploding comic ball */}
      <ComicBall
        cx={ballX}
        cy={ballY}
        r={84}
        fill={C.PAPER}
        stretchX={1 + hit * 0.24}
        stretchY={1 - hit * 0.18}
        rotDeg={dt * 120}
      />

      {/* HERO Z-LAYER: Giant skewed overlapping ransom-note '672.6' — all 5 digits cleanly inside viewport! */}
      <div
        style={{
          position: 'absolute',
          left: 74,
          top: 765,
          transform: `rotate(-6deg) scale(${(1 + beat * 0.05 + hit * 0.07).toFixed(3)})`,
        }}
      >
        <RansomTiles
          text={t > 14.8 ? '672.6' : score.toFixed(1)}
          size={152}
          seed={672}
          fontFamily={FONT_NUM}
          gap={12}
          tiltRange={9}
          shadowOffset={14}
          jitter={hit * 2.0}
          palette={[
            { bg: C.INK, fg: C.YELLOW },
            { bg: C.PAPER, fg: C.INK },
            { bg: C.TANGERINE, fg: C.PAPER },
            { bg: C.COBALT, fg: C.PAPER },
            { bg: C.YELLOW, fg: C.INK },
          ]}
        />
      </div>

      {/* FRONT Z-LAYER: Shards bursting right in front of the digits for Spider-Verse depth! */}
      <ComicShardsField
        cx={540}
        cy={860}
        progress={0.25 + clamp((dt * 1.15) % 1.15, 0, 1.15)}
        count={16}
        seed={309}
        colors={[C.YELLOW, C.CORAL, C.PAPER, C.TANGERINE]}
        spread={680}
      />

      {/* Action-hugging comic pop starbursts! */}
      <ComicBurst
        text="BOOM!"
        cx={725}
        cy={395}
        radius={126}
        fill={C.YELLOW}
        textColor={C.INK}
        rotDeg={11}
        fontSize={64}
        fontFamily={FONT_NUM}
        scale={popScale(dt - 0.1, 0.25) * (1 + beat * 0.08)}
        seed={144}
      />

      <ComicBurst
        text="×81!"
        subText="清屏!"
        cx={280}
        cy={1245}
        radius={130}
        fill={C.TANGERINE}
        textColor={C.PAPER}
        rotDeg={-11}
        fontSize={74}
        fontFamily={FONT_NUM}
        scale={popScale(dt - 0.45, 0.28) * (1 + beat * 0.06)}
        seed={155}
      />

      {/* Top-left spinning discarded 8.3 flying out of frame */}
      <div
        style={{
          position: 'absolute',
          left: 110 - dt * 110,
          top: 230 - dt * 45,
          transform: `rotate(${-24 - dt * 65}deg) scale(0.85)`,
          opacity: clamp(1 - dt * 0.28, 0, 1),
        }}
      >
        <span
          style={{
            backgroundColor: C.PAPER,
            color: C.INK,
            fontFamily: FONT_NUM,
            fontSize: 72,
            fontWeight: 900,
            padding: '10px 22px',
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

      {/* Bottom playful punch banner above safe bottom! */}
      <div style={{ position: 'absolute', left: 388, top: 1320, transform: 'rotate(3deg)' }}>
        <RansomTiles
          text="墙自己塌了"
          size={66}
          seed={88}
          gap={9}
          tiltRange={7}
          shadowOffset={9}
          enterProgress={clamp((dt - 0.7) / 0.35, 0, 1.2)}
          palette={[
            { bg: C.COBALT, fg: C.PAPER },
            { bg: C.YELLOW, fg: C.INK },
            { bg: C.PAPER, fg: C.INK },
            { bg: C.TANGERINE, fg: C.PAPER },
          ]}
        />
      </div>
    </div>
  );
};
