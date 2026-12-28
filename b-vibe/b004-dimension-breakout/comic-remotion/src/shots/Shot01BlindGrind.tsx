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
  TapeStrip,
  TelopTag,
} from '../ComicAtoms';
import { DULL_HIT_TIMES, getBeatPulse, getRecentImpulse } from '../physicsEvents';
import { C, FONT_NUM, clamp, popScale } from '../theme';

/**
 * SHOT 01 (0.00 - 2.8125s):
 * Layout: Asymmetric -8deg slanted tangerine halftone slab bleeding off top +
 * left-hugged skewed cream comic panel + giant crooked torn-paper '8.3' taped bottom-right.
 * ZERO pinned header bar! Telop reactions hug the ball & angry sweating paddle!
 */
export const Shot01BlindGrind: React.FC<{ t: number }> = ({ t }) => {
  const bonk = getRecentImpulse(t, DULL_HIT_TIMES, 9.5);
  const beat = getBeatPulse(t, 5.0);
  const shakeX = Math.sin(t * 95) * bonk * 16;
  const shakeY = Math.cos(t * 81) * bonk * 12;

  // Deterministic ball bouncing blindly against lower thick brick wall (hits at 0.13, 1.20, 2.40s)
  const localLoop = (t % 1.15) / 1.15;
  const ballX = 200 + Math.sin(t * 3.8 + 0.5) * 235 + 150;
  const ballY = 930 - Math.abs(Math.sin(t * Math.PI * 0.92 + 0.25)) * 285;
  // Paddle lags behind the ball frantically!
  const paddleX = 200 + Math.sin((t - 0.28) * 3.8 + 0.5) * 215 + 150;
  const scoreShown = t < 0.13 ? '0.0' : t < 1.2 ? '1.7' : t < 2.4 ? '3.9' : '8.3';

  // Telop cycle reacting directly to the 3 dull hits!
  const tag1 = t >= 0.13 && t < 1.18;
  const tag2 = t >= 1.2 && t < 2.38;
  const tag3 = t >= 2.4;

  const brickColors = [C.INK, C.PAPER, C.TANGERINE, C.INK, C.PAPER];

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        backgroundColor: C.CREAM,
        overflow: 'hidden',
        transform: `translate(${shakeX.toFixed(1)}px, ${shakeY.toFixed(1)}px)`,
      }}
    >
      {/* Background comic cream halftone paper */}
      <HalftoneLayer id="s1-bg-ht" dotColor={C.INK} spacing={28} radius={3.2} opacity={0.1} />

      {/* WILD ASYMMETRIC -9deg TANGERINE SLAB bleeding off top-left */}
      <div
        style={{
          position: 'absolute',
          left: -180,
          top: -140,
          width: 1480,
          height: 520,
          backgroundColor: C.TANGERINE,
          transform: 'rotate(-8.5deg)',
          borderBottom: `12px solid ${C.INK}`,
          boxShadow: `0 18px 0 ${C.YELLOW}`,
          overflow: 'hidden',
        }}
      >
        <HalftoneLayer id="s1-top-ht" dotColor={C.INK} spacing={18} radius={5} opacity={0.22} />
        <div
          style={{
            position: 'absolute',
            left: 250,
            top: 235,
            transform: `rotate(2deg) scale(${(1 + beat * 0.04).toFixed(3)})`,
          }}
        >
          <RansomTiles
            text="硬刚到底"
            size={84}
            seed={11}
            gap={10}
            tiltRange={7}
            shadowOffset={10}
            enterProgress={clamp(t / 0.35, 0, 1.2)}
            palette={[
              { bg: C.PAPER, fg: C.INK },
              { bg: C.YELLOW, fg: C.INK },
              { bg: C.INK, fg: C.YELLOW },
              { bg: C.PAPER, fg: C.TANGERINE },
            ]}
          />
        </div>
      </div>

      {/* Tiny rebellious sticker perched on slab seam (NOT a dashboard pill!) */}
      <ComicBurst
        text="第1排"
        subText="纹丝不动"
        cx={815}
        cy={328}
        radius={84}
        fill={C.YELLOW}
        rotDeg={11}
        fontSize={36}
        scale={popScale(t - 0.15, 0.3)}
        seed={21}
      />

      {/* LEFT-HUGGED SKEWED COMIC ARENA PANEL (leaving dramatic right gutter!) */}
      <div
        style={{
          position: 'absolute',
          left: 36,
          top: 410,
          width: 790,
          height: 820,
          backgroundColor: C.PAPER,
          border: `10px solid ${C.INK}`,
          boxShadow: `18px 20px 0 ${C.INK}`,
          transform: 'rotate(-2.4deg) skewX(-2deg)',
          overflow: 'hidden',
        }}
      >
        <HalftoneLayer id="s1-panel-ht" dotColor={C.TANGERINE} spacing={22} radius={3.5} opacity={0.14} />
        <SpeedLinesBurst
          cx={ballX}
          cy={ballY - 260}
          count={26}
          color={C.INK}
          innerR={180}
          outerR={760}
          seed={3}
          opacity={0.16 + bonk * 0.25}
        />

        {/* Dense stubborn brick wall (row after row, bottom row unbreakable!) */}
        {[0, 1, 2, 3].map((row) =>
          [0, 1, 2, 3, 4].map((col) => {
            const bw = 126;
            const bh = 58;
            const bx = 24 + col * 140 + (row % 2 ? 16 : 0);
            const by = 52 + row * 74;
            const colr = brickColors[(row + col) % brickColors.length];
            const jitterHit = row === 3 && bonk > 0.1 ? Math.sin(t * 90 + col) * bonk * 6 : 0;
            return (
              <ComicBrick
                key={`${row}-${col}`}
                x={bx}
                y={by + jitterHit}
                w={bw}
                h={bh}
                color={colr}
                cracks={row === 3 && col === 2 && t > 1.2 ? 1 : 0}
                shadowOffset={6}
              />
            );
          })
        )}

        {/* Motion trail arc behind ball */}
        {[1, 2, 3, 4].map((k) => {
          const tt = t - k * 0.032;
          const tx = 200 + Math.sin(tt * 3.8 + 0.5) * 235 + 150;
          const ty = 930 - Math.abs(Math.sin(tt * Math.PI * 0.92 + 0.25)) * 285 - 260;
          return (
            <div
              key={k}
              style={{
                position: 'absolute',
                left: tx - (28 - k * 5),
                top: ty - (28 - k * 5),
                width: (28 - k * 5) * 2,
                height: (28 - k * 5) * 2,
                borderRadius: '50%',
                backgroundColor: k % 2 ? C.TANGERINE : C.YELLOW,
                border: `4px solid ${C.INK}`,
                opacity: 0.72 - k * 0.15,
              }}
            />
          );
        })}

        {/* Bouncing comic ball with bonk squash */}
        <ComicBall
          cx={ballX}
          cy={ballY - 260}
          r={34}
          fill={C.YELLOW}
          stretchX={1 + bonk * 0.32}
          stretchY={1 - bonk * 0.25}
          rotDeg={bonk * 18}
        />

        {/* Hero expressive Character Paddle chasing frantically */}
        <CharacterPaddle
          cx={paddleX}
          cy={710}
          width={245}
          height={76}
          mood="panicked"
          t={t}
          rotDeg={Math.sin(t * 14) * 5}
          squashX={1 + beat * 0.04}
          squashY={1 - beat * 0.04}
        />

        {/* Glossy comic sweat drops flying off panicked paddle */}
        <MangaSweatDrop
          x={paddleX + 128}
          y={660 - ((t * 95) % 45)}
          size={40}
          rotDeg={24}
          scale={popScale(t - 0.2, 0.25)}
        />
        <MangaSweatDrop
          x={paddleX - 134}
          y={672 - (((t + 0.22) * 85) % 40)}
          size={34}
          rotDeg={-28}
          scale={popScale(t - 0.5, 0.25)}
        />

        {/* Action-hugging Telop reactions (NO static header bar!) */}
        {tag1 && (
          <TelopTag
            text="硬刚!"
            x={clamp(ballX + 120, 140, 620)}
            y={clamp(ballY - 320, 320, 560)}
            bg={C.YELLOW}
            rotDeg={-9}
            fontSize={52}
            scale={popScale(t - 0.13, 0.24)}
          />
        )}
        {tag2 && (
          <TelopTag
            text="快一点!"
            x={clamp(paddleX + 60, 160, 600)}
            y={565}
            bg={C.PAPER}
            rotDeg={7}
            fontSize={48}
            scale={popScale(t - 1.2, 0.24)}
          />
        )}
        {tag3 && (
          <TelopTag
            text="汗白流了!"
            x={clamp(ballX - 95, 190, 580)}
            y={465}
            bg={C.TANGERINE}
            fg={C.PAPER}
            rotDeg={-7}
            fontSize={46}
            scale={popScale(t - 2.4, 0.24)}
          />
        )}
      </div>

      {/* VERTICAL MANGA STRIP ON EXTREME RIGHT GUTTER */}
      <div
        style={{
          position: 'absolute',
          left: 842,
          top: 560,
          backgroundColor: C.INK,
          color: C.YELLOW,
          padding: '22px 18px',
          writingMode: 'vertical-rl',
          fontSize: 44,
          fontWeight: 900,
          letterSpacing: 12,
          border: `6px solid ${C.INK}`,
          boxShadow: `8px 8px 0 ${C.TANGERINE}`,
          transform: 'rotate(2deg)',
        }}
      >
        盲撞中
      </div>

      {/* GIANT CROOKED TORN-PAPER SCORE TICKET PINNED BOTTOM-LEFT/CENTER (WITH TAPE!) */}
      <div
        style={{
          position: 'absolute',
          left: 78,
          top: 1290,
          width: 720,
          height: 228,
          backgroundColor: C.PAPER,
          border: `9px solid ${C.INK}`,
          boxShadow: `16px 16px 0 ${C.INK}`,
          transform: `rotate(3.6deg) scale(${(1 + bonk * 0.08).toFixed(3)})`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '0 40px',
        }}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <span
            style={{
              backgroundColor: C.INK,
              color: C.YELLOW,
              padding: '6px 14px',
              fontSize: 30,
              fontWeight: 900,
              transform: 'rotate(-3deg)',
              display: 'inline-block',
              width: 'fit-content',
            }}
          >
            试了 {Math.min(186, Math.floor(t * 68) + 12)} 次
          </span>
          <span style={{ color: C.INK, fontSize: 32, fontWeight: 900, marginTop: 6 }}>
            卡在原地...
          </span>
        </div>
        <RansomTiles
          text={scoreShown}
          size={112}
          seed={30 + Math.floor(t * 1.2)}
          fontFamily={FONT_NUM}
          gap={8}
          tiltRange={8}
          shadowOffset={9}
          palette={[
            { bg: C.TANGERINE, fg: C.PAPER },
            { bg: C.YELLOW, fg: C.INK },
            { bg: C.INK, fg: C.PAPER },
          ]}
        />
      </div>

      {/* Masking tape holding ticket & panel */}
      <TapeStrip x={150} y={1290} w={155} h={46} rotDeg={-32} />
      <TapeStrip x={720} y={1312} w={145} h={44} rotDeg={24} />

      {/* Subtle comic hazard tape accent bleeding bottom edge for zine polish */}
      <div
        style={{
          position: 'absolute',
          left: -120,
          bottom: 42,
          width: 1320,
          height: 52,
          background: `repeating-linear-gradient(-45deg, ${C.INK} 0px, ${C.INK} 28px, ${C.YELLOW} 28px, ${C.YELLOW} 56px)`,
          borderTop: `6px solid ${C.INK}`,
          borderBottom: `6px solid ${C.INK}`,
          transform: 'rotate(-2.5deg)',
          opacity: 0.9,
        }}
      />
    </div>
  );
};
