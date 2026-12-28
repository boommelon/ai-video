import React from 'react';
import {Composition} from 'remotion';
import {CodeVideoPipeline014} from './CodeVideoPipeline014';
import timeline from './timeline.json';

export const Root: React.FC = () => {
  const fps = timeline.fps || 30;
  const frames = Math.round((timeline.durationSec || 67.5) * fps);
  return (
    <Composition
      id="CodeVideoPipeline014"
      component={CodeVideoPipeline014}
      durationInFrames={frames}
      fps={fps}
      width={timeline.width || 1920}
      height={timeline.height || 1080}
    />
  );
};
