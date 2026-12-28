import React from 'react';
import {AbsoluteFill} from 'remotion';
import {SubtitleCue} from './AcousticTimeline';

export interface TelemetryHudProps {
  topTag: string;
  mainValue: string;
  mainUnit: string;
  subMetricLabel: string;
  subMetricValue: string;
  statusText: string;
  progressRatio: number; // 0..1
  accentColor: string;
  cue: SubtitleCue | null;
  timeInCue: number;
  pulse: number;
  hookBadge?: string | null;
  subtitleBottom?: number; // >= 400 keeps bottom 20% UI zone clear
  outroQuote?: {headline: string; subline: string; progress: number} | null;
}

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
              textShadow: `0 0 22px ${accent}AA, 0 3px 12px rgba(0,0,0,0.98)`,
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

export const TelemetryHud: React.FC<TelemetryHudProps> = ({
  topTag,
  mainValue,
  mainUnit,
  subMetricLabel,
  subMetricValue,
  statusText,
  progressRatio,
  accentColor,
  cue,
  timeInCue,
  pulse,
  hookBadge = null,
  subtitleBottom = 415,
  outroQuote = null,
}) => {
  const stepScale = 1 + Math.min(0.08, pulse * 0.05);
  const subFade = timeInCue < 0.12 ? timeInCue / 0.12 : 1;
  const prog = Math.max(0, Math.min(1, progressRatio));

  return (
    <AbsoluteFill
      style={{
        pointerEvents: 'none',
        fontFamily: '"Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", sans-serif',
        color: '#FFFFFF',
      }}
    >
      {/* Top gradient scrim inside safe area (keeps right 15% calm) */}
      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          height: 360,
          background: 'linear-gradient(180deg, rgba(4,8,18,0.72) 0%, rgba(4,8,18,0.28) 58%, transparent 100%)',
        }}
      />

      {/* Right 15% UI Safe Zone Guard (Douyin/XHS interaction column) */}
      <div
        style={{
          position: 'absolute',
          top: 0,
          right: 0,
          bottom: 0,
          width: 192,
          background: 'linear-gradient(270deg, rgba(2,5,12,0.92) 0%, rgba(2,5,12,0.68) 58%, transparent 100%)',
        }}
      />

      {/* Top Left Telemetry (strictly x < 84% so right 15% Douyin/XHS bar stays clean) */}
      <div
        style={{
          position: 'absolute',
          top: 86,
          left: 56,
          right: 192,
          textShadow: '0 4px 16px rgba(0,0,0,0.88)',
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 12,
            fontSize: 22,
            letterSpacing: 2.5,
            color: 'rgba(226,232,240,0.9)',
            fontWeight: 700,
          }}
        >
          <span style={{width: 26, height: 3, background: accentColor, display: 'inline-block'}} />
          <span>{topTag}</span>
        </div>

        <div
          style={{
            display: 'flex',
            alignItems: 'baseline',
            gap: 14,
            marginTop: 8,
            transform: `scale(${stepScale})`,
            transformOrigin: 'left center',
          }}
        >
          <span
            style={{
              fontSize: 84,
              fontWeight: 900,
              lineHeight: 1,
              fontVariantNumeric: 'tabular-nums',
              color: '#FFFFFF',
              WebkitTextStroke: '2px rgba(4,8,16,0.75)',
              paintOrder: 'stroke fill',
            }}
          >
            {mainValue}
          </span>
          <span style={{fontSize: 34, fontWeight: 900, color: accentColor}}>{mainUnit}</span>
        </div>

        {/* Clean thin progress bar (strictly inside left 82% width) */}
        <div
          style={{
            marginTop: 14,
            height: 4,
            width: '100%',
            background: 'rgba(255,255,255,0.16)',
            borderRadius: 2,
            overflow: 'hidden',
          }}
        >
          <div
            style={{
              width: `${Math.round(prog * 100)}%`,
              height: '100%',
              background: accentColor,
              boxShadow: `0 0 12px ${accentColor}`,
            }}
          />
        </div>

        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 14,
            marginTop: 12,
            fontSize: 26,
            fontWeight: 800,
          }}
        >
          <span style={{color: accentColor, fontVariantNumeric: 'tabular-nums'}}>
            {subMetricLabel} {subMetricValue}
          </span>
          <span style={{color: 'rgba(255,255,255,0.35)'}}>|</span>
          <span style={{color: '#FDE68A'}}>{statusText}</span>
        </div>
      </div>

      {/* First 3s High-Contrast Visual Hook Callout */}
      {hookBadge && (
        <div
          style={{
            position: 'absolute',
            left: 56,
            right: 192,
            top: 360,
            textAlign: 'center',
            fontSize: 44,
            fontWeight: 900,
            letterSpacing: 2,
            color: '#FFFFFF',
            WebkitTextStroke: '3px rgba(4,8,16,0.92)',
            paintOrder: 'stroke fill',
            textShadow: `0 0 28px ${accentColor}99, 0 6px 24px rgba(0,0,0,0.95)`,
          }}
        >
          {hookBadge}
        </div>
      )}

      {/* Optional Outro Restrained Punchline */}
      {outroQuote && outroQuote.progress > 0 && (
        <div
          style={{
            position: 'absolute',
            left: 56,
            right: 192,
            top: 360,
            textAlign: 'center',
            opacity: Math.min(1, outroQuote.progress * 1.6),
            transform: `translateY(${(1 - Math.min(1, outroQuote.progress)) * 14}px)`,
            WebkitTextStroke: '2.5px rgba(4,8,16,0.9)',
            paintOrder: 'stroke fill',
            textShadow: '0 6px 28px rgba(0,0,0,0.95)',
          }}
        >
          <div style={{fontSize: 54, fontWeight: 900, letterSpacing: 2, color: '#FFFFFF', lineHeight: 1.35}}>
            {outroQuote.headline}
          </div>
          <div style={{fontSize: 34, fontWeight: 800, letterSpacing: 3, color: '#FDE68A', marginTop: 16}}>
            {outroQuote.subline}
          </div>
        </div>
      )}

      {/* Bottom 20% Dark Safe Zone Guard + High-Contrast Subtitle Band */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          bottom: 0,
          height: 384,
          background: 'linear-gradient(0deg, rgba(3,6,14,0.94) 0%, rgba(3,6,14,0.82) 70%, rgba(3,6,14,0.45) 100%)',
        }}
      />
      {cue && (
        <div
          style={{
            position: 'absolute',
            left: 44,
            right: 178,
            bottom: subtitleBottom,
            padding: '14px 20px',
            background: 'linear-gradient(90deg, rgba(4,8,18,0.0) 0%, rgba(4,8,18,0.84) 15%, rgba(4,8,18,0.84) 85%, rgba(4,8,18,0.0) 100%)',
            textAlign: 'center',
            opacity: subFade,
            transform: `translateY(${(1 - subFade) * 8}px)`,
            fontSize: 47,
            lineHeight: 1.35,
            fontWeight: 900,
            letterSpacing: 1.2,
            color: '#FFFFFF',
            WebkitTextStroke: '2.5px rgba(2,5,12,0.95)',
            paintOrder: 'stroke fill',
            textShadow: '0 4px 18px rgba(0,0,0,0.98)',
          }}
        >
          {renderHighlighted(cue.text, cue.keywords, accentColor)}
        </div>
      )}
    </AbsoluteFill>
  );
};
