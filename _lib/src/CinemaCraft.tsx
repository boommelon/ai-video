/**
 * CinemaCraft — Film-grade tactile micro-craft & physical hardware primitives for Remotion (V4.3).
 *
 * Components:
 * 1. CameraImpactRig       — Multi-beat impact shake (`dampedSettle` + deterministic jitter) + flash/RGB pulse.
 * 2. FilmAtmosphereOverlay — 12fps quantized film grain (`quantizeFrame(frame, 3)`) + optical vignette + dark/paper lighting.
 * 3. KineticWordSlam       — High-density 0.8-1.2s fast-cut editorial slam (1.32->0.98->1.0 + blur + shake + echo trail).
 * 4. AnalogMeterFrame      — Precision brushed-metal oscilloscope/instrument bezel with glass sheen, rivets, graticule & scanline.
 */
import React, {useId} from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {dampedSettle, lagged, quantizeFrame} from './MotionPhysics';
import {detHash, MotionBlurWrap} from './CinemaTransitions';

const FONT_ZH = '"Noto Sans SC", "Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", sans-serif';
const FONT_MONO = '"JetBrains Mono", "DIN Alternate", "SFMono-Regular", monospace';

const sanitizeId = (raw: string, prefix: string): string =>
  `${prefix}-${raw.replace(/[^a-zA-Z0-9_-]/g, '')}`;

/* -------------------------------------------------------------------------- */
/* 1. CameraImpactRig                                                         */
/* -------------------------------------------------------------------------- */

export type CameraImpactRigProps = {
  /** Global (or local) frame indices where physical impacts/slams occur. */
  impactFrames: number[];
  /** Shake amplitude multiplier (default 1.0; subtle = 0.6, heavy slam = 1.4). */
  intensity?: number;
  /** Number of frames each impact rings out (recommended 4-6, default 6). */
  durationFrames?: number;
  /** Optional exposure flash pulse opacity on frame 0-2 of impact (0 = off, default 0.12). */
  flashOpacity?: number;
  /** Optional optical RGB chromatic split pulse in px on frame 0-2 of impact (0 = off, default 1.6). */
  chromaticPulsePx?: number;
  /** Deterministic seed for high-frequency micro-jitter. */
  seed?: number;
  frameOverride?: number;
  children: React.ReactNode;
};

/**
 * CameraImpactRig — Drives tactile lens recoil on every impact frame using `dampedSettle`
 * plus deterministic high-frequency micro-jitter (`translate + rotate + scale`) and optional
 * exposure flash / chromatic aberration pulse. Zero overhead on calm frames.
 */
export const CameraImpactRig: React.FC<CameraImpactRigProps> = ({
  impactFrames,
  intensity = 1.0,
  durationFrames = 6,
  flashOpacity = 0.12,
  chromaticPulsePx = 1.6,
  seed = 91,
  frameOverride,
  children,
}) => {
  const ctxFrame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const frame = frameOverride ?? ctxFrame;

  let dx = 0;
  let dy = 0;
  let rotDeg = 0;
  let scaleBoost = 0;
  let flash = 0;
  let rgbPulse = 0;
  let isActive = false;

  const dur = Math.max(2, durationFrames);

  for (let i = 0; i < impactFrames.length; i++) {
    const localF = frame - impactFrames[i];
    if (localF >= 0 && localF <= dur) {
      isActive = true;
      const t = (localF + 0.35) / fps;
      const env = Math.exp(-localF * 0.56);
      const settle = dampedSettle(t, 18, 15);
      const jx = detHash(seed + impactFrames[i] * 31.7 + localF * 13.3) * 2 - 1;
      const jy = detHash(seed + impactFrames[i] * 47.1 + localF * 19.7 + 5) * 2 - 1;
      const jr = detHash(seed + impactFrames[i] * 61.9 + localF * 23.1 + 11) * 2 - 1;

      dx += (jx * 9.5 * env + settle * 7.5) * intensity;
      dy += (jy * 8.0 * env + settle * 6.0) * intensity;
      rotDeg += (jr * 0.65 * env + settle * 0.45) * intensity;
      scaleBoost += 0.014 * env * intensity;

      if (localF <= 2 && flashOpacity > 0) {
        const fEnv = localF === 0 ? 1 : localF === 1 ? 0.52 : 0.2;
        flash = Math.max(flash, flashOpacity * fEnv * Math.min(1.4, intensity));
      }
      if (localF <= 2 && chromaticPulsePx > 0) {
        const cEnv = localF === 0 ? 1 : localF === 1 ? 0.55 : 0.22;
        rgbPulse = Math.max(rgbPulse, chromaticPulsePx * cEnv * Math.min(1.4, intensity));
      }
    }
  }

  if (!isActive) {
    return <AbsoluteFill>{children}</AbsoluteFill>;
  }

  // Overscan 1.032 prevents black seams at canvas edges during physical camera recoil
  const scale = 1.032 + scaleBoost;

  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <MotionBlurWrap
        rgbSplitX={rgbPulse}
        style={{
          position: 'absolute',
          inset: 0,
          transform: `translate3d(${dx.toFixed(2)}px, ${dy.toFixed(2)}px, 0) rotate(${rotDeg.toFixed(3)}deg) scale(${scale.toFixed(4)})`,
          transformOrigin: '50% 50%',
        }}
      >
        {children}
      </MotionBlurWrap>

      {flash > 0.005 ? (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            mixBlendMode: 'screen',
            opacity: flash,
            background:
              'radial-gradient(ellipse at 50% 45%, rgba(255,248,232,0.95) 0%, rgba(230,168,50,0.35) 55%, rgba(255,255,255,0) 100%)',
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};

/* -------------------------------------------------------------------------- */
/* 2. FilmAtmosphereOverlay                                                   */
/* -------------------------------------------------------------------------- */

export type FilmAtmosphereOverlayProps = {
  /** Surface material theme: 'dark' (editorial darkroom) or 'paper' (warm archival cotton stock). */
  surface: 'dark' | 'paper';
  /** Quantized film grain opacity (default 0.055 dark / 0.042 paper). */
  grainOpacity?: number;
  /** Optical radial vignette strength (0..1, default 0.56 dark / 0.22 paper). */
  vignetteStrength?: number;
  /** Grain cadence step in frames (`quantizeFrame(frame, 3)` -> ~10-12fps organic film stock). */
  cadenceStep?: number;
  /** Ambient lighting tint intensity (0..1, default 1.0). */
  ambientGlow?: number;
  frameOverride?: number;
};

/**
 * FilmAtmosphereOverlay — Adds tactile celluloid micro-grain quantized at 10-12fps
 * (`quantizeFrame(frame, 3)`), optical lens vignette, and surface-matched material lighting
 * (cool/warm darkroom bloom vs. warm drafting-paper fibers).
 */
export const FilmAtmosphereOverlay: React.FC<FilmAtmosphereOverlayProps> = ({
  surface,
  grainOpacity,
  vignetteStrength,
  cadenceStep = 3,
  ambientGlow = 1.0,
  frameOverride,
}) => {
  const ctxFrame = useCurrentFrame();
  const autoId = useId();
  const frame = frameOverride ?? ctxFrame;
  const qFrame = quantizeFrame(frame, cadenceStep);
  const grainSeed = (Math.abs(Math.floor(qFrame / Math.max(1, cadenceStep))) % 89) + 1;
  const filterId = sanitizeId(autoId, 'film-grain');

  const isDark = surface === 'dark';
  const gOp = grainOpacity ?? (isDark ? 0.055 : 0.042);
  const vig = vignetteStrength ?? (isDark ? 0.56 : 0.22);

  return (
    <AbsoluteFill style={{pointerEvents: 'none', overflow: 'hidden'}}>
      {/* Surface-specific optical lighting & material texture */}
      {ambientGlow > 0.01 ? (
        isDark ? (
          <AbsoluteFill
            style={{
              opacity: ambientGlow,
              background:
                'radial-gradient(ellipse 68% 58% at 18% 16%, rgba(88, 124, 168, 0.085) 0%, transparent 62%), ' +
                'radial-gradient(ellipse 64% 54% at 84% 82%, rgba(230, 168, 50, 0.075) 0%, transparent 60%)',
            }}
          />
        ) : (
          <>
            {/* Warm editorial desk-lamp overhead bloom */}
            <AbsoluteFill
              style={{
                opacity: ambientGlow,
                background:
                  'radial-gradient(ellipse 74% 66% at 50% 34%, rgba(255, 250, 238, 0.24) 0%, rgba(214, 198, 170, 0.08) 65%, rgba(160, 140, 112, 0.14) 100%)',
              }}
            />
            {/* Subtle archival paper fiber cross-tooth */}
            <AbsoluteFill
              style={{
                opacity: 0.035 * ambientGlow,
                backgroundImage:
                  'repeating-linear-gradient(12deg, rgba(60, 48, 34, 0.35) 0px, rgba(60, 48, 34, 0.35) 1px, transparent 1px, transparent 9px), ' +
                  'repeating-linear-gradient(102deg, rgba(60, 48, 34, 0.22) 0px, rgba(60, 48, 34, 0.22) 1px, transparent 1px, transparent 13px)',
              }}
            />
          </>
        )
      ) : null}

      {/* 12fps quantized SVG fractalNoise film grain */}
      {gOp > 0.002 ? (
        <svg
          width="100%"
          height="100%"
          aria-hidden="true"
          style={{
            position: 'absolute',
            inset: 0,
            opacity: gOp,
            mixBlendMode: isDark ? 'overlay' : 'multiply',
          }}
        >
          <defs>
            <filter id={filterId} x="0%" y="0%" width="100%" height="100%">
              <feTurbulence
                type="fractalNoise"
                baseFrequency={isDark ? '0.78' : '0.68'}
                numOctaves={2}
                seed={grainSeed}
                stitchTiles="stitch"
              />
              <feColorMatrix type="saturate" values="0" />
            </filter>
          </defs>
          <rect width="100%" height="100%" filter={`url(#${filterId})`} />
        </svg>
      ) : null}

      {/* Cinematic optical radial vignette */}
      {vig > 0.01 ? (
        <AbsoluteFill
          style={{
            background: isDark
              ? `radial-gradient(ellipse 76% 74% at 50% 50%, rgba(10,12,15,0) 46%, rgba(6,8,11,${(vig * 0.65).toFixed(3)}) 78%, rgba(4,5,8,${vig.toFixed(3)}) 100%)`
              : `radial-gradient(ellipse 80% 78% at 50% 50%, rgba(40,34,26,0) 56%, rgba(40,34,26,${(vig * 0.52).toFixed(3)}) 84%, rgba(28,23,18,${vig.toFixed(3)}) 100%)`,
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};

/* -------------------------------------------------------------------------- */
/* 3. KineticWordSlam                                                         */
/* -------------------------------------------------------------------------- */

export type KineticWordSlamProps = {
  /** Primary punchline / montage word. */
  text: string;
  /** Optional secondary monospace tag / kicker above or below. */
  subtext?: string;
  /** Accent highlight color (default Vox amber '#E6A832'). */
  accentColor?: string;
  /** Main text color (default '#F2F0EB'). */
  textColor?: string;
  /** Optional solid/tinted surface backdrop (if omitted, renders transparent over stage). */
  bgColor?: string;
  /** Main headline font size in px (default 118). */
  fontSize?: number;
  /** Entry slam direction (default 'up'). */
  enterDirection?: 'up' | 'down' | 'left' | 'right';
  /** Number of initial frames with inverted high-contrast flash cut (0 = off, default 1). */
  invertFlashFrames?: number;
  /** Render dark shadow afterimage via `lagged()` (default true). */
  echoTrail?: boolean;
  /** Impact shake intensity (default 1.0). */
  impactIntensity?: number;
  frameOverride?: number;
};

/**
 * KineticWordSlam — Film-grade kinetic typography slam built for 0.8s-1.2s rapid montage cuts.
 * Features overshoot scale (`1.32 -> 0.98 -> 1.0`), 3-frame directional motion blur,
 * impact micro-shake, optional inverted flash frame, and dark lagged afterimage.
 */
export const KineticWordSlam: React.FC<KineticWordSlamProps> = ({
  text,
  subtext,
  accentColor = '#E6A832',
  textColor = '#F2F0EB',
  bgColor,
  fontSize = 118,
  enterDirection = 'up',
  invertFlashFrames = 1,
  echoTrail = true,
  impactIntensity = 1.0,
  frameOverride,
}) => {
  const ctxFrame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const frame = frameOverride ?? ctxFrame;

  const isHorizontal = enterDirection === 'left' || enterDirection === 'right';
  const dirSign = enterDirection === 'up' || enterDirection === 'left' ? 1 : -1;

  // Pure frame-driven kinetic state for both live word and lagged shadow echo
  const slamStateAt = (f: number) => {
    const cf = Math.max(0, f);
    // Scale curve: 1.32 -> 0.98 at frame 4 -> 1.00 settled by frame 8
    const scale =
      cf <= 4
        ? interpolate(cf, [0, 4], [1.32, 0.98], {extrapolateRight: 'clamp'})
        : cf <= 8
          ? interpolate(cf, [4, 8], [0.98, 1.0], {extrapolateRight: 'clamp'})
          : 1.0;

    // Fast entry displacement snapping to 0 by frame 3
    const enterOffset =
      cf <= 3 ? dirSign * interpolate(cf, [0, 3], [92, 0], {extrapolateRight: 'clamp'}) : 0;

    // Micro impact recoil on frames 2..7
    let shakeX = 0;
    let shakeY = 0;
    let shakeRot = 0;
    if (cf >= 2 && cf <= 7) {
      const lf = cf - 2;
      const env = Math.exp(-lf * 0.6);
      const settle = dampedSettle((lf + 0.3) / fps, 20, 16);
      shakeX = (detHash(cf * 17.3 + 3) * 2 - 1) * 7 * env * impactIntensity + settle * 4;
      shakeY = (detHash(cf * 29.1 + 9) * 2 - 1) * 6 * env * impactIntensity;
      shakeRot = (detHash(cf * 43.7 + 1) * 2 - 1) * 0.85 * env * impactIntensity;
    }

    const tx = (isHorizontal ? enterOffset : 0) + shakeX;
    const ty = (!isHorizontal ? enterOffset : 0) + shakeY;
    return {scale, tx, ty, shakeRot};
  };

  const cur = slamStateAt(frame);
  const echo = lagged(slamStateAt, frame, 2);

  // Entry 3-frame directional motion blur
  const entryBlur =
    frame <= 3 ? interpolate(frame, [0, 3], [16, 0], {extrapolateRight: 'clamp'}) : 0;
  const blurX = isHorizontal ? entryBlur : 0;
  const blurY = !isHorizontal ? entryBlur : 0;

  const isInvertFlash = invertFlashFrames > 0 && frame >= 0 && frame < invertFlashFrames;
  const resolvedBg = isInvertFlash ? accentColor : bgColor;
  const resolvedText = isInvertFlash ? '#111317' : textColor;
  const resolvedSub = isInvertFlash ? '#111317' : accentColor;

  const echoOpacity =
    echoTrail && frame >= 1 && frame <= 9
      ? interpolate(frame, [1, 3, 9], [0.42, 0.34, 0], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        })
      : 0;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: resolvedBg,
        justifyContent: 'center',
        alignItems: 'center',
        overflow: 'hidden',
      }}
    >
      {/* Underlying dark shadow afterimage (`lagged`) */}
      {echoOpacity > 0.01 ? (
        <div
          style={{
            position: 'absolute',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            pointerEvents: 'none',
            opacity: echoOpacity,
            transform: `translate3d(${(echo.tx + 8).toFixed(2)}px, ${(echo.ty + 10).toFixed(2)}px, 0) scale(${(echo.scale * 1.02).toFixed(4)}) rotate(${echo.shakeRot.toFixed(2)}deg)`,
            filter: 'blur(3px)',
          }}
        >
          <div
            style={{
              fontFamily: FONT_ZH,
              fontWeight: 900,
              fontSize,
              letterSpacing: '-0.02em',
              lineHeight: 1.05,
              color: 'rgba(8, 10, 14, 0.92)',
              whiteSpace: 'nowrap',
            }}
          >
            {text}
          </div>
        </div>
      ) : null}

      {/* Main kinetic word with entry directional motion blur */}
      <MotionBlurWrap
        blurX={blurX}
        blurY={blurY}
        rgbSplitX={frame <= 2 && isHorizontal ? 2.2 : 0}
        rgbSplitY={frame <= 2 && !isHorizontal ? 2.2 : 0}
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          transform: `translate3d(${cur.tx.toFixed(2)}px, ${cur.ty.toFixed(2)}px, 0) scale(${cur.scale.toFixed(4)}) rotate(${cur.shakeRot.toFixed(2)}deg)`,
        }}
      >
        {subtext ? (
          <div
            style={{
              fontFamily: FONT_MONO,
              fontWeight: 700,
              fontSize: Math.max(18, Math.round(fontSize * 0.16)),
              letterSpacing: '0.18em',
              textTransform: 'uppercase',
              color: resolvedSub,
              marginBottom: 18,
              padding: '7px 20px',
              borderLeft: `4px solid ${resolvedSub}`,
              backgroundColor: isInvertFlash ? 'rgba(17,19,23,0.16)' : 'rgba(14, 17, 22, 0.95)',
              boxShadow: isInvertFlash ? 'none' : '0 8px 24px rgba(0, 0, 0, 0.55)',
            }}
          >
            {subtext}
          </div>
        ) : null}

        <div
          style={{
            fontFamily: FONT_ZH,
            fontWeight: 900,
            fontSize,
            letterSpacing: '-0.025em',
            lineHeight: 1.04,
            color: resolvedText,
            textShadow: isInvertFlash
              ? 'none'
              : '0 10px 30px rgba(0, 0, 0, 0.52), 0 2px 4px rgba(0, 0, 0, 0.65)',
            whiteSpace: 'nowrap',
          }}
        >
          {text}
        </div>
      </MotionBlurWrap>
    </AbsoluteFill>
  );
};

/* -------------------------------------------------------------------------- */
/* 4. AnalogMeterFrame                                                        */
/* -------------------------------------------------------------------------- */

export type AnalogMeterFrameProps = {
  /** Top bezel engraved instrument title. */
  title?: string;
  /** Right-side hardware model / channel code (e.g. 'RTX-3060 // 6GB BUS'). */
  modelCode?: string;
  /** Recessed status LED label (e.g. 'ACTIVE', 'ZERO CLOUD', 'LOCKED'). */
  statusLabel?: string;
  /** Status LED indicator color (default '#4ADE80'). */
  statusColor?: string;
  width?: number | string;
  height?: number | string;
  /** Oscilloscope graticule grid columns (default 10). */
  gridCols?: number;
  /** Oscilloscope graticule grid rows (default 6). */
  gridRows?: number;
  /** Render moving phosphor scanline sweep + subtle CRT lines (default true). */
  showScanline?: boolean;
  /** Phosphor grid/scanline tint color (default '#4ADE80'). */
  phosphorColor?: string;
  /** Chassis surface material (default 'dark-chassis'). */
  theme?: 'dark-chassis' | 'brushed-steel' | 'oscilloscope';
  style?: React.CSSProperties;
  children: React.ReactNode;
};

const ScrewRivet: React.FC<{
  style: React.CSSProperties;
  angleDeg: number;
}> = ({style, angleDeg}) => (
  <div
    style={{
      position: 'absolute',
      width: 12,
      height: 12,
      borderRadius: '50%',
      background:
        'radial-gradient(circle at 35% 30%, #646B75 0%, #3A3F47 52%, #1E2126 100%)',
      boxShadow:
        'inset 0 1px 1px rgba(255,255,255,0.3), 0 1px 2px rgba(0,0,0,0.85), 0 0 0 1px rgba(0,0,0,0.55)',
      pointerEvents: 'none',
      ...style,
    }}
  >
    {/* Machined screw slot */}
    <div
      style={{
        position: 'absolute',
        top: '50%',
        left: 2,
        right: 2,
        height: 1.6,
        marginTop: -0.8,
        backgroundColor: 'rgba(10, 12, 15, 0.88)',
        boxShadow: '0 0.7px 0 rgba(255,255,255,0.22)',
        transform: `rotate(${angleDeg}deg)`,
      }}
    />
  </div>
);

/**
 * AnalogMeterFrame — Precision analog hardware / oscilloscope physical bezel primitive.
 * Combines brushed-metal housing, 4 recessed slotted screws, deep inset CRT glass bezel,
 * precision graticule grid with 0.2-division sub-ticks, diagonal glass specular reflection,
 * and frame-pure phosphor scanline afterglow.
 */
export const AnalogMeterFrame: React.FC<AnalogMeterFrameProps> = ({
  title = 'SIGNAL MONITOR',
  modelCode = 'UNIT-02 // 48kHz',
  statusLabel = 'ONLINE',
  statusColor = '#4ADE80',
  width = '100%',
  height = '100%',
  gridCols = 10,
  gridRows = 6,
  showScanline = true,
  phosphorColor = '#4ADE80',
  theme = 'dark-chassis',
  style,
  children,
}) => {
  const frame = useCurrentFrame();

  const chassisBg =
    theme === 'brushed-steel'
      ? 'linear-gradient(168deg, #4B515B 0%, #343942 42%, #252930 100%)'
      : theme === 'oscilloscope'
        ? 'linear-gradient(168deg, #2C333B 0%, #1F252C 48%, #15191F 100%)'
        : 'linear-gradient(168deg, #2A2E35 0%, #1C1F25 48%, #13161B 100%)';

  const screenBg =
    theme === 'oscilloscope'
      ? 'radial-gradient(ellipse at 50% 48%, #12211B 0%, #0A1411 65%, #060B09 100%)'
      : 'radial-gradient(ellipse at 50% 45%, #161A20 0%, #0E1116 68%, #090B0E 100%)';

  // Frame-pure phosphor sweep position (0..100%)
  const sweepPct = (frame * 1.45) % 120;
  // Subtle LED pulse (stateless sine)
  const ledPulse = 0.86 + 0.14 * Math.sin(frame * 0.22);

  return (
    <div
      style={{
        position: 'relative',
        width,
        height,
        borderRadius: 10,
        padding: '38px 20px 20px 20px',
        boxSizing: 'border-box',
        background: chassisBg,
        border: '1px solid rgba(255,255,255,0.14)',
        boxShadow:
          '0 22px 54px rgba(0, 0, 0, 0.62), 0 4px 12px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255,255,255,0.16), inset 0 -2px 4px rgba(0,0,0,0.65)',
        overflow: 'hidden',
        ...style,
      }}
    >
      {/* Brushed-metal horizontal micro-grain */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          pointerEvents: 'none',
          opacity: 0.08,
          backgroundImage:
            'repeating-linear-gradient(0deg, rgba(255,255,255,0.45) 0px, transparent 1px, transparent 3px)',
        }}
      />

      {/* 4 corner recessed machined screws */}
      <ScrewRivet style={{top: 10, left: 10}} angleDeg={32} />
      <ScrewRivet style={{top: 10, right: 10}} angleDeg={-48} />
      <ScrewRivet style={{bottom: 6, left: 10}} angleDeg={112} />
      <ScrewRivet style={{bottom: 6, right: 10}} angleDeg={-18} />

      {/* Top engraved nameplate bar */}
      <div
        style={{
          position: 'absolute',
          top: 8,
          left: 34,
          right: 34,
          height: 22,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          pointerEvents: 'none',
        }}
      >
        <div style={{display: 'flex', alignItems: 'center', gap: 10}}>
          {/* Recessed physical status LED */}
          <div
            style={{
              width: 9,
              height: 9,
              borderRadius: '50%',
              backgroundColor: statusColor,
              opacity: ledPulse,
              boxShadow: `0 0 6px ${statusColor}, inset 0 1px 2px rgba(255,255,255,0.65), 0 0 0 2px rgba(0,0,0,0.65)`,
            }}
          />
          <span
            style={{
              fontFamily: FONT_MONO,
              fontSize: 12,
              fontWeight: 700,
              letterSpacing: '0.14em',
              color: 'rgba(236, 234, 228, 0.86)',
              textTransform: 'uppercase',
            }}
          >
            {title}
          </span>
          {statusLabel ? (
            <span
              style={{
                fontFamily: FONT_MONO,
                fontSize: 10,
                fontWeight: 700,
                letterSpacing: '0.12em',
                color: statusColor,
                padding: '1px 6px',
                borderRadius: 2,
                backgroundColor: 'rgba(0,0,0,0.42)',
                border: `1px solid ${statusColor}55`,
              }}
            >
              {statusLabel}
            </span>
          ) : null}
        </div>

        <span
          style={{
            fontFamily: FONT_MONO,
            fontSize: 11,
            letterSpacing: '0.12em',
            color: 'rgba(182, 188, 198, 0.62)',
          }}
        >
          {modelCode}
        </span>
      </div>

      {/* Recessed CRT / instrument glass well */}
      <div
        style={{
          position: 'relative',
          width: '100%',
          height: '100%',
          borderRadius: 6,
          background: screenBg,
          border: '1px solid rgba(0, 0, 0, 0.85)',
          boxShadow:
            'inset 0 8px 24px rgba(0,0,0,0.88), inset 0 0 0 1px rgba(255,255,255,0.06), 0 1px 0 rgba(255,255,255,0.12)',
          overflow: 'hidden',
        }}
      >
        {/* Precision graticule grid + center axis sub-ticks */}
        <svg
          width="100%"
          height="100%"
          viewBox="0 0 1000 600"
          preserveAspectRatio="none"
          aria-hidden="true"
          style={{position: 'absolute', inset: 0, pointerEvents: 'none'}}
        >
          {/* Major vertical grid */}
          {Array.from({length: gridCols - 1}, (_, i) => {
            const x = ((i + 1) / gridCols) * 1000;
            const isCenter = i + 1 === Math.floor(gridCols / 2);
            return (
              <line
                key={`v-${i}`}
                x1={x}
                y1={0}
                x2={x}
                y2={600}
                stroke={phosphorColor}
                strokeOpacity={isCenter ? 0.22 : 0.1}
                strokeWidth={isCenter ? 1.4 : 1}
              />
            );
          })}
          {/* Major horizontal grid */}
          {Array.from({length: gridRows - 1}, (_, i) => {
            const y = ((i + 1) / gridRows) * 600;
            const isCenter = i + 1 === Math.floor(gridRows / 2);
            return (
              <line
                key={`h-${i}`}
                x1={0}
                y1={y}
                x2={1000}
                y2={y}
                stroke={phosphorColor}
                strokeOpacity={isCenter ? 0.22 : 0.1}
                strokeWidth={isCenter ? 1.4 : 1}
              />
            );
          })}
          {/* Center horizontal axis 0.2-division calibration ticks */}
          {Array.from({length: gridCols * 5 - 1}, (_, i) => {
            const x = ((i + 1) / (gridCols * 5)) * 1000;
            return (
              <line
                key={`tx-${i}`}
                x1={x}
                y1={294}
                x2={x}
                y2={306}
                stroke={phosphorColor}
                strokeOpacity={0.28}
                strokeWidth={1}
              />
            );
          })}
          {/* Center vertical axis 0.2-division calibration ticks */}
          {Array.from({length: gridRows * 5 - 1}, (_, i) => {
            const y = ((i + 1) / (gridRows * 5)) * 600;
            return (
              <line
                key={`ty-${i}`}
                x1={494}
                y1={y}
                x2={506}
                y2={y}
                stroke={phosphorColor}
                strokeOpacity={0.28}
                strokeWidth={1}
              />
            );
          })}
        </svg>

        {/* Main inner instrumentation content */}
        <div style={{position: 'relative', width: '100%', height: '100%', zIndex: 2}}>
          {children}
        </div>

        {/* Phosphor scanline afterglow & subtle CRT scanlines */}
        {showScanline ? (
          <>
            <div
              style={{
                position: 'absolute',
                left: 0,
                right: 0,
                top: `${(sweepPct - 18).toFixed(2)}%`,
                height: '18%',
                pointerEvents: 'none',
                zIndex: 3,
                background: `linear-gradient(180deg, transparent 0%, ${phosphorColor}14 78%, ${phosphorColor}2B 98%, transparent 100%)`,
              }}
            />
            <div
              style={{
                position: 'absolute',
                inset: 0,
                pointerEvents: 'none',
                zIndex: 3,
                opacity: 0.16,
                backgroundImage:
                  'repeating-linear-gradient(0deg, rgba(0,0,0,0.65) 0px, rgba(0,0,0,0.65) 1px, transparent 1px, transparent 3px)',
              }}
            />
          </>
        ) : null}

        {/* Concave glass reflection sheen */}
        <div
          style={{
            position: 'absolute',
            inset: 0,
            pointerEvents: 'none',
            zIndex: 4,
            background:
              'linear-gradient(128deg, rgba(255,255,255,0.08) 0%, rgba(255,255,255,0.025) 26%, transparent 48%, rgba(0,0,0,0.22) 100%)',
          }}
        />
      </div>
    </div>
  );
};
