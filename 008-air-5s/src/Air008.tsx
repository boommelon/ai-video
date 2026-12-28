import React from 'react';
import {AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {
  DirectorTimeline,
  resolveDirectorFrame,
  TelemetryHud,
} from '../../_lib/src';
import {AirScene} from './AirScene';
import timelineData from './timeline.json';

const timeline = timelineData as DirectorTimeline;

export const Air008: React.FC = () => {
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

  const pressureKpa = Math.max(0, stepFloat);
  const progressRatio = pressureKpa / 101.3;

  // Countdown timer T+0.0s .. T+5.0s across the vacuum scenes
  let countdown = 'T -0.0';
  if (seg.scene === 'snap_shock') countdown = `T +${(sceneT * 1.0).toFixed(1)}`;
  else if (seg.scene === 'black_sky') countdown = `T +${(1.0 + sceneT * 2.0).toFixed(1)}`;
  else if (seg.scene === 'ocean_boil') countdown = `T +${(3.0 + sceneT * 2.0).toFixed(1)}`;
  else if (seg.scene === 'air_lift') countdown = 'T +5.0';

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
      ? '如果空气消失 5 秒：只是憋口气？'
      : t < 3.4
        ? '错！第 1 秒正午直接变黑夜'
        : null;

  return (
    <AbsoluteFill style={{backgroundColor: seg.palette.colorA}}>
      {timeline.hasAudio && (
        <Audio src={staticFile(timeline.audioFile || 'mix_008.wav')} />
      )}

      <ThreeCanvas width={width} height={height} fov={45}>
        <AirScene
          t={t}
          seg={seg}
          sceneT={sceneT}
          segDur={segDur}
          enterEase={enterEase}
          exitDive={exitDive}
          pressureKpa={pressureKpa}
          pulse={pulse}
        />
      </ThreeCanvas>

      <TelemetryHud
        topTag="ATMOS · 101.3 kPa → VACUUM"
        mainValue={pressureKpa.toFixed(1)}
        mainUnit="kPa"
        subMetricLabel={countdown + 's'}
        subMetricValue={pressureKpa < 1 ? 'VACUUM' : '10.3 t/m²'}
        statusText={labelText}
        progressRatio={progressRatio}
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
