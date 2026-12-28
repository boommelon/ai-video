import React from 'react';
import {Composition} from 'remotion';
import {WhiteboardEuler010} from './WhiteboardEuler010';
import timeline from './timeline.json';

export const Root: React.FC = () => {
  const fps = timeline.fps || 30;
  const frames = Math.round((timeline.durationSec || 27) * fps);
  return (
    <Composition
      id="WhiteboardEuler010"
      component={WhiteboardEuler010}
      durationInFrames={frames}
      fps={fps}
      width={timeline.width || 1920}
      height={timeline.height || 1080}
    />
  );
};
