import React from 'react';
import {Composition} from 'remotion';
import {Moon} from './Moon';
import {DURATION, FPS, H, W} from './tl';

export const RemotionRoot: React.FC = () => (
  <Composition id="Moon" component={Moon} durationInFrames={DURATION} fps={FPS} width={W} height={H} />
);
