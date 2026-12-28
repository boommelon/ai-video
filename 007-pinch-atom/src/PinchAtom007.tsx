import React from 'react';
import {AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {
  DirectorTimeline,
  resolveDirectorFrame,
  formatPinchDistance,
  formatFoldThickness,
  clamp01,
  OpticalHud,
} from '../../_lib/src';
import {FullScaleScene} from './FullScaleScene';
import timelineData from './timeline.json';

const timeline = timelineData as DirectorTimeline;

export const PinchAtom007: React.FC = () => {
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
    stepN,
    pulse,
    cue,
    timeInCue,
    labelText,
    activeRuler,
  } = resolveDirectorFrame(timeline, t);

  const isFold = activeRuler?.mode === 'fold';
  const dist = isFold ? formatFoldThickness(stepFloat) : formatPinchDistance(stepFloat);
  const maxN = activeRuler?.maxN ?? 110;
  const minN = activeRuler?.minN ?? 0;
  const progressRatio = clamp01((stepFloat - minN) / Math.max(1, maxN - minN));

  const outroSpec = timeline.outroQuote;
  const outroQuote =
    outroSpec && t >= outroSpec.t0
      ? {
          headline: outroSpec.headline,
          subline: outroSpec.subline,
          progress: clamp01((t - outroSpec.t0) / 1.1),
        }
      : null;

  return (
    <AbsoluteFill style={{backgroundColor: seg.palette.colorA}}>
      {timeline.hasAudio && (
        <Audio src={staticFile(timeline.audioFile || 'mix_007.wav')} />
      )}

      <ThreeCanvas width={width} height={height} fov={46}>
        <FullScaleScene
          t={t}
          seg={seg}
          sceneT={sceneT}
          segDur={segDur}
          enterEase={enterEase}
          exitDive={exitDive}
          stepFloat={stepFloat}
          pulse={pulse}
        />
      </ThreeCanvas>

      <OpticalHud
        stepN={stepN}
        distanceText={dist.value}
        unitLabel={dist.unit}
        distanceSup={dist.sup}
        compactValue={dist.compact}
        benchmarkText={labelText}
        progressRatio={progressRatio}
        accentColor={seg.palette.accent}
        cue={outroQuote ? null : cue}
        timeInCue={timeInCue}
        pulse={pulse}
        formulaTag={activeRuler?.formulaTag ?? 'GAP · 1.5 cm × 2⁻ⁿ'}
        stepVerb={activeRuler?.stepVerb ?? '对半'}
        rulerMaxN={maxN}
        rulerStops={activeRuler?.stops}
        subtitleBottom={395}
        rulerTop={350}
        rulerHeight={520}
        outroQuote={outroQuote}
      />
    </AbsoluteFill>
  );
};
