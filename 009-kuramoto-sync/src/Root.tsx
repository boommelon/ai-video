import React from 'react';
import {Composition} from 'remotion';
import {Kuramoto009} from './Kuramoto009';
import timeline from './timeline.json';

export const Root: React.FC = () => {
  const fps = timeline.fps || 30;
  const frames = Math.round((timeline.durationSec || 21) * fps);
  return (
    <Composition
      id="Kuramoto009"
      component={Kuramoto009}
      durationInFrames={frames}
      fps={fps}
      width={1080}
      height={1920}
    />
  );
};
