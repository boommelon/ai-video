import React from 'react';
import {Composition} from 'remotion';
import {V45EditorialProof} from './V45EditorialProof';

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="V45EditorialProof"
      component={V45EditorialProof}
      durationInFrames={540}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
