import {BeatEvent, SubtitleCue, beatPulse, activeCue, clamp01, easeOutExpo, easeInOutCubic} from './AcousticTimeline';

export type StageMode = 'whiteboard' | 'threejs_sandbox' | 'neopop_cards' | 'dark_geek' | 'telemetry_3d' | 'investigative_doc' | 'custom';
export type SubtitleMode = 'none' | 'minimal_ink' | 'capsule_pill' | 'stroke_dark' | 'clean_micro';
export type BackdropMode = 'whiteboard' | 'neopop_paper' | 'sandbox_studio' | 'shader_grid' | 'ambient_blur' | 'solid';

export interface PaletteSpec {
  colorA: string;
  colorB: string;
  accent: string;
  gridScale?: number;
}

export interface RulerStop {
  n: number;
  label: string;
}

export interface RulerSpec {
  mode: 'pinch' | 'fold';
  minN: number;
  maxN: number;
  formulaTag: string;
  stepVerb: string;
  stops: RulerStop[];
}

export interface SceneSegment {
  id: string;
  t: number;
  scene: string;
  rulerKey?: string;
  nStart: number;
  nHold: number;
  nEnd: number;
  holdFrac: number;
  label: string;
  altLabel?: {at: number; text: string};
  palette: PaletteSpec;
  params?: Record<string, number | string>;
}

export interface StageSegment {
  id: string;
  t: number;
  scene: string;
  label: string;
  palette?: Partial<PaletteSpec>;
  transitionSec?: number;
  params?: Record<string, number | string>;
}

export interface OutroQuoteSpec {
  t0: number;
  headline: string;
  subline: string;
}

export interface DirectorTimeline {
  id: string;
  title: string;
  fps: number;
  durationSec: number;
  audioFile?: string;
  hasAudio: boolean;
  rulers?: Record<string, RulerSpec>;
  segments: SceneSegment[];
  beats: BeatEvent[];
  cues: SubtitleCue[];
  outroQuote?: OutroQuoteSpec;
}

export interface StageTimeline {
  id: string;
  title: string;
  stageMode: StageMode;
  subtitleMode: SubtitleMode;
  fps: number;
  width: number;
  height: number;
  durationSec: number;
  audioFile?: string;
  hasAudio: boolean;
  segments: StageSegment[];
  beats: BeatEvent[];
  cues: SubtitleCue[];
  meta?: Record<string, unknown>;
}

export interface ResolvedDirectorFrame {
  seg: SceneSegment;
  segIdx: number;
  segDur: number;
  sceneT: number;
  localSec: number;
  remSec: number;
  enterEase: number;
  exitDive: number;
  stepFloat: number;
  stepN: number;
  pulse: number;
  cue: SubtitleCue | null;
  timeInCue: number;
  labelText: string;
  activeRuler: RulerSpec | null;
}

export interface ResolvedStageFrame {
  seg: StageSegment;
  segIdx: number;
  segDur: number;
  sceneT: number;
  localSec: number;
  remSec: number;
  enterEase: number;
  exitEase: number;
  pulse: number;
  cue: SubtitleCue | null;
  timeInCue: number;
  labelText: string;
}

export function resolveDirectorFrame(tl: DirectorTimeline, t: number): ResolvedDirectorFrame {
  const segs = tl.segments;
  let segIdx = 0;
  for (let i = 0; i < segs.length; i++) {
    if (t >= segs[i].t) segIdx = i;
  }
  const seg = segs[segIdx];
  const nextT = segIdx + 1 < segs.length ? segs[segIdx + 1].t : tl.durationSec;
  const segDur = Math.max(0.1, nextT - seg.t);
  const sceneT = clamp01((t - seg.t) / segDur);
  const localSec = sceneT * segDur;
  const remSec = (1 - sceneT) * segDur;

  const enterEase = easeOutExpo(clamp01(localSec / 0.48));
  const exitDive = easeInOutCubic(clamp01(1 - remSec / 0.42));

  let stepFloat: number;
  if (sceneT <= seg.holdFrac) {
    const p = easeOutExpo(clamp01(sceneT / Math.max(0.05, seg.holdFrac * 0.45)));
    stepFloat = seg.nStart + (seg.nHold - seg.nStart) * p;
  } else {
    const p = easeInOutCubic(clamp01((sceneT - seg.holdFrac) / Math.max(0.05, 1 - seg.holdFrac)));
    stepFloat = seg.nHold + (seg.nEnd - seg.nHold) * p;
  }

  const stepN = Math.round(stepFloat);
  const pulse = beatPulse(tl.beats, t, 0.16);
  const cue = activeCue(tl.cues, t);
  const timeInCue = cue ? t - cue.t0 : 0;
  const labelText = seg.altLabel && t >= seg.altLabel.at ? seg.altLabel.text : seg.label;
  const activeRuler = tl.rulers && seg.rulerKey ? (tl.rulers[seg.rulerKey] ?? null) : null;

  return {
    seg,
    segIdx,
    segDur,
    sceneT,
    localSec,
    remSec,
    enterEase,
    exitDive,
    stepFloat,
    stepN,
    pulse,
    cue,
    timeInCue,
    labelText,
    activeRuler,
  };
}

export function resolveStageFrame(tl: StageTimeline, t: number, defaultTransitionSec = 0.28): ResolvedStageFrame {
  const segs = tl.segments;
  let segIdx = 0;
  for (let i = 0; i < segs.length; i++) {
    if (t >= segs[i].t) segIdx = i;
  }
  const seg = segs[segIdx];
  const nextT = segIdx + 1 < segs.length ? segs[segIdx + 1].t : tl.durationSec;
  const segDur = Math.max(0.1, nextT - seg.t);
  const sceneT = clamp01((t - seg.t) / segDur);
  const localSec = sceneT * segDur;
  const remSec = (1 - sceneT) * segDur;
  const trans = seg.transitionSec ?? defaultTransitionSec;
  const enterEase = trans > 0 ? easeOutExpo(clamp01(localSec / trans)) : 1;
  const exitEase = trans > 0 ? easeInOutCubic(clamp01(1 - remSec / trans)) : 0;

  const pulse = beatPulse(tl.beats, t, 0.16);
  const cue = activeCue(tl.cues, t);
  const timeInCue = cue ? t - cue.t0 : 0;

  return {
    seg,
    segIdx,
    segDur,
    sceneT,
    localSec,
    remSec,
    enterEase,
    exitEase,
    pulse,
    cue,
    timeInCue,
    labelText: seg.label,
  };
}
