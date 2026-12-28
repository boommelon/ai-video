import React from 'react';
import {Composition} from 'remotion';
import {GradientDescent} from './GradientDescent';

export const RemotionRoot: React.FC = () => (
  <Composition id="GradientDescent" component={GradientDescent} durationInFrames={45 * 30} fps={30} width={1920} height={1080} />
);
