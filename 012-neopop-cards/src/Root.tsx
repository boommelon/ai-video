import React from 'react';
import {Composition} from 'remotion';
import {NeoPop012} from './NeoPop012';
import timeline from './timeline.json';

export const Root: React.FC = () => {
  const fps = timeline.fps || 30;
  const frames = Math.round((timeline.durationSec || 25) * fps);
  return (
    <Composition
      id="NeoPop012"
      component={NeoPop012}
      durationInFrames={frames}
      fps={fps}
      width={timeline.width || 1080}
      height={timeline.height || 1920}
    />
  );
};
