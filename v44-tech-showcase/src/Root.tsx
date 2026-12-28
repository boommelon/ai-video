import React from 'react';
import {Composition} from 'remotion';
import {V44TechShowcase} from './V44TechShowcase';

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="V44TechShowcase"
      component={V44TechShowcase}
      durationInFrames={450}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
