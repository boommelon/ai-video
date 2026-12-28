import React from 'react';
import {
  AbsoluteFill,
  Img,
  OffthreadVideo,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {dampedSettle, quantizeFrame} from './MotionPhysics';

export const VOX_CXY_PALETTE = {
  bgDark: '#121417',
  bgPaper: '#F4F1EA',
  bgPaperAlt: '#E8E3D8',
  textOnDark: '#F2F0EB',
  textOnPaper: '#1C1D20',
  textMuted: '#6E7177',
  accentAmber: '#E6A832',
  accentRed: '#C83E37',
  alertRed: '#D13B32',
} as const;

const FONT_ZH = '"Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif';
const FONT_SERIF = '"Noto Serif SC", "Songti SC", Georgia, serif';
const FONT_MONO = '"JetBrains Mono", "DIN Alternate", "SFMono-Regular", monospace';

/**
 * 1. DimmedBrollBackdrop — 压暗 75%~85% 实拍 B-roll 底轨 + 纪实暗角与微颗粒
 * 遵循 90/8/2 低饱和色盘，为前景物理实体提供连续且克制的视觉画布。
 */
export const DimmedBrollBackdrop: React.FC<{
  videoSrc?: string;
  imageSrc?: string;
  /** 压暗遮罩不透明度（默认 0.78，推荐 0.75~0.85） */
  dimOpacity?: number;
  /** 视频起始偏移秒 */
  startFromSec?: number;
  /** 是否叠加轻微胶片颗粒纹（纯 CSS 轻量实现，零渲染拖慢） */
  grain?: boolean;
  /** 去饱和程度（0~1，默认 0.65 纪实低饱和） */
  desaturate?: number;
}> = ({
  videoSrc,
  imageSrc,
  dimOpacity = 0.78,
  startFromSec = 0,
  grain = true,
  desaturate = 0.65,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const subtleScale = interpolate(frame, [0, fps * 25], [1.0, 1.045], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const filterCss = `saturate(${(1 - desaturate).toFixed(2)}) contrast(1.06)`;

  return (
    <AbsoluteFill style={{backgroundColor: VOX_CXY_PALETTE.bgDark, overflow: 'hidden'}}>
      {videoSrc ? (
        <AbsoluteFill style={{transform: `scale(${subtleScale.toFixed(4)})`, filter: filterCss}}>
          <OffthreadVideo
            src={videoSrc}
            startFrom={Math.round(startFromSec * fps)}
            muted
            style={{width: '100%', height: '100%', objectFit: 'cover'}}
          />
        </AbsoluteFill>
      ) : imageSrc ? (
        <AbsoluteFill style={{transform: `scale(${subtleScale.toFixed(4)})`, filter: filterCss}}>
          <Img src={imageSrc} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
        </AbsoluteFill>
      ) : (
        <AbsoluteFill
          style={{
            background:
              'radial-gradient(ellipse at 35% 30%, #1C2026 0%, #121417 65%, #0B0D10 100%)',
          }}
        />
      )}

      {/* 压暗 80% 纪实遮罩 */}
      <AbsoluteFill
        style={{
          backgroundColor: VOX_CXY_PALETTE.bgDark,
          opacity: dimOpacity,
        }}
      />

      {/* 四角暗角压边 */}
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          background:
            'radial-gradient(circle at 50% 50%, rgba(18,20,23,0) 42%, rgba(8,10,12,0.72) 100%)',
        }}
      />

      {/* 轻量细微纹理（4% 不透明度，去塑料感） */}
      {grain && (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            opacity: 0.04,
            backgroundImage:
              'repeating-radial-gradient(circle at 0 0, rgba(242,240,235,0.6) 0px, transparent 1px, transparent 4px)',
            backgroundSize: '6px 6px',
          }}
        />
      )}
    </AbsoluteFill>
  );
};

/**
 * 2. ChapterProgressPill — 右上角极简 4 格（或 N 格）章节进度标签栏
 * 纪实编辑部风格：无大圆角、无霓虹发光，高对比极简定位观众当前所处章节。
 */
export const ChapterProgressPill: React.FC<{
  chapters: string[];
  activeIndex: number;
  accentColor?: string;
  onPaper?: boolean;
}> = ({
  chapters,
  activeIndex,
  accentColor = VOX_CXY_PALETTE.accentAmber,
  onPaper = false,
}) => {
  return (
    <div
      style={{
        position: 'absolute',
        top: 44,
        right: 64,
        display: 'flex',
        flexDirection: 'row',
        alignItems: 'center',
        gap: 6,
        zIndex: 40,
        fontFamily: FONT_ZH,
      }}
    >
      {chapters.map((label, idx) => {
        const isActive = idx === activeIndex;
        const isDone = idx < activeIndex;
        const bg = isActive
          ? accentColor
          : onPaper
            ? 'rgba(28,29,32,0.08)'
            : 'rgba(242,240,235,0.10)';
        const color = isActive
          ? '#121417'
          : onPaper
            ? isDone
              ? '#1C1D20'
              : '#6E7177'
            : isDone
              ? '#E2DFD7'
              : '#8A8E96';
        return (
          <div
            key={`${label}-${idx}`}
            style={{
              padding: '6px 14px',
              backgroundColor: bg,
              color,
              fontSize: 20,
              fontWeight: isActive ? 800 : 500,
              letterSpacing: '0.04em',
              borderBottom: isDone
                ? `2px solid ${accentColor}`
                : isActive
                  ? '2px solid transparent'
                  : `2px solid ${onPaper ? 'rgba(28,29,32,0.15)' : 'rgba(242,240,235,0.15)'}`,
              borderRadius: 0,
            }}
          >
            {label}
          </div>
        );
      })}
    </div>
  );
};

export type ReceiptLine = {
  label: string;
  value: string;
  /** 在第几帧打印出现（相对于组件挂载帧） */
  revealFrame: number;
  /** 若设置，在此帧触发红线划除动效 */
  strikeFrame?: number;
  /** 是否强调该行 */
  highlight?: boolean;
};

/**
 * 3. ThermalReceiptProp — 白纸热敏小票（锯齿纸边 + 等宽逐行打印 + 红线划除）
 * 零 CSS 圆角卡片；通过物理纸张锯齿、投影与阻尼落纸建立纪实取证桌手感。
 */
export const ThermalReceiptProp: React.FC<{
  title: string;
  subtitle?: string;
  lines: ReceiptLine[];
  totalLabel?: string;
  totalValue?: string;
  totalRevealFrame?: number;
  stampText?: string;
  stampFrame?: number;
  width?: number;
  accentColor?: string;
}> = ({
  title,
  subtitle,
  lines,
  totalLabel,
  totalValue,
  totalRevealFrame = 60,
  stampText,
  stampFrame,
  width = 640,
  accentColor = VOX_CXY_PALETTE.accentRed,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const enterP = spring({frame, fps, config: {damping: 18, stiffness: 140, mass: 0.9}});
  const enterY = interpolate(enterP, [0, 1], [64, 0]);
  const enterRot = interpolate(enterP, [0, 1], [-1.8, -0.6]);

  // 锯齿底边/顶边 SVG path
  const teethCount = 24;
  const toothW = width / teethCount;
  const topZigzag = Array.from({length: teethCount}, (_, i) => {
    const x0 = i * toothW;
    const xm = x0 + toothW / 2;
    const x1 = x0 + toothW;
    return `L ${xm.toFixed(1)} 0 L ${x1.toFixed(1)} 10`;
  }).join(' ');
  const botZigzag = Array.from({length: teethCount}, (_, i) => {
    const x0 = i * toothW;
    const xm = x0 + toothW / 2;
    const x1 = x0 + toothW;
    return `L ${xm.toFixed(1)} 10 L ${x1.toFixed(1)} 0`;
  }).join(' ');

  const stampLocalT = stampFrame !== undefined ? (frame - stampFrame) / fps : -1;
  const showStamp = stampText && stampFrame !== undefined && frame >= stampFrame;
  const stampScale = showStamp
    ? 1 + dampedSettle(stampLocalT, 5.5, 9.0) * 0.25 + interpolate(frame - stampFrame!, [0, 4], [0.55, 0], {extrapolateRight: 'clamp'})
    : 1;

  return (
    <div
      style={{
        width,
        transform: `translateY(${enterY.toFixed(1)}px) rotate(${enterRot.toFixed(2)}deg)`,
        filter: 'drop-shadow(0 24px 44px rgba(0,0,0,0.52))',
        position: 'relative',
      }}
    >
      <svg width={width} height={10} style={{display: 'block'}}>
        <path d={`M 0 10 ${topZigzag} L ${width} 10 Z`} fill={VOX_CXY_PALETTE.bgPaper} />
      </svg>

      <div
        style={{
          backgroundColor: VOX_CXY_PALETTE.bgPaper,
          color: VOX_CXY_PALETTE.textOnPaper,
          padding: '28px 40px 32px',
          fontFamily: FONT_MONO,
          borderRadius: 0,
        }}
      >
        <div
          style={{
            borderBottom: '2px dashed #9B9890',
            paddingBottom: 16,
            marginBottom: 20,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'baseline',
          }}
        >
          <div style={{fontFamily: FONT_ZH, fontSize: 32, fontWeight: 800, letterSpacing: '0.04em'}}>
            {title}
          </div>
          {subtitle && (
            <div style={{fontSize: 18, color: VOX_CXY_PALETTE.textMuted, fontWeight: 500}}>
              {subtitle}
            </div>
          )}
        </div>

        <div style={{display: 'flex', flexDirection: 'column', gap: 14}}>
          {lines.map((line, i) => {
            if (frame < line.revealFrame) return null;
            const lineP = interpolate(frame - line.revealFrame, [0, 6], [0, 1], {
              extrapolateLeft: 'clamp',
              extrapolateRight: 'clamp',
            });
            const strikeP =
              line.strikeFrame !== undefined
                ? interpolate(frame - line.strikeFrame, [0, 10], [0, 1], {
                    extrapolateLeft: 'clamp',
                    extrapolateRight: 'clamp',
                  })
                : 0;
            return (
              <div
                key={`${line.label}-${i}`}
                style={{
                  position: 'relative',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'baseline',
                  opacity: lineP,
                  transform: `translateY(${((1 - lineP) * 8).toFixed(1)}px)`,
                  padding: line.highlight ? '6px 10px' : '2px 0',
                  backgroundColor: line.highlight ? 'rgba(230,168,50,0.22)' : 'transparent',
                }}
              >
                <span
                  style={{
                    fontFamily: FONT_ZH,
                    fontSize: 28,
                    fontWeight: line.highlight ? 700 : 500,
                    color: strikeP > 0.5 ? VOX_CXY_PALETTE.textMuted : VOX_CXY_PALETTE.textOnPaper,
                  }}
                >
                  {line.label}
                </span>
                <span
                  style={{
                    fontSize: 28,
                    fontWeight: 700,
                    fontVariantNumeric: 'tabular-nums',
                    color: strikeP > 0.5 ? VOX_CXY_PALETTE.textMuted : VOX_CXY_PALETTE.textOnPaper,
                  }}
                >
                  {line.value}
                </span>
                {strikeP > 0.01 && (
                  <div
                    style={{
                      position: 'absolute',
                      left: -6,
                      top: '52%',
                      height: 4,
                      width: `${(strikeP * 102).toFixed(1)}%`,
                      backgroundColor: accentColor,
                      transform: 'rotate(-0.6deg)',
                    }}
                  />
                )}
              </div>
            );
          })}
        </div>

        {totalLabel && totalValue && frame >= totalRevealFrame && (
          <div
            style={{
              marginTop: 22,
              paddingTop: 18,
              borderTop: '2px solid #1C1D20',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'baseline',
            }}
          >
            <span style={{fontFamily: FONT_ZH, fontSize: 30, fontWeight: 800}}>{totalLabel}</span>
            <span
              style={{
                fontSize: 44,
                fontWeight: 900,
                fontVariantNumeric: 'tabular-nums',
                color: accentColor,
              }}
            >
              {totalValue}
            </span>
          </div>
        )}
      </div>

      <svg width={width} height={10} style={{display: 'block'}}>
        <path d={`M 0 0 ${botZigzag} L ${width} 0 Z`} fill={VOX_CXY_PALETTE.bgPaper} />
      </svg>

      {showStamp && (
        <div
          style={{
            position: 'absolute',
            right: 26,
            top: 72,
            border: `4px solid ${accentColor}`,
            padding: '6px 18px',
            color: accentColor,
            fontFamily: FONT_ZH,
            fontSize: 30,
            fontWeight: 900,
            letterSpacing: '0.12em',
            transform: `rotate(-11deg) scale(${stampScale.toFixed(3)})`,
            opacity: 0.90,
            backgroundColor: 'rgba(244,241,234,0.88)',
            borderRadius: 0,
          }}
        >
          {stampText}
        </div>
      )}
    </div>
  );
};

/**
 * 4. PaperClippingProp — 论文/文档纸质剪报（大引号 + 荧光笔逐帧划亮 + 12fps 手作感）
 */
export const PaperClippingProp: React.FC<{
  quotePrefix: string;
  highlightText: string;
  quoteSuffix?: string;
  sourceLabel: string;
  highlightStartFrame?: number;
  highlightDurationFrames?: number;
  highlightColor?: string;
  width?: number;
  handcrafted12fps?: boolean;
}> = ({
  quotePrefix,
  highlightText,
  quoteSuffix = '',
  sourceLabel,
  highlightStartFrame = 15,
  highlightDurationFrames = 24,
  highlightColor = 'rgba(230, 168, 50, 0.55)',
  width = 920,
  handcrafted12fps = true,
}) => {
  const rawFrame = useCurrentFrame();
  const frame = handcrafted12fps ? quantizeFrame(rawFrame, 2) : rawFrame;
  const {fps} = useVideoConfig();

  const enterP = spring({frame: rawFrame, fps, config: {damping: 20, stiffness: 150}});
  const hlP = interpolate(
    frame,
    [highlightStartFrame, highlightStartFrame + highlightDurationFrames],
    [0, 100],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
  );

  return (
    <div
      style={{
        width,
        backgroundColor: VOX_CXY_PALETTE.bgPaper,
        color: VOX_CXY_PALETTE.textOnPaper,
        padding: '44px 56px 36px',
        borderLeft: `8px solid ${VOX_CXY_PALETTE.accentAmber}`,
        boxShadow: '0 26px 48px rgba(0,0,0,0.48)',
        transform: `translateY(${((1 - enterP) * 32).toFixed(1)}px) rotate(-0.4deg)`,
        position: 'relative',
        borderRadius: 0,
      }}
    >
      {/* 巨大编辑部衬线引号 */}
      <div
        style={{
          position: 'absolute',
          top: -12,
          left: 24,
          fontFamily: FONT_SERIF,
          fontSize: 132,
          lineHeight: 1,
          color: 'rgba(28,29,32,0.12)',
          userSelect: 'none',
        }}
      >
        “
      </div>

      <div
        style={{
          position: 'relative',
          fontFamily: FONT_SERIF,
          fontSize: 42,
          lineHeight: 1.52,
          fontWeight: 700,
          letterSpacing: '0.02em',
        }}
      >
        <span>{quotePrefix}</span>
        <span
          style={{
            backgroundImage: `linear-gradient(90deg, ${highlightColor} ${hlP.toFixed(1)}%, transparent ${hlP.toFixed(1)}%)`,
            padding: '2px 6px',
          }}
        >
          {highlightText}
        </span>
        <span>{quoteSuffix}</span>
      </div>

      <div
        style={{
          marginTop: 28,
          paddingTop: 14,
          borderTop: '1px solid #C8C3B8',
          fontFamily: FONT_MONO,
          fontSize: 22,
          color: VOX_CXY_PALETTE.textMuted,
          letterSpacing: '0.03em',
        }}
      >
        SOURCE // {sourceLabel}
      </div>
    </div>
  );
};

/**
 * 5. DarkChapterCard — 整 2.00s（60f@30fps）暗场呼吸章节卡
 * 用于替代高频硬切，制造纪实章节感，主副字号比 >= 2.5x。
 */
export const DarkChapterCard: React.FC<{
  indexLabel: string;
  title: string;
  subtitle?: string;
  accentColor?: string;
}> = ({
  indexLabel,
  title,
  subtitle,
  accentColor = VOX_CXY_PALETTE.accentAmber,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const lineW = interpolate(frame, [0, Math.round(fps * 0.45)], [0, 140], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const titleOp = interpolate(frame, [2, 12], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const titleY = interpolate(frame, [2, 14], [18, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill
      style={{
        backgroundColor: VOX_CXY_PALETTE.bgDark,
        justifyContent: 'center',
        alignItems: 'flex-start',
        paddingLeft: 180,
        paddingRight: 180,
        fontFamily: FONT_ZH,
      }}
    >
      <div
        style={{
          fontFamily: FONT_MONO,
          fontSize: 26,
          fontWeight: 700,
          color: accentColor,
          letterSpacing: '0.18em',
          marginBottom: 18,
          opacity: titleOp,
        }}
      >
        {indexLabel}
      </div>

      <div
        style={{
          fontSize: 84,
          fontWeight: 900,
          color: VOX_CXY_PALETTE.textOnDark,
          lineHeight: 1.15,
          letterSpacing: '0.02em',
          opacity: titleOp,
          transform: `translateY(${titleY.toFixed(1)}px)`,
        }}
      >
        {title}
      </div>

      <div
        style={{
          width: lineW,
          height: 5,
          backgroundColor: accentColor,
          marginTop: 28,
          marginBottom: 24,
        }}
      />

      {subtitle && (
        <div
          style={{
            fontSize: 30,
            fontWeight: 500,
            color: '#9BA0A8',
            letterSpacing: '0.04em',
            opacity: titleOp,
          }}
        >
          {subtitle}
        </div>
      )}
    </AbsoluteFill>
  );
};
