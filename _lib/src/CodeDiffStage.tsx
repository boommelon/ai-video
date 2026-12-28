import React from 'react';
import {Easing, interpolate, useCurrentFrame} from 'remotion';
import {EDITORIAL_FONTS, MacWindowFrame} from './ScreenSpotlightRig';

/**
 * CodeDiffStage — V4.5 Fireship / Vercel / Stripe Docs Code Focus & Live Diff Engine
 *
 * Design rules from REAL_HITS_VFX_TAXONOMY:
 * - Max 10–14 lines per screen, fontSize >= 24px (razor-sharp on mobile viewing 16:9)
 * - Line Spotlight: non-focused lines dim to 0.22 + 0.8px blur, focused lines get 3px accent rail
 * - Live Diff Reflow: removed lines collapse smoothly, added lines expand organically
 * - Terminal Trace: realistic cadence + brake & highlight lock on key status output
 */

const EXPO_OUT = Easing.bezier(0.16, 1, 0.3, 1);

export interface CodeLineSpec {
  id: string;
  text: string;
  /** 'context' = always visible, 'remove' = collapses after diffFrame, 'add' = expands after diffFrame */
  kind?: 'context' | 'remove' | 'add';
  /** Optional inline Chinese annotation on the right */
  note?: string;
}

export interface CodeDiffStageProps {
  filename: string;
  language?: string;
  lines: CodeLineSpec[];
  /** Frame when diff transition starts (remove collapses, add expands) */
  diffStartFrame?: number;
  /** 1-based inclusive range of visible lines to spotlight (null = all bright) */
  focusLineIds?: string[];
  focusStartFrame?: number;
  accentColor?: string;
  width?: number;
  height?: number;
  fontSize?: number;
}

/** Lightweight deterministic syntax tokenizer for crisp JS/TS/YAML/Python/JSON readability */
const renderHighlightedTokens = (line: string): React.ReactNode => {
  const trimmed = line.trimStart();
  if (trimmed.startsWith('//') || trimmed.startsWith('#')) {
    return <span style={{color: '#6E7681'}}>{line}</span>;
  }

  const parts = line.split(
    /(\b(?:const|let|async|await|return|if|else|export|from|import|fallback|retry|route|nodes|primary|backup|timeout|true|false)\b|"[^"]*"|'[^']*'|\b\d+(?:ms|s|%)?\b)/g,
  );
  return parts.map((tok, i) => {
    if (!tok) return null;
    if (/^(".*"|'.*')$/.test(tok)) {
      return (
        <span key={i} style={{color: '#A5D6FF'}}>
          {tok}
        </span>
      );
    }
    if (
      /^(const|let|async|await|return|if|else|export|from|import|true|false)$/.test(
        tok,
      )
    ) {
      return (
        <span key={i} style={{color: '#FF7B72'}}>
          {tok}
        </span>
      );
    }
    if (/^(fallback|retry|route|nodes|primary|backup|timeout)$/.test(tok)) {
      return (
        <span key={i} style={{color: '#79C0FF'}}>
          {tok}
        </span>
      );
    }
    if (/^\d+(?:ms|s|%)?$/.test(tok)) {
      return (
        <span key={i} style={{color: '#F2CC60'}}>
          {tok}
        </span>
      );
    }
    return (
      <span key={i} style={{color: '#E6EDF3'}}>
        {tok}
      </span>
    );
  });
};

export const CodeDiffStage: React.FC<CodeDiffStageProps> = ({
  filename,
  language = 'TS',
  lines,
  diffStartFrame = 22,
  focusLineIds,
  focusStartFrame = 42,
  accentColor = '#10B981',
  width = 1040,
  height = 560,
  fontSize = 25,
}) => {
  const frame = useCurrentFrame();

  const diffProgress = interpolate(
    frame,
    [diffStartFrame, diffStartFrame + 16],
    [0, 1],
    {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: EXPO_OUT,
    },
  );

  const focusProgress =
    focusLineIds && focusLineIds.length > 0
      ? interpolate(frame, [focusStartFrame, focusStartFrame + 10], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
          easing: EXPO_OUT,
        })
      : 0;

  const rowHeight = Math.round(fontSize * 1.92);

  let visibleLineNumber = 0;

  return (
    <MacWindowFrame
      title={filename}
      subtitle={language}
      width={width}
      height={height}
      surfaceColor="#0D1117"
      titleBarColor="#141923"
    >
      <div
        style={{
          padding: '22px 0',
          fontFamily: EDITORIAL_FONTS.mono,
          fontSize,
          lineHeight: 1.5,
        }}
      >
        {lines.map((line) => {
          const kind = line.kind ?? 'context';
          let hRatio = 1;
          let rowOpacity = 1;
          let bg = 'transparent';
          let gutterMark = ' ';
          let gutterColor = '#484F58';

          if (kind === 'remove') {
            // Show red strike first, then smoothly collapse height
            const redFlash = interpolate(
              frame,
              [diffStartFrame - 8, diffStartFrame],
              [0, 1],
              {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
            );
            hRatio = 1 - diffProgress;
            rowOpacity = 1 - diffProgress;
            bg = `rgba(248, 81, 73, ${0.18 * redFlash})`;
            gutterMark = '-';
            gutterColor = '#F85149';
          } else if (kind === 'add') {
            hRatio = diffProgress;
            rowOpacity = diffProgress;
            bg = `rgba(16, 185, 129, ${0.15 * diffProgress})`;
            gutterMark = '+';
            gutterColor = '#3FB950';
          }

          if (hRatio <= 0.01) {
            return null;
          }

          visibleLineNumber += 1;

          const isFocused =
            !focusLineIds ||
            focusLineIds.length === 0 ||
            focusLineIds.includes(line.id);
          const spotlightOpacity = isFocused
            ? 1
            : 1 - 0.78 * focusProgress;
          const spotlightBlur = isFocused ? 0 : 0.9 * focusProgress;
          const showFocusRail =
            Boolean(focusLineIds && focusLineIds.length > 0) &&
            isFocused &&
            focusProgress > 0.05;

          return (
            <div
              key={line.id}
              style={{
                height: rowHeight * hRatio,
                overflow: 'hidden',
                opacity: rowOpacity * spotlightOpacity,
                filter: spotlightBlur > 0.05 ? `blur(${spotlightBlur}px)` : undefined,
                backgroundColor: showFocusRail
                  ? 'rgba(16, 185, 129, 0.11)'
                  : bg,
                borderLeft: showFocusRail
                  ? `4px solid ${accentColor}`
                  : '4px solid transparent',
                display: 'flex',
                alignItems: 'center',
                padding: '0 24px 0 14px',
                whiteSpace: 'pre',
              }}
            >
              <span
                style={{
                  width: 38,
                  textAlign: 'right',
                  marginRight: 14,
                  color: '#484F58',
                  fontSize: fontSize * 0.76,
                  fontVariantNumeric: 'tabular-nums',
                  userSelect: 'none',
                }}
              >
                {visibleLineNumber}
              </span>
              <span
                style={{
                  width: 22,
                  color: gutterColor,
                  fontWeight: 700,
                }}
              >
                {gutterMark}
              </span>
              <span>{renderHighlightedTokens(line.text)}</span>
              {line.note && rowOpacity > 0.7 ? (
                <span
                  style={{
                    marginLeft: 24,
                    padding: '4px 12px',
                    borderRadius: 6,
                    backgroundColor: 'rgba(16, 185, 129, 0.16)',
                    border: '1px solid rgba(16, 185, 129, 0.38)',
                    color: '#6EE7B7',
                    fontSize: Math.round(fontSize * 0.7),
                    fontFamily: EDITORIAL_FONTS.sans,
                    fontWeight: 700,
                  }}
                >
                  {line.note}
                </span>
              ) : null}
            </div>
          );
        })}
      </div>
    </MacWindowFrame>
  );
};

export interface TerminalLogLine {
  frame: number;
  text: string;
  tone?: 'muted' | 'info' | 'warn' | 'error' | 'success';
  /** Auto-brake and lock highlight frame around this line */
  lockHighlight?: boolean;
}

export interface TerminalTraceCardProps {
  title?: string;
  command: string;
  commandStartFrame?: number;
  logs: TerminalLogLine[];
  width?: number;
  height?: number;
  statusLeft?: string;
  statusRight?: string;
}

const LOG_COLORS: Record<NonNullable<TerminalLogLine['tone']>, string> = {
  muted: '#8B949E',
  info: '#C9D1D9',
  warn: '#F2CC60',
  error: '#FF7B72',
  success: '#3FB950',
};

/**
 * Realistic streaming terminal with natural typing cadence and
 * automatic highlight lock on key metric / status lines.
 */
export const TerminalTraceCard: React.FC<TerminalTraceCardProps> = ({
  title = 'zsh — mambabot-relay',
  command,
  commandStartFrame = 4,
  logs,
  width = 660,
  height = 560,
  statusLeft = 'zsh · 12ms',
  statusRight = 'UTF-8',
}) => {
  const frame = useCurrentFrame();

  // Natural typing progress (slight pause mid-command, faster finish)
  const charsShown = Math.floor(
    interpolate(
      frame,
      [commandStartFrame, commandStartFrame + 18],
      [0, command.length],
      {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
    ),
  );
  const typed = command.slice(0, charsShown);
  const cursorBlink = Math.floor(frame / 10) % 2 === 0;

  return (
    <MacWindowFrame
      title={title}
      subtitle="LIVE"
      width={width}
      height={height}
      surfaceColor="#0B0F15"
      titleBarColor="#131922"
    >
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          height: '100%',
          fontFamily: EDITORIAL_FONTS.mono,
        }}
      >
        <div
          style={{
            flex: 1,
            padding: '26px 28px',
            fontSize: 25,
            lineHeight: 1.72,
            overflow: 'hidden',
          }}
        >
          {/* Command prompt */}
          <div style={{marginBottom: 14, color: '#E6EDF3'}}>
            <span style={{color: '#10B981', fontWeight: 700}}>➜ </span>
            <span style={{color: '#79C0FF'}}>~/relay</span>
            <span> $ {typed}</span>
            {charsShown < command.length && cursorBlink ? (
              <span
                style={{
                  display: 'inline-block',
                  width: 10,
                  height: 22,
                  backgroundColor: '#10B981',
                  verticalAlign: 'middle',
                  marginLeft: 3,
                }}
              />
            ) : null}
          </div>

          {/* Streaming logs */}
          {logs.map((log, i) => {
            if (frame < log.frame) return null;
            const p = interpolate(frame, [log.frame, log.frame + 6], [0, 1], {
              extrapolateLeft: 'clamp',
              extrapolateRight: 'clamp',
              easing: EXPO_OUT,
            });
            const color = LOG_COLORS[log.tone ?? 'info'];
            return (
              <div
                key={i}
                style={{
                  opacity: p,
                  transform: `translateY(${(1 - p) * 8}px)`,
                  color,
                  fontWeight: log.lockHighlight ? 700 : 400,
                  padding: log.lockHighlight ? '8px 14px' : '2px 0',
                  marginTop: log.lockHighlight ? 10 : 0,
                  borderRadius: log.lockHighlight ? 8 : 0,
                  backgroundColor: log.lockHighlight
                    ? log.tone === 'error'
                      ? 'rgba(248, 81, 73, 0.16)'
                      : 'rgba(16, 185, 129, 0.16)'
                    : 'transparent',
                  border: log.lockHighlight
                    ? log.tone === 'error'
                      ? '1.5px solid rgba(248, 81, 73, 0.7)'
                      : '1.5px solid rgba(16, 185, 129, 0.75)'
                    : 'none',
                  fontVariantNumeric: 'tabular-nums',
                }}
              >
                {log.text}
              </div>
            );
          })}
        </div>

        {/* Restrained bottom status bar */}
        <div
          style={{
            height: 36,
            padding: '0 20px',
            borderTop: '1px solid rgba(255,255,255,0.07)',
            backgroundColor: '#10151E',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            fontSize: 14,
            color: '#6E7681',
          }}
        >
          <span>{statusLeft}</span>
          <span>{statusRight}</span>
        </div>
      </div>
    </MacWindowFrame>
  );
};
