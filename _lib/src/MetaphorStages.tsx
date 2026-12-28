/**
 * MetaphorStages.tsx — Universal Silent-Test Readable Visual Metaphor Primitives.
 *
 * Bridges the #1 storytelling gap in AI/code video: instead of writing slogans in boxes,
 * the PHYSICS & GEOMETRY carry the meaning (寓意). Every component:
 *  - Adapts automatically to any `StyleSkin` (via `useSkin()` or explicit `skin` prop)
 *  - Works in BOTH 16:9 and 9:16 (auto viewBox layout inside `width × height`)
 *  - Runs Disney-grade physics from `AnimationCraft.tsx` (squash/stretch, anticipation,
 *    hit-stop feel, velocity smear, contact shadows, expressive 7-mood actors)
 *  - Is 100% deterministic & frame-pure (`progress: 0..1` + `tSec`)
 */
import React, {useId} from 'react';
import {useSkin, type StyleSkin} from './StyleSkins';
import {
  ExpressiveActor,
  GroundShadow,
  ImpactShockRing,
  SmearTrail,
  anticipationPunch,
  clampVal,
  easeOutBack,
  easeOutExpoFast,
  impactSquash,
  lerpVal,
  smoothstepVal,
} from './AnimationCraft';
import {detHash} from './CinemaTransitions';

interface BaseMetaphorProps {
  /** Normalized storytelling progression 0..1 across the beat. */
  progress: number;
  /** Elapsed time in seconds (drives breathing, blinking, wave shimmer). */
  tSec?: number;
  width?: number;
  height?: number;
  skin?: StyleSkin;
  /** Optional concise labels (keep <=6 chars, zero paragraph walls!). */
  labels?: Record<string, string>;
}

const isDarkBackdrop = (sk: StyleSkin): boolean =>
  sk.id === 'analog_film_35mm' || sk.id === 'klein_blueprint_cad' || sk.id === 'cutpaper_shadowbox';

const chipColors = (sk: StyleSkin) => ({
  bg: sk.surface,
  fg: sk.cardInk ?? sk.ink,
  stroke: sk.id === 'cutpaper_shadowbox' ? '#1E2832' : sk.ink,
});

/* -------------------------------------------------------------------------- */
/* 1. WallAndGapMetaphor — 硬刚撞墙 vs 绕开缝隙（破局 / 换维度）                */
/* -------------------------------------------------------------------------- */

export const WallAndGapMetaphor: React.FC<BaseMetaphorProps> = ({
  progress,
  tSec = 0,
  width = 920,
  height = 700,
  skin,
  labels,
}) => {
  const ctx = useSkin();
  const sk = skin ?? ctx;
  const p = clampVal(progress, 0, 1);

  const wallY = height * 0.43;
  const wallH = 66;
  const wallLeft = width * 0.08;
  const wallW = width * 0.62;
  const gapCenterX = wallLeft + wallW + (width * 0.92 - (wallLeft + wallW)) * 0.5;
  const floorY = height * 0.84;

  // Phase breakdown:
  // [0.00..0.44]: 3 futile impacts against the armored wall (cracks accumulate, actor struggles)
  // [0.44..0.62]: Spotlight reveals the wide bypass gap on the right (actor shocked -> eureka)
  // [0.62..0.82]: Projectile glides effortlessly through the gap behind the wall (actor smug!)
  // [0.82..1.00]: Entire armored wall loses backing & collapses downward!
  const hitCount = p < 0.16 ? 1 : p < 0.28 ? 2 : 3;
  const hitPhase = p < 0.40 ? ((p % 0.132) / 0.132) : 1;
  const impactDt = p < 0.40 ? (p % 0.132) * 2.2 : 99;
  const gapReveal = smoothstepVal(0.38, 0.52, p);
  const bypassU = smoothstepVal(0.50, 0.74, p);
  const collapseU = smoothstepVal(0.70, 0.96, p);

  const actorX =
    p < 0.42
      ? width * 0.38
      : lerpVal(width * 0.38, gapCenterX, smoothstepVal(0.44, 0.56, p));

  const ballPosAt = (uRaw: number) => {
    const u = clampVal(uRaw, 0, 1);
    if (u < 0.40) {
      const local = (u % 0.132) / 0.132;
      const arc = Math.sin(local * Math.PI);
      return {
        x: width * 0.38 + Math.sin(u * 22) * 34,
        y: lerpVal(floorY - 96, wallY + wallH + 22, arc),
      };
    }
    if (u < 0.52) {
      const idle = (u - 0.40) / 0.12;
      return {
        x: lerpVal(width * 0.38, gapCenterX, easeOutExpoFast(idle)),
        y: floorY - 102 - Math.sin(idle * Math.PI) * 30,
      };
    }
    const b = (u - 0.52) / 0.24;
    if (b < 0.62) {
      const k = b / 0.62;
      return {
        x: gapCenterX,
        y: lerpVal(floorY - 98, height * 0.16, easeOutExpoFast(k)),
      };
    }
    const k = clampVal((b - 0.62) / 0.38, 0, 1);
    return {
      x: lerpVal(gapCenterX, wallLeft + wallW * 0.42, k),
      y: height * 0.16 + Math.sin(k * Math.PI) * -18 + k * 70,
    };
  };

  const ballNow = ballPosAt(p);
  const actorMood =
    p < 0.40 ? 'struggling' : p < 0.49 ? 'shocked' : p < 0.62 ? 'eureka' : 'smug';
  const actorSq = p < 0.40 && impactDt < 0.18 ? impactSquash(impactDt, 0.26) : {sx: 1, sy: 1};

  const wallBlocks = 4;
  const blkW = (wallW - (wallBlocks - 1) * 10) / wallBlocks;
  const wallShake = p < 0.40 && impactDt < 0.12 ? Math.sin(impactDt * 180) * 7 : 0;

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{overflow: 'visible'}}>
      {/* Ground line */}
      <line
        x1={width * 0.05}
        y1={floorY}
        x2={width * 0.95}
        y2={floorY}
        stroke={sk.ink}
        strokeWidth={3}
        opacity={0.35}
      />

      {/* Hidden side gap spotlight corridor */}
      <g opacity={gapReveal}>
        <rect
          x={wallLeft + wallW + 18}
          y={height * 0.12}
          width={width * 0.92 - (wallLeft + wallW + 18)}
          height={floorY - height * 0.12}
          rx={14}
          fill={sk.highlight}
          fillOpacity={isDarkBackdrop(sk) ? 0.2 : 0.34}
          stroke={sk.accent}
          strokeWidth={3.5}
          strokeDasharray="12 10"
        />
        {/* Upward bypass trajectory arc */}
        <path
          d={`M ${gapCenterX} ${floorY - 125} L ${gapCenterX} ${height * 0.16} L ${wallLeft + wallW * 0.48} ${height * 0.16}`}
          fill="none"
          stroke={sk.accent}
          strokeWidth={5}
          strokeLinecap="round"
          strokeDasharray="14 10"
          strokeDashoffset={-tSec * 52}
        />
        <polygon
          points={`${wallLeft + wallW * 0.48 - 18},${height * 0.16} ${wallLeft + wallW * 0.48 + 8},${height * 0.16 - 13} ${wallLeft + wallW * 0.48 + 8},${height * 0.16 + 13}`}
          fill={sk.accent}
        />
        {labels?.gap && (
          <text
            x={gapCenterX}
            y={wallY + wallH * 0.62}
            textAnchor="middle"
            fontFamily={sk.fontDisplay}
            fontSize={30}
            fontWeight={900}
            fill={isDarkBackdrop(sk) ? sk.highlight : sk.ink}
          >
            {labels.gap}
          </text>
        )}
      </g>

      {/* Soft prize targets sitting behind the armored wall */}
      {[0, 1, 2, 3].map((i) => {
        const tx = wallLeft + 18 + i * (blkW + 10);
        const ty = wallY - 58;
        const cleared = bypassU > 0.6 + i * 0.08;
        if (cleared) return null;
        return (
          <g key={`soft-${i}`}>
            <rect
              x={tx + 6}
              y={ty + 6}
              width={blkW - 24}
              height={36}
              rx={8}
              fill={sk.ink}
              opacity={0.22}
            />
            <rect
              x={tx}
              y={ty}
              width={blkW - 24}
              height={36}
              rx={8}
              fill={i % 2 === 0 ? sk.accent2 : sk.highlight}
              stroke={sk.ink}
              strokeWidth={4}
            />
          </g>
        );
      })}

      {/* Reinforced armored barrier blocks (collapse when top targets clear!) */}
      {Array.from({length: wallBlocks}).map((_, i) => {
        const bx = wallLeft + i * (blkW + 10);
        const fallT = clampVal((collapseU - i * 0.06) / 0.72, 0, 1);
        const fy = fallT * fallT * (floorY - wallY + 40);
        const rot = fallT * (i % 2 === 0 ? -1 : 1) * (32 + i * 16);
        const fx = fallT * (i - 1.5) * 44;
        const op = clampVal(1 - fallT * 0.75, 0, 1);
        return (
          <g
            key={`wall-${i}`}
            opacity={op}
            transform={`translate(${(bx + blkW / 2 + fx).toFixed(1)}, ${(wallY + wallH / 2 + fy + wallShake * (i === 1 ? 1 : 0.4)).toFixed(1)}) rotate(${rot.toFixed(1)})`}
          >
            <rect x={-blkW / 2 + 7} y={-wallH / 2 + 8} width={blkW} height={wallH} rx={8} fill={sk.ink} opacity={0.35} />
            <rect
              x={-blkW / 2}
              y={-wallH / 2}
              width={blkW}
              height={wallH}
              rx={8}
              fill={sk.id === 'klein_blueprint_cad' ? '#1E2C4A' : '#2D3138'}
              stroke={sk.ink}
              strokeWidth={4.5}
            />
            {/* Corner steel rivets = unmistakably armored wall */}
            {[
              [-blkW / 2 + 12, -wallH / 2 + 12],
              [blkW / 2 - 12, -wallH / 2 + 12],
              [-blkW / 2 + 12, wallH / 2 - 12],
              [blkW / 2 - 12, wallH / 2 - 12],
            ].map(([rx, ry], k) => (
              <circle key={k} cx={rx} cy={ry} r={4} fill="#C6CBD4" />
            ))}
            {/* Accumulating stress cracks on brute strikes */}
            {i === 1 && hitCount >= 1 && (
              <path
                d={`M -16 ${wallH / 2} L -4 0 L 14 -14`}
                fill="none"
                stroke={sk.highlight}
                strokeWidth={3.5}
                strokeLinecap="round"
              />
            )}
            {i === 1 && hitCount >= 2 && (
              <path
                d={`M 18 ${wallH / 2} L 6 8 L -18 -20`}
                fill="none"
                stroke={sk.accent}
                strokeWidth={3.5}
                strokeLinecap="round"
              />
            )}
          </g>
        );
      })}

      {/* Impact ring on brute wall hits */}
      {p < 0.44 && hitPhase > 0.44 && hitPhase < 0.72 && (
        <ImpactShockRing
          cx={wallLeft + wallW * 0.42}
          cy={wallY + wallH + 6}
          dtSec={(hitPhase - 0.44) * 0.9}
          durationSec={0.34}
          maxRadius={92}
          color={sk.accent}
          sparks={7}
          seed={hitCount * 11}
        />
      )}

      {/* Collapse boom shockwave */}
      {collapseU > 0.04 && collapseU < 0.85 && (
        <ImpactShockRing
          cx={wallLeft + wallW * 0.5}
          cy={wallY + wallH * 0.6}
          dtSec={collapseU * 0.55}
          durationSec={0.5}
          maxRadius={240}
          color={sk.highlight}
          inkColor={sk.ink}
          sparks={12}
          seed={99}
        />
      )}

      {/* Smear trail + projectile */}
      <SmearTrail
        posAt={(f) => ballPosAt(p + (f - 0) * 0.004)}
        frame={0}
        count={4}
        lagStep={2.4}
        radius={21}
        color={p < 0.58 ? sk.accent : sk.highlight}
        minSpeed={0.1}
        opacityScale={0.36}
      />
      <g transform={`translate(${ballNow.x.toFixed(1)}, ${ballNow.y.toFixed(1)})`}>
        <circle cx={4} cy={5} r={22} fill={sk.ink} opacity={0.35} />
        <circle
          cx={0}
          cy={0}
          r={22}
          fill={p < 0.58 ? sk.surface : sk.highlight}
          stroke={sk.ink}
          strokeWidth={5}
        />
        <ellipse cx={-7} cy={-7} rx={6} ry={4} fill="#FFF" opacity={0.78} transform="rotate(-28 -7 -7)" />
      </g>

      {/* Expressive Actor reacting to futility -> gap -> effortless win */}
      <ExpressiveActor
        cx={actorX}
        cy={floorY - 46}
        size={92}
        shape="pill"
        mood={actorMood}
        bodyColor={p < 0.44 ? sk.accent : p < 0.62 ? sk.highlight : sk.surface}
        accentColor={sk.highlight}
        inkColor={sk.cardInk ?? (isDarkBackdrop(sk) ? '#14110F' : sk.ink)}
        lookAt={ballNow}
        sx={actorSq.sx}
        sy={actorSq.sy}
        t={tSec}
        shadesDrop={smoothstepVal(0.66, 0.78, p)}
        seed={4}
      />

      {/* Minimal optional single-word status stamp */}
      {labels?.wall && p < 0.48 && (
        <text
          x={wallLeft + wallW * 0.5}
          y={wallY - 76}
          textAnchor="middle"
          fontFamily={sk.fontDisplay}
          fontSize={28}
          fontWeight={900}
          fill={sk.inkMuted}
        >
          {labels.wall}
        </text>
      )}
    </svg>
  );
};

/* -------------------------------------------------------------------------- */
/* 2. LeverageScaleMetaphor — 蛮力堆量 vs 支点杠杆（借力撬动）                   */
/* -------------------------------------------------------------------------- */

export const LeverageScaleMetaphor: React.FC<BaseMetaphorProps> = ({
  progress,
  tSec = 0,
  width = 920,
  height = 660,
  skin,
  labels,
}) => {
  const ctx = useSkin();
  const sk = skin ?? ctx;
  const p = clampVal(progress, 0, 1);

  const floorY = height * 0.84;
  const beamW = width * 0.78;
  const beamMidX = width * 0.5;
  const fulcrumH = 92;

  // Phase 1 [0..0.30]: Heavy blocks slam onto left arm (beam pinned down on left!)
  // Phase 2 [0.30..0.52]: Fulcrum glides toward heavy blocks (leverage!)
  // Phase 3 [0.48..0.88]: Tiny glowing smart-unit drops onto long right arm -> lifts entire stack!
  const fulcrumShift = anticipationPunch(smoothstepVal(0.28, 0.54, p), {pullback: 0.08, overshoot: 0.1});
  const fulcrumX = lerpVal(beamMidX, beamMidX - beamW * 0.2, fulcrumShift);
  const fulcrumY = floorY - fulcrumH;

  const smartDropU = smoothstepVal(0.46, 0.62, p);
  const flipU = anticipationPunch(smoothstepVal(0.60, 0.86, p), {pullback: 0.12, overshoot: 0.2});
  const heavyFall = smoothstepVal(0.04, 0.22, p);

  // Beam tilt in deg: starts heavy-left (+14 deg), pivots effortlessly to right-down (-13 deg)!
  const tiltDeg = lerpVal(13 * easeOutBack(heavyFall), -13, flipU);
  const pivotLocalX = fulcrumX - beamMidX; // shift relative to beam center

  const leftStack = [0, 1, 2, 3, 4];
  const smartY =
    smartDropU < 1
      ? lerpVal(height * 0.08, fulcrumY - 125, smartDropU * smartDropU)
      : fulcrumY - 125;

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{overflow: 'visible'}}>
      {/* Floor baseline */}
      <line x1={width * 0.06} y1={floorY} x2={width * 0.94} y2={floorY} stroke={sk.ink} strokeWidth={3} opacity={0.38} />
      <GroundShadow cx={fulcrumX} cy={floorY + 4} baseRx={130} maxOpacity={0.22} color={sk.ink} />

      {/* Sliding track marks under fulcrum */}
      <line
        x1={beamMidX - beamW * 0.24}
        y1={floorY - 6}
        x2={beamMidX + beamW * 0.06}
        y2={floorY - 6}
        stroke={sk.accent}
        strokeWidth={4}
        strokeDasharray="10 8"
        opacity={smoothstepVal(0.32, 0.45, p) * 0.7}
      />

      {/* Tilting rigid beam + weights mounted in beam-local frame */}
      <g transform={`translate(${fulcrumX.toFixed(1)}, ${fulcrumY.toFixed(1)}) rotate(${(-tiltDeg).toFixed(2)})`}>
        {/* Beam body offset so fulcrum slides smoothly beneath it */}
        <g transform={`translate(${(-pivotLocalX).toFixed(1)}, 0)`}>
          <rect
            x={-beamW / 2 + 6}
            y={-8}
            width={beamW}
            height={22}
            rx={6}
            fill={sk.ink}
            opacity={0.28}
          />
          <rect
            x={-beamW / 2}
            y={-12}
            width={beamW}
            height={22}
            rx={6}
            fill={sk.surface}
            stroke={sk.ink}
            strokeWidth={5}
          />
          {/* Lever arm graduation ticks */}
          {Array.from({length: 13}).map((_, i) => {
            const tx = -beamW / 2 + 30 + i * ((beamW - 60) / 12);
            return (
              <line
                key={i}
                x1={tx}
                y1={-12}
                x2={tx}
                y2={i % 3 === 0 ? 2 : -4}
                stroke={sk.ink}
                strokeWidth={2}
                opacity={0.45}
              />
            );
          })}

          {/* Heavy brute-force stack on LEFT side */}
          {leftStack.map((i) => {
            const stagger = clampVal((heavyFall * 1.4 - i * 0.14) / 0.55, 0, 1);
            const fallOff = (1 - easeOutBack(stagger, 1.3)) * -200;
            const bw = 112 - i * 6;
            const bh = 38;
            const by = -12 - (i + 1) * (bh + 3) + fallOff;
            return (
              <g key={`blk-${i}`} opacity={stagger > 0.01 ? 1 : 0}>
                <rect x={-beamW * 0.34 - bw / 2 + 5} y={by + 5} width={bw} height={bh} rx={5} fill={sk.ink} opacity={0.3} />
                <rect
                  x={-beamW * 0.34 - bw / 2}
                  y={by}
                  width={bw}
                  height={bh}
                  rx={5}
                  fill={i % 2 === 0 ? sk.inkMuted : '#3B3F46'}
                  stroke={sk.ink}
                  strokeWidth={4}
                />
              </g>
            );
          })}
          {labels?.heavy && (
            <text
              x={-beamW * 0.34}
              y={-236}
              textAnchor="middle"
              fontFamily={sk.fontDisplay}
              fontSize={30}
              fontWeight={900}
              fill={sk.ink}
            >
              {labels.heavy}
            </text>
          )}

          {/* Small high-leverage glowing smart unit seated on far RIGHT */}
          {smartDropU >= 0.99 && (
            <ExpressiveActor
              cx={beamW * 0.38}
              cy={-54}
              size={74}
              shape="orb"
              mood={flipU > 0.45 ? 'smug' : 'eureka'}
              bodyColor={sk.accent}
              accentColor={sk.highlight}
              inkColor={sk.cardInk ?? (isDarkBackdrop(sk) ? '#14110F' : sk.ink)}
              t={tSec}
              showShadow={false}
              shadesDrop={smoothstepVal(0.76, 0.9, p)}
              seed={9}
            />
          )}
          {labels?.smart && smartDropU >= 0.7 && (
            <text
              x={beamW * 0.38}
              y={-114}
              textAnchor="middle"
              fontFamily={sk.fontDisplay}
              fontSize={30}
              fontWeight={900}
              fill={sk.accent}
            >
              {labels.smart}
            </text>
          )}
        </g>
      </g>

      {/* Falling smart unit before contact */}
      {smartDropU > 0.01 && smartDropU < 0.99 && (
        <ExpressiveActor
          cx={beamMidX + beamW * 0.38}
          cy={smartY}
          size={74}
          shape="orb"
          mood="focused"
          bodyColor={sk.accent}
          accentColor={sk.highlight}
          inkColor={sk.cardInk ?? (isDarkBackdrop(sk) ? '#14110F' : sk.ink)}
          sx={0.84}
          sy={1.19}
          t={tSec}
          showShadow={false}
          seed={9}
        />
      )}

      {/* Impact ring when smart unit lands on far arm */}
      {p >= 0.72 && p <= 0.88 && (
        <ImpactShockRing
          cx={beamMidX + beamW * 0.36}
          cy={fulcrumY - 12}
          dtSec={(p - 0.72) * 2.4}
          durationSec={0.38}
          maxRadius={110}
          color={sk.accent}
          sparks={9}
          seed={21}
        />
      )}

      {/* Solid triangular fulcrum wedge */}
      <g>
        <polygon
          points={`${fulcrumX + 8},${fulcrumY + 4} ${fulcrumX - 42 + 8},${floorY} ${fulcrumX + 42 + 8},${floorY}`}
          fill={sk.ink}
          opacity={0.25}
        />
        <polygon
          points={`${fulcrumX},${fulcrumY} ${fulcrumX - 42},${floorY} ${fulcrumX + 42},${floorY}`}
          fill={sk.accent}
          stroke={sk.ink}
          strokeWidth={5}
          strokeLinejoin="round"
        />
        <circle cx={fulcrumX} cy={fulcrumY + 12} r={9} fill={sk.surface} stroke={sk.ink} strokeWidth={4} />
      </g>

      {labels?.fulcrum && p > 0.36 && (
        <text
          x={fulcrumX}
          y={floorY + 44}
          textAnchor="middle"
          fontFamily={sk.fontDisplay}
          fontSize={26}
          fontWeight={900}
          fill={sk.accent}
        >
          {labels.fulcrum}
        </text>
      )}
    </svg>
  );
};

/* -------------------------------------------------------------------------- */
/* 3. DominoCascadeMetaphor — 几何倍增连锁反应（微习惯 / 复利）                 */
/* -------------------------------------------------------------------------- */

export const DominoCascadeMetaphor: React.FC<BaseMetaphorProps> = ({
  progress,
  tSec = 0,
  width = 940,
  height = 660,
  skin,
  labels,
}) => {
  const ctx = useSkin();
  const sk = skin ?? ctx;
  const p = clampVal(progress, 0, 1);

  const floorY = height * 0.84;
  const count = 8;
  // Exponentially growing heights: tiny chip (52px) -> towering monolith (365px)!
  const heights = Array.from({length: count}, (_, i) => 52 * Math.pow(1.32, i));
  const widths = Array.from({length: count}, (_, i) => 18 + i * 5.2);
  const startX = width * 0.14;
  const totalSpan = width * 0.72;

  const xs: number[] = [];
  let cursor = startX;
  for (let i = 0; i < count; i++) {
    xs.push(cursor);
    cursor += (totalSpan / count) * (0.68 + i * 0.11);
  }

  // Trigger wave marches cleanly from domino 0 to monolith (count-1)
  const triggerAt = (i: number) => 0.12 + i * 0.088;
  const hitMonolith = p > triggerAt(count - 1) + 0.08;

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{overflow: 'visible'}}>
      <line x1={width * 0.05} y1={floorY} x2={width * 0.95} y2={floorY} stroke={sk.ink} strokeWidth={3} opacity={0.38} />

      {/* Subtle scale ratio curve connecting tops (shows exponential compounding visually!) */}
      <path
        d={xs.map((x, i) => `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${(floorY - heights[i] - 24).toFixed(1)}`).join(' ')}
        fill="none"
        stroke={sk.accent}
        strokeWidth={3}
        strokeDasharray="8 8"
        opacity={0.48}
      />

      {/* Tiny pusher actor nudging domino #0 */}
      <ExpressiveActor
        cx={lerpVal(startX - 110, startX - 42, smoothstepVal(0, 0.14, p))}
        cy={floorY - 36}
        size={64}
        shape="orb"
        mood={hitMonolith ? 'smug' : p > 0.12 ? 'eureka' : 'focused'}
        bodyColor={sk.accent}
        accentColor={sk.highlight}
        inkColor={sk.cardInk ?? (isDarkBackdrop(sk) ? '#14110F' : sk.ink)}
        t={tSec}
        seed={7}
      />

      {/* Dominoes rotating from bottom-right pivot */}
      {xs.map((x, i) => {
        const h = heights[i];
        const w = widths[i];
        const localU = clampVal((p - triggerAt(i)) / 0.16, 0, 1);
        const angle = localU === 0 ? 0 : (i === count - 1 ? 82 : 64) * easeOutBack(localU, 1.15);
        const isLast = i === count - 1;
        const fill = isLast ? sk.accent : i % 2 === 0 ? sk.surface : sk.accent2;
        return (
          <g key={i}>
            <GroundShadow cx={x + Math.sin((angle * Math.PI) / 180) * h * 0.45} cy={floorY + 3} baseRx={w * 0.9 + localU * 32} maxOpacity={0.22} color={sk.ink} />
            <g transform={`translate(${x.toFixed(1)}, ${floorY.toFixed(1)}) rotate(${angle.toFixed(2)})`}>
              <rect x={-w + 5} y={-h + 5} width={w} height={h} rx={5} fill={sk.ink} opacity={0.26} />
              <rect
                x={-w}
                y={-h}
                width={w}
                height={h}
                rx={5}
                fill={fill}
                stroke={sk.ink}
                strokeWidth={isLast ? 5.5 : 4}
              />
              {/* Crisp top index stripe */}
              <rect
                x={-w + 4}
                y={-h + 8}
                width={Math.max(4, w - 8)}
                height={Math.min(18, h * 0.14)}
                rx={2}
                fill={sk.highlight}
                opacity={isLast ? 0.95 : 0.72}
              />
            </g>
            {/* Tiny impact spark between dominoes */}
            {localU > 0.45 && localU < 0.85 && (
              <ImpactShockRing
                cx={x + (xs[Math.min(count - 1, i + 1)] - x) * 0.5}
                cy={floorY - h * 0.52}
                dtSec={(localU - 0.45) * 0.55}
                durationSec={0.28}
                maxRadius={38 + i * 9}
                color={isLast ? sk.highlight : sk.accent}
                sparks={5}
                seed={i * 13}
              />
            )}
          </g>
        );
      })}

      {/* Big monolith slam ring */}
      {hitMonolith && (
        <ImpactShockRing
          cx={xs[count - 1] + 150}
          cy={floorY - 12}
          dtSec={(p - (triggerAt(count - 1) + 0.08)) * 2.2}
          durationSec={0.45}
          maxRadius={170}
          color={sk.accent}
          inkColor={sk.ink}
          sparks={10}
          seed={77}
        />
      )}

      {labels?.start && (
        <text x={startX} y={floorY - heights[0] - 46} textAnchor="middle" fontFamily={sk.fontDisplay} fontSize={26} fontWeight={900} fill={sk.ink}>
          {labels.start}
        </text>
      )}
      {labels?.end && (
        <text x={xs[count - 1] - 18} y={floorY - heights[count - 1] - 28} textAnchor="middle" fontFamily={sk.fontDisplay} fontSize={32} fontWeight={900} fill={sk.accent}>
          {labels.end}
        </text>
      )}
    </svg>
  );
};

/* -------------------------------------------------------------------------- */
/* 4. SignalPrismMetaphor — 噪声迷雾折射为清晰信号轨道（去芜存菁 / 本质拆解）   */
/* -------------------------------------------------------------------------- */

export const SignalPrismMetaphor: React.FC<BaseMetaphorProps> = ({
  progress,
  tSec = 0,
  width = 920,
  height = 640,
  skin,
  labels,
}) => {
  const ctx = useSkin();
  const sk = skin ?? ctx;
  const p = clampVal(progress, 0, 1);

  const prismX = width * 0.46;
  const prismY = height * 0.5;
  const prismR = 122;
  const beamReveal = smoothstepVal(0.24, 0.78, p);
  const channels = [
    {yOff: -120, color: sk.accent, label: labels?.ch1 ?? ''},
    {yOff: 0, color: sk.highlight, label: labels?.ch2 ?? ''},
    {yOff: 120, color: sk.accent2, label: labels?.ch3 ?? ''},
  ];

  // Chaotic noise field swirling toward prism from left
  const noiseNodes = Array.from({length: 26}, (_, i) => {
    const seed = i * 17.3 + 4.1;
    const lane = ((i % 7) - 3) * 44;
    const drift = ((tSec * (90 + detHash(seed) * 110) + detHash(seed + 2) * 380) % (prismX - 60));
    const nx = 44 + drift;
    const ny = prismY + lane + Math.sin(tSec * (3 + detHash(seed) * 4) + seed) * 28;
    const r = 6 + detHash(seed + 5) * 10;
    const rot = tSec * 90 + seed * 30;
    return {nx, ny, r, rot, kind: i % 3};
  });

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{overflow: 'visible'}}>
      {/* Swirling left-side chaotic noise particles */}
      {noiseNodes.map((n, i) => (
        <g key={i} transform={`translate(${n.nx.toFixed(1)}, ${n.ny.toFixed(1)}) rotate(${n.rot.toFixed(1)})`} opacity={0.62}>
          {n.kind === 0 && <rect x={-n.r} y={-n.r * 0.4} width={n.r * 2} height={n.r * 0.8} fill={sk.inkMuted} rx={2} />}
          {n.kind === 1 && <circle cx={0} cy={0} r={n.r * 0.65} fill={sk.inkMuted} />}
          {n.kind === 2 && <line x1={-n.r} y1={0} x2={n.r} y2={0} stroke={sk.ink} strokeWidth={3} strokeLinecap="round" />}
        </g>
      ))}

      {/* Clean refracted parallel signal beams exiting prism */}
      {channels.map((ch, i) => {
        const xEnd = lerpVal(prismX + 42, width * 0.9, clampVal(beamReveal * 1.25 - i * 0.14, 0, 1));
        const yEnd = prismY + ch.yOff;
        return (
          <g key={i}>
            <path
              d={`M ${prismX + 34} ${prismY} L ${prismX + 128} ${yEnd} L ${xEnd} ${yEnd}`}
              fill="none"
              stroke={ch.color}
              strokeWidth={18}
              strokeOpacity={0.2}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <path
              d={`M ${prismX + 34} ${prismY} L ${prismX + 128} ${yEnd} L ${xEnd} ${yEnd}`}
              fill="none"
              stroke={ch.color}
              strokeWidth={7}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            {beamReveal > 0.35 && (
              <circle cx={xEnd} cy={yEnd} r={10} fill={ch.color} stroke={sk.ink} strokeWidth={3.5} />
            )}
            {/* Animated traveling signal pulse packet */}
            {beamReveal > 0.45 && (() => {
              const frac = (tSec * (0.9 + i * 0.14) + i * 0.31) % 1;
              const px = lerpVal(prismX + 128, xEnd, frac);
              return (
                <circle
                  cx={px}
                  cy={yEnd}
                  r={7}
                  fill="#FFFFFF"
                  stroke={ch.color}
                  strokeWidth={3}
                  opacity={0.92}
                />
              );
            })()}
            {ch.label && beamReveal > 0.55 && (
              <text
                x={width * 0.9}
                y={yEnd - 22}
                textAnchor="end"
                fontFamily={sk.fontDisplay}
                fontSize={28}
                fontWeight={900}
                fill={sk.ink}
              >
                {ch.label}
              </text>
            )}
          </g>
        );
      })}

      {/* Central optical crystal prism */}
      <g transform={`translate(${prismX}, ${prismY})`}>
        {/* Soft prism glow halo */}
        <polygon
          points={`0,${-prismR - 14} ${prismR + 12},${prismR * 0.86} ${-prismR - 12},${prismR * 0.86}`}
          fill={sk.highlight}
          opacity={0.14 + 0.08 * Math.sin(tSec * 3)}
        />
        <polygon
          points={`8,${-prismR + 8} ${prismR + 8},${prismR * 0.82} ${-prismR + 8},${prismR * 0.82}`}
          fill={sk.ink}
          opacity={0.28}
        />
        <polygon
          points={`0,${-prismR} ${prismR},${prismR * 0.78} ${-prismR},${prismR * 0.78}`}
          fill={isDarkBackdrop(sk) ? 'rgba(255,255,255,0.16)' : sk.surface}
          stroke={sk.ink}
          strokeWidth={5.5}
          strokeLinejoin="round"
        />
        {/* Internal refraction facet */}
        <polygon
          points={`0,${-prismR + 18} ${prismR * 0.28},${prismR * 0.68} ${-prismR * 0.52},${prismR * 0.68}`}
          fill={sk.accent2}
          opacity={0.18}
        />
        <line x1={-12} y1={-prismR + 30} x2={-prismR * 0.55} y2={prismR * 0.58} stroke="#FFFFFF" strokeWidth={4} opacity={0.65} strokeLinecap="round" />
      </g>

      {labels?.noise && (
        <text x={width * 0.16} y={height * 0.16} textAnchor="middle" fontFamily={sk.fontDisplay} fontSize={28} fontWeight={900} fill={sk.inkMuted}>
          {labels.noise}
        </text>
      )}
    </svg>
  );
};

/* -------------------------------------------------------------------------- */
/* 5. OrbitEscapeMetaphor — 死循环车辙与逃逸轨道（破内耗 / 跃迁）              */
/* -------------------------------------------------------------------------- */

export const OrbitEscapeMetaphor: React.FC<BaseMetaphorProps> = ({
  progress,
  tSec = 0,
  width = 900,
  height = 680,
  skin,
  labels,
}) => {
  const ctx = useSkin();
  const sk = skin ?? ctx;
  const p = clampVal(progress, 0, 1);

  const cx = width * 0.34;
  const cy = height * 0.60;
  const orbitR = Math.min(width, height) * 0.24;

  // Exact quadratic Bezier escape curve shared between rendered path & actor!
  const p0 = {x: cx + orbitR, y: cy};
  const p1 = {x: cx + orbitR + 65, y: cy - 260};
  const p2 = {x: width * 0.88, y: height * 0.14};
  const bezierAt = (e: number) => {
    const k = 1 - e;
    return {
      x: k * k * p0.x + 2 * k * e * p1.x + e * e * p2.x,
      y: k * k * p0.y + 2 * k * e * p1.y + e * e * p2.y,
    };
  };

  // [0..0.48]: Actor runs round & round worn rut loop (2.25 laps -> lands cleanly at 3 o'clock tangent!)
  // [0.48..1.00]: Tiny impulse nudge launches actor along exact rising Bezier arc!
  const escapeStart = 0.48;
  const isEscaping = p >= escapeStart;
  const rutDepth = smoothstepVal(0, escapeStart, p);

  const posAt = (uRaw: number) => {
    const u = clampVal(uRaw, 0, 1);
    if (u < escapeStart) {
      // End precisely at angle 0 (3 o'clock = p0!) so transition is seamless
      const angle = ((u / escapeStart) * 2.0 - 0.5) * Math.PI * 2 + Math.PI * 0.5;
      // Start at top (-PI/2), finish at right (0) after 2.25 laps
      const theta = -Math.PI * 0.5 + (u / escapeStart) * (2.25 * Math.PI * 2);
      void angle;
      return {
        x: cx + Math.cos(theta) * orbitR,
        y: cy + Math.sin(theta) * orbitR,
      };
    }
    const e = (u - escapeStart) / (1 - escapeStart);
    return bezierAt(easeOutExpoFast(e));
  };

  const now = posAt(p);
  const escTrailProg = isEscaping ? easeOutExpoFast((p - escapeStart) / (1 - escapeStart)) : 0;

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{overflow: 'visible'}}>
      {/* Subtle macro ink pulse ripples expanding from center during escape for strong full-stage energy */}
      {isEscaping && (
        <circle
          cx={cx}
          cy={cy}
          r={orbitR + escTrailProg * 280}
          fill={sk.accent}
          opacity={(1 - escTrailProg) * 0.14}
        />
      )}
      {/* Worn circular rut scars darkening with each futile lap */}
      {[0, 1, 2].map((i) => (
        <circle
          key={i}
          cx={cx}
          cy={cy}
          r={orbitR + (i - 1) * 7}
          fill="none"
          stroke={sk.ink}
          strokeWidth={2 + rutDepth * 7 - i * 1.2}
          strokeDasharray={i === 1 ? 'none' : '16 12'}
          opacity={0.14 + rutDepth * 0.25}
        />
      ))}

      {/* Faint ghost preview of the escape tangent */}
      <path
        d={`M ${p0.x} ${p0.y} Q ${p1.x} ${p1.y} ${p2.x} ${p2.y}`}
        fill="none"
        stroke={sk.accent}
        strokeWidth={3}
        strokeDasharray="10 12"
        opacity={0.28}
      />

      {/* Bold solid escape golden trajectory painted right behind the escaping actor */}
      {isEscaping && (
        <path
          d={`M ${p0.x} ${p0.y} Q ${p1.x} ${p1.y} ${p2.x} ${p2.y}`}
          fill="none"
          stroke={sk.accent}
          strokeWidth={11}
          strokeLinecap="round"
          pathLength={100}
          strokeDasharray="100 100"
          strokeDashoffset={100 * (1 - escTrailProg)}
        />
      )}

      {/* Breakout target star marker at apex */}
      <polygon
        points={`${p2.x},${p2.y - 22} ${p2.x + 8},${p2.y - 8} ${p2.x + 22},${p2.y} ${p2.x + 8},${p2.y + 8} ${p2.x},${p2.y + 22} ${p2.x - 8},${p2.y + 8} ${p2.x - 22},${p2.y} ${p2.x - 8},${p2.y - 8}`}
        fill={sk.highlight}
        stroke={sk.ink}
        strokeWidth={3}
        opacity={0.45 + 0.55 * escTrailProg}
      />

      {/* Tiny nudge chevron at breakout tangent */}
      {p >= escapeStart - 0.06 && (
        <ImpactShockRing
          cx={p0.x}
          cy={p0.y}
          dtSec={Math.max(0, (p - (escapeStart - 0.06)) * 2.0)}
          durationSec={0.45}
          maxRadius={135}
          color={sk.highlight}
          inkColor={sk.ink}
          sparks={9}
          seed={44}
        />
      )}

      {/* Motion smear trail behind orbiting/escaping actor */}
      <SmearTrail
        posAt={(f) => posAt(p + f * 0.006)}
        frame={0}
        count={6}
        lagStep={1.8}
        radius={24}
        color={isEscaping ? sk.highlight : sk.inkMuted}
        minSpeed={0.05}
        opacityScale={0.42}
      />

      {/* Expressive Actor */}
      <ExpressiveActor
        cx={now.x}
        cy={now.y}
        size={72}
        shape="orb"
        mood={p < 0.35 ? 'focused' : p < escapeStart ? 'exhausted' : p < 0.78 ? 'eureka' : 'smug'}
        bodyColor={isEscaping ? sk.accent : sk.surface}
        accentColor={sk.highlight}
        inkColor={sk.cardInk ?? (isDarkBackdrop(sk) ? '#14110F' : sk.ink)}
        t={tSec}
        showShadow={false}
        shadesDrop={smoothstepVal(0.76, 0.88, p)}
        seed={12}
      />

      {labels?.loop && (
        <text x={cx} y={cy + 10} textAnchor="middle" fontFamily={sk.fontDisplay} fontSize={32} fontWeight={900} fill={sk.inkMuted} opacity={0.85}>
          {labels.loop}
        </text>
      )}
      {labels?.escape && escTrailProg > 0.45 && (
        <text x={width * 0.82} y={height * 0.25} textAnchor="middle" fontFamily={sk.fontDisplay} fontSize={32} fontWeight={900} fill={sk.accent}>
          {labels.escape}
        </text>
      )}
    </svg>
  );
};

/* -------------------------------------------------------------------------- */
/* 6. IcebergCrossSectionMetaphor — 冰山切面与隐形体量（表象 vs 冰下代价）       */
/* -------------------------------------------------------------------------- */

export const IcebergCrossSectionMetaphor: React.FC<BaseMetaphorProps> = ({
  progress,
  tSec = 0,
  width = 920,
  height = 700,
  skin,
  labels,
}) => {
  const ctx = useSkin();
  const sk = skin ?? ctx;
  const p = clampVal(progress, 0, 1);
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const clipSub = `ice-sub-${uid}`;

  // Waterline rises upward smoothly, revealing the monumental hidden mass underneath!
  const revealU = smoothstepVal(0.12, 0.86, p);
  const waterY = lerpVal(height * 0.56, height * 0.27, revealU);
  const wavePath = `M 0 ${waterY.toFixed(1)} Q ${width * 0.25} ${(waterY + Math.sin(tSec * 2.2) * 10).toFixed(1)} ${width * 0.5} ${waterY.toFixed(1)} T ${width} ${waterY.toFixed(1)} L ${width} ${height} L 0 ${height} Z`;
  const chip = chipColors(sk);

  // Iceberg silhouette: tiny crisp tip, colossal faceted submerged base
  const tipX = width * 0.5;
  const bob = Math.sin(tSec * 1.4) * 5;
  const bergTop = waterY - 122 + bob;
  const bergPts = [
    `${tipX},${bergTop}`,
    `${tipX + 74},${waterY - 10 + bob}`,
    `${tipX + 204},${waterY + 130 + bob}`,
    `${tipX + 162},${waterY + 340 + bob}`,
    `${tipX - 28},${waterY + 420 + bob}`,
    `${tipX - 188},${waterY + 290 + bob}`,
    `${tipX - 152},${waterY + 100 + bob}`,
    `${tipX - 66},${waterY - 8 + bob}`,
  ].join(' ');

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{overflow: 'visible'}}>
      <defs>
        <clipPath id={clipSub}>
          <path d={wavePath} />
        </clipPath>
      </defs>

      {/* Deep submerged water volume */}
      <path d={wavePath} fill={sk.accent2} opacity={isDarkBackdrop(sk) ? 0.34 : 0.22} />

      {/* Subtle horizontal depth scale lines inside water */}
      <g clipPath={`url(#${clipSub})`} opacity={0.35}>
        {[1, 2, 3, 4].map((d) => {
          const ly = waterY + d * 95;
          return (
            <g key={d}>
              <line x1={32} y1={ly} x2={width - 32} y2={ly} stroke={sk.ink} strokeWidth={1.5} strokeDasharray="6 10" />
              <text x={44} y={ly - 6} fontFamily={sk.fontMono} fontSize={15} fill={sk.inkMuted} fontWeight={700}>
                {`-${d * 25}%`}
              </text>
            </g>
          );
        })}
      </g>

      {/* Iceberg body (uses cardInk outline on shadowbox so silhouette stays razor crisp!) */}
      <polygon points={bergPts} fill={sk.surface} stroke={sk.cardInk ?? sk.ink} strokeWidth={5} strokeLinejoin="round" />
      {/* Faceted cool shadow plane on right side */}
      <polygon
        points={`${tipX},${bergTop} ${tipX + 74},${waterY - 10 + bob} ${tipX + 204},${waterY + 130 + bob} ${tipX + 162},${waterY + 340 + bob} ${tipX - 28},${waterY + 420 + bob} ${tipX + 12},${waterY + 100 + bob}`}
        fill={sk.accent2}
        opacity={0.28}
      />

      {/* Underwater tint wash layered over submerged portion */}
      <g clipPath={`url(#${clipSub})`}>
        <polygon points={bergPts} fill={sk.accent2} opacity={0.42} />
      </g>

      {/* Sparkling living waterline crest */}
      <path
        d={`M 0 ${waterY.toFixed(1)} Q ${width * 0.25} ${(waterY + Math.sin(tSec * 2.2) * 10).toFixed(1)} ${width * 0.5} ${waterY.toFixed(1)} T ${width} ${waterY.toFixed(1)}`}
        fill="none"
        stroke={sk.highlight}
        strokeWidth={6}
        strokeLinecap="round"
      />

      {/* Crisp callout labels (above vs submerged mass) */}
      {labels?.tip && (
        <g transform={`translate(${tipX + 150}, ${bergTop + 56})`}>
          <line x1={-88} y1={0} x2={-16} y2={0} stroke={sk.ink} strokeWidth={3} />
          <text x={-8} y={9} fontFamily={sk.fontDisplay} fontSize={28} fontWeight={900} fill={sk.ink}>
            {labels.tip}
          </text>
        </g>
      )}
      {labels?.depth && revealU > 0.45 && (
        <g opacity={smoothstepVal(0.45, 0.72, revealU)}>
          <rect
            x={tipX - 108}
            y={waterY + 178}
            width={216}
            height={54}
            rx={8}
            fill={chip.bg}
            stroke={chip.stroke}
            strokeWidth={3.5}
          />
          <text
            x={tipX}
            y={waterY + 215}
            textAnchor="middle"
            fontFamily={sk.fontDisplay}
            fontSize={30}
            fontWeight={900}
            fill={sk.accent}
          >
            {labels.depth}
          </text>
        </g>
      )}
    </svg>
  );
};

/* -------------------------------------------------------------------------- */
/* 7. XRayLensReveal — 光学透视镜剥离表象（现象 vs 底层机制）                   */
/* -------------------------------------------------------------------------- */

export const XRayLensReveal: React.FC<{
  lensX: number;
  lensY: number;
  radius?: number;
  width?: number;
  height?: number;
  surfaceLayer: React.ReactNode;
  truthLayer: React.ReactNode;
  skin?: StyleSkin;
}> = ({lensX, lensY, radius = 155, width = 920, height = 640, surfaceLayer, truthLayer, skin}) => {
  const ctx = useSkin();
  const sk = skin ?? ctx;
  return (
    <div style={{position: 'relative', width, height, overflow: 'hidden'}}>
      {/* Base surface illusion layer */}
      <div style={{position: 'absolute', inset: 0}}>{surfaceLayer}</div>
      {/* Clipped hidden mechanism layer inside optical lens */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          clipPath: `circle(${radius}px at ${lensX}px ${lensY}px)`,
        }}
      >
        {truthLayer}
      </div>
      {/* Precision glass bezel & crosshair handle */}
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        style={{position: 'absolute', inset: 0, pointerEvents: 'none'}}
      >
        <line
          x1={lensX + radius * 0.7}
          y1={lensY + radius * 0.7}
          x2={lensX + radius * 1.24}
          y2={lensY + radius * 1.24}
          stroke={sk.ink}
          strokeWidth={18}
          strokeLinecap="round"
        />
        <circle cx={lensX} cy={lensY} r={radius + 6} fill="none" stroke={sk.ink} strokeWidth={11} />
        <circle cx={lensX} cy={lensY} r={radius} fill="none" stroke={sk.accent} strokeWidth={5} />
        {/* Optical crescent sheen */}
        <path
          d={`M ${lensX - radius * 0.56} ${lensY - radius * 0.5} A ${radius * 0.78} ${radius * 0.78} 0 0 1 ${lensX + radius * 0.14} ${lensY - radius * 0.74}`}
          fill="none"
          stroke="#FFFFFF"
          strokeWidth={7}
          strokeLinecap="round"
          opacity={0.5}
        />
      </svg>
    </div>
  );
};
