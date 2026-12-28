import React from 'react';
import {AbsoluteFill} from 'remotion';
import {BackdropMode} from './DirectorDsl';

export interface StageBackdrop2DProps {
  mode: Extract<BackdropMode, 'whiteboard' | 'neopop_paper' | 'solid'>;
  bgColor?: string;
  accentColor?: string;
  gridOpacity?: number;
}

export const StageBackdrop2D: React.FC<StageBackdrop2DProps> = ({
  mode,
  bgColor,
  accentColor = '#C8FF2E',
  gridOpacity,
}) => {
  if (mode === 'whiteboard') {
    const bg = bgColor || '#FFFFFF';
    const gOp = gridOpacity ?? 0;
    return (
      <AbsoluteFill
        style={{
          backgroundColor: bg,
          backgroundImage:
            gOp > 0
              ? `radial-gradient(rgba(17,24,39,${gOp}) 1.5px, transparent 1.5px)`
              : undefined,
          backgroundSize: gOp > 0 ? '36px 36px' : undefined,
        }}
      />
    );
  }

  if (mode === 'neopop_paper') {
    const bg = bgColor || '#F6F4EC';
    const gOp = gridOpacity ?? 0.04;
    return (
      <AbsoluteFill
        style={{
          backgroundColor: bg,
          backgroundImage: [
            `radial-gradient(circle at 18% 12%, ${accentColor}26 0%, transparent 42%)`,
            `radial-gradient(circle at 85% 84%, rgba(56,189,248,0.08) 0%, transparent 40%)`,
            `linear-gradient(to right, rgba(34,43,58,${gOp}) 1px, transparent 1px)`,
            `linear-gradient(to bottom, rgba(34,43,58,${gOp}) 1px, transparent 1px)`,
          ].join(','),
          backgroundSize: '100% 100%, 100% 100%, 48px 48px, 48px 48px',
        }}
      />
    );
  }

  return <AbsoluteFill style={{backgroundColor: bgColor || '#0F172A'}} />;
};

export interface SandboxStudioLightsProps {
  bgColor?: string;
  fogColor?: string;
  fogNear?: number;
  fogFar?: number;
  keyPos?: [number, number, number];
  keyIntensity?: number;
  accentColor?: string;
}

export const SandboxStudioLights: React.FC<SandboxStudioLightsProps> = ({
  bgColor = '#0E1525',
  fogColor = '#0E1525',
  fogNear = 12,
  fogFar = 46,
  keyPos = [10, 16, 12],
  keyIntensity = 2.6,
  accentColor = '#38BDF8',
}) => {
  return (
    <>
      <color attach="background" args={[bgColor]} />
      <fog attach="fog" args={[fogColor, fogNear, fogFar]} />
      <hemisphereLight args={['#E2E8F0', '#1E293B', 0.72]} />
      <directionalLight
        position={keyPos}
        intensity={keyIntensity}
        color="#FFF7ED"
        castShadow
        shadow-mapSize-width={2048}
        shadow-mapSize-height={2048}
        shadow-camera-near={1}
        shadow-camera-far={55}
        shadow-camera-left={-14}
        shadow-camera-right={14}
        shadow-camera-top={14}
        shadow-camera-bottom={-14}
      />
      <pointLight position={[-9, 6, -8]} intensity={1.1} color={accentColor} />
    </>
  );
};
