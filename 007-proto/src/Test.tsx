import React from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useCurrentFrame} from 'remotion';
export const Test: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <ThreeCanvas width={1080} height={1920}>
      <ambientLight intensity={1.5} />
      <mesh rotation={[0, f * 0.2, 0]}>
        <boxGeometry args={[1.5, 1.5, 1.5]} />
        <meshStandardMaterial color="#38bdf8" />
      </mesh>
    </ThreeCanvas>
  );
};
