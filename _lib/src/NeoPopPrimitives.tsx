import React from 'react';
import {clamp01, easeOutExpo} from './AcousticTimeline';

export interface NeoPopCardProps {
  enterProgress: number;
  bg?: string;
  borderColor?: string;
  shadowColor?: string;
  shadowOffset?: number;
  borderRadius?: number;
  padding?: string | number;
  style?: React.CSSProperties;
  children: React.ReactNode;
}

export const NeoPopCard: React.FC<NeoPopCardProps> = ({
  enterProgress,
  bg = '#FFFFFF',
  borderColor = '#222B3A',
  shadowColor = '#222B3A',
  shadowOffset = 7,
  borderRadius = 22,
  padding = '28px 30px',
  style,
  children,
}) => {
  const p = easeOutExpo(clamp01(enterProgress));
  return (
    <div
      style={{
        backgroundColor: bg,
        border: `3px solid ${borderColor}`,
        borderRadius,
        boxShadow: `${shadowOffset}px ${shadowOffset}px 0px ${shadowColor}`,
        padding,
        opacity: Math.min(1, p * 1.4),
        transform: `translateY(${(1 - p) * 26}px) scale(${0.96 + 0.04 * p})`,
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export interface NeoPopPillProps {
  text: string;
  bg?: string;
  fg?: string;
  borderColor?: string;
  fontSize?: number;
  style?: React.CSSProperties;
}

export const NeoPopPill: React.FC<NeoPopPillProps> = ({
  text,
  bg = '#C8FF2E',
  fg = '#222B3A',
  borderColor = '#222B3A',
  fontSize = 24,
  style,
}) => {
  return (
    <span
      style={{
        display: 'inline-block',
        backgroundColor: bg,
        color: fg,
        border: `2.5px solid ${borderColor}`,
        boxShadow: `3px 3px 0px ${borderColor}`,
        borderRadius: 999,
        padding: '6px 18px',
        fontSize,
        fontWeight: 800,
        letterSpacing: 0.5,
        fontFamily: '"Noto Sans SC", "PingFang SC", sans-serif',
        ...style,
      }}
    >
      {text}
    </span>
  );
};

export interface NeoPopHeaderProps {
  tag: string;
  stepIdx: number;
  totalSteps: number;
  progressRatio: number;
  accentColor?: string;
  inkColor?: string;
}

export const NeoPopHeader: React.FC<NeoPopHeaderProps> = ({
  tag,
  stepIdx,
  totalSteps,
  progressRatio,
  accentColor = '#C8FF2E',
  inkColor = '#222B3A',
}) => {
  return (
    <div style={{position: 'absolute', left: 56, right: 176, top: 82, pointerEvents: 'none'}}>
      <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14}}>
        <NeoPopPill text={tag} bg={accentColor} fg={inkColor} borderColor={inkColor} fontSize={23} />
        <span
          style={{
            fontSize: 22,
            fontWeight: 800,
            color: inkColor,
            fontFamily: 'ui-monospace, monospace',
          }}
        >
          {String(stepIdx + 1).padStart(2, '0')} / {String(totalSteps).padStart(2, '0')}
        </span>
      </div>
      <div
        style={{
          height: 8,
          backgroundColor: 'rgba(34,43,58,0.12)',
          borderRadius: 999,
          overflow: 'hidden',
          border: `1.5px solid ${inkColor}`,
        }}
      >
        <div
          style={{
            height: '100%',
            width: `${clamp01(progressRatio) * 100}%`,
            backgroundColor: accentColor,
          }}
        />
      </div>
    </div>
  );
};
