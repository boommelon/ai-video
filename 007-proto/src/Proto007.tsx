import React from 'react';
import {AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {beatPulse, activeCue, easeOutExpo, easeInOutCubic, clamp01, BeatEvent, SubtitleCue, OpticalHud} from '../../_lib/src';
import {ScaleScene} from './ScaleScene';
import timeline from './timeline.json';

interface CutSeg {
  t: number;
  scene: string;
  nStart: number;
  nHold: number;
  nEnd: number;
  holdFrac: number;
  label: string;
  colorA: string;
  colorB: string;
  accent: string;
}

function formatDistance(n: number): {text: string; unit: string} {
  const meters = 0.015 / Math.pow(2, n);
  if (meters >= 0.01) return {text: (meters * 100).toFixed(2), unit: 'cm'};
  if (meters >= 1e-3) return {text: (meters * 1000).toFixed(2), unit: 'mm'};
  if (meters >= 1e-6) return {text: (meters * 1e6).toFixed(1), unit: 'μm'};
  return {text: (meters * 1e9).toFixed(3), unit: 'nm'};
}

export const Proto007: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;

  const cuts = timeline.cuts as CutSeg[];
  let idx = 0;
  for (let i = 0; i < cuts.length; i++) {
    if (t >= cuts[i].t) idx = i;
  }
  const cur = cuts[idx];
  const nextT = idx + 1 < cuts.length ? cuts[idx + 1].t : (timeline.durationSec as number);
  const segDur = Math.max(0.1, nextT - cur.t);
  const sceneT = clamp01((t - cur.t) / segDur);

  // Hold landmark N cleanly while voice speaks it, then climb smoothly into the exit match-cut
  let stepFloat: number;
  if (sceneT <= cur.holdFrac) {
    const p = easeOutExpo(clamp01(sceneT / Math.max(0.05, cur.holdFrac * 0.45)));
    stepFloat = cur.nStart + (cur.nHold - cur.nStart) * p;
  } else {
    const p = easeInOutCubic(clamp01((sceneT - cur.holdFrac) / Math.max(0.05, 1 - cur.holdFrac)));
    stepFloat = cur.nHold + (cur.nEnd - cur.nHold) * p;
  }

  const stepN = Math.round(stepFloat);
  const dist = formatDistance(stepFloat);
  const pulse = beatPulse(timeline.beats as BeatEvent[], t, 0.16);
  const cue = activeCue(timeline.cues as SubtitleCue[], t);
  const timeInCue = cue ? t - cue.t0 : 0;

  // Dynamic label override at 6.245s inside tunnel scene
  const labelText = cur.scene === 'tunnel' && t < 6.245 ? '直觉误区 · 几百万次？' : cur.label;

  return (
    <AbsoluteFill style={{backgroundColor: cur.colorA}}>
      {timeline.hasAudio && <Audio src={staticFile('mix_proto.wav')} />}

      <ThreeCanvas width={width} height={height} fov={46}>
        <ScaleScene
          t={t}
          scene={cur.scene}
          sceneT={sceneT}
          segDur={segDur}
          pulse={pulse}
          colorA={cur.colorA}
          colorB={cur.colorB}
          accent={cur.accent}
        />
      </ThreeCanvas>

      <OpticalHud
        stepN={stepN}
        distanceText={dist.text}
        unitLabel={dist.unit}
        benchmarkText={labelText}
        progressRatio={Math.min(1, stepFloat / 26)}
        accentColor={cur.accent}
        cue={cue}
        timeInCue={timeInCue}
        pulse={pulse}
      />
    </AbsoluteFill>
  );
};
