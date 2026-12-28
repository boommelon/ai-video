import React from 'react';
import {clamp01, easeInOutCubic} from './AcousticTimeline';

export interface CameraKeyframe {
  t: number;
  x: number;
  y: number;
  zoom: number;
}

export function evalCamera(keyframes: CameraKeyframe[], t: number): {x: number; y: number; zoom: number} {
  if (!keyframes.length) return {x: 960, y: 540, zoom: 1};
  if (t <= keyframes[0].t) return keyframes[0];
  if (t >= keyframes[keyframes.length - 1].t) return keyframes[keyframes.length - 1];
  for (let i = 0; i < keyframes.length - 1; i++) {
    const a = keyframes[i];
    const b = keyframes[i + 1];
    if (t >= a.t && t <= b.t) {
      const u = easeInOutCubic(clamp01((t - a.t) / Math.max(1e-4, b.t - a.t)));
      return {
        x: a.x + (b.x - a.x) * u,
        y: a.y + (b.y - a.y) * u,
        zoom: a.zoom + (b.zoom - a.zoom) * u,
      };
    }
  }
  return keyframes[keyframes.length - 1];
}

export interface WhiteboardCameraProps {
  width: number;
  height: number;
  keyframes: CameraKeyframe[];
  t: number;
  children: React.ReactNode;
}

export const WhiteboardCamera: React.FC<WhiteboardCameraProps> = ({width, height, keyframes, t, children}) => {
  const cam = evalCamera(keyframes, t);
  const tx = width / 2 - cam.x * cam.zoom;
  const ty = height / 2 - cam.y * cam.zoom;
  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        top: 0,
        transformOrigin: '0 0',
        transform: `translate(${tx.toFixed(2)}px, ${ty.toFixed(2)}px) scale(${cam.zoom.toFixed(4)})`,
      }}
    >
      {children}
    </div>
  );
};

export interface InkPathProps {
  d: string;
  progress: number;
  color?: string;
  strokeWidth?: number;
  fill?: string;
  dashArray?: string;
}

export const InkPath: React.FC<InkPathProps> = ({
  d,
  progress,
  color = '#111827',
  strokeWidth = 5,
  fill = 'none',
  dashArray,
}) => {
  const p = clamp01(progress);
  if (p <= 0.001) return null;
  if (dashArray) {
    return (
      <path
        d={d}
        stroke={color}
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeDasharray={dashArray}
        fill={fill}
        opacity={p}
      />
    );
  }
  return (
    <path
      d={d}
      pathLength={1}
      stroke={color}
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeDasharray="1"
      strokeDashoffset={1 - p}
      fill={fill}
    />
  );
};

export interface HighlighterSweepProps {
  x: number;
  y: number;
  width: number;
  height: number;
  progress: number;
  color?: string;
}

export const HighlighterSweep: React.FC<HighlighterSweepProps> = ({
  x,
  y,
  width,
  height,
  progress,
  color = '#FEF08A',
}) => {
  const p = clamp01(progress);
  if (p <= 0.001) return null;
  return (
    <rect
      x={x}
      y={y}
      width={width * p}
      height={height}
      rx={height * 0.28}
      fill={color}
      opacity={0.72}
    />
  );
};
