import React from 'react';
import {AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {
  DirectorTimeline,
  resolveDirectorFrame,
  TelemetryHud,
} from '../../_lib/src';
import {KuramotoScene} from './KuramotoScene';
import timelineData from './timeline.json';

const timeline = timelineData as DirectorTimeline;

export const Kuramoto009: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;

  const {
    seg,
    segDur,
    sceneT,
    enterEase,
    exitDive,
    stepFloat,
    pulse,
    cue,
    timeInCue,
    labelText,
  } = resolveDirectorFrame(timeline, t);

  const syncR = Math.max(0.03, Math.min(0.99, stepFloat));
  const couplingK =
    seg.scene === 'chaos_wide'
      ? 0.15
      : seg.scene === 'chaos_zoom'
        ? 0.25 + sceneT * 0.45
        : seg.scene === 'coupling_rise'
          ? 0.70 + sceneT * 2.10
          : 2.80 + sceneT * 0.90;

  const outroSpec = timeline.outroQuote;
  const outroQuote =
    outroSpec && t >= outroSpec.t0
      ? {
          headline: outroSpec.headline,
          subline: outroSpec.subline,
          progress: Math.max(0, Math.min(1, (t - outroSpec.t0) / 1.0)),
        }
      : null;

  const hookBadge =
    t < 2.2
      ? '1,000 颗粒子 · 0 位指挥官'
      : t < 3.6
        ? '为什么会在 1 秒内彻底同频？'
        : null;

  return (
    <AbsoluteFill style={{backgroundColor: seg.palette.colorA}}>
      {timeline.hasAudio && (
        <Audio src={staticFile(timeline.audioFile || 'mix_009.wav')} />
      )}

      <ThreeCanvas width={width} height={height} fov={46}>
        <KuramotoScene
          t={t}
          seg={seg}
          sceneT={sceneT}
          segDur={segDur}
          enterEase={enterEase}
          exitDive={exitDive}
          syncR={syncR}
          couplingK={couplingK}
          pulse={pulse}
        />
      </ThreeCanvas>

      <TelemetryHud
        topTag="KURAMOTO · dθᵢ/dt = ωᵢ + (K/N) Σ sin(θⱼ-θᵢ)"
        mainValue={syncR.toFixed(2)}
        mainUnit="r(t)"
        subMetricLabel="K ="
        subMetricValue={couplingK.toFixed(2)}
        statusText={labelText}
        progressRatio={syncR}
        accentColor={seg.palette.accent}
        cue={cue}
        timeInCue={timeInCue}
        pulse={pulse}
        hookBadge={hookBadge}
        subtitleBottom={415}
        outroQuote={outroQuote}
      />
    </AbsoluteFill>
  );
};
