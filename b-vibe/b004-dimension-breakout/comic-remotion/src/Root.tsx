import React from 'react';
import { Composition } from 'remotion';
import { B004ComicC } from './B004ComicC';
import { B004ClearStory } from './v4/B004ClearStory';
import { FPS, TOTAL_FRAMES } from './physicsEvents';
import { H, W } from './theme';

export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="B004ComicC"
      component={B004ComicC}
      durationInFrames={TOTAL_FRAMES}
      fps={FPS}
      width={W}
      height={H}
    />
    <Composition
      id="B004ClearStory"
      component={B004ClearStory}
      durationInFrames={1050}
      fps={FPS}
      width={W}
      height={H}
    />
  </>
);
