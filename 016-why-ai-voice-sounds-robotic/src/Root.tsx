import React from 'react';
import {Composition} from 'remotion';
import {WhyAiVoiceSoundsRobotic016} from './WhyAiVoiceSoundsRobotic016';
import timeline from './timeline.json';

export const Root: React.FC = () => {
  const fps = timeline.fps || 30;
  const frames = Math.max(1, Math.round((timeline.durationSec || 70.0) * fps));
  return (
    <Composition
      id="016WhyAiVoiceSoundsRobotic"
      component={WhyAiVoiceSoundsRobotic016}
      durationInFrames={frames}
      fps={fps}
      width={timeline.width || 1920}
      height={timeline.height || 1080}
    />
  );
};
