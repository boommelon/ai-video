import React from 'react';
import {Composition} from 'remotion';
import {Air008} from './Air008';
import timeline from './timeline.json';

export const Root: React.FC = () => {
  const fps = timeline.fps || 30;
  const frames = Math.round((timeline.durationSec || 21) * fps);
  return (
    <Composition
      id="Air008"
      component={Air008}
      durationInFrames={frames}
      fps={fps}
      width={1080}
      height={1920}
    />
  );
};
