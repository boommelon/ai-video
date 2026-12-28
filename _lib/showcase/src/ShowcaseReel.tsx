import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import {
  DynamicCameraRig,
  ExpressiveActor,
  InkBoilWrap,
  type ActorMood,
} from '../../src/AnimationCraft';
import {
  DominoCascadeMetaphor,
  IcebergCrossSectionMetaphor,
  LeverageScaleMetaphor,
  OrbitEscapeMetaphor,
  SignalPrismMetaphor,
  WallAndGapMetaphor,
  XRayLensReveal,
} from '../../src/MetaphorStages';
import {
  SkinBackdrop,
  SkinCard,
  SkinHeadline,
  SkinStamp,
  SkinTransitionWipe,
  STYLE_SKINS,
  safeZoneFor,
  type StyleSkinId,
  type SkinTransitionKind,
} from '../../src/StyleSkins';
import {RansomTiles} from '../../visual_atoms/comic_pop_kit';

export const REEL_W = 1080;
export const REEL_H = 1920;
export const FPS = 30;
export const SHOT_SEC = 3.0; // 120 BPM = 6 exact beats per shot!
export const SHOT_COUNT = 7;
export const TOTAL_FRAMES = Math.round(SHOT_SEC * SHOT_COUNT * FPS); // 630 frames = 21.0s
const TRANS_FRAMES = 10; // crisp 0.33s species-matched wipe

type ShotDef = {
  id: string;
  skin: StyleSkinId;
  transition: SkinTransitionKind;
  kicker: string;
  title: string;
  accentWord: string;
  stamp: string;
  stampSub: string;
  impactLocalFrames: number[];
  renderStage: (p: number, tSec: number, localFrame: number) => React.ReactNode;
};

const ALL_MOODS: ActorMood[] = [
  'focused',
  'struggling',
  'shocked',
  'eureka',
  'smug',
  'exhausted',
  'serene',
];
const MOOD_ZH: Record<ActorMood, string> = {
  focused: '专注',
  struggling: '硬刚',
  shocked: '顿悟',
  eureka: '开窍',
  smug: '破局',
  exhausted: '内耗',
  serene: '松弛',
};

const SHOTS: ShotDef[] = [
  {
    id: '01_riso_wall_gap',
    skin: 'risograph_editorial',
    transition: 'diagonal_slash',
    kicker: '01 · RISOGRAPH · 破局隐喻',
    title: '硬撞死墙\n不如找缝',
    accentWord: '找缝',
    stamp: '丝网孔版',
    stampSub: 'WALL & GAP',
    impactLocalFrames: [12, 26, 39, 76],
    renderStage: (p, tSec) => (
      <InkBoilWrap strength={1.6} cadenceFps={8} frequency={0.032}>
        <WallAndGapMetaphor
          progress={p}
          tSec={tSec}
          width={860}
          height={680}
          skin={STYLE_SKINS.risograph_editorial}
          labels={{wall: '死墙', gap: '缝'}}
        />
      </InkBoilWrap>
    ),
  },
  {
    id: '02_bauhaus_leverage',
    skin: 'bauhaus_constructivist',
    transition: 'diagonal_slash',
    kicker: '02 · BAUHAUS · 支点杠杆',
    title: '堆五倍蛮力\n不如挪支点',
    accentWord: '挪支点',
    stamp: '构成海报',
    stampSub: 'LEVERAGE',
    impactLocalFrames: [18, 66],
    renderStage: (p, tSec) => (
      <LeverageScaleMetaphor
        progress={p}
        tSec={tSec}
        width={860}
        height={660}
        skin={STYLE_SKINS.bauhaus_constructivist}
        labels={{heavy: '5× 蛮力', smart: '1× 巧力', fulcrum: '支点'}}
      />
    ),
  },
  {
    id: '03_braun_domino',
    skin: 'braun_hardware_panel',
    transition: 'riso_misreg',
    kicker: '03 · BRAUN / TE · 复合倍增',
    title: '极小的一推\n能砸倒巨塔',
    accentWord: '巨塔',
    stamp: '工业面板',
    stampSub: 'CASCADE ×8',
    impactLocalFrames: [20, 42, 60, 74],
    renderStage: (p, tSec) => (
      <SkinCard
        skin={STYLE_SKINS.braun_hardware_panel}
        darkWell={false}
        style={{padding: '28px 18px 20px', width: 860}}
      >
        <DominoCascadeMetaphor
          progress={p}
          tSec={tSec}
          width={820}
          height={600}
          skin={STYLE_SKINS.braun_hardware_panel}
          labels={{start: '1×', end: '×7.0'}}
        />
      </SkinCard>
    ),
  },
  {
    id: '04_sumie_orbit',
    skin: 'sumie_ink_scroll',
    transition: 'paper_fold',
    kicker: '04 · SUMI-E INK · 逃逸轨道',
    title: '别在车辙里\n越转越深',
    accentWord: '车辙',
    stamp: '破局',
    stampSub: 'ESCAPE',
    impactLocalFrames: [54],
    renderStage: (p, tSec) => (
      <OrbitEscapeMetaphor
        progress={p}
        tSec={tSec}
        width={850}
        height={660}
        skin={STYLE_SKINS.sumie_ink_scroll}
        labels={{loop: '内耗', escape: '跃迁'}}
      />
    ),
  },
  {
    id: '05_cutpaper_iceberg',
    skin: 'cutpaper_shadowbox',
    transition: 'iris_aperture',
    kicker: '05 · SHADOWBOX · 冰山切面',
    title: '水面之上\n只是冰山一角',
    accentWord: '一角',
    stamp: '剪纸影盒',
    stampSub: 'ICEBERG',
    impactLocalFrames: [68],
    renderStage: (p, tSec) => (
      <IcebergCrossSectionMetaphor
        progress={p}
        tSec={tSec}
        width={840}
        height={670}
        skin={STYLE_SKINS.cutpaper_shadowbox}
        labels={{tip: '10%', depth: '90% 底层'}}
      />
    ),
  },
  {
    id: '06_blueprint_prism',
    skin: 'klein_blueprint_cad',
    transition: 'ruler_sweep',
    kicker: '06 · KLEIN CAD · 棱镜降噪',
    title: '把混沌噪音\n拆成三条主线',
    accentWord: '主线',
    stamp: '工程蓝图',
    stampSub: 'PRISM',
    impactLocalFrames: [26, 70],
    renderStage: (p, tSec) => (
      <SignalPrismMetaphor
        progress={p}
        tSec={tSec}
        width={860}
        height={630}
        skin={STYLE_SKINS.klein_blueprint_cad}
        labels={{noise: '噪音', ch1: '主线 A', ch2: '核心 B', ch3: '备份 C'}}
      />
    ),
  },
  {
    id: '07_film_pop_xray',
    skin: 'analog_film_35mm',
    transition: 'film_flash',
    kicker: '07 · 35MM × POP ZINE · 透视与七态',
    title: '同一帧画面\n两种视觉物种',
    accentWord: '两种',
    stamp: '双端库',
    stampSub: 'V2.0 LIVE',
    impactLocalFrames: [12, 46],
    renderStage: (p, tSec) => {
      const lensX = 160 + (0.5 + 0.5 * Math.sin(p * Math.PI * 1.15 - 0.8)) * 500;
      const lensY = 238;
      return (
        <div style={{width: 820, display: 'flex', flexDirection: 'column', gap: 28, alignItems: 'center'}}>
          <XRayLensReveal
            width={800}
            height={470}
            lensX={lensX}
            lensY={lensY}
            radius={162}
            skin={STYLE_SKINS.analog_film_35mm}
            surfaceLayer={
              <div
                style={{
                  width: 800,
                  height: 470,
                  background: 'linear-gradient(135deg, #2C241E 0%, #171310 100%)',
                  border: '2px solid rgba(232,141,56,0.45)',
                  borderRadius: 12,
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#F2E6D0',
                  gap: 16,
                }}
              >
                <div style={{fontSize: 21, letterSpacing: '0.2em', color: '#E88D38', fontWeight: 700}}>
                  SURFACE · 35MM FILM
                </div>
                <div style={{fontSize: 78, fontWeight: 900, letterSpacing: '0.02em', lineHeight: 1.0}}>表面平静</div>
                <div style={{fontSize: 24, opacity: 0.72}}>划动透视镜看底层机制 →</div>
              </div>
            }
            truthLayer={
              <div
                style={{
                  width: 800,
                  height: 470,
                  backgroundColor: STYLE_SKINS.pop_manga_zine.highlight,
                  border: '6px solid #141114',
                  borderRadius: 12,
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#141114',
                  gap: 16,
                }}
              >
                <div style={{fontSize: 21, fontWeight: 900, letterSpacing: '0.16em'}}>
                  TRUTH · POP ZINE
                </div>
                <RansomTiles text="底层机制" size={72} seed={21} enterProgress={1} />
                <div style={{fontSize: 24, fontWeight: 900}}>物理 · 隐喻 · 情绪同频</div>
              </div>
            }
          />
          {/* 7-Mood ExpressiveActor Showcase Row */}
          <svg width={840} height={160} viewBox="0 0 840 160" style={{overflow: 'visible'}}>
            {ALL_MOODS.map((mood, i) => {
              const cx = 64 + i * 118;
              const cy = 62;
              return (
                <g key={mood}>
                  <ExpressiveActor
                    cx={cx}
                    cy={cy}
                    size={62}
                    shape="squircle"
                    mood={mood}
                    bodyColor={i % 2 === 0 ? '#F2E6D0' : '#E88D38'}
                    accentColor="#F4C96B"
                    inkColor="#14110F"
                    t={tSec + i * 0.4}
                    strokeWidth={4}
                    showShadow={false}
                    seed={i + 1}
                  />
                  <text
                    x={cx}
                    y={132}
                    textAnchor="middle"
                    fill="#F2E6D0"
                    fontSize={22}
                    fontWeight={800}
                    fontFamily={STYLE_SKINS.analog_film_35mm.fontBody}
                  >
                    {MOOD_ZH[mood]}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      );
    },
  },
];

const renderShotFrame = (shotIdx: number, localFrame: number) => {
  const shot = SHOTS[Math.max(0, Math.min(SHOTS.length - 1, shotIdx))];
  const sk = STYLE_SKINS[shot.skin];
  const durF = Math.round(SHOT_SEC * FPS);
  const p = Math.max(0, Math.min(1, localFrame / Math.max(1, durF - 1)));
  const tSec = localFrame / FPS;
  const safe = safeZoneFor(REEL_W, REEL_H);

  // Dynamic dolly-in breath across each shot (1.0 -> 1.075) for lively kinetic rhythm
  const zoom = 1.0 + p * 0.075;
  const lines = shot.title.split('\n');

  return (
    <SkinBackdrop skin={sk} width={REEL_W} height={REEL_H} animate frameOverride={localFrame}>
      <DynamicCameraRig
        impactFrames={shot.impactLocalFrames}
        impactStrength={0.72}
        handheldBreath={0.7}
        zoom={zoom}
        overscan={1.03}
      >
        <AbsoluteFill
          style={{
            paddingTop: safe.top + 38,
            paddingLeft: safe.left + 8,
            paddingRight: safe.right + 8,
            paddingBottom: safe.bottom,
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
          }}
        >
          {/* Legacy comparison fixture only. For new studies, use directions/Study.tsx. */}
          <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16}}>
            <SkinHeadline
              skin={sk}
              kicker={shot.kicker}
              title={lines.join('\n')}
              accentWord={shot.accentWord}
              size={66}
              progress={Math.min(1, localFrame / 14)}
              style={{whiteSpace: 'pre-line', maxWidth: 640}}
            />
            <div style={{marginTop: 18}}>
              <SkinStamp
                skin={sk}
                text={shot.stamp}
                subText={shot.stampSub}
                enterProgress={Math.min(1, Math.max(0, (localFrame - 5) / 14))}
                rotDeg={shotIdx % 2 === 0 ? -7 : 6}
              />
            </div>
          </div>

          {/* Center concrete metaphor stage */}
          <div
            style={{
              flex: 1,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginTop: 16,
            }}
          >
            {shot.renderStage(p, tSec, localFrame)}
          </div>

          {/* Minimal bottom cadence marker inside safe zone */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              paddingBottom: 16,
              color: sk.inkMuted,
              fontFamily: sk.fontMono,
              fontSize: 20,
              fontWeight: 700,
              letterSpacing: '0.1em',
            }}
          >
            <span>{`${sk.name_en.toUpperCase()}`}</span>
            <div style={{display: 'flex', gap: 8}}>
              {SHOTS.map((_, i) => (
                <span
                  key={i}
                  style={{
                    width: i === shotIdx ? 34 : 12,
                    height: 8,
                    borderRadius: 4,
                    backgroundColor: i === shotIdx ? sk.accent : sk.inkMuted,
                    opacity: i === shotIdx ? 1 : 0.35,
                    display: 'inline-block',
                  }}
                />
              ))}
            </div>
          </div>
        </AbsoluteFill>
      </DynamicCameraRig>
    </SkinBackdrop>
  );
};

export const ShowcaseReel: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const durF = Math.round(SHOT_SEC * fps);
  const idx = Math.min(SHOTS.length - 1, Math.floor(frame / durF));
  const localF = frame - idx * durF;

  if (idx > 0 && localF < TRANS_FRAMES) {
    const prevIdx = idx - 1;
    const wipeP = localF / TRANS_FRAMES;
    const activeShot = SHOTS[idx];
    return (
      <SkinTransitionWipe
        kind={activeShot.transition}
        progress={wipeP}
        skin={STYLE_SKINS[activeShot.skin]}
        width={REEL_W}
        height={REEL_H}
        sceneA={renderShotFrame(prevIdx, durF - 1)}
        sceneB={renderShotFrame(idx, localF)}
      />
    );
  }

  return renderShotFrame(idx, localF);
};
