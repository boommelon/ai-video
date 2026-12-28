import React from 'react';
import {Composition} from 'remotion';
import {Sandbox011} from './Sandbox011';
import timeline from './timeline.json';

export const Root: React.FC = () => {
  const fps = timeline.fps || 30;
  const frames = Math.round((timeline.durationSec || 22) * fps);
  return (
    <Composition
      id="Sandbox011"
      component={Sandbox011}
      durationInFrames={frames}
      fps={fps}
      width={timeline.width || 1920}
      height={timeline.height || 1080}
    />
  );
};
