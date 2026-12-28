import React from 'react';
import {AbsoluteFill} from 'remotion';
import {SubtitleCue} from './AcousticTimeline';

export interface HudProps {
  stepN: number;
  distanceText: string;
  unitLabel: string;
  benchmarkText: string;
  progressRatio: number; // 0..1 across N=0..26
  accentColor: string;
  cue: SubtitleCue | null;
  timeInCue: number;
  pulse: number;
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
              textShadow: `0 0 22px ${accent}88, 0 4px 14px rgba(0,0,0,0.75)`,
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

export const HudOverlay: React.FC<HudProps> = ({
  stepN,
  distanceText,
  unitLabel,
  benchmarkText,
  progressRatio,
  accentColor,
  cue,
  timeInCue,
  pulse,
}) => {
  const stepScale = 1 + Math.min(0.14, pulse * 0.1);
  const subScale = timeInCue < 0.14 ? 0.94 + (timeInCue / 0.14) * 0.06 : 1;

  return (
    <AbsoluteFill
      style={{
        pointerEvents: 'none',
        fontFamily: '"Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", sans-serif',
        color: '#F8FAFC',
      }}
    >
      {/* Top scientific telemetry HUD */}
      <div
        style={{
          position: 'absolute',
          top: 84,
          left: 56,
          right: 56,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'stretch',
          gap: 20,
        }}
      >
        <div
          style={{
            flex: 1,
            background: 'rgba(15, 23, 42, 0.58)',
            border: `2px solid ${accentColor}88`,
            borderRadius: 20,
            padding: '18px 24px',
            backdropFilter: 'blur(8px)',
            boxShadow: '0 10px 30px rgba(0,0,0,0.3)',
          }}
        >
          <div style={{fontSize: 24, letterSpacing: 2, color: '#CBD5E1', fontWeight: 700}}>
            对半折叠次数 · HALVING STEP
          </div>
          <div
            style={{
              display: 'flex',
              alignItems: 'baseline',
              gap: 14,
              marginTop: 4,
              transform: `scale(${stepScale})`,
              transformOrigin: 'left center',
            }}
          >
            <span style={{fontSize: 64, fontWeight: 900, fontVariantNumeric: 'tabular-nums', color: accentColor}}>
              N = {stepN}
            </span>
            <span style={{fontSize: 26, color: '#E2E8F0', fontWeight: 700}}>
              / 26 次
            </span>
          </div>
          <div
            style={{
              marginTop: 10,
              height: 10,
              borderRadius: 999,
              background: 'rgba(255,255,255,0.16)',
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                width: `${Math.round(progressRatio * 100)}%`,
                height: '100%',
                background: `linear-gradient(90deg, #38BDF8, ${accentColor})`,
                borderRadius: 999,
              }}
            />
          </div>
        </div>

        <div
          style={{
            flex: 1.15,
            background: 'rgba(15, 23, 42, 0.58)',
            border: '2px solid rgba(255,255,255,0.28)',
            borderRadius: 20,
            padding: '18px 24px',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'center',
            boxShadow: '0 10px 30px rgba(0,0,0,0.3)',
          }}
        >
          <div style={{fontSize: 24, color: '#CBD5E1', fontWeight: 700}}>
            当前指尖间距 · 1.5 cm × 2⁻ⁿ
          </div>
          <div style={{display: 'flex', alignItems: 'baseline', gap: 10, marginTop: 4}}>
            <span style={{fontSize: 54, fontWeight: 900, fontVariantNumeric: 'tabular-nums', color: '#FFFFFF'}}>
              {distanceText}
            </span>
            <span style={{fontSize: 30, fontWeight: 800, color: accentColor}}>{unitLabel}</span>
          </div>
          <div style={{fontSize: 25, color: '#FDE68A', fontWeight: 700, marginTop: 6}}>
            {benchmarkText}
          </div>
        </div>
      </div>

      {/* Bottom kinetic subtitle */}
      {cue && (
        <div
          style={{
            position: 'absolute',
            left: 56,
            right: 56,
            bottom: 185,
            display: 'flex',
            justifyContent: 'center',
            transform: `scale(${subScale})`,
          }}
        >
          <div
            style={{
              background: 'rgba(15, 23, 42, 0.72)',
              border: '2px solid rgba(255,255,255,0.24)',
              borderRadius: 22,
              padding: '20px 34px',
              textAlign: 'center',
              fontSize: 50,
              lineHeight: 1.35,
              fontWeight: 800,
              letterSpacing: 1,
              boxShadow: '0 14px 36px rgba(0,0,0,0.45)',
            }}
          >
            {renderHighlighted(cue.text, cue.keywords, accentColor)}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
