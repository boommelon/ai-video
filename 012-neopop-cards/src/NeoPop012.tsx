import React from 'react';
import {AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {
  StageBackdrop2D,
  StageTimeline,
  SubtitleLayer,
  NeoPopHeader,
  NeoPopCard,
  NeoPopPill,
  resolveStageFrame,
  clamp01,
  easeOutExpo,
} from '../../_lib/src';
import timelineData from './timeline.json';

const timeline = timelineData as StageTimeline;
const INK = '#141821';
const PILL_INK = '#222B3A';
const LIME = '#C8FF2E';
const CORAL = '#FF6B35';

export const NeoPop012: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;

  const {seg, segIdx, localSec, enterEase, cue, timeInCue} = resolveStageFrame(timeline, t, 0.24);
  const subReveal = easeOutExpo(clamp01((localSec - 1.35) / 0.25));

  return (
    <AbsoluteFill style={{backgroundColor: '#F6F4EC', fontFamily: '"Noto Sans SC", "PingFang SC", sans-serif'}}>
      {timeline.hasAudio && <Audio src={staticFile(timeline.audioFile || 'mix_012.wav')} />}

      <StageBackdrop2D mode="neopop_paper" bgColor="#F6F4EC" accentColor={LIME} gridOpacity={0.03} />

      <NeoPopHeader
        tag="AI-VIDEO · DECOUPLED V3"
        stepIdx={segIdx}
        totalSteps={timeline.segments.length}
        progressRatio={t / timeline.durationSec}
        accentColor={LIME}
        inkColor={INK}
      />

      {/* Safe content stage: left 56, right 176 (protects 15% right UI bar), bottom >= 530 */}
      <div style={{position: 'absolute', left: 56, right: 176, top: 205, bottom: 530}}>
        {seg.scene === 'pain_lock' && (
          <div>
            <div style={{fontSize: 54, fontWeight: 900, color: INK, lineHeight: 1.25, marginBottom: 24}}>
              AI 科普视频最怕的
              <br />
              <span style={{backgroundColor: LIME, padding: '2px 14px', borderRadius: 10}}>
                不是写代码
              </span>
              <br />
              而是条条长得一样
            </div>
            <NeoPopCard enterProgress={enterEase} bg="#FFFFFF" borderColor={INK} shadowColor={INK}>
              <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 18}}>
                <NeoPopPill text="旧版硬编码模板" bg="#FEE2E2" fg="#991B1B" borderColor={INK} fontSize={22} />
                <span style={{fontSize: 22, fontWeight: 800, color: CORAL}}>LOCKED · 128 BPM</span>
              </div>
              <div style={{display: 'flex', gap: 14}}>
                {['007 同款网格', '008 同款HUD', '009 同款节拍'].map((item, idx) => (
                  <div
                    key={idx}
                    style={{
                      flex: 1,
                      backgroundColor: '#F1F5F9',
                      border: `2px solid ${INK}`,
                      borderRadius: 12,
                      padding: '18px 10px',
                      textAlign: 'center',
                      fontSize: 22,
                      fontWeight: 700,
                      color: INK,
                    }}
                  >
                    {item}
                  </div>
                ))}
              </div>
              <div
                style={{
                  marginTop: 22,
                  padding: '14px 18px',
                  borderRadius: 12,
                  backgroundColor: LIME,
                  border: `2.5px solid ${INK}`,
                  fontSize: 25,
                  fontWeight: 900,
                  color: INK,
                  textAlign: 'center',
                  opacity: subReveal,
                  transform: `scale(${0.92 + 0.08 * subReveal})`,
                }}
              >
                用 3 个解耦原语 · 彻底打破八股文 ✓
              </div>
            </NeoPopCard>
          </div>
        )}

        {seg.scene === 'router_atlas' && (
          <div>
            <div style={{fontSize: 52, fontWeight: 900, color: INK, lineHeight: 1.25, marginBottom: 24}}>
              ① 先过前置路由器
              <br />
              <span style={{backgroundColor: LIME, padding: '2px 14px', borderRadius: 10}}>
                20 个自然流派
              </span>
            </div>
            <NeoPopCard enterProgress={enterEase} bg="#FFFFFF" borderColor={INK} shadowColor={INK}>
              <div style={{fontSize: 24, fontWeight: 800, color: '#475569', marginBottom: 16}}>
                recipe_router.py · Topic × Style Atlas + 近 5 期防撞车
              </div>
              <div style={{display: 'flex', flexDirection: 'column', gap: 16}}>
                {[
                  {tag: 'Cluster #16', name: '16:9 纯白电子板书一镜到底', bg: '#EFF6FF'},
                  {tag: 'Cluster #04', name: 'WebGL / Three.js 3D 物理沙盒', bg: '#FEF3C7'},
                  {tag: 'Cluster #19', name: '9:16 暖白荧光绿新波普卡片', bg: LIME},
                ].map((row, idx) => (
                  <div
                    key={idx}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '16px 20px',
                      borderRadius: 14,
                      border: `2.5px solid ${INK}`,
                      backgroundColor: idx === 2 ? (subReveal > 0.5 ? LIME : '#FFFFFF') : row.bg,
                    }}
                  >
                    <span style={{fontSize: 22, fontWeight: 900, color: INK, fontFamily: 'ui-monospace, monospace'}}>
                      {row.tag}
                    </span>
                    <span style={{fontSize: 24, fontWeight: 800, color: INK}}>{row.name}</span>
                  </div>
                ))}
              </div>
            </NeoPopCard>
          </div>
        )}

        {seg.scene === 'stage_decouple' && (
          <div>
            <div style={{fontSize: 52, fontWeight: 900, color: INK, lineHeight: 1.25, marginBottom: 24}}>
              ② 底座彻底去耦合
              <br />
              <span style={{backgroundColor: LIME, padding: '2px 14px', borderRadius: 10}}>
                一套引擎多舞台
              </span>
            </div>
            <NeoPopCard enterProgress={enterEase} bg="#FFFFFF" borderColor={INK} shadowColor={INK}>
              <div style={{display: 'flex', flexDirection: 'column', gap: 18}}>
                <div style={{padding: '16px 18px', borderRadius: 14, backgroundColor: '#FEF2F2', border: `2px solid ${INK}`}}>
                  <div style={{fontSize: 22, fontWeight: 900, color: CORAL}}>拆掉旧版强制外壳</div>
                  <div style={{fontSize: 25, fontWeight: 800, color: INK, marginTop: 6}}>
                    TelemetryHud / 单一 Shader / 128 BPM / 0.16s
                  </div>
                </div>
                <div
                  style={{
                    padding: '18px 20px',
                    borderRadius: 14,
                    backgroundColor: LIME,
                    border: `2.5px solid ${INK}`,
                    opacity: 0.45 + 0.55 * subReveal,
                  }}
                >
                  <div style={{fontSize: 22, fontWeight: 900, color: INK}}>✓ StageBackdrop + AdaptiveHud</div>
                  <div style={{fontSize: 25, fontWeight: 800, color: INK, marginTop: 6}}>
                    自由停顿留白 · 多流派 BGM + 物理 Foley
                  </div>
                </div>
              </div>
            </NeoPopCard>
          </div>
        )}

        {seg.scene === 'audit_bucket' && (
          <div>
            <div style={{fontSize: 52, fontWeight: 900, color: INK, lineHeight: 1.25, marginBottom: 24}}>
              ③ audit_v3 分桶验收
              <br />
              <span style={{backgroundColor: LIME, padding: '2px 14px', borderRadius: 10}}>
                P10 ~ P90 区间校验
              </span>
            </div>
            <NeoPopCard enterProgress={enterEase} bg="#FFFFFF" borderColor={INK} shadowColor={INK}>
              <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: 18}}>
                <NeoPopPill text="Tier 1: 全局安全红线" bg="#E0F2FE" fg={INK} borderColor={INK} fontSize={21} />
                <NeoPopPill text="-14 LUFS · UI Clear" bg={LIME} fg={INK} borderColor={INK} fontSize={21} />
              </div>
              <div style={{fontSize: 24, fontWeight: 800, color: INK, marginBottom: 14}}>
                Tier 2: 所属流派桶指标分布
              </div>
              {[
                {label: 'v_bright 亮度', pct: 0.92},
                {label: 'negative_space 留白', pct: 0.85},
                {label: 'a_voice_snr 人声净度', pct: 0.78},
              ].map((bar, idx) => (
                <div key={idx} style={{marginBottom: 14}}>
                  <div style={{display: 'flex', justifyContent: 'space-between', fontSize: 22, fontWeight: 700, color: INK, marginBottom: 6}}>
                    <span>{bar.label}</span>
                    <span>IN P10..P90 ✓</span>
                  </div>
                  <div style={{height: 14, backgroundColor: '#E2E8F0', borderRadius: 999, border: `2px solid ${INK}`, overflow: 'hidden'}}>
                    <div
                      style={{
                        height: '100%',
                        width: `${bar.pct * 100 * (0.4 + 0.6 * subReveal)}%`,
                        backgroundColor: LIME,
                      }}
                    />
                  </div>
                </div>
              ))}
            </NeoPopCard>
          </div>
        )}
      </div>

      <SubtitleLayer
        mode="capsule_pill"
        cue={cue}
        timeInCue={timeInCue}
        isVertical
        bottom={415}
        pillBg={PILL_INK}
        accentColor={LIME}
      />
    </AbsoluteFill>
  );
};
