import React from 'react';
import {AbsoluteFill, Img} from 'remotion';
import {clamp01, easeOutExpo} from './AcousticTimeline';

/**
 * 1. AmbientBlurBackdrop: Zero-dead-solid-color stage floor.
 * Renders a blurred, darkened photographic/atmospheric backdrop + radial vignette.
 */
export const AmbientBlurBackdrop: React.FC<{
  src?: string;
  fallbackColor?: string;
  brightness?: number;
  blurPx?: number;
  zoom?: number;
}> = ({src, fallbackColor = '#121417', brightness = 0.28, blurPx = 28, zoom = 1.06}) => {
  return (
    <AbsoluteFill style={{backgroundColor: fallbackColor, overflow: 'hidden'}}>
      {src ? (
        <Img
          src={src}
          style={{
            width: '100%',
            height: '100%',
            objectFit: 'cover',
            transform: `scale(${zoom})`,
            filter: `blur(${blurPx}px) brightness(${brightness}) saturate(0.88)`,
          }}
        />
      ) : null}
      <AbsoluteFill
        style={{
          background:
            'radial-gradient(ellipse at center, rgba(12,15,20,0.18) 0%, rgba(8,10,14,0.78) 100%)',
        }}
      />
    </AbsoluteFill>
  );
};

/**
 * 2. ViewfinderFrame: Amber L-bracket media container with mandatory provenance badge
 * (`AI 示意` or `资料画面：<具体来源>`).
 */
export const ViewfinderFrame: React.FC<{
  src: string;
  badgeText: string;
  accentColor?: string;
  width?: number | string;
  height?: number | string;
  enterProgress?: number;
  highlightBox?: {leftPct: number; topPct: number; widthPct: number; heightPct: number};
}> = ({
  src,
  badgeText,
  accentColor = '#F5C518',
  width = 780,
  height = 520,
  enterProgress = 1,
  highlightBox,
}) => {
  const p = easeOutExpo(clamp01(enterProgress));
  const corner = 16;
  const stroke = 3;
  const cornerStyle = (top?: boolean, left?: boolean): React.CSSProperties => ({
    position: 'absolute',
    width: corner,
    height: corner,
    ...(top ? {top: -2} : {bottom: -2}),
    ...(left ? {left: -2} : {right: -2}),
    borderTop: top ? `${stroke}px solid ${accentColor}` : undefined,
    borderBottom: !top ? `${stroke}px solid ${accentColor}` : undefined,
    borderLeft: left ? `${stroke}px solid ${accentColor}` : undefined,
    borderRight: !left ? `${stroke}px solid ${accentColor}` : undefined,
    pointerEvents: 'none',
  });

  return (
    <div
      style={{
        position: 'relative',
        width,
        height,
        opacity: p,
        transform: `translateY(${(1 - p) * 18}px) scale(${0.97 + 0.03 * p})`,
        boxShadow: '0 22px 54px rgba(0,0,0,0.58)',
      }}
    >
      <div style={{width: '100%', height: '100%', overflow: 'hidden', borderRadius: 4, backgroundColor: '#1A1D24'}}>
        <Img src={src} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
      </div>
      {highlightBox ? (
        <div
          style={{
            position: 'absolute',
            left: `${highlightBox.leftPct}%`,
            top: `${highlightBox.topPct}%`,
            width: `${highlightBox.widthPct}%`,
            height: `${highlightBox.heightPct}%`,
            border: `2.5px solid ${accentColor}`,
            boxShadow: `0 0 18px ${accentColor}66`,
            borderRadius: 3,
          }}
        />
      ) : null}
      <div style={cornerStyle(true, true)} />
      <div style={cornerStyle(true, false)} />
      <div style={cornerStyle(false, true)} />
      <div style={cornerStyle(false, false)} />
      <div
        style={{
          position: 'absolute',
          right: 12,
          bottom: 12,
          padding: '4px 10px',
          borderRadius: 4,
          backgroundColor: 'rgba(10, 12, 16, 0.72)',
          color: 'rgba(255, 255, 255, 0.78)',
          fontSize: 16,
          fontWeight: 600,
          letterSpacing: 0.5,
          fontFamily: '"Noto Sans SC", "PingFang SC", sans-serif',
        }}
      >
        {badgeText}
      </div>
    </div>
  );
};

/**
 * 3. ArchivalDocumentCard: Warm paper primary-source card (legal statute / financial report / academic citation)
 * with progressive word-synced amber highlighter sweep & bottom-left source attribution.
 */
export const ArchivalDocumentCard: React.FC<{
  headerTitle: string;
  subHeader?: string;
  clauses: Array<{
    text: string;
    revealProgress: number;
    highlightPhrase?: string;
    highlightProgress?: number;
  }>;
  sourceNote: string;
  tiltDeg?: number;
  highlightColor?: string;
}> = ({
  headerTitle,
  subHeader,
  clauses,
  sourceNote,
  tiltDeg = -0.8,
  highlightColor = '#FDE047',
}) => {
  return (
    <div
      style={{
        position: 'relative',
        width: 1080,
        padding: '44px 56px 38px',
        backgroundColor: '#F5F0E1',
        borderRadius: 6,
        transform: `rotate(${tiltDeg}deg)`,
        boxShadow: '0 28px 68px rgba(0, 0, 0, 0.65)',
        color: '#1F2328',
        fontFamily: '"Noto Serif SC", "Noto Sans SC", serif',
      }}
    >
      <div
        style={{
          color: '#991B1B',
          fontSize: 30,
          fontWeight: 800,
          letterSpacing: 1,
          paddingBottom: 14,
          borderBottom: '2px solid #B91C1C',
          marginBottom: 24,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'baseline',
        }}
      >
        <span>{headerTitle}</span>
        {subHeader ? <span style={{fontSize: 20, color: '#6B7280', fontWeight: 600}}>{subHeader}</span> : null}
      </div>

      <div style={{display: 'flex', flexDirection: 'column', gap: 16}}>
        {clauses.map((cl, idx) => {
          const vis = clamp01(cl.revealProgress);
          const hp = clamp01(cl.highlightProgress ?? 0);
          if (vis <= 0.01) return null;
          let content: React.ReactNode = cl.text;
          if (cl.highlightPhrase && cl.text.includes(cl.highlightPhrase)) {
            const [before, after] = cl.text.split(cl.highlightPhrase);
            content = (
              <>
                <span>{before}</span>
                <span style={{position: 'relative', display: 'inline-block', fontWeight: 900}}>
                  <span
                    style={{
                      position: 'absolute',
                      left: -4,
                      right: -4,
                      bottom: 2,
                      height: '78%',
                      backgroundColor: highlightColor,
                      transformOrigin: 'left center',
                      transform: `scaleX(${hp})`,
                      zIndex: 0,
                      borderRadius: 2,
                    }}
                  />
                  <span style={{position: 'relative', zIndex: 1}}>{cl.highlightPhrase}</span>
                </span>
                <span>{after}</span>
              </>
            );
          }
          return (
            <div
              key={idx}
              style={{
                opacity: vis,
                transform: `translateY(${(1 - vis) * 8}px)`,
                fontSize: 28,
                lineHeight: 1.65,
                fontWeight: 500,
              }}
            >
              {content}
            </div>
          );
        })}
      </div>

      <div
        style={{
          marginTop: 28,
          paddingTop: 12,
          borderTop: '1px solid rgba(31,35,40,0.14)',
          fontSize: 16,
          color: '#57606A',
          fontFamily: '"Noto Sans SC", sans-serif',
        }}
      >
        {sourceNote}
      </div>
    </div>
  );
};

/**
 * 4. RigorDisclaimerNote: Top-right subtle estimation/methodology note (e.g. `按公共用电约 1 元/度估算`).
 */
export const RigorDisclaimerNote: React.FC<{text: string}> = ({text}) => {
  if (!text) return null;
  return (
    <div
      style={{
        position: 'absolute',
        top: 32,
        right: 42,
        fontSize: 17,
        fontWeight: 500,
        color: 'rgba(255, 255, 255, 0.52)',
        letterSpacing: 0.5,
        fontFamily: '"Noto Sans SC", "PingFang SC", sans-serif',
        pointerEvents: 'none',
      }}
    >
      {text}
    </div>
  );
};

/**
 * 5. UnitMathBuildUp: Progressive micro-vs-macro calculation panel synced to spoken ledger beats.
 */
export const UnitMathBuildUp: React.FC<{
  heroValue: string;
  heroUnit?: string;
  formulaSteps: Array<{label: string; progress: number}>;
  accentColor?: string;
}> = ({heroValue, heroUnit, formulaSteps, accentColor = '#F5C518'}) => {
  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 20,
        color: '#FFFFFF',
        fontFamily: '"Noto Sans SC", "PingFang SC", sans-serif',
      }}
    >
      <div style={{display: 'flex', alignItems: 'baseline', gap: 12}}>
        <span style={{fontSize: 84, fontWeight: 900, color: accentColor, letterSpacing: -1}}>{heroValue}</span>
        {heroUnit ? <span style={{fontSize: 32, fontWeight: 700, color: '#E5E7EB'}}>{heroUnit}</span> : null}
      </div>
      <div style={{display: 'flex', flexWrap: 'wrap', gap: 14, alignItems: 'center'}}>
        {formulaSteps.map((st, idx) => {
          const p = clamp01(st.progress);
          if (p <= 0.01) return null;
          return (
            <div
              key={idx}
              style={{
                opacity: p,
                transform: `translateX(${(1 - p) * 12}px)`,
                padding: '8px 16px',
                borderRadius: 6,
                backgroundColor: 'rgba(255,255,255,0.08)',
                border: '1px solid rgba(255,255,255,0.16)',
                fontSize: 24,
                fontWeight: 600,
                color: '#F3F4F6',
              }}
            >
              {st.label}
            </div>
          );
        })}
      </div>
    </div>
  );
};
