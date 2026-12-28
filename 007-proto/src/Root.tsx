import React from 'react';
import {Composition} from 'remotion';
import {Proto007} from './Proto007';
import timeline from './timeline.json';

export const Root: React.FC = () => {
  const fps = timeline.fps || 30;
  const frames = Math.round((timeline.durationSec || 14.8) * fps);
  return (
    <Composition
      id="Proto007"
      component={Proto007}
      durationInFrames={frames}
      fps={fps}
      width={1080}
      height={1920}
    />
  );
};
