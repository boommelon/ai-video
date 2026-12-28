import React from 'react';
import {Composition} from 'remotion';
import {DualMachineAgent013, DualMachineVfxReel} from './DualMachineAgent013';
import timeline from './timeline.json';

export const Root: React.FC = () => {
  const fps = timeline.fps || 30;
  const frames = Math.round((timeline.durationSec || 70) * fps);
  return (
    <>
      <Composition
        id="DualMachineAgent013"
        component={DualMachineAgent013}
        durationInFrames={frames}
        fps={fps}
        width={timeline.width || 1920}
        height={timeline.height || 1080}
      />
      <Composition
        id="DualMachineVfxReel"
        component={DualMachineVfxReel}
        durationInFrames={18 * fps}
        fps={fps}
        width={1920}
        height={1080}
      />
    </>
  );
};
