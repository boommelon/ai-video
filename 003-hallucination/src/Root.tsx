import React from 'react';
import {Composition} from 'remotion';
import {Hallucination} from './Hallucination';
import {DURATION, FPS} from './tl';

export const RemotionRoot: React.FC = () => (
  <Composition id="Hallucination" component={Hallucination} durationInFrames={DURATION} fps={FPS} width={1920} height={1080} />
);
