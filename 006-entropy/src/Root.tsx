import React from 'react';
import {Composition} from 'remotion';
import {Entropy} from './Entropy';
import {DURATION, FPS, H, W} from './tl';

export const RemotionRoot: React.FC = () => (
  <Composition id="Entropy" component={Entropy} durationInFrames={DURATION} fps={FPS} width={W} height={H} />
);
