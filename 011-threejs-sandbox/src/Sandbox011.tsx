import React from 'react';
import {AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {StageTimeline, resolveStageFrame, clamp01} from '../../_lib/src';
import {DominoPhysicsScene} from './DominoPhysicsScene';
import timelineData from './timeline.json';

const timeline = timelineData as StageTimeline;

export const Sandbox011: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;

  const {seg, pulse, labelText} = resolveStageFrame(timeline, t, 0);
  const badgeFade = 1 - clamp01((t - 3.6) / 0.8);

  return (
    <AbsoluteFill style={{backgroundColor: '#0E1525'}}>
      {timeline.hasAudio && (
        <Audio src={staticFile(timeline.audioFile || 'mix_011.wav')} />
      )}

      <ThreeCanvas width={width} height={height} fov={46}>
        <DominoPhysicsScene t={t} pulse={pulse} />
      </ThreeCanvas>

      {/* Minimal unobtrusive world-space metadata (NO TelemetryHud) */}
      {badgeFade > 0.01 && (
        <div
          style={{
            position: 'absolute',
            left: 52,
            top: 44,
            opacity: badgeFade,
            padding: '10px 18px',
            borderRadius: 10,
            backgroundColor: 'rgba(15, 23, 42, 0.72)',
            border: '1px solid rgba(245, 158, 11, 0.45)',
            color: '#F8FAFC',
            fontSize: 22,
            fontWeight: 700,
            letterSpacing: 1,
            fontFamily: 'ui-monospace, monospace',
          }}
        >
          WEBGL RIGID-BODY SANDBOX · 46 BODIES · REAL-TIME PHYSICS
        </div>
      )}

      <div
        style={{
          position: 'absolute',
          left: 52,
          bottom: 42,
          padding: '8px 18px',
          borderRadius: 999,
          backgroundColor: 'rgba(15, 23, 42, 0.65)',
          border: '1px solid rgba(148, 163, 184, 0.28)',
          color: '#E2E8F0',
          fontSize: 22,
          fontWeight: 600,
          letterSpacing: 0.8,
          fontFamily: '"Noto Sans SC", sans-serif',
        }}
      >
        {labelText}
      </div>
    </AbsoluteFill>
  );
};
