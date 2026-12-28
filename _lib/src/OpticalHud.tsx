import React from 'react';
import {AbsoluteFill} from 'remotion';
import {SubtitleCue} from './AcousticTimeline';
import {RulerStop} from './DirectorDsl';

export interface OpticalHudProps {
  stepN: number;
  distanceText: string;
  unitLabel: string;
  benchmarkText: string;
  progressRatio: number; // 0..1 across active ruler range
  accentColor: string;
  cue: SubtitleCue | null;
  timeInCue: number;
  pulse: number;
  // Stage 3 general extensions (defaults preserve 007-proto compatibility)
  formulaTag?: string;
  stepVerb?: string;
  rulerMaxN?: number;
  rulerStops?: RulerStop[];
  compactValue?: boolean;
  distanceSup?: string;
  subtitleBottom?: number;
  rulerTop?: number;
  rulerHeight?: number;
  outroQuote?: {headline: string; subline: string; progress: number} | null;
}

const DEFAULT_STOPS: RulerStop[] = [
  {n: 0, label: '1.5 cm'},
  {n: 8, label: 'N=8 发丝'},
  {n: 11, label: 'N=11 红细胞'},
  {n: 26, label: 'N=26 金原子'},
];

function renderHighlighted(text: string, keywords: string[], accent: string) {
  if (!keywords.length) return <span>{text}</span>;
  const escaped = keywords.map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const re = new RegExp(`(${escaped.join('|')})`, 'g');
  const parts = text.split(re);
  return (
    <>
      {parts.map((part, idx) =>
        keywords.includes(part) ? (
          <span
            key={idx}
            style={{
              color: accent,
              fontWeight: 900,
              textShadow: `0 0 24px ${accent}99, 0 4px 16px rgba(0,0,0,0.9)`,
            }}
          >
            {part}
          </span>
        ) : (
          <span key={idx}>{part}</span>
        ),
      )}
    </>
  );
}

export const OpticalHud: React.FC<OpticalHudProps> = ({
  stepN,
  distanceText,
  unitLabel,
  benchmarkText,
  progressRatio,
  accentColor,
  cue,
  timeInCue,
  pulse,
  formulaTag = 'GAP · 1.5 cm × 2⁻ⁿ',
  stepVerb = '对半',
  rulerMaxN = 26,
  rulerStops = DEFAULT_STOPS,
  compactValue = false,
  distanceSup,
  subtitleBottom = 185,
  rulerTop = 340,
  rulerHeight = 1160,
  outroQuote = null,
}) => {
  const stepScale = 1 + Math.min(0.08, pulse * 0.05);
  const subFade = timeInCue < 0.14 ? timeInCue / 0.14 : 1;
  const clampedProg = Math.max(0, Math.min(1, progressRatio));

  return (
    <AbsoluteFill
      style={{
        pointerEvents: 'none',
        fontFamily: '"Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", sans-serif',
        color: '#F8FAFC',
      }}
    >
      {/* Subtle top-edge gradient scrim only (no AI card boxes) */}
      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          height: 360,
          background: 'linear-gradient(180deg, rgba(6,12,24,0.52) 0%, rgba(6,12,24,0.18) 55%, transparent 100%)',
        }}
      />

      {/* Top Left: Bare typographic optical readout */}
      <div
        style={{
          position: 'absolute',
          top: 84,
          left: 60,
          textShadow: '0 4px 18px rgba(0,0,0,0.72)',
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 14,
            fontSize: 22,
            letterSpacing: 3,
            color: 'rgba(226, 232, 240, 0.86)',
            fontWeight: 700,
          }}
        >
          <span style={{width: 28, height: 2, background: accentColor, display: 'inline-block'}} />
          <span>{formulaTag}</span>
        </div>

        <div
          style={{
            display: 'flex',
            alignItems: 'baseline',
            gap: 14,
            marginTop: 6,
            transform: `scale(${stepScale})`,
            transformOrigin: 'left center',
          }}
        >
          <span
            style={{
              fontSize: compactValue ? 64 : 82,
              fontWeight: 900,
              lineHeight: 1,
              fontVariantNumeric: 'tabular-nums',
              color: '#FFFFFF',
            }}
          >
            {distanceText}
            {distanceSup && <sup style={{fontSize: '0.52em', marginLeft: 3, verticalAlign: 'super'}}>{distanceSup}</sup>}
          </span>
          <span style={{fontSize: compactValue ? 30 : 34, fontWeight: 800, color: accentColor}}>
            {unitLabel}
          </span>
        </div>

        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 18,
            marginTop: 12,
            fontSize: 27,
            fontWeight: 700,
          }}
        >
          <span
            style={{
              color: accentColor,
              fontVariantNumeric: 'tabular-nums',
              letterSpacing: 1,
            }}
          >
            第 {String(stepN).padStart(2, '0')} 次{stepVerb}
          </span>
          <span style={{color: 'rgba(255,255,255,0.38)'}}>|</span>
          <span style={{color: '#FDE68A'}}>{benchmarkText}</span>
        </div>
      </div>

      {/* Right Edge: Minimalist logarithmic optical vernier ruler */}
      <div
        style={{
          position: 'absolute',
          right: 44,
          top: rulerTop,
          height: rulerHeight,
          width: 160,
          textShadow: '0 2px 10px rgba(0,0,0,0.85)',
        }}
      >
        <div
          style={{
            position: 'absolute',
            right: 8,
            top: 0,
            bottom: 0,
            width: 2,
            background: 'rgba(255,255,255,0.22)',
          }}
        />
        <div
          style={{
            position: 'absolute',
            right: 7,
            top: 0,
            height: `${Math.round(clampedProg * 100)}%`,
            width: 4,
            background: accentColor,
            boxShadow: `0 0 12px ${accentColor}`,
          }}
        />
        {rulerStops.map((st) => {
          const pct = Math.max(0, Math.min(1, st.n / Math.max(1, rulerMaxN))) * 100;
          const passed = stepN >= st.n;
          return (
            <div
              key={st.n}
              style={{
                position: 'absolute',
                top: `${pct}%`,
                right: 0,
                transform: 'translateY(-50%)',
                display: 'flex',
                alignItems: 'center',
                gap: 8,
              }}
            >
              <span
                style={{
                  fontSize: 18,
                  fontWeight: passed ? 800 : 600,
                  color: passed ? '#FFFFFF' : 'rgba(226,232,240,0.52)',
                  whiteSpace: 'nowrap',
                }}
              >
                {st.label}
              </span>
              <span
                style={{
                  width: 15,
                  height: 2,
                  background: passed ? accentColor : 'rgba(255,255,255,0.35)',
                }}
              />
            </div>
          );
        })}
        <div
          style={{
            position: 'absolute',
            top: `${Math.round(clampedProg * 100)}%`,
            right: 2,
            transform: 'translateY(-50%)',
            width: 14,
            height: 14,
            borderRadius: '50%',
            background: accentColor,
            border: '2px solid #FFFFFF',
            boxShadow: `0 0 16px ${accentColor}`,
          }}
        />
      </div>

      {/* Optional Outro Restrained Punchline */}
      {outroQuote && outroQuote.progress > 0 && (
        <div
          style={{
            position: 'absolute',
            left: 72,
            right: 72,
            top: 345,
            textAlign: 'center',
            opacity: Math.min(1, outroQuote.progress * 1.6),
            transform: `translateY(${(1 - Math.min(1, outroQuote.progress)) * 14}px)`,
            textShadow: '0 6px 28px rgba(0,0,0,0.9)',
          }}
        >
          <div style={{fontSize: 56, fontWeight: 900, letterSpacing: 3, color: '#FFFFFF', lineHeight: 1.35}}>
            {outroQuote.headline}
          </div>
          <div style={{fontSize: 34, fontWeight: 800, letterSpacing: 4, color: '#FDE68A', marginTop: 18}}>
            {outroQuote.subline}
          </div>
        </div>
      )}

      {/* Bottom: Bare cinematic subtitle with soft gradient scrim */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          bottom: 0,
          height: subtitleBottom + 220,
          background: 'linear-gradient(0deg, rgba(6,12,24,0.68) 0%, rgba(6,12,24,0.24) 55%, transparent 100%)',
        }}
      />
      {cue && (
        <div
          style={{
            position: 'absolute',
            left: 48,
            right: 48,
            bottom: subtitleBottom,
            textAlign: 'center',
            opacity: subFade,
            transform: `translateY(${(1 - subFade) * 10}px)`,
            fontSize: 47,
            lineHeight: 1.38,
            fontWeight: 900,
            letterSpacing: 1.2,
            textShadow: '0 4px 20px rgba(0,0,0,0.92), 0 1px 4px rgba(0,0,0,0.95)',
          }}
        >
          {renderHighlighted(cue.text, cue.keywords, accentColor)}
        </div>
      )}
    </AbsoluteFill>
  );
};
