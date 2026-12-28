import React from 'react';
import {AbsoluteFill} from 'remotion';
import {
  SkinBackdrop,
  SkinCard,
  SkinHeadline,
  SkinStamp,
  STYLE_SKIN_IDS,
  STYLE_SKINS,
} from '../../src/StyleSkins';
import {ExpressiveActor, type ActorMood} from '../../src/AnimationCraft';

const CARD_W = 446;
const CARD_H = 448;
const MOODS: ActorMood[] = [
  'eureka',
  'struggling',
  'focused',
  'serene',
  'smug',
  'shocked',
  'focused',
  'eureka',
];

const SHORT_NAME: Record<string, string> = {
  risograph_editorial: '二色丝网孔版',
  bauhaus_constructivist: '构成主义海报',
  braun_hardware_panel: '博朗工业面板',
  sumie_ink_scroll: '宣纸水墨版画',
  cutpaper_shadowbox: '立体剪纸影盒',
  analog_film_35mm: '35mm 暖胶片',
  klein_blueprint_cad: '克莱因蓝图',
  pop_manga_zine: '波普漫画杂志',
};
const STAMP_LABEL: Record<string, [string, string]> = {
  risograph_editorial: ['孔版', 'PRINT'],
  bauhaus_constructivist: ['海报', 'POSTER'],
  braun_hardware_panel: ['硬件', 'PANEL'],
  sumie_ink_scroll: ['水墨', 'INK'],
  cutpaper_shadowbox: ['影盒', 'PAPER'],
  analog_film_35mm: ['胶片', 'FILM'],
  klein_blueprint_cad: ['蓝图', 'CAD'],
  pop_manga_zine: ['波普', 'ZINE'],
};

export const StyleAtlasGrid: React.FC = () => (
  <AbsoluteFill
    style={{
      backgroundColor: '#161618',
      padding: '44px 44px 36px',
      display: 'flex',
      flexDirection: 'column',
      justifyContent: 'space-between',
      fontFamily: '"Noto Sans CJK SC", sans-serif',
    }}
  >
    <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', color: '#F5EFE2'}}>
      <div style={{fontSize: 34, fontWeight: 900, letterSpacing: '0.02em'}}>
        材质校样 V2.0 · 同一版式下的八套皮肤
      </div>
      <div style={{fontSize: 18, color: '#AAA49A', fontFamily: 'monospace'}}>
        SHARED TOKENS: _lib/visual_atoms/skins.json · REMOTION × PYTHON
      </div>
    </div>

    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(4, 1fr)',
        gridTemplateRows: 'repeat(2, 1fr)',
        gap: 20,
        marginTop: 18,
      }}
    >
      {STYLE_SKIN_IDS.map((sid, i) => {
        const sk = STYLE_SKINS[sid];
        const [stMain, stSub] = STAMP_LABEL[sid] ?? ['样式', sk.family.toUpperCase()];
        const isDark = sid === 'analog_film_35mm' || sid === 'cutpaper_shadowbox' || sid === 'klein_blueprint_cad';
        const padX = sid === 'cutpaper_shadowbox' ? 58 : sid === 'analog_film_35mm' ? 42 : 26;
        const padTop = sid === 'cutpaper_shadowbox' ? 60 : 26;
        const padBot = sid === 'cutpaper_shadowbox' ? 60 : sid === 'bauhaus_constructivist' ? 30 : 22;
        return (
          <div
            key={sid}
            style={{
              position: 'relative',
              width: CARD_W,
              height: CARD_H,
              overflow: 'hidden',
              borderRadius: 12,
              boxShadow: '0 14px 32px rgba(0,0,0,0.45)',
            }}
          >
            <SkinBackdrop skin={sk} width={CARD_W} height={CARD_H} animate={false} frameOverride={0}>
              <div
                style={{
                  position: 'absolute',
                  inset: 0,
                  padding: `${padTop}px ${padX}px ${padBot}px`,
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                }}
              >
                <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start'}}>
                  <SkinHeadline
                    skin={sk}
                    kicker={`0${i + 1} · ${sk.family.toUpperCase()}`}
                    title={SHORT_NAME[sid] ?? sk.name}
                    size={sid === 'cutpaper_shadowbox' ? 26 : 30}
                    progress={1}
                  />
                  <div style={{transform: 'scale(0.68)', transformOrigin: 'top right'}}>
                    <SkinStamp
                      skin={sk}
                      text={stMain}
                      subText={stSub}
                      rotDeg={i % 2 === 0 ? -6 : 6}
                    />
                  </div>
                </div>

                <div style={{display: 'flex', alignItems: 'flex-end', justifyContent: 'space-between'}}>
                  <SkinCard skin={sk} style={{padding: '10px 14px', maxWidth: sid === 'cutpaper_shadowbox' ? 210 : 230}}>
                    <div style={{fontSize: 12, fontWeight: 700, opacity: 0.72, fontFamily: sk.fontMono}}>
                      {sid}
                    </div>
                    <div style={{fontSize: 15, fontWeight: 800, marginTop: 4}}>
                      {sk.bestFor.slice(0, 2).join(' · ')}
                    </div>
                  </SkinCard>
                  <svg width={108} height={106} viewBox="-56 -64 112 114" style={{overflow: 'visible', marginBottom: 4}}>
                    <ExpressiveActor
                      cx={0}
                      cy={0}
                      size={62}
                      shape={i % 3 === 0 ? 'orb' : i % 3 === 1 ? 'pill' : 'squircle'}
                      mood={MOODS[i]}
                      bodyColor={
                        sid === 'analog_film_35mm'
                          ? sk.ink
                          : sid === 'klein_blueprint_cad'
                            ? sk.accent
                            : sid === 'cutpaper_shadowbox'
                              ? sk.surface
                              : i % 2 === 0
                                ? sk.accent
                                : sk.surface
                      }
                      accentColor={sk.highlight}
                      inkColor={isDark ? '#1A1E24' : sk.ink}
                      strokeWidth={4.5}
                      t={0.4}
                      showShadow={false}
                      seed={i + 2}
                    />
                  </svg>
                </div>
              </div>
            </SkinBackdrop>
          </div>
        );
      })}
    </div>
  </AbsoluteFill>
);
