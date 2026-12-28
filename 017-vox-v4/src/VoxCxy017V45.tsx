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
  CodeDiffStage,
  DarkGridStage,
  DashedFormulaCard,
  EDITORIAL_FONTS,
  EditorialPaperStage,
  EditorialSplitCompare,
  EvidencePaperCard,
  HandCurvedArrow,
  HighlightCalloutTag,
  KineticSubtitleV45,
  OrganicHighlighter,
  ProgressiveChecklistStage,
  ScreenSpotlightRig,
  TerminalTraceCard,
  ThreeTrackFlowBoard,
} from '../../_lib/src';
import timeline from './timeline.json';

/**
 * VoxCxy017V45 — Feature-Engineered V4.5 Upgrade Built Directly on 017 V4.2 Spawnpoint
 *
 * Targets the 4 empirical feature gaps identified from 225 B站 real videos:
 * 1. Golden 3s visual ignition (first visual event at 0.35s, 100% red wall slam at 2.50s)
 * 2. Fewer hard cuts (8 cohesive stages -> cuts_per_min ~8.8 inside [3, 10])
 *    + high in-shot progressive reveal density (macro_stage_shift_per_min boosted 2x+)
 * 3. Beat-locked transitions & physical micro-foley (mix_017_vox_v45.wav, -14.0 LUFS)
 * 4. High-credibility editorial aesthetic (Screen Studio × Fireship × Vox × 3B1B), zero 3D sci-fi
 */

const EXPO_OUT = Easing.bezier(0.16, 1, 0.3, 1);

/** Stage 1 (0–203f / 0.00–6.76s): Golden 3s Ignition — macOS Quota Alert Console */
const Stage1QuotaAlert: React.FC = () => {
  const frame = useCurrentFrame();
  // Fast surge 28% -> 86% by 1.45s (44f) -> slam 100% at 2.50s (75f)
  const pct =
    frame < 44
      ? interpolate(frame, [6, 44], [28, 86], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
          easing: EXPO_OUT,
        })
      : interpolate(frame, [44, 75], [86, 100], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
          easing: EXPO_OUT,
        });
  const isWarn = frame >= 36;
  const isRedWall = frame >= 75;
  const barColor = isRedWall ? '#EF4444' : isWarn ? '#F59E0B' : '#10B981';

  const alertDrop = interpolate(frame, [75, 85], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EXPO_OUT,
  });

  return (
    <ScreenSpotlightRig
      title="build-host — 主力模型额度监控"
      subtitle="LIVE QUOTA"
      sourceLabel="来源：云机实测监控面板 · 16:00"
      windowWidth={1420}
      windowHeight={720}
      keyframes={[
        {frame: 0, x: 0.30, y: 0.34, zoom: 1.0},
        {frame: 44, x: 0.82, y: 0.18, zoom: 1.04},
        {frame: 75, x: 0.875, y: 0.135, zoom: 1.08, click: true},
        {frame: 96, x: 0.875, y: 0.135, zoom: 1.13},
        {frame: 203, x: 0.875, y: 0.135, zoom: 1.15},
      ]}
      overlay={
        <HighlightCalloutTag
          text="16:00 实测撞墙 · 主力额度 100%"
          subtext="HTTP 429 · 任务链随时可能中断"
          x={140}
          y={760}
          enterFrame={148}
          accentColor="#991B1B"
          textColor="#FEF2F2"
        />
      }
    >
      <div
        style={{
          height: '100%',
          backgroundColor: '#0F141E',
          padding: '38px 50px',
          display: 'flex',
          flexDirection: 'column',
          gap: 28,
          fontFamily: EDITORIAL_FONTS.sans,
          color: '#E2E8F0',
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <div>
            <div style={{fontSize: 34, fontWeight: 800, color: '#F8FAFC'}}>
              主力账号 · 实时调用额度
            </div>
            <div style={{fontSize: 20, color: '#94A3B8', marginTop: 4}}>
              任务进度：批量岗位筛查 + 文档整理（进行中）
            </div>
          </div>
          <div
            style={{
              padding: '10px 22px',
              borderRadius: 10,
              backgroundColor: isRedWall
                ? 'rgba(239, 68, 68, 0.2)'
                : isWarn
                  ? 'rgba(245, 158, 11, 0.18)'
                  : 'rgba(16, 185, 129, 0.16)',
              border: `1.5px solid ${barColor}`,
              color: barColor,
              fontSize: 22,
              fontWeight: 800,
              fontFamily: EDITORIAL_FONTS.mono,
            }}
          >
            {isRedWall ? '● 429 QUOTA FULL' : isWarn ? '● HIGH LOAD' : '● RUNNING'}
          </div>
        </div>

        {/* Giant high-readability progress gauge */}
        <div
          style={{
            padding: '34px 36px',
            borderRadius: 16,
            backgroundColor: isRedWall ? 'rgba(127, 29, 29, 0.22)' : '#151B28',
            border: isRedWall
              ? '2px solid rgba(239, 68, 68, 0.75)'
              : '1px solid rgba(255,255,255,0.1)',
          }}
        >
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'baseline',
              marginBottom: 18,
            }}
          >
            <span style={{fontSize: 24, fontWeight: 700, color: '#CBD5E1'}}>
              5 小时滚动窗口消耗
            </span>
            <span
              style={{
                fontSize: 78,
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
          <div
            style={{
              height: 26,
              borderRadius: 999,
              backgroundColor: 'rgba(255,255,255,0.08)',
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                width: `${pct}%`,
                height: '100%',
                backgroundColor: barColor,
                borderRadius: 999,
              }}
            />
          </div>
        </div>

        {/* 429 Slam Alert Banner */}
        {alertDrop > 0.01 ? (
          <div
            style={{
              opacity: alertDrop,
              transform: `translateY(${(1 - alertDrop) * 20}px)`,
              padding: '22px 30px',
              borderRadius: 12,
              backgroundColor: '#7F1D1D',
              border: '2px solid #F87171',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              color: '#FEF2F2',
            }}
          >
            <div style={{fontSize: 28, fontWeight: 800}}>
              ▲ 触发 HTTP 429：主力额度已耗尽，请求被强制拦截
            </div>
            <div
              style={{
                fontSize: 20,
                fontFamily: EDITORIAL_FONTS.mono,
                color: '#FECACA',
              }}
            >
              16:00:12 UTC+8
            </div>
          </div>
        ) : null}
      </div>
    </ScreenSpotlightRig>
  );
};

/** Stage 2 (203–341f / 6.76–11.37s): Warm Paper Proof — 3 Emails Still Dispatched */
const Stage2BackupDispatch: React.FC = () => {
  const frame = useCurrentFrame();
  const mails = [
    {to: 'AI 应用运营 · 临港研发中心', time: '16:02', f: 31},
    {to: '自动化工作流工程师 · 浦东软件园', time: '16:05', f: 44},
    {to: 'AIGC 内容自动化 · 滴水湖基地', time: '16:08', f: 57},
  ];

  return (
    <EditorialPaperStage
      sourceLabel="来源：云机实测发信台账 · ledger.jsonl"
      totalFrames={138}
    >
      <div
        style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          paddingBottom: 95,
        }}
      >
        <div style={{position: 'relative'}}>
          <EvidencePaperCard
            publication="任务续跑实证 · BACKUP LINE"
            docDate="16:00 — 16:10"
            headline="主力撞墙没停手，另一条线无缝接班"
            footerSource="实测记录：3 封目标岗位邮件零延迟全部发出"
            width={1360}
            tiltDeg={-0.8}
            enterFrame={0}
            accentRuleColor="#047857"
          >
            <p style={{margin: '0 0 22px 0'}}>
              主力额度归零后，系统立即切至备用通道，{' '}
              <OrganicHighlighter
                startFrame={32}
                durationFrames={12}
                color="#FFE055"
                filterId="v45-s2-hl"
              >
                三封岗位邮件照常发出
              </OrganicHighlighter>
              ，全程未丢一封。
            </p>

            {/* 3 progressive mail dispatch rows */}
            <div style={{display: 'flex', flexDirection: 'column', gap: 12}}>
              {mails.map((m, i) => {
                const p = interpolate(frame, [m.f, m.f + 9], [0, 1], {
                  extrapolateLeft: 'clamp',
                  extrapolateRight: 'clamp',
                  easing: EXPO_OUT,
                });
                return (
                  <div
                    key={i}
                    style={{
                      opacity: p,
                      transform: `translateX(${(1 - p) * -20}px)`,
                      padding: '12px 20px',
                      borderRadius: 8,
                      backgroundColor: '#F0ECE2',
                      border: '1px solid rgba(26,29,36,0.12)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      fontSize: 24,
                    }}
                  >
                    <span style={{fontWeight: 700, color: '#1F2937'}}>
                      #{i + 1} · {m.to}
                    </span>
                    <span
                      style={{
                        fontFamily: EDITORIAL_FONTS.mono,
                        fontSize: 20,
                        fontWeight: 800,
                        color: '#047857',
                      }}
                    >
                      ✓ SENT · {m.time}
                    </span>
                  </div>
                );
              })}
            </div>
          </EvidencePaperCard>

          <HandCurvedArrow
            x={835}
            y={-52}
            width={230}
            height={275}
            startFrame={88}
            durationFrames={14}
            color="#047857"
            variant="curve-down-left"
            label="备用线自动接班"
          />
        </div>
      </div>
    </EditorialPaperStage>
  );
};

/** Stage 3 (341–534f / 11.37–17.81s): Single-Window Progressive Overload */
const Stage3SingleWindowOverload: React.FC = () => {
  return (
    <DarkGridStage sourceLabel="痛点拆解：单窗口满载推理误区">
      <div
        style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          paddingBottom: 95,
        }}
      >
        <ProgressiveChecklistStage
          title="flagship-chat — 单一旗舰窗口"
          subtitle="ALL-IN-ONE"
          headerBadgeText="REASONING: MAX 满载"
          headerBadgeActiveFrame={47}
          overloadFrame={148}
          overloadBannerText="全部塞进一个窗口 · 额度瞬间拉爆"
          overloadSubtext="TOKEN BURN 4.8x"
          width={1360}
          height={640}
          items={[
            {
              label: '扫网页 · 抓公开信息',
              detail: '高频低价值抓取却占用旗舰推理额度',
              tag: '扫网页',
              enterFrame: 75,
            },
            {
              label: '改错字 · 润色标点格式',
              detail: '轻量文本清洗同样消耗高价上下文',
              tag: '改错字',
              enterFrame: 105,
            },
            {
              label: '审架构 · 核心代码重构',
              detail: '真正需要深度思考的重活被迫排队',
              tag: '审架构',
              enterFrame: 130,
              tone: 'error',
            },
          ]}
        />
      </div>
    </DarkGridStage>
  );
};

/** Stage 4 (534–786f / 17.81–26.19s): Community Proof + Architect Formula + Audio Drop */
const Stage4CommunityProof: React.FC = () => {
  const frame = useCurrentFrame();
  // Subtle calm dimming during the 0.6s pre-pivot Audio Drop (238..252f)
  const breathDim = interpolate(frame, [238, 252], [1, 0.86], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <EditorialPaperStage
      sourceLabel="来源：开发者社区实测统计"
      totalFrames={252}
    >
      <div
        style={{
          position: 'absolute',
          inset: 0,
          padding: '84px 90px 130px',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 32,
          opacity: breathDim,
        }}
      >
        <EvidencePaperCard
          publication="社区消耗实测 · QUOTA AUDIT"
          docDate="HIGH-EFFORT MODE"
          headline="高阶推理全开，半天烧空一半预算"
          footerSource="数据来源：开发者社区实测反馈 · 高推理档位连续运行记录"
          width={1360}
          tiltDeg={-0.7}
          enterFrame={0}
        >
          <p style={{margin: 0}}>
            把杂活全塞旗舰模型，社区实测{' '}
            <OrganicHighlighter
              startFrame={32}
              durationFrames={12}
              color="#FFE055"
              filterId="v45-s4-hl1"
            >
              才跑 5 小时
            </OrganicHighlighter>
            就{' '}
            <OrganicHighlighter
              startFrame={69}
              durationFrames={12}
              color="#FCA5A5"
              filterId="v45-s4-hl2"
            >
              烧空一半额度
            </OrganicHighlighter>
            ，好比让总设计师天天去抄电表。
          </p>
        </EvidencePaperCard>

        <DashedFormulaCard
          startFrame={110}
          staggerFrames={14}
          dark={false}
          accentColor="#DC2626"
          terms={[
            {label: '总设计师', sublabel: '顶级旗舰模型', operatorAfter: '+'},
            {label: '天天去抄表', sublabel: '扫网页 / 改错字', operatorAfter: '='},
            {label: '半天见底', sublabel: '预算严重错配', highlight: true},
          ]}
        />
      </div>
    </EditorialPaperStage>
  );
};

/** Stage 5 (786–1058f / 26.19–35.27s): 1 -> 3 Track Split + Lane 1 Spotlight */
const Stage5ThreeTracks: React.FC = () => {
  const frame = useCurrentFrame();
  const focusLane1 = frame >= 170;

  return (
    <DarkGridStage sourceLabel="核心架构：三轨分流 · 不断电工作台">
      <div
        style={{
          position: 'absolute',
          inset: 0,
          padding: '86px 90px 128px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          alignItems: 'center',
          gap: 28,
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
          <div style={{fontSize: 44, fontWeight: 800, color: '#F8FAFC'}}>
            {frame < 120 ? (
              <>
                不断电工作台，不靠押注{' '}
                <span style={{color: '#F87171'}}>一个神仙模型</span>
              </>
            ) : (
              <>
                把任务按成本拆成 <span style={{color: '#10B981'}}>三条轨</span>
              </>
            )}
          </div>
          <div
            style={{
              fontSize: 20,
              color: '#94A3B8',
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
              color: '#10B981',
            },
            {
              id: 'lane2',
              badge: '轨 2 · 本机 6G 显卡',
              title: '本地配音 · 700 条批量打标',
              desc: '唤醒家里 RTX 3060 离线跑完重算力',
              metric: '0 云端额度',
              color: '#64748B',
            },
            {
              id: 'lane3',
              badge: '轨 3 · 旗舰攻坚',
              title: '最后 5% 硬骨头才请出山',
              desc: '架构决策与关键排障，好钢用在刀刃上',
              metric: '仅占 5%',
              color: '#F59E0B',
            },
          ]}
        />
      </div>
    </DarkGridStage>
  );
};

/** Stage 6 (1058–1216f / 35.27–40.53s): Local 6G GPU Config + Live Terminal Lock */
const Stage6LocalGpuTrace: React.FC = () => {
  return (
    <DarkGridStage sourceLabel="轨 2 实景：本机 RTX 3060 6GB 离线算力">
      <div
        style={{
          position: 'absolute',
          inset: 0,
          padding: '92px 64px 132px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          gap: 30,
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'baseline',
          }}
        >
          <div style={{fontSize: 44, fontWeight: 800, color: '#F8FAFC'}}>
            配音与 700 条打标交给{' '}
            <span style={{color: '#10B981'}}>家里 6G 显卡</span>
          </div>
          <div
            style={{
              fontSize: 20,
              color: '#94A3B8',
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
            height={500}
            fontSize={28}
            diffStartFrame={18}
            focusLineIds={['add1', 'add2']}
            focusStartFrame={64}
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
            height={500}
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
    </DarkGridStage>
  );
};

/** Stage 7A (1216–1320f / 40.53–44.00s): 5% Flagship Editorial Bar on Warm Paper */
const Stage7AFlagship5Pct: React.FC = () => {
  const frame = useCurrentFrame();
  const pop = interpolate(frame, [56, 68], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EXPO_OUT,
  });

  return (
    <EditorialPaperStage
      sourceLabel="轨 3 策略：好钢用在最后 5%"
      totalFrames={104}
    >
      <div
        style={{
          position: 'absolute',
          inset: 0,
          padding: '90px 140px 140px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          gap: 36,
        }}
      >
        <div
          style={{
            fontSize: 48,
            fontWeight: 900,
            color: '#111827',
            fontFamily: EDITORIAL_FONTS.serif,
          }}
        >
          95% 杂活分流消化，只有最后{' '}
          <span style={{color: '#D97706'}}>5% 硬骨头</span> 才请旗舰出山
        </div>

        {/* Clean 95% vs 5% proportional bar */}
        <div
          style={{
            display: 'flex',
            height: 128,
            borderRadius: 16,
            overflow: 'hidden',
            border: '4px solid #FFFFFF',
            boxShadow: '0 20px 50px rgba(30,24,16,0.14)',
          }}
        >
          <div
            style={{
              width: '86%',
              backgroundColor: '#1E293B',
              color: '#E2E8F0',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '0 40px',
            }}
          >
            <span style={{fontSize: 28, fontWeight: 700}}>
              轨 1 轻量哨兵 + 轨 2 本机 6G 显卡
            </span>
            <span
              style={{
                fontSize: 44,
                fontWeight: 900,
                fontFamily: EDITORIAL_FONTS.mono,
                color: '#34D399',
              }}
            >
              95%
            </span>
          </div>
          <div
            style={{
              flex: 1,
              backgroundColor: '#D97706',
              color: '#FFFFFF',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              transform: `scale(${1 + 0.04 * pop})`,
            }}
          >
            <span
              style={{
                fontSize: 44,
                fontWeight: 900,
                fontFamily: EDITORIAL_FONTS.mono,
                lineHeight: 1,
              }}
            >
              5%
            </span>
            <span style={{fontSize: 18, fontWeight: 700, marginTop: 4}}>
              旗舰攻坚
            </span>
          </div>
        </div>

        {/* Crisp callout row */}
        <div
          style={{
            opacity: pop,
            transform: `translateY(${(1 - pop) * 14}px)`,
            display: 'flex',
            justifyContent: 'flex-end',
          }}
        >
          <div
            style={{
              padding: '14px 28px',
              borderRadius: 10,
              backgroundColor: '#FEF3C7',
              border: '2px solid #D97706',
              color: '#92400E',
              fontSize: 26,
              fontWeight: 800,
            }}
          >
            ▲ 旗舰额度寿命直接拉长 20 倍
          </div>
        </div>
      </div>
    </EditorialPaperStage>
  );
};

/** Stage 7B (1320–1431f / 44.00–47.69s): Auto-Failover Toggle Click Spotlight */
const Stage7BAutoRelayClick: React.FC = () => {
  const frame = useCurrentFrame();
  // Click happens right at 45.23s -> local frame 37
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
      windowHeight={680}
      keyframes={[
        {frame: 0, x: 0.42, y: 0.45, zoom: 1.0},
        {frame: 22, x: 0.88, y: 0.54, zoom: 1.03},
        {frame: 37, x: 0.922, y: 0.56, zoom: 1.07, click: true},
        {frame: 58, x: 0.922, y: 0.56, zoom: 1.13},
        {frame: 111, x: 0.922, y: 0.56, zoom: 1.15},
      ]}
      overlay={
        <HighlightCalloutTag
          text="撞上限流 → 自动切备用号"
          subtext="整晚零中断 · 上下文 12ms 无感续传"
          x={960}
          y={730}
          enterFrame={52}
          accentColor="#065F46"
          textColor="#ECFDF5"
        />
      }
    >
      <div
        style={{
          height: '100%',
          backgroundColor: '#0F141E',
          padding: '44px 52px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          gap: 26,
          fontFamily: EDITORIAL_FONTS.sans,
          color: '#E2E8F0',
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <div style={{fontSize: 34, fontWeight: 800, color: '#F8FAFC'}}>
            夜间无人值守 · 限流自动接力
          </div>
          <div
            style={{
              padding: '8px 18px',
              borderRadius: 999,
              backgroundColor: isOn
                ? 'rgba(16, 185, 129, 0.18)'
                : 'rgba(245, 158, 11, 0.16)',
              border: isOn
                ? '1.5px solid #10B981'
                : '1.5px solid #F59E0B',
              color: isOn ? '#34D399' : '#FBBF24',
              fontSize: 20,
              fontWeight: 700,
            }}
          >
            {isOn ? '● 整晚零中断已开启' : '● 等待启用'}
          </div>
        </div>

        {/* Main toggle card (switch center ~x:0.922, y:0.56) */}
        <div
          style={{
            padding: '32px 34px',
            borderRadius: 16,
            backgroundColor: isOn ? 'rgba(16, 185, 129, 0.12)' : '#171E2E',
            border: isOn
              ? '2px solid rgba(16, 185, 129, 0.7)'
              : '1px solid rgba(255,255,255,0.14)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div>
            <div style={{fontSize: 28, fontWeight: 800, color: '#F8FAFC'}}>
              撞上限流自动切换备用账号
            </div>
            <div style={{fontSize: 20, color: '#94A3B8', marginTop: 6}}>
              检测 HTTP 429 自动接力，无需人工重登
            </div>
          </div>
          <div
            style={{
              width: 72,
              height: 40,
              borderRadius: 999,
              backgroundColor: isOn ? '#10B981' : '#334155',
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
                backgroundColor: '#FFFFFF',
              }}
            />
          </div>
        </div>
      </div>
    </ScreenSpotlightRig>
  );
};

/** Stage 8 (1431–1621f / 47.69–54.02s): High-Contrast Split Compare + 1.5s Breath Lock */
const Stage8ClosingCompare: React.FC = () => {
  return (
    <DarkGridStage sourceLabel="收束对照：拆开三条轨 · 错峰接力">
      <div
        style={{
          position: 'absolute',
          inset: 0,
          padding: '88px 86px 144px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          gap: 30,
        }}
      >
        <DashedFormulaCard
          startFrame={0}
          staggerFrames={10}
          terms={[
            {label: '轻量哨兵', sublabel: '高频巡检', operatorAfter: '+'},
            {label: '本机 6G 显卡', sublabel: '离线算力', operatorAfter: '+'},
            {label: '5% 旗舰错峰', sublabel: '自动接力', highlight: true},
          ]}
        />

        <EditorialSplitCompare
          revealStartFrame={106}
          left={{
            badge: '单模型硬扛',
            title: '撞上红墙直接熄火',
            metrics: [
              {label: '烧空一半', from: 0, to: 5, unit: '小时'},
              {label: '任务中断', from: 0, to: 100, unit: '%'},
            ],
            bullets: ['扫网页改错字全占旗舰额度', '半夜限流直接停摆'],
          }}
          right={{
            badge: '三轨错峰接力',
            title: '不断电自动化工作台',
            metrics: [
              {label: '夜间中断', from: 4, to: 0, unit: '次'},
              {label: '省下旗舰额', from: 0, to: 95, unit: '%'},
            ],
            bullets: ['本机 6G 显卡零云端消耗', '撞限流 12ms 自动切备号'],
          }}
        />
      </div>
    </DarkGridStage>
  );
};

export const VoxCxy017V45: React.FC = () => {
  const frame = useCurrentFrame();
  const tSec = frame / timeline.fps;

  const activeSub = timeline.subtitles.find(
    (s) => tSec >= s.t0 && tSec <= s.t1,
  );
  const isPaperSurface =
    (frame >= 203 && frame < 341) ||
    (frame >= 534 && frame < 786) ||
    (frame >= 1216 && frame < 1320);

  return (
    <AbsoluteFill style={{backgroundColor: '#0D1017'}}>
      <Audio src={staticFile('mix_017_vox_v45.wav')} />

      {/* 8 cohesive progressive-reveal stages (7 cuts -> ~7.8 cuts/min inside [3,10]) */}
      <Sequence from={0} durationInFrames={203}>
        <Stage1QuotaAlert />
      </Sequence>
      <Sequence from={203} durationInFrames={138}>
        <Stage2BackupDispatch />
      </Sequence>
      <Sequence from={341} durationInFrames={193}>
        <Stage3SingleWindowOverload />
      </Sequence>
      <Sequence from={534} durationInFrames={252}>
        <Stage4CommunityProof />
      </Sequence>
      <Sequence from={786} durationInFrames={272}>
        <Stage5ThreeTracks />
      </Sequence>
      <Sequence from={1058} durationInFrames={158}>
        <Stage6LocalGpuTrace />
      </Sequence>
      <Sequence from={1216} durationInFrames={104}>
        <Stage7AFlagship5Pct />
      </Sequence>
      <Sequence from={1320} durationInFrames={111}>
        <Stage7BAutoRelayClick />
      </Sequence>
      <Sequence from={1431} durationInFrames={190}>
        <Stage8ClosingCompare />
      </Sequence>

      <KineticSubtitleV45
        text={activeSub?.text ?? ''}
        darkSurface={!isPaperSurface}
      />
    </AbsoluteFill>
  );
};
