import React from 'react';
import {Composition} from 'remotion';
import {VoxCxy017} from './VoxCxy017';
import {VoxCxy017V43} from './VoxCxy017V43';
import {VoxCxy017V45} from './VoxCxy017V45';
import {VoxCxy017V46} from './VoxCxy017V46';
import timeline from './timeline.json';
import timelineV43 from './timeline_v43.json';

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="VoxCxy017"
        component={VoxCxy017}
        durationInFrames={timeline.durationFrames}
        fps={timeline.fps}
        width={1920}
        height={1080}
      />
      <Composition
        id="VoxCxy017V43"
        component={VoxCxy017V43}
        durationInFrames={timelineV43.durationFrames}
        fps={timelineV43.fps}
        width={1920}
        height={1080}
      />
      <Composition
        id="VoxCxy017V45"
        component={VoxCxy017V45}
        durationInFrames={timeline.durationFrames}
        fps={timeline.fps}
        width={1920}
        height={1080}
      />
      <Composition
        id="VoxCxy017V46"
        component={VoxCxy017V46}
        durationInFrames={timeline.durationFrames}
        fps={timeline.fps}
        width={1920}
        height={1080}
      />
    </>
  );
};
