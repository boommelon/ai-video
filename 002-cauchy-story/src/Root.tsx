import React from 'react';
import {Composition} from 'remotion';
import {CauchyStory} from './CauchyStory';

export const RemotionRoot: React.FC = () => (
  <Composition id="CauchyStory" component={CauchyStory} durationInFrames={75 * 30} fps={30} width={1920} height={1080} />
);
