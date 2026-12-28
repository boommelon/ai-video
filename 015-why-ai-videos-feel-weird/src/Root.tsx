import React from 'react';
import {Composition} from 'remotion';
import {WhyAiVideosFeelWeird015} from './WhyAiVideosFeelWeird015';
import timeline from './timeline.json';

export const Root: React.FC = () => {
  const fps = timeline.fps || 30;
  const frames = Math.round((timeline.durationSec || 68.3) * fps);
  return (
    <Composition
      id="015WhyAiVideosFeelWeird"
      component={WhyAiVideosFeelWeird015}
      durationInFrames={frames}
      fps={fps}
      width={timeline.width || 1920}
      height={timeline.height || 1080}
    />
  );
};
