import React from 'react';
import {Composition} from 'remotion';
import {Light} from './Light';
import {DURATION, FPS, H, W} from './tl';

export const RemotionRoot: React.FC = () => (
  <Composition id="Light" component={Light} durationInFrames={DURATION} fps={FPS} width={W} height={H} />
);
