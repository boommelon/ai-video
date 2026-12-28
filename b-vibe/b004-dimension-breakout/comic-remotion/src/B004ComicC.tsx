import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import './fonts.css';
import { PrintGrainOverlay } from './ComicAtoms';
import { Shot01BlindGrind } from './shots/Shot01BlindGrind';
import { Shot02OverheatMiss } from './shots/Shot02OverheatMiss';
import { Shot03SlashBreak } from './shots/Shot03SlashBreak';
import { Shot04GapForesight } from './shots/Shot04GapForesight';
import { Shot05MangaSplit } from './shots/Shot05MangaSplit';
import { Shot06BoomClimax } from './shots/Shot06BoomClimax';
import { Shot07ZineEpilogue } from './shots/Shot07ZineEpilogue';

export const B004ComicC: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  let active: React.ReactNode;
  if (t < 2.8125) {
    active = <Shot01BlindGrind t={t} />;
  } else if (t < 5.625) {
    active = <Shot02OverheatMiss t={t} />;
  } else if (t < 6.5625) {
    active = <Shot03SlashBreak t={t} />;
  } else if (t < 10.3125) {
    active = <Shot04GapForesight t={t} />;
  } else if (t < 12.65625) {
    active = <Shot05MangaSplit t={t} />;
  } else if (t < 15.9375) {
    active = <Shot06BoomClimax t={t} />;
  } else {
    active = <Shot07ZineEpilogue t={t} />;
  }

  return (
    <AbsoluteFill>
      {active}
      {/* Subtle silkscreen print texture across every frame */}
      <PrintGrainOverlay opacity={0.075} />
    </AbsoluteFill>
  );
};
