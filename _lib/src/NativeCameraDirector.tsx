import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

export type CameraBeat = {
  /** 节拍开始时间（秒） */
  t: number;
  /** 镜头缩放（1.0 = 全景, 1.35~1.85 = 局部特写推镜） */
  scale: number;
  /** 焦点归一化坐标 x (0~1, 默认 0.5) */
  fx?: number;
  /** 焦点归一化坐标 y (0~1, 默认 0.5) */
  fy?: number;
  /** 镜头微倾角（度，制造电影感动态张力；兼容 legacy 2D 旋转） */
  rotateDeg?: number;
  /** 2.5D PageCam 透视俯仰角（度，仅 mode="pagecam" 生效） */
  rotX?: number;
  /** 2.5D PageCam 透视偏航角（度，仅 mode="pagecam" 生效） */
  rotY?: number;
  /** 2.5D PageCam 滚转角（度，未填时回退至 rotateDeg） */
  rotZ?: number;
  /** 2.5D PageCam 透视视距（px，默认 1600） */
  persp?: number;
  /** 屏幕空间伪景深顶带模糊强度（px，0 = 关闭，典型值 4~8） */
  dofBlur?: number;
  /** 伪景深遮罩渐变终止高度百分比（0~100，默认 36） */
  dofMaskStop?: number;
  /** 镜头切换风格：hard=硬切（0.12s内瞬间到位）, glide=平滑推拉, hold=真静止锁画（口播停顿气口专用） */
  cut?: 'hard' | 'glide' | 'hold';
  /** 氛围色调滤镜/背景光晕色（用于不同叙事阶段自然区分明暗与情绪） */
  ambientColor?: string;
  /** 氛围光晕强度 0~1 */
  ambientAlpha?: number;
  /** 亮场反转（例如从深色暗室瞬间切入高对比亮场强调证据/结论） */
  lightMode?: boolean;
};

/**
 * NativeCameraDirector — 泛化的 Remotion 原生运镜与明暗场导演容器（V4 升级版）
 *
 * - mode="legacy"（默认）：100% 保持旧期次像素级兼容；
 * - mode="pagecam"：引入 video-shotcraft PageCam 布局级 CSS `zoom` + 焦点反算，
 *   避免 Chromium 3D 透视下 `transform: scale()` 造成的文字发糊，并支持可选 2.5D 倾角与伪景深。
 * - cut="hold"：在口播气口停顿期锁死画面（零 drift 漂移），遵守 X_pause_visual_shift 铁律。
 */
export const NativeCameraDirector: React.FC<{
  beats: CameraBeat[];
  children: React.ReactNode;
  mode?: 'legacy' | 'pagecam';
  pageHeight?: number;
  hideAmbientFrame?: boolean;
}> = ({beats, children, mode = 'legacy', pageHeight = 1080, hideAmbientFrame = false}) => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;

  if (!beats.length) {
    return <AbsoluteFill>{children}</AbsoluteFill>;
  }

  let idx = 0;
  for (let i = 0; i < beats.length; i++) {
    if (t >= beats[i].t) idx = i;
  }

  const cur = beats[idx];
  const prev = idx > 0 ? beats[idx - 1] : cur;
  const localT = Math.max(0, t - cur.t);
  const nextT = idx + 1 < beats.length ? beats[idx + 1].t : cur.t + 6;
  const beatDur = Math.max(0.4, nextT - cur.t);
  const isHold = cur.cut === 'hold';

  // 硬切用极快 spring（~0.14s 视觉硬切），平滑推拉用 0.55s 缓动，hold 立即锁死
  const transProgress = isHold
    ? 1
    : cur.cut === 'hard'
      ? spring({frame: Math.round(localT * fps), fps, config: {damping: 22, stiffness: 280, mass: 0.5}})
      : interpolate(localT, [0, 0.55], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

  // 在非 hold 节拍内叠加持续缓慢推镜（Ken Burns 呼吸感）；hold 模式完全锁死零漂移
  const driftScale = isHold
    ? 0
    : interpolate(localT, [0, beatDur], [0, mode === 'pagecam' ? 0.035 : 0.065], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      });
  const driftX = isHold ? 0 : Math.sin(t * 0.9) * (mode === 'pagecam' ? 6 : 14);
  const driftY = isHold ? 0 : Math.cos(t * 0.7) * (mode === 'pagecam' ? 4 : 8);

  const baseScale = interpolate(transProgress, [0, 1], [prev.scale, cur.scale]);
  const scale = Math.max(0.25, baseScale + driftScale);

  const fx = interpolate(transProgress, [0, 1], [prev.fx ?? 0.5, cur.fx ?? 0.5]);
  const fy = interpolate(transProgress, [0, 1], [prev.fy ?? 0.5, cur.fy ?? 0.5]);
  const rotZ = interpolate(
    transProgress,
    [0, 1],
    [prev.rotZ ?? prev.rotateDeg ?? 0, cur.rotZ ?? cur.rotateDeg ?? 0],
  );
  const rotX = interpolate(transProgress, [0, 1], [prev.rotX ?? 0, cur.rotX ?? 0]);
  const rotY = interpolate(transProgress, [0, 1], [prev.rotY ?? 0, cur.rotY ?? 0]);
  const persp = interpolate(transProgress, [0, 1], [prev.persp ?? 1600, cur.persp ?? 1600]);
  const dofBlur = interpolate(transProgress, [0, 1], [prev.dofBlur ?? 0, cur.dofBlur ?? 0]);
  const dofMaskStop = cur.dofMaskStop ?? 36;

  // 硬切瞬间的微弱光学闪白/曝光呼吸（0.12s），强化剪辑节奏感
  const cutFlash =
    cur.cut === 'hard' && idx > 0
      ? interpolate(localT, [0, 0.06, 0.16], [0.22, 0.08, 0], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        })
      : 0;

  const ambientColor = cur.ambientColor || '#38BDF8';
  const ambientAlpha = cur.ambientAlpha ?? 0.16;

  if (mode === 'pagecam') {
    const cx = fx * width - driftX;
    const cy = fy * pageHeight - driftY;
    const has3D = Math.abs(rotX) > 0.01 || Math.abs(rotY) > 0.01;
    const transform3D = has3D
      ? `translate(${(width / 2 / scale - cx).toFixed(2)}px, ${(height / 2 / scale - cy).toFixed(2)}px) rotateY(${rotY.toFixed(2)}deg) rotateX(${rotX.toFixed(2)}deg) rotateZ(${rotZ.toFixed(2)}deg)`
      : `translate(${(width / 2 / scale - cx).toFixed(2)}px, ${(height / 2 / scale - cy).toFixed(2)}px) rotate(${rotZ.toFixed(2)}deg)`;

    return (
      <AbsoluteFill
        style={{
          overflow: 'hidden',
          backgroundColor: cur.lightMode ? '#F4F1EA' : '#121417',
          perspective: has3D ? `${persp.toFixed(0)}px` : undefined,
        }}
      >
        <div
          style={{
            position: 'absolute',
            left: 0,
            top: 0,
            width,
            height: pageHeight,
            zoom: scale,
            transform: transform3D,
            transformOrigin: `${cx.toFixed(1)}px ${cy.toFixed(1)}px`,
            transformStyle: has3D ? 'preserve-3d' : undefined,
          }}
        >
          {children}
        </div>

        {/* 屏幕空间伪景深（仅在 dofBlur > 0.1 时渲染顶带柔焦） */}
        {dofBlur > 0.1 && (
          <AbsoluteFill
            style={{
              pointerEvents: 'none',
              backdropFilter: `blur(${dofBlur.toFixed(2)}px)`,
              WebkitBackdropFilter: `blur(${dofBlur.toFixed(2)}px)`,
              maskImage: `linear-gradient(to bottom, rgba(0,0,0,0.95) 0%, rgba(0,0,0,0) ${dofMaskStop}%)`,
              WebkitMaskImage: `linear-gradient(to bottom, rgba(0,0,0,0.95) 0%, rgba(0,0,0,0) ${dofMaskStop}%)`,
            }}
          />
        )}

        {!hideAmbientFrame && ambientAlpha > 0.005 && (
          <AbsoluteFill
            style={{
              pointerEvents: 'none',
              borderTop: `3px solid ${ambientColor}`,
              opacity: Math.min(1, ambientAlpha * 2),
            }}
          />
        )}
      </AbsoluteFill>
    );
  }

  // Legacy 2D 路径：保持旧期次 100% 像素级兼容
  const tx = (0.5 - fx) * 1920 * (scale - 1) * 0.72 + driftX;
  const ty = (0.5 - fy) * 1080 * (scale - 1) * 0.72 + driftY;

  return (
    <AbsoluteFill style={{overflow: 'hidden', backgroundColor: cur.lightMode ? '#EAEFF7' : '#070B14'}}>
      <AbsoluteFill
        style={{
          transform: `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(${scale.toFixed(4)}) rotate(${rotZ.toFixed(2)}deg)`,
          transformOrigin: '50% 50%',
        }}
      >
        {children}
      </AbsoluteFill>

      {cur.lightMode && (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            backgroundColor: '#E2E8F0',
            opacity: 0.28,
          }}
        />
      )}

      {!hideAmbientFrame && (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            borderTop: `4px solid ${ambientColor}`,
            boxShadow: `inset 0 0 120px ${ambientColor}33`,
            opacity: 0.85,
          }}
        />
      )}

      {cutFlash > 0.005 && (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            backgroundColor: '#FFFFFF',
            opacity: cutFlash,
          }}
        />
      )}
    </AbsoluteFill>
  );
};
