import React from 'react';
import {
  CharacterPaddle,
  ComicBurst,
  ComicShardsField,
  HalftoneLayer,
  RansomTiles,
  SlicedScore83,
  SpeedLinesBurst,
} from '../ComicAtoms';
import { SLASH_START_TIME } from '../physicsEvents';
import { C, clamp, popScale } from '../theme';

/**
 * SHOT 03 (5.625 - 6.5625s):
 * Layout: FULL-BLEED RAZOR DIAGONAL SLASH! ZERO PANEL BORDERS!
 * Matches the vacuum-breath riser in b004_master_audio.wav!
 * Giant '8.3' physically CLEAVES IN HALF along a blinding ink+white lightning crack!
 * Massive cut-paper '打 缝 里 !' slams down dead-center across the seam!
 */
export const Shot03SlashBreak: React.FC<{ t: number }> = ({ t }) => {
  const dt = clamp(t - SLASH_START_TIME, 0, 1.0);
  const progress = clamp(dt / 0.9375, 0, 1);
  // Crisp 2-frame graphic negative flash at exact cut start!
  const flash = dt < 0.045;
  const split = Math.pow(clamp((dt - 0.06) / 0.65, 0, 1), 0.7);
  const slashLen = clamp(dt / 0.22, 0, 1);

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        backgroundColor: flash ? C.PAPER : C.COBALT,
        overflow: 'hidden',
        filter: flash ? 'invert(1)' : undefined,
      }}
    >
      {/* Top diagonal tangerine wedge */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundColor: C.TANGERINE,
          clipPath: 'polygon(0% 0%, 100% 0%, 100% 34%, 0% 68%)',
        }}
      >
        <HalftoneLayer id="s3-top-ht" dotColor={C.INK} spacing={18} radius={5.2} opacity={0.28} />
      </div>

      {/* Bottom diagonal cobalt wedge */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundColor: C.COBALT,
          clipPath: 'polygon(0% 68%, 100% 34%, 100% 100%, 0% 100%)',
        }}
      >
        <HalftoneLayer id="s3-bot-ht" dotColor={C.CYAN} spacing={20} radius={5.0} opacity={0.28} />
      </div>

      {/* Razor acid-yellow central lightning ribbon slicing diagonally */}
      <div
        style={{
          position: 'absolute',
          left: -260,
          top: 660,
          width: 1700,
          height: 410,
          backgroundColor: C.YELLOW,
          transform: 'rotate(-19.5deg)',
          borderTop: `14px solid ${C.INK}`,
          borderBottom: `14px solid ${C.INK}`,
          overflow: 'hidden',
        }}
      >
        <HalftoneLayer id="s3-mid-ht" dotColor={C.TANGERINE} spacing={16} radius={4} opacity={0.25} />
      </div>

      {/* Explosive comic speedlines radiating from cleave center */}
      <SpeedLinesBurst
        cx={540}
        cy={860}
        count={52}
        color={C.INK}
        innerR={200}
        outerR={1380}
        seed={61}
        wobble={t * 30}
        opacity={0.38}
      />

      {/* Flying white paper shards bursting out of the sliced 8.3! */}
      <ComicShardsField
        cx={540}
        cy={820}
        progress={split}
        count={28}
        seed={77}
        colors={[C.PAPER, C.YELLOW, C.TANGERINE, C.COBALT, C.CYAN]}
        spread={620}
      />

      {/* Giant 8.3 literally CLEAVED right along the lightning blade seam! */}
      <SlicedScore83 cx={520} cy={805} splitProgress={split * 0.56} size={235} />

      {/* Thick hand-drawn lightning fissure slicing corner to corner */}
      <svg
        width={1080}
        height={1920}
        viewBox="0 0 1080 1920"
        style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}
      >
        <polyline
          points="-40,1080 280,960 440,865 620,795 810,695 1140,565"
          fill="none"
          stroke={C.INK}
          strokeWidth={42}
          strokeLinecap="square"
          strokeDasharray={1500}
          strokeDashoffset={1500 * (1 - slashLen)}
        />
        <polyline
          points="-40,1080 280,960 440,865 620,795 810,695 1140,565"
          fill="none"
          stroke={C.WHITE}
          strokeWidth={18}
          strokeLinecap="square"
          strokeDasharray={1500}
          strokeDashoffset={1500 * (1 - slashLen)}
        />
      </svg>

      {/* Bold cut-paper hero epiphany slamming cleanly below the cleaved 8.3! */}
      <div
        style={{
          position: 'absolute',
          left: 112,
          top: 1095,
          transform: 'rotate(-7deg)',
        }}
      >
        <RansomTiles
          text="打缝里!"
          size={140}
          seed={99}
          gap={16}
          tiltRange={9}
          shadowOffset={16}
          enterProgress={clamp((dt - 0.14) / 0.35, 0, 1.3)}
          palette={[
            { bg: C.INK, fg: C.YELLOW },
            { bg: C.PAPER, fg: C.COBALT },
            { bg: C.TANGERINE, fg: C.PAPER },
            { bg: C.YELLOW, fg: C.INK },
          ]}
        />
      </div>

      {/* Tiny exclamation starburst */}
      <ComicBurst
        text="醒了!"
        cx={845}
        cy={345}
        radius={94}
        fill={C.PAPER}
        textColor={C.COBALT}
        rotDeg={14}
        fontSize={46}
        scale={popScale(dt - 0.22, 0.25)}
        seed={88}
      />

      {/* Shocked hero paddle peeking up from bottom-left watching 8.3 explode! */}
      <CharacterPaddle
        cx={330}
        cy={1485}
        width={330}
        height={106}
        mood="shocked"
        bodyColor={C.PAPER}
        rotDeg={11}
        t={t}
      />
    </div>
  );
};
