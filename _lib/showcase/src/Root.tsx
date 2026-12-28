import {ExplanationComps} from '../directions/Compositions';
import React from 'react';
import {Composition} from 'remotion';
import {ShowcaseReel, TOTAL_FRAMES, FPS, REEL_W, REEL_H} from './ShowcaseReel';
import {StyleAtlasGrid} from './StyleAtlasGrid';

export const RemotionRoot: React.FC = () => (
  <>
    <ExplanationComps/>
    <Composition
      id="StyleMetaphorReel"
      component={ShowcaseReel}
      durationInFrames={TOTAL_FRAMES}
      fps={FPS}
      width={REEL_W}
      height={REEL_H}
    />
    <Composition
      id="StyleAtlas8"
      component={StyleAtlasGrid}
      durationInFrames={1}
      fps={30}
      width={1920}
      height={1080}
    />
  </>
);
