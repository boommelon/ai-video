import React from 'react';
import {AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {
  StageBackdrop2D,
  StageTimeline,
  SubtitleLayer,
  WhiteboardCamera,
  InkPath,
  HighlighterSweep,
  CameraKeyframe,
  resolveStageFrame,
  clamp01,
} from '../../_lib/src';
import timelineData from './timeline.json';

const timeline = timelineData as StageTimeline;

export const WhiteboardEuler010: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;
  const {cue, timeInCue} = resolveStageFrame(timeline, t, 0);

  const segs = timeline.segments;
  const tRot = segs[1]?.t ?? 9.5;
  const tStep = segs[2]?.t ?? 18.5;
  const tPi = segs[3]?.t ?? 26.5;

  // Wider zone spacing across a 3600x2000 board so adjacent zones never clip into viewport
  const keyframes: CameraKeyframe[] = [
    {t: 0.0, x: 860, y: 470, zoom: 1.05},
    {t: Math.max(0.5, tRot - 0.15), x: 860, y: 470, zoom: 1.05},
    {t: tRot + 0.95, x: 2660, y: 470, zoom: 1.05},
    {t: Math.max(tRot + 1.1, tStep - 0.15), x: 2660, y: 470, zoom: 1.05},
    {t: tStep + 0.95, x: 2660, y: 1450, zoom: 1.05},
    {t: Math.max(tStep + 1.1, tPi - 0.15), x: 2660, y: 1450, zoom: 1.05},
    {t: tPi + 1.15, x: 1760, y: 940, zoom: 0.52},
    {t: timeline.durationSec, x: 1760, y: 940, zoom: 0.52},
  ];

  const pEq = clamp01((t - 0.35) / 1.8);
  const pLoop = clamp01((t - 2.6) / 1.1);
  const pAxes = clamp01((t - (tRot + 0.4)) / 1.2);
  const pRealStretch = clamp01((t - (tRot + 2.0)) / 1.1);
  const pRot90 = clamp01((t - (tRot + 3.6)) / 1.5);
  const pRot180 = clamp01((t - (tRot + 5.3)) / 1.4);

  const pCircle = clamp01((t - (tStep + 0.3)) / 1.4);
  const thetaFrac = clamp01((t - (tStep + 1.8)) / Math.max(2.5, tPi - tStep - 1.4));
  const theta = thetaFrac * Math.PI;
  const cx = 2660;
  const cy = 1480;
  const R = 245;
  const px = cx + R * Math.cos(theta);
  const py = cy - R * Math.sin(theta);
  const tx = -Math.sin(theta);
  const ty = -Math.cos(theta);
  const tanLen = 135;

  const pOutroBox = clamp01((t - (tPi + 0.6)) / 1.2);

  const arcPath =
    thetaFrac > 0.01
      ? `M ${cx + R} ${cy} A ${R} ${R} 0 0 0 ${px.toFixed(1)} ${py.toFixed(1)}`
      : '';

  return (
    <AbsoluteFill style={{backgroundColor: '#EAECEF'}}>
      {timeline.hasAudio && <Audio src={staticFile(timeline.audioFile || 'mix_010.wav')} />}

      <StageBackdrop2D mode="whiteboard" bgColor="#E6E9EE" gridOpacity={0.12} />

      <WhiteboardCamera width={width} height={height} keyframes={keyframes} t={t}>
        <svg width={3600} height={2000} viewBox="0 0 3600 2000">
          {/* ZONE 1: Hook Equation e^(i*pi) + 1 = 0 */}
          <g>
            <rect
              x={210}
              y={110}
              width={1300}
              height={680}
              rx={28}
              fill="#F7F8FA"
              stroke="#475569"
              strokeWidth={6}
            />
            <text
              x={270}
              y={198}
              fontSize={44}
              fontWeight={900}
              fill="#334155"
              fontFamily='"Noto Sans SC", sans-serif'
            >
              ① 为什么欧拉公式会刚好等于 0 ？
            </text>
            <HighlighterSweep x={445} y={295} width={155} height={95} progress={pLoop} color="#FEF08A" />
            <HighlighterSweep x={860} y={345} width={125} height={88} progress={clamp01((t - 4.2) / 0.8)} color="#FECACA" />
            <text
              x={315}
              y={445}
              fontSize={164}
              fontWeight={900}
              fill="#0F172A"
              opacity={clamp01(pEq * 1.5)}
              fontFamily="Georgia, serif"
            >
              e
            </text>
            <text
              x={435}
              y={355}
              fontSize={96}
              fontWeight={900}
              fill="#DC2626"
              opacity={clamp01((pEq - 0.2) * 2)}
              fontFamily="Georgia, serif"
            >
              iπ
            </text>
            <text
              x={575}
              y={445}
              fontSize={152}
              fontWeight={800}
              fill="#0F172A"
              opacity={clamp01((pEq - 0.45) * 2)}
              fontFamily="Georgia, serif"
            >
              + 1 = 0
            </text>
            <InkPath
              d="M 418 320 C 414 265, 560 258, 572 322 C 578 386, 422 390, 418 320 Z"
              progress={pLoop}
              color="#DC2626"
              strokeWidth={7}
            />
            <InkPath
              d="M 300 492 Q 660 505 1060 488"
              progress={clamp01((pEq - 0.5) * 2)}
              color="#0F172A"
              strokeWidth={7}
            />
            <text
              x={290}
              y={605}
              fontSize={44}
              fontWeight={800}
              fill="#DC2626"
              opacity={clamp01((t - 3.6) / 0.7)}
              fontFamily='"Noto Sans SC", sans-serif'
            >
              自然常数 e 是增长，乘上虚数 i 为什么变成旋转半圈？
            </text>
            <text
              x={290}
              y={685}
              fontSize={36}
              fontWeight={700}
              fill="#475569"
              opacity={clamp01((t - 5.2) / 0.7)}
              fontFamily='"Noto Sans SC", sans-serif'
            >
              把乘法当成几何变换，答案三步就看清 →
            </text>
          </g>

          {/* ZONE 2: Multiplication as Rotation by 90 deg */}
          <g>
            <rect
              x={1980}
              y={110}
              width={1360}
              height={680}
              rx={28}
              fill="#F7F8FA"
              stroke="#475569"
              strokeWidth={6}
            />
            <text
              x={2040}
              y={192}
              fontSize={42}
              fontWeight={900}
              fill="#334155"
              fontFamily='"Noto Sans SC", sans-serif'
            >
              ② 乘以 i 的几何本质：逆时针旋转 90°
            </text>
            <InkPath d="M 2180 480 L 3140 480" progress={pAxes} color="#334155" strokeWidth={5} />
            <InkPath d="M 2660 710 L 2660 225" progress={pAxes} color="#334155" strokeWidth={5} />
            <text x={3158} y={490} fontSize={34} fontWeight={800} fill="#334155" opacity={pAxes}>Re</text>
            <text x={2678} y={248} fontSize={34} fontWeight={800} fill="#334155" opacity={pAxes}>Im</text>

            <InkPath d="M 2660 480 L 2860 480" progress={pRealStretch} color="#475569" strokeWidth={8} />
            <InkPath d="M 2860 480 L 3020 480" progress={pRealStretch} color="#94A3B8" strokeWidth={6} dashArray="12 10" />
            <text x={2815} y={536} fontSize={34} fontWeight={800} fill="#475569" opacity={pRealStretch}>+1 → ×2 只拉伸</text>

            <InkPath d="M 2660 480 L 2660 280" progress={pRot90} color="#2563EB" strokeWidth={9} />
            <InkPath d="M 2855 480 A 195 195 0 0 0 2660 285" progress={pRot90} color="#DC2626" strokeWidth={6} />
            <text x={2775} y={315} fontSize={36} fontWeight={900} fill="#DC2626" opacity={pRot90}>× i (转 90°)</text>
            <text x={2598} y={268} fontSize={38} fontWeight={900} fill="#2563EB" opacity={pRot90}>+i</text>

            <InkPath d="M 2660 480 L 2460 480" progress={pRot180} color="#DC2626" strokeWidth={9} />
            <InkPath d="M 2660 285 A 195 195 0 0 0 2465 480" progress={pRot180} color="#DC2626" strokeWidth={6} />
            <text x={2335} y={536} fontSize={40} fontWeight={900} fill="#DC2626" opacity={pRot180}>-1 (i²)</text>
          </g>

          {/* ZONE 3: Unit Circle + Tangent Vector i*dtheta */}
          <g>
            <rect
              x={1980}
              y={1040}
              width={1360}
              height={780}
              rx={28}
              fill="#F7F8FA"
              stroke="#475569"
              strokeWidth={6}
            />
            <text
              x={2040}
              y={1122}
              fontSize={42}
              fontWeight={900}
              fill="#334155"
              fontFamily='"Noto Sans SC", sans-serif'
            >
              ③ 每一步沿切线拐弯，半径永远锁死 r = 1
            </text>
            <InkPath d={`M ${cx - 300} ${cy} L ${cx + 300} ${cy}`} progress={pCircle} color="#CBD5E1" strokeWidth={4} />
            <InkPath d={`M ${cx} ${cy + 275} L ${cx} ${cy - 275}`} progress={pCircle} color="#CBD5E1" strokeWidth={4} />
            <InkPath
              d={`M ${cx + R} ${cy} A ${R} ${R} 0 1 0 ${cx - R} ${cy} A ${R} ${R} 0 1 0 ${cx + R} ${cy}`}
              progress={pCircle}
              color="#0F172A"
              strokeWidth={5}
            />
            {arcPath && <path d={arcPath} stroke="#DC2626" strokeWidth={10} fill="none" strokeLinecap="round" />}
            {thetaFrac > 0.01 && (
              <>
                <line x1={cx} y1={cy} x2={px} y2={py} stroke="#2563EB" strokeWidth={6} />
                <line
                  x1={px}
                  y1={py}
                  x2={px + tx * tanLen}
                  y2={py + ty * tanLen}
                  stroke="#DC2626"
                  strokeWidth={6}
                  strokeLinecap="round"
                />
                <circle cx={px} cy={py} r={13} fill="#DC2626" />
                <text
                  x={px + tx * tanLen - 45}
                  y={py + ty * tanLen - 18}
                  fontSize={34}
                  fontWeight={900}
                  fill="#DC2626"
                >
                  切线 i·dθ
                </text>
              </>
            )}
            <HighlighterSweep x={2080} y={1705} width={760} height={64} progress={clamp01(thetaFrac * 1.4)} color="#BBF7D0" />
            <text x={2100} y={1750} fontSize={38} fontWeight={900} fill="#14532D" opacity={clamp01(thetaFrac * 1.5)}>
              |e^(iθ)| = 1 · 走完 π 弧度正好停在 -1
            </text>
          </g>

          {/* ZONE 4: Connecting Flow + Final Proof Box */}
          <g>
            <InkPath
              d="M 1510 450 Q 1745 450 1965 450"
              progress={pOutroBox}
              color="#16A34A"
              strokeWidth={7}
              dashArray="14 10"
            />
            <InkPath
              d="M 2660 800 L 2660 1025"
              progress={pOutroBox}
              color="#16A34A"
              strokeWidth={7}
              dashArray="14 10"
            />
            <rect
              x={210}
              y={1040}
              width={1300}
              height={420}
              rx={28}
              fill="#FFFFFF"
              stroke="#16A34A"
              strokeWidth={6}
              opacity={pOutroBox}
            />
            <HighlighterSweep x={275} y={1140} width={1140} height={120} progress={pOutroBox} color="#BBF7D0" />
            <text
              x={310}
              y={1224}
              fontSize={72}
              fontWeight={900}
              fill="#14532D"
              opacity={pOutroBox}
              fontFamily="Georgia, serif"
            >
              e^(iπ) = -1   ⇒   e^(iπ) + 1 = 0
            </text>
            <text
              x={315}
              y={1355}
              fontSize={42}
              fontWeight={800}
              fill="#1E293B"
              opacity={pOutroBox}
              fontFamily='"Noto Sans SC", sans-serif'
            >
              增长 × 旋转 = 圆周运动，走半圈刚好回到 -1 ！
            </text>
          </g>
        </svg>
      </WhiteboardCamera>

      <SubtitleLayer mode="minimal_ink" cue={cue} timeInCue={timeInCue} bottom={68} inkColor="#0F172A" />
    </AbsoluteFill>
  );
};
