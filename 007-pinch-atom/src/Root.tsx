import React from 'react';
import {Composition} from 'remotion';
import {PinchAtom007} from './PinchAtom007';
import timeline from './timeline.json';

export const Root: React.FC = () => {
  const fps = timeline.fps || 30;
  const frames = Math.round((timeline.durationSec || 68) * fps);
  return (
    <Composition
      id="PinchAtom007"
      component={PinchAtom007}
      durationInFrames={frames}
      fps={fps}
      width={1080}
      height={1920}
    />
  );
};
