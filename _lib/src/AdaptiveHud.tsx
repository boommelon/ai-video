import React from 'react';
import {AbsoluteFill} from 'remotion';
import {SubtitleCue, clamp01} from './AcousticTimeline';
import {SubtitleMode} from './DirectorDsl';

export interface SubtitleLayerProps {
  mode: SubtitleMode;
  cue: SubtitleCue | null;
  timeInCue: number;
  isVertical?: boolean;
  bottom?: number;
  accentColor?: string;
  pillBg?: string;
  inkColor?: string;
}

function renderHighlighted(text: string, keywords: string[], color: string, underline = false) {
  if (!keywords.length) return <span>{text}</span>;
  const escaped = keywords.map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const re = new RegExp(`(${escaped.join('|')})`, 'g');
  const parts = text.split(re);
  return (
    <>
      {parts.map((p, idx) =>
        keywords.includes(p) ? (
          <span
            key={idx}
            style={{
              color,
              textDecoration: underline ? 'underline' : undefined,
              textUnderlineOffset: underline ? 6 : undefined,
              textDecorationThickness: underline ? 3 : undefined,
            }}
          >
            {p}
          </span>
        ) : (
          <span key={idx}>{p}</span>
        ),
      )}
    </>
  );
}

function stripMicroPunctuation(text: string): string {
  // Documentary clean_micro style: remove trailing/inline commas & periods, space out ASCII numbers/words
  return text
    .replace(/[，。、；：]/g, ' ')
    .replace(/([A-Za-z0-9.%¥+-]+)([\u4e00-\u9fff])/g, '$1 $2')
    .replace(/([\u4e00-\u9fff])([A-Za-z0-9¥+-]+)/g, '$1 $2')
    .replace(/\s+/g, ' ')
    .trim();
}

export const SubtitleLayer: React.FC<SubtitleLayerProps> = ({
  mode,
  cue,
  timeInCue,
  isVertical = false,
  bottom,
  accentColor = '#C8FF2E',
  pillBg = '#222B3A',
  inkColor = '#111827',
}) => {
  if (mode === 'none' || !cue) return null;
  const fade = clamp01(timeInCue / 0.14);
  const posBottom = bottom ?? (isVertical ? 415 : 88);

  if (mode === 'clean_micro') {
    const cleanText = stripMicroPunctuation(cue.text);
    return (
      <AbsoluteFill style={{pointerEvents: 'none'}}>
        <div
          style={{
            position: 'absolute',
            left: isVertical ? 56 : 180,
            right: isVertical ? 176 : 180,
            bottom: bottom ?? (isVertical ? 410 : 58),
            textAlign: 'center',
            opacity: fade,
            fontSize: isVertical ? 42 : 40,
            lineHeight: 1.3,
            fontWeight: 700,
            letterSpacing: 1.0,
            color: '#FFFFFF',
            textShadow: '0 2px 10px rgba(0,0,0,0.92), 0 0 3px rgba(0,0,0,0.85)',
            fontFamily: '"Noto Sans SC", "PingFang SC", sans-serif',
          }}
        >
          {cleanText}
        </div>
      </AbsoluteFill>
    );
  }

  if (mode === 'minimal_ink') {
    return (
      <AbsoluteFill style={{pointerEvents: 'none'}}>
        <div
          style={{
            position: 'absolute',
            left: isVertical ? 48 : 140,
            right: isVertical ? 178 : 140,
            bottom: posBottom,
            display: 'flex',
            justifyContent: 'center',
            opacity: fade,
          }}
        >
          <div
            style={{
              backgroundColor: '#FFFFFF',
              border: `5px solid ${inkColor}`,
              boxShadow: `6px 8px 0px ${inkColor}`,
              borderRadius: 14,
              padding: '10px 30px',
              textAlign: 'center',
              fontSize: 48,
              lineHeight: 1.32,
              fontWeight: 900,
              letterSpacing: 1,
              color: inkColor,
              fontFamily: '"Noto Sans SC", "PingFang SC", sans-serif',
            }}
          >
            {renderHighlighted(cue.text, cue.keywords, '#DC2626', true)}
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  if (mode === 'capsule_pill') {
    return (
      <AbsoluteFill style={{pointerEvents: 'none'}}>
        <div
          style={{
            position: 'absolute',
            left: isVertical ? 46 : 160,
            right: isVertical ? 176 : 160,
            bottom: posBottom,
            display: 'flex',
            justifyContent: 'center',
            opacity: fade,
            transform: `translateY(${(1 - fade) * 6}px)`,
          }}
        >
          <div
            style={{
              backgroundColor: pillBg,
              color: '#FFFFFF',
              padding: isVertical ? '14px 28px' : '12px 28px',
              borderRadius: 999,
              fontSize: isVertical ? 38 : 36,
              lineHeight: 1.32,
              fontWeight: 800,
              letterSpacing: 1,
              textAlign: 'center',
              boxShadow: '0 6px 18px rgba(34,43,58,0.18)',
              fontFamily: '"Noto Sans SC", "PingFang SC", sans-serif',
            }}
          >
            {renderHighlighted(cue.text, cue.keywords, accentColor)}
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <div
        style={{
          position: 'absolute',
          left: isVertical ? 44 : 160,
          right: isVertical ? 178 : 160,
          bottom: posBottom,
          textAlign: 'center',
          opacity: fade,
          fontSize: isVertical ? 46 : 44,
          lineHeight: 1.35,
          fontWeight: 900,
          letterSpacing: 1.2,
          color: '#FFFFFF',
          WebkitTextStroke: '3px rgba(6,10,20,0.94)',
          paintOrder: 'stroke fill',
          textShadow: '0 4px 18px rgba(0,0,0,0.95)',
          fontFamily: '"Noto Sans SC", "PingFang SC", sans-serif',
        }}
      >
        {renderHighlighted(cue.text, cue.keywords, accentColor)}
      </div>
    </AbsoluteFill>
  );
};
