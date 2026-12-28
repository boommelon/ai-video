import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Easing,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
} from 'remotion';
import {
  ANTIBOX_PALETTE,
  CodeDiffStage,
  DepthTypographyHero,
  EDITORIAL_FONTS,
  FramelessCinemaSubtitle,
  HighlightCalloutTag,
  OpenCanvasBreath,
  OpenDataPanorama,
  PaperRipWipe,
  ScreenSpotlightRig,
  TactilePinboardCanvas,
  TerminalTraceCard,
  ThreeTrackFlowBoard,
} from '../../_lib/src';
import timeline from './timeline.json';

/**
 * VoxCxy017V46 — Master Director Best-of-Breed Assembly (Anti-Box Richness × Continuous Breath)
 *
 * Champion Fusion per `_lib/champions.json`:
 * - Voiceover: V4.2 Route A locked embedding (F0 span 18Hz)
 * - Foley & Audio Drop: V4.5 31 beat-locked physical micro-foley hits (-14.0 LUFS, SNR ~25dB)
 * - Transitions & Camera Breath: V4.3 PaperRipWipe + V4.6 OpenCanvasBreath continuous push
 * - Progressive Reveal: V4.5 beat-locked in-shot reveals (cuts_per_min inside [3, 10])
 * - Anti-Box Richness: Only 2/9 stages use macOS window chrome (22% <= 40%), zero consecutive boxes,
 *   mixing 5 distinct non-box media (DepthTypographyHero, TactilePinboardCanvas, OpenDataPanorama,
 *   OpenCanvas kinetic strips, 3B1B ThreeTrackFlowBoard)
 * - Subtitles: FramelessCinemaSubtitle (pure white + 8-way black stroke, v_sub_contrast >= 0.25)
 * - Palette: ANTIBOX_PALETTE low-saturation documentary tones (v_sat inside [0.10, 0.30])
 */

const EXPO_OUT = Easing.bezier(0.16, 1, 0.3, 1);

/** Stage 1 (0–203f / 0.00–6.76s): Anti-Box DepthTypographyHero — Giant 100% Backdrop + Borderless Quota Surge */
const Stage1DepthHook: React.FC = () => {
  const frame = useCurrentFrame();
  // Frame 0 starts at 42% (100% visible, never blank!) -> surges to 100% at 2.50s (75f)
  const pct =
    frame < 44
      ? interpolate(frame, [0, 44], [42, 86], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
          easing: EXPO_OUT,
        })
      : interpolate(frame, [44, 75], [86, 100], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
          easing: EXPO_OUT,
        });
  const isRedWall = frame >= 75;
  const barColor = isRedWall
    ? ANTIBOX_PALETTE.crimson
    : frame >= 36
      ? ANTIBOX_PALETTE.ochre
      : ANTIBOX_PALETTE.teal;

  const stampP = interpolate(frame, [75, 86], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EXPO_OUT,
  });

  return (
    <DepthTypographyHero
      surface="dark"
      backdropText={isRedWall ? ['QUOTA', 'LIMIT'] : ['QUOTA', 'LOAD']}
      fontSize={250}
      typographyStyle="mixed"
      backdropColor={
        isRedWall ? 'rgba(163, 66, 60, 0.22)' : 'rgba(234, 230, 221, 0.09)'
      }
      strokeColor={
        isRedWall ? 'rgba(163, 66, 60, 0.42)' : 'rgba(234, 230, 221, 0.16)'
      }
      kicker="INCIDENT LOG · 16:00 UTC+8 · 云机实测"
      floatingBadges={[
        {
          id: 'b1',
          label: '当前任务',
          value: '批量筛查进行中',
          x: '11%',
          y: '22%',
          rotate: -2.2,
          depth: 'mid',
          tone: 'ink',
          startFrame: 0,
        },
        {
          id: 'b2',
          label: '实测触发',
          value: 'HTTP 429 撞红墙',
          x: '71%',
          y: '20%',
          rotate: 1.8,
          depth: 'front',
          tone: 'crimson',
          startFrame: 75,
        },
        {
          id: 'b3',
          label: '今天下午 4:00',
          value: '主力额度瞬间见底',
          x: '65%',
          y: '68%',
          rotate: -1.4,
          depth: 'front',
          tone: 'warm',
          startFrame: 146,
        },
      ]}
      foregroundContent={
        <div
          style={{
            width: 1060,
            display: 'flex',
            flexDirection: 'column',
            gap: 20,
            fontFamily: EDITORIAL_FONTS.sans,
          }}
        >
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'baseline',
            }}
          >
            <span
              style={{
                fontSize: 32,
                fontWeight: 700,
                color: ANTIBOX_PALETTE.darkInk,
                letterSpacing: '0.02em',
              }}
            >
              主力模型 5 小时窗口消耗
            </span>
            <span
              style={{
                fontSize: 96,
                fontWeight: 900,
                color: barColor,
                fontFamily: EDITORIAL_FONTS.mono,
                fontVariantNumeric: 'tabular-nums',
                lineHeight: 1,
              }}
            >
              {Math.round(pct)}%
            </span>
          </div>

          {/* Open-canvas borderless progress ribbon (zero macOS window shell) */}
          <div
            style={{
              height: 22,
              backgroundColor: 'rgba(234, 230, 221, 0.12)',
              borderRadius: 4,
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                width: `${pct}%`,
                height: '100%',
                backgroundColor: barColor,
              }}
            />
          </div>

          {stampP > 0.01 ? (
            <div
              style={{
                opacity: stampP,
                transform: `translateY(${(1 - stampP) * 14}px)`,
                display: 'flex',
                alignItems: 'center',
                gap: 16,
                marginTop: 6,
              }}
            >
              <span
                style={{
                  padding: '6px 16px',
                  backgroundColor: ANTIBOX_PALETTE.crimson,
                  color: '#FAF7F0',
                  fontSize: 22,
                  fontWeight: 800,
                  borderRadius: 4,
                }}
              >
                QUOTA REACHED
              </span>
              <span
                style={{
                  fontSize: 26,
                  fontWeight: 600,
                  color: ANTIBOX_PALETTE.darkInk,
                }}
              >
                活干到一半，主力通道被直接熔断
              </span>
            </div>
          ) : null}
        </div>
      }
    />
  );
};

/** Stage 2 (193–341f, PaperRipWipe 10f overlap): Johnny Harris Tactile Pinboard — 3 Mails + Red String */
const Stage2PinboardMails: React.FC = () => {
  return (
    <PaperRipWipe direction="left-to-right" durationFrames={11} seed={207}>
      <TactilePinboardCanvas
        surface="paper"
        cameraDrift
        items={[
          {
            id: 'hub',
            x: 120,
            y: 165,
            width: 520,
            rotate: -1.8,
            kind: 'clipping',
            pin: 'tape-corners',
            meta: '16:00 实测回执 · LEDGER',
            title: '主力撞墙，但我没停手',
            body: '备用路由自动接管后，三封目标岗位邮件按原计划照常发出。',
            highlightText: '三封目标岗位邮件',
            revealFrame: 0,
          },
          {
            id: 'm1',
            x: 780,
            y: 135,
            width: 440,
            rotate: 1.4,
            kind: 'receipt',
            pin: 'pushpin',
            meta: 'SENT · 16:02',
            title: '#01 临港研发中心',
            body: 'AI 应用运营 · 简历已投递 ✓',
            revealFrame: 38,
          },
          {
            id: 'm2',
            x: 1280,
            y: 230,
            width: 450,
            rotate: -1.6,
            kind: 'receipt',
            pin: 'pushpin',
            meta: 'SENT · 16:05',
            title: '#02 浦东软件园',
            body: '自动化工作流 · 简历已投递 ✓',
            revealFrame: 52,
          },
          {
            id: 'm3',
            x: 840,
            y: 500,
            width: 470,
            rotate: 1.1,
            kind: 'receipt',
            pin: 'tape-top',
            meta: 'SENT · 16:08',
            title: '#03 滴水湖基地',
            body: 'AIGC 自动化 · 简历已投递 ✓',
            revealFrame: 66,
          },
          {
            id: 'note',
            x: 1390,
            y: 545,
            width: 340,
            rotate: -2.4,
            kind: 'sticky',
            pin: 'none',
            meta: 'BACKUP LINE',
            title: '另一条线接了班',
            body: '全程零手动介入',
            revealFrame: 96,
          },
        ]}
        connections={[
          {
            fromId: 'hub',
            toId: 'm1',
            startFrame: 42,
            durationFrames: 14,
            color: ANTIBOX_PALETTE.teal,
          },
          {
            fromId: 'm1',
            toId: 'm2',
            startFrame: 56,
            durationFrames: 14,
            color: ANTIBOX_PALETTE.teal,
          },
          {
            fromId: 'm2',
            toId: 'm3',
            startFrame: 70,
            durationFrames: 14,
            color: ANTIBOX_PALETTE.teal,
          },
          {
            fromId: 'm3',
            toId: 'note',
            startFrame: 98,
            durationFrames: 14,
            color: ANTIBOX_PALETTE.crimson,
            label: '无缝接班',
          },
        ]}
      />
    </PaperRipWipe>
  );
};

/** Stage 3 (341–534f / 11.37–17.81s): Open-Canvas Kinetic Strips (Anti-Box Progressive Overload) */
const Stage3OpenOverload: React.FC = () => {
  const frame = useCurrentFrame();
  const isDialMax = frame >= 47;
  const isOverload = frame >= 148;
  const overloadP = interpolate(frame, [148, 158], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EXPO_OUT,
  });

  const strips = [
    {num: '01', verb: '扫网页', desc: '抓公开信息却开满最高推理', f: 75, dir: -1},
    {num: '02', verb: '改错字', desc: '润色标点同样消耗旗舰上下文', f: 105, dir: 1},
    {num: '03', verb: '审架构', desc: '真正重活被杂活挤爆排长队', f: 130, dir: -1},
  ];

  return (
    <OpenCanvasBreath
      surface="dark"
      scaleFrom={1.0}
      scaleTo={1.06}
      driftX={-20}
      driftY={-10}
      durationFrames={193}
      backgroundLayer={
        <div
          style={{
            position: 'absolute',
            inset: 0,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: 320,
            fontWeight: 900,
            color: isOverload
              ? 'rgba(163, 66, 60, 0.14)'
              : 'rgba(234, 230, 221, 0.045)',
            fontFamily: EDITORIAL_FONTS.mono,
            letterSpacing: '0.06em',
            userSelect: 'none',
          }}
        >
          {isOverload ? 'OVERLOAD' : 'MAX'}
        </div>
      }
    >
      <div
        style={{
          position: 'absolute',
          inset: 0,
          padding: '84px 120px 140px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          gap: 28,
        }}
      >
        {/* Frameless editorial header + reasoning indicator */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-end',
            borderBottom: '1px solid rgba(234,230,221,0.16)',
            paddingBottom: 20,
          }}
        >
          <div
            style={{
              fontSize: 48,
              fontWeight: 900,
              color: ANTIBOX_PALETTE.darkInk,
            }}
          >
            一开新模型就把推理拉满，把所有活全塞一起
          </div>
          <div
            style={{
              padding: '8px 20px',
              backgroundColor: isDialMax
                ? ANTIBOX_PALETTE.crimson
                : 'rgba(234,230,221,0.12)',
              color: '#FAF7F0',
              fontSize: 22,
              fontWeight: 800,
              fontFamily: EDITORIAL_FONTS.mono,
              borderRadius: 4,
            }}
          >
            {isDialMax ? 'REASONING · 100% MAX' : 'REASONING · INIT'}
          </div>
        </div>

        {/* 3 borderless kinetic task ribbons (no rectangular window wrapper) */}
        <div style={{display: 'flex', flexDirection: 'column', gap: 20}}>
          {strips.map((s) => {
            const p = interpolate(frame, [s.f, s.f + 9], [0, 1], {
              extrapolateLeft: 'clamp',
              extrapolateRight: 'clamp',
              easing: EXPO_OUT,
            });
            if (p <= 0.01) return null;
            return (
              <div
                key={s.num}
                style={{
                  opacity: p,
                  transform: `translateX(${(1 - p) * s.dir * 80}px)`,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '22px 32px',
                  borderLeft: `6px solid ${isOverload ? ANTIBOX_PALETTE.crimson : ANTIBOX_PALETTE.ochre}`,
                  backgroundColor: isOverload
                    ? 'rgba(163, 66, 60, 0.16)'
                    : 'rgba(234, 230, 221, 0.05)',
                }}
              >
                <div style={{display: 'flex', alignItems: 'baseline', gap: 26}}>
                  <span
                    style={{
                      fontSize: 28,
                      fontWeight: 800,
                      fontFamily: EDITORIAL_FONTS.mono,
                      color: isOverload
                        ? ANTIBOX_PALETTE.crimson
                        : ANTIBOX_PALETTE.ochre,
                    }}
                  >
                    {s.num}
                  </span>
                  <span
                    style={{
                      fontSize: 44,
                      fontWeight: 900,
                      color: ANTIBOX_PALETTE.darkInk,
                    }}
                  >
                    {s.verb}
                  </span>
                  <span
                    style={{
                      fontSize: 26,
                      color: ANTIBOX_PALETTE.darkMuted,
                    }}
                  >
                    {s.desc}
                  </span>
                </div>
                <span
                  style={{
                    fontSize: 22,
                    fontFamily: EDITORIAL_FONTS.mono,
                    color: isOverload
                      ? '#E59A94'
                      : ANTIBOX_PALETTE.darkMuted,
                  }}
                >
                  {isOverload ? 'BLOCKED' : 'QUEUED'}
                </span>
              </div>
            );
          })}
        </div>

        {/* Full-width overload tape */}
        {overloadP > 0.01 ? (
          <div
            style={{
              opacity: overloadP,
              transform: `scale(${0.97 + 0.03 * overloadP})`,
              padding: '18px 32px',
              backgroundColor: ANTIBOX_PALETTE.crimson,
              color: '#FAF7F0',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              fontSize: 30,
              fontWeight: 800,
            }}
          >
            <span>▲ 全塞同一个窗口 · 额度消耗瞬间飙升</span>
            <span style={{fontFamily: EDITORIAL_FONTS.mono, fontSize: 24}}>
              SINGLE WINDOW BOTTLENECK
            </span>
          </div>
        ) : null}
      </div>
    </OpenCanvasBreath>
  );
};

/** Stage 4 (524–786f, PaperRipWipe 10f overlap): OpenDataPanorama — 5 Hours Burn 50% + Architect Analogy */
const Stage4DataPanorama: React.FC = () => {
  return (
    <PaperRipWipe direction="left-to-right" durationFrames={11} seed={404}>
      <OpenDataPanorama
        surface="paper"
        sourceNote="来源：开发者社区实测 · 高推理档位连续运行"
        headlineMetric={{
          value: 5,
          suffix: ' 小时',
          label: '社区实测 · 才跑五小时就烧空一半额度',
          sublabel: '总设计师天天抄电表，预算必然半天见底',
          countStartFrame: 22,
          countDurationFrames: 26,
        }}
        showRuler
        rulerTicks={10}
        rulerUnit="%"
        sweepStartFrame={42}
        sweepDurationFrames={28}
        segments={[
          {
            id: 'burned',
            label: '杂活烧空（扫网页/改错字）',
            value: 50,
            unit: '%',
            color: ANTIBOX_PALETTE.crimson,
            revealFrame: 42,
          },
          {
            id: 'remaining',
            label: '剩余可用额度',
            value: 50,
            unit: '%',
            color: ANTIBOX_PALETTE.graphite,
            revealFrame: 56,
          },
        ]}
        callouts={[
          {
            text: '总设计师天天抄表',
            subtext: '旗舰算力严重错配',
            x: '18%',
            y: '74%',
            align: 'left',
            revealFrame: 112,
            tone: 'crimson',
          },
          {
            text: '半天预算直接见底',
            subtext: '需要按成本拆轨分流',
            x: '64%',
            y: '74%',
            align: 'left',
            revealFrame: 165,
            tone: 'accent',
          },
        ]}
      />
    </PaperRipWipe>
  );
};

/** Stage 5 (786–1058f / 26.19–35.27s): OpenCanvasBreath + 3Blue1Brown ThreeTrackFlowBoard */
const Stage5ThreeTracks: React.FC = () => {
  const frame = useCurrentFrame();
  const focusLane1 = frame >= 170;

  return (
    <OpenCanvasBreath
      surface="dark"
      scaleFrom={1.0}
      scaleTo={1.055}
      driftX={20}
      driftY={-8}
      durationFrames={272}
    >
      <div
        style={{
          position: 'absolute',
          inset: 0,
          padding: '76px 90px 140px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          alignItems: 'center',
          gap: 26,
        }}
      >
        <div
          style={{
            width: 1620,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'baseline',
          }}
        >
          <div
            style={{
              fontSize: 44,
              fontWeight: 800,
              color: ANTIBOX_PALETTE.darkInk,
            }}
          >
            {frame < 120 ? (
              <>
                不断电工作台，不靠押注{' '}
                <span style={{color: ANTIBOX_PALETTE.crimson}}>
                  一个神仙模型
                </span>
              </>
            ) : (
              <>
                把活按成本拆成{' '}
                <span style={{color: ANTIBOX_PALETTE.teal}}>三条轨</span>
              </>
            )}
          </div>
          <div
            style={{
              fontSize: 20,
              color: ANTIBOX_PALETTE.darkMuted,
              fontFamily: EDITORIAL_FONTS.mono,
            }}
          >
            {focusLane1 ? 'FOCUS · TRACK 01' : 'ARCHITECTURE · 3-LANE'}
          </div>
        </div>

        <ThreeTrackFlowBoard
          splitFrame={120}
          focusLaneId={focusLane1 ? 'lane1' : null}
          focusStartFrame={172}
          lanes={[
            {
              id: 'lane1',
              badge: '轨 1 · 轻量哨兵',
              title: '每 2 小时扫网页 · 筛邮箱',
              desc: '高频定时巡检，低耗轻量模型常驻',
              metric: '极低消耗',
              color: ANTIBOX_PALETTE.teal,
            },
            {
              id: 'lane2',
              badge: '轨 2 · 本机 6G 显卡',
              title: '本地配音 · 700 条批量打标',
              desc: '唤醒家里 RTX 3060 离线跑完重算力',
              metric: '0 云端额度',
              color: ANTIBOX_PALETTE.slateBlue,
            },
            {
              id: 'lane3',
              badge: '轨 3 · 旗舰攻坚',
              title: '最后 5% 硬骨头才请出山',
              desc: '架构决策与关键排障，好钢用在刀刃上',
              metric: '仅占 5%',
              color: ANTIBOX_PALETTE.ochre,
            },
          ]}
        />
      </div>
    </OpenCanvasBreath>
  );
};

/** Stage 6 (1058–1216f / 35.27–40.53s): Boxed Shot #1 — Local 6G GPU Config + Terminal inside Breathing Canvas */
const Stage6LocalGpuTrace: React.FC = () => {
  return (
    <OpenCanvasBreath
      surface="dark"
      scaleFrom={1.0}
      scaleTo={1.048}
      driftX={-14}
      driftY={-8}
      durationFrames={158}
    >
      <div
        style={{
          position: 'absolute',
          inset: 0,
          padding: '84px 64px 140px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          gap: 28,
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'baseline',
          }}
        >
          <div
            style={{
              fontSize: 44,
              fontWeight: 800,
              color: ANTIBOX_PALETTE.darkInk,
            }}
          >
            配音与 700 条打标交给{' '}
            <span style={{color: '#5EC2B1'}}>家里 6G 显卡</span>
          </div>
          <div
            style={{
              fontSize: 20,
              color: ANTIBOX_PALETTE.darkMuted,
              fontFamily: EDITORIAL_FONTS.mono,
            }}
          >
            TRACK 02 · LOCAL GPU
          </div>
        </div>

        <div style={{display: 'flex', gap: 32, alignItems: 'center'}}>
          <CodeDiffStage
            filename="local-gpu.yaml"
            language="YAML"
            width={1020}
            height={490}
            fontSize={28}
            diffStartFrame={18}
            focusLineIds={['add1', 'add2']}
            focusStartFrame={64}
            accentColor={ANTIBOX_PALETTE.teal}
            lines={[
              {id: 'c1', text: 'batch_tasks:'},
              {id: 'c2', text: '  tts_voice: "cosyvoice3-local"'},
              {id: 'c3', text: '  label_items: 700'},
              {
                id: 'rem1',
                kind: 'remove',
                text: '  worker: "cloud-flagship-api"',
              },
              {
                id: 'add1',
                kind: 'add',
                text: '  worker: "home-rtx3060-6gb"',
                note: '唤醒本机显卡',
              },
              {
                id: 'add2',
                kind: 'add',
                text: '  cloud_quota_cost: "$0.00"',
                note: '零云端额度',
              },
            ]}
          />

          <TerminalTraceCard
            title="zsh — render-host (RTX 3060)"
            command="ssh render-host run_batch"
            commandStartFrame={6}
            width={740}
            height={490}
            statusLeft="CUDA · 6GB VRAM"
            statusRight="$0.00 CLOUD"
            logs={[
              {
                frame: 34,
                text: '[GPU] RTX 3060 6GB woken via Tailscale',
                tone: 'info',
              },
              {
                frame: 62,
                text: '[TTS] CosyVoice3 local voiceover OK',
                tone: 'info',
              },
              {
                frame: 88,
                text: '[TAG] 700/700 items labeled (local)',
                tone: 'warn',
              },
              {
                frame: 120,
                text: '✓ CLOUD QUOTA: $0.00 · 零云端额度',
                tone: 'success',
                lockHighlight: true,
              },
            ]}
          />
        </div>
      </div>
    </OpenCanvasBreath>
  );
};

/** Stage 7A (1206–1320f, PaperRipWipe 10f overlap): OpenDataPanorama — 95% Offloaded vs 5% Flagship */
const Stage7AFlagshipPanorama: React.FC = () => {
  return (
    <PaperRipWipe direction="left-to-right" durationFrames={11} seed={705}>
      <OpenDataPanorama
        surface="paper"
        sourceNote="轨 3 策略：好钢用在最后 5%"
        headlineMetric={{
          value: 5,
          suffix: '%',
          label: '只有最后百分之五的硬骨头，才请旗舰出山',
          sublabel: '95% 高频杂活与离线算力由前两条轨彻底消化',
          countStartFrame: 12,
          countDurationFrames: 24,
        }}
        showRuler
        rulerTicks={10}
        rulerUnit="%"
        sweepStartFrame={18}
        sweepDurationFrames={26}
        segments={[
          {
            id: 'offloaded',
            label: '轨 1 轻量哨兵 + 轨 2 本机 6G 显卡',
            value: 95,
            unit: '%',
            color: ANTIBOX_PALETTE.slateBlue,
            revealFrame: 18,
          },
          {
            id: 'flagship',
            label: '旗舰攻坚',
            value: 5,
            unit: '%',
            color: ANTIBOX_PALETTE.ochre,
            revealFrame: 56,
          },
        ]}
        callouts={[
          {
            text: '旗舰额度寿命拉长 20 倍',
            subtext: '只处理架构与核心排障',
            x: '58%',
            y: '74%',
            align: 'left',
            revealFrame: 62,
            tone: 'accent',
          },
        ]}
      />
    </PaperRipWipe>
  );
};

/** Stage 7B (1320–1431f / 44.00–47.69s): Boxed Shot #2 — Auto-Failover Toggle Click Spotlight */
const Stage7BAutoRelayClick: React.FC = () => {
  const frame = useCurrentFrame();
  const isOn = frame >= 37;
  const knobX = interpolate(frame, [37, 45], [4, 34], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EXPO_OUT,
  });

  return (
    <ScreenSpotlightRig
      title="mambabot-router — 夜间自动接力"
      subtitle="AUTO-FAILOVER"
      sourceLabel="来源：夜间自动接力控制台"
      windowWidth={1420}
      windowHeight={640}
      keyframes={[
        {frame: 0, x: 0.42, y: 0.45, zoom: 1.0},
        {frame: 22, x: 0.88, y: 0.54, zoom: 1.04},
        {frame: 37, x: 0.922, y: 0.56, zoom: 1.08, click: true},
        {frame: 58, x: 0.922, y: 0.56, zoom: 1.13},
        {frame: 111, x: 0.922, y: 0.56, zoom: 1.16},
      ]}
      overlay={
        <HighlightCalloutTag
          text="撞上限流 → 自动切备用号"
          subtext="整晚零中断 · 上下文 12ms 无感续传"
          x={960}
          y={710}
          enterFrame={52}
          accentColor="#264943"
          textColor="#EAE6DD"
        />
      }
    >
      <div
        style={{
          height: '100%',
          backgroundColor: '#11151E',
          padding: '42px 52px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          gap: 26,
          fontFamily: EDITORIAL_FONTS.sans,
          color: ANTIBOX_PALETTE.darkInk,
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <div style={{fontSize: 34, fontWeight: 800}}>
            夜间无人值守 · 限流自动接力
          </div>
          <div
            style={{
              padding: '8px 18px',
              borderRadius: 6,
              backgroundColor: isOn
                ? 'rgba(69, 118, 110, 0.24)'
                : 'rgba(158, 130, 75, 0.2)',
              border: `1.5px solid ${isOn ? ANTIBOX_PALETTE.teal : ANTIBOX_PALETTE.ochre}`,
              color: isOn ? '#8FBDB4' : '#D5BD88',
              fontSize: 20,
              fontWeight: 700,
            }}
          >
            {isOn ? '● 整晚零中断已开启' : '● 等待启用'}
          </div>
        </div>

        <div
          style={{
            padding: '30px 34px',
            borderRadius: 12,
            backgroundColor: isOn ? 'rgba(69, 118, 110, 0.16)' : '#171D29',
            border: isOn
              ? `2px solid ${ANTIBOX_PALETTE.teal}`
              : '1px solid rgba(255,255,255,0.14)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div>
            <div style={{fontSize: 28, fontWeight: 800}}>
              撞上限流自动切换备用账号
            </div>
            <div
              style={{
                fontSize: 20,
                color: ANTIBOX_PALETTE.darkMuted,
                marginTop: 6,
              }}
            >
              检测 HTTP 429 自动接力，无需人工重登
            </div>
          </div>
          <div
            style={{
              width: 72,
              height: 40,
              borderRadius: 999,
              backgroundColor: isOn ? ANTIBOX_PALETTE.teal : '#3A4252',
              position: 'relative',
            }}
          >
            <div
              style={{
                position: 'absolute',
                top: 4,
                left: knobX,
                width: 32,
                height: 32,
                borderRadius: '50%',
                backgroundColor: '#FAF7F0',
              }}
            />
          </div>
        </div>
      </div>
    </ScreenSpotlightRig>
  );
};

/** Stage 8 (1431–1621f / 47.69–54.02s): Anti-Box DepthTypographyHero Closing Compare (Zero Box Shell) */
const Stage8DepthClosing: React.FC = () => {
  const frame = useCurrentFrame();
  const rightP = interpolate(frame, [104, 120], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EXPO_OUT,
  });

  return (
    <DepthTypographyHero
      surface="dark"
      backdropText={['错峰接力']}
      fontSize={295}
      typographyStyle="outline"
      strokeColor="rgba(234, 230, 221, 0.085)"
      kicker="FINAL SUMMARY · 拆开三条轨 · 错峰接力"
      foregroundContent={
        <div
          style={{
            width: 1560,
            display: 'grid',
            gridTemplateColumns: '1fr 90px 1fr',
            alignItems: 'center',
            fontFamily: EDITORIAL_FONTS.sans,
          }}
        >
          {/* Left Open Column — Before */}
          <div
            style={{
              borderTop: `5px solid ${ANTIBOX_PALETTE.crimson}`,
              paddingTop: 34,
              paddingRight: 28,
            }}
          >
            <div
              style={{
                fontSize: 26,
                fontWeight: 700,
                color: '#E09A94',
                marginBottom: 14,
              }}
            >
              改造前 · 单模型硬扛
            </div>
            <div
              style={{
                fontSize: 46,
                fontWeight: 900,
                color: ANTIBOX_PALETTE.darkInk,
                marginBottom: 32,
              }}
            >
              撞上红墙直接熄火
            </div>
            <div style={{display: 'flex', gap: 68}}>
              <div>
                <div style={{fontSize: 22, color: ANTIBOX_PALETTE.darkMuted, marginBottom: 6}}>
                  烧空一半
                </div>
                <div
                  style={{
                    fontSize: 84,
                    fontWeight: 900,
                    color: '#C95B54',
                    fontFamily: EDITORIAL_FONTS.mono,
                    fontVariantNumeric: 'tabular-nums',
                    lineHeight: 1.05,
                  }}
                >
                  5<span style={{fontSize: 30, marginLeft: 6}}>小时</span>
                </div>
              </div>
              <div>
                <div style={{fontSize: 22, color: ANTIBOX_PALETTE.darkMuted, marginBottom: 6}}>
                  夜间停摆
                </div>
                <div
                  style={{
                    fontSize: 84,
                    fontWeight: 900,
                    color: '#C95B54',
                    fontFamily: EDITORIAL_FONTS.mono,
                    fontVariantNumeric: 'tabular-nums',
                    lineHeight: 1.05,
                  }}
                >
                  100<span style={{fontSize: 30, marginLeft: 6}}>%</span>
                </div>
              </div>
            </div>
          </div>

          {/* Center Hairline */}
          <div
            style={{
              display: 'flex',
              justifyContent: 'center',
              alignItems: 'center',
              height: 290,
            }}
          >
            <div
              style={{
                width: 2,
                height: '100%',
                backgroundColor: 'rgba(234, 230, 221, 0.24)',
              }}
            />
          </div>

          {/* Right Open Column — After */}
          <div
            style={{
              opacity: rightP,
              transform: `translateY(${(1 - rightP) * 20}px)`,
              borderTop: `5px solid ${ANTIBOX_PALETTE.teal}`,
              paddingTop: 34,
              paddingLeft: 28,
            }}
          >
            <div
              style={{
                fontSize: 26,
                fontWeight: 700,
                color: '#8FBDB4',
                marginBottom: 14,
              }}
            >
              改造后 · 三轨错峰接力
            </div>
            <div
              style={{
                fontSize: 46,
                fontWeight: 900,
                color: ANTIBOX_PALETTE.darkInk,
                marginBottom: 32,
              }}
            >
              不断电自动化工作台
            </div>
            <div style={{display: 'flex', gap: 68}}>
              <div>
                <div style={{fontSize: 22, color: ANTIBOX_PALETTE.darkMuted, marginBottom: 6}}>
                  夜间中断
                </div>
                <div
                  style={{
                    fontSize: 84,
                    fontWeight: 900,
                    color: '#6BA399',
                    fontFamily: EDITORIAL_FONTS.mono,
                    fontVariantNumeric: 'tabular-nums',
                    lineHeight: 1.05,
                  }}
                >
                  0<span style={{fontSize: 30, marginLeft: 6}}>次</span>
                </div>
              </div>
              <div>
                <div style={{fontSize: 22, color: ANTIBOX_PALETTE.darkMuted, marginBottom: 6}}>
                  省下旗舰额度
                </div>
                <div
                  style={{
                    fontSize: 84,
                    fontWeight: 900,
                    color: '#6BA399',
                    fontFamily: EDITORIAL_FONTS.mono,
                    fontVariantNumeric: 'tabular-nums',
                    lineHeight: 1.05,
                  }}
                >
                  95<span style={{fontSize: 30, marginLeft: 6}}>%</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      }
    />
  );
};

export const VoxCxy017V46: React.FC = () => {
  const frame = useCurrentFrame();
  const isPaperSurface =
    (frame >= 193 && frame < 341) ||
    (frame >= 524 && frame < 786) ||
    (frame >= 1206 && frame < 1320);

  return (
    <AbsoluteFill style={{backgroundColor: ANTIBOX_PALETTE.darkCanvas}}>
      <Audio src={staticFile('mix_017_vox_v45.wav')} />

      {/* 8 cohesive stages with 10f PaperRipWipe overlaps on Dark -> Paper transitions */}
      <Sequence from={0} durationInFrames={204}>
        <Stage1DepthHook />
      </Sequence>
      <Sequence from={193} durationInFrames={149}>
        <Stage2PinboardMails />
      </Sequence>
      <Sequence from={341} durationInFrames={194}>
        <Stage3OpenOverload />
      </Sequence>
      <Sequence from={524} durationInFrames={263}>
        <Stage4DataPanorama />
      </Sequence>
      <Sequence from={786} durationInFrames={272}>
        <Stage5ThreeTracks />
      </Sequence>
      <Sequence from={1058} durationInFrames={159}>
        <Stage6LocalGpuTrace />
      </Sequence>
      <Sequence from={1206} durationInFrames={115}>
        <Stage7AFlagshipPanorama />
      </Sequence>
      <Sequence from={1320} durationInFrames={111}>
        <Stage7BAutoRelayClick />
      </Sequence>
      <Sequence from={1431} durationInFrames={190}>
        <Stage8DepthClosing />
      </Sequence>

      {/* V4.3/V4.6 Frameless High-Contrast Subtitle (softScrim on light paper for high contrast) */}
      <FramelessCinemaSubtitle
        cues={timeline.subtitles}
        fontSize={44}
        bottomSafePx={64}
        softScrim={isPaperSurface}
      />
    </AbsoluteFill>
  );
};
