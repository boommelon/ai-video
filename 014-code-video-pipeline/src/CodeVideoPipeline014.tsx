import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {StageTimeline, resolveStageFrame} from '../../_lib/src/DirectorDsl';
import rawTimeline from './timeline.json';

const timeline = rawTimeline as unknown as StageTimeline;

const FONT_SANS = '"Noto Sans CJK SC", "Noto Sans SC", "PingFang SC", sans-serif';
const FONT_MONO = '"JetBrains Mono", "DejaVu Sans Mono", monospace';

const P = {
  paper: '#F6F2E9',
  paperDark: '#ECE6D8',
  ink: '#121212',
  inkSub: '#4B4842',
  lime: '#B9F94E',
  orange: '#FF5C35',
  yellow: '#FFE14D',
  cobalt: '#2B59FF',
  white: '#FFFFFF',
  border: '3px solid #121212',
  shadow: '8px 8px 0px #121212',
  shadowSm: '5px 5px 0px #121212',
};

const PaperBackdrop: React.FC<{t: number; segIndex: number}> = ({t, segIndex}) => {
  const drift = Math.sin(t * 0.4) * 14;
  return (
    <AbsoluteFill
      style={{
        backgroundColor: P.paper,
        backgroundImage:
          'radial-gradient(rgba(18,18,18,0.11) 1.4px, transparent 1.4px)',
        backgroundSize: '30px 30px',
        overflow: 'hidden',
      }}
    >
      {/* 杂志角落印刷大色块装饰（随镜头轻切位置） */}
      <div
        style={{
          position: 'absolute',
          right: segIndex % 2 === 0 ? -120 : 'auto',
          left: segIndex % 2 === 1 ? -120 : 'auto',
          top: -120 + drift,
          width: 440,
          height: 440,
          borderRadius: '50%',
          backgroundColor: segIndex % 2 === 0 ? 'rgba(185, 249, 78, 0.36)' : 'rgba(255, 92, 53, 0.22)',
          pointerEvents: 'none',
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: 44,
          right: 44,
          top: 26,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          fontFamily: FONT_MONO,
          fontSize: 15,
          fontWeight: 800,
          color: P.ink,
          borderBottom: '2px solid #121212',
          paddingBottom: 10,
          zIndex: 20,
        }}
      >
        <div style={{display: 'flex', alignItems: 'center', gap: 14}}>
          <span
            style={{
              backgroundColor: P.ink,
              color: P.lime,
              padding: '3px 10px',
              letterSpacing: 1,
            }}
          >
            ISSUE NO.014
          </span>
          <span>CODE VIDEO JOURNAL // 防翻车实录</span>
        </div>
        <div style={{display: 'flex', alignItems: 'center', gap: 8}}>
          {Array.from({length: 6}).map((_, i) => (
            <div
              key={i}
              style={{
                width: i === segIndex ? 34 : 12,
                height: 12,
                backgroundColor: i === segIndex ? P.orange : i < segIndex ? P.ink : 'transparent',
                border: '2px solid #121212',
              }}
            />
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};

const renderKeywords = (text: string, keywords: string[] = []) => {
  if (!keywords.length) return text;
  const escaped = keywords.filter(Boolean).map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  if (!escaped.length) return text;
  const regex = new RegExp(`(${escaped.join('|')})`, 'g');
  return text.split(regex).map((part, i) =>
    keywords.includes(part) ? (
      <span
        key={i}
        style={{
          backgroundColor: P.lime,
          color: P.ink,
          padding: '0 6px',
          margin: '0 2px',
          borderBottom: '3px solid #121212',
        }}
      >
        {part}
      </span>
    ) : (
      <React.Fragment key={i}>{part}</React.Fragment>
    ),
  );
};

/* 轻盈新波普纸条字幕（贴纸硬阴影，绝非圆角黑胶囊） */
const StickerSubtitle: React.FC<{text?: string; keywords?: string[]}> = ({text, keywords}) => {
  if (!text) return null;
  return (
    <div
      style={{
        position: 'absolute',
        left: 72,
        right: 72,
        bottom: 30,
        display: 'flex',
        justifyContent: 'center',
        zIndex: 40,
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          backgroundColor: P.white,
          border: P.border,
          boxShadow: P.shadowSm,
          padding: '13px 28px',
          fontFamily: FONT_SANS,
          fontSize: 33,
          fontWeight: 900,
          color: P.ink,
          lineHeight: 1.35,
          textAlign: 'center',
        }}
      >
        {renderKeywords(text, keywords)}
      </div>
    </div>
  );
};

/* ============================================================================
 * SHOT 1: 真实翻车现场（左巨幅杂志标题 + 右被裁坏的拍立得封面与红笔批注）
 * ========================================================================== */
const Shot1RealCrash: React.FC<{localT: number}> = ({localT}) => {
  const wobble = Math.sin(localT * 4) * 1.2;
  return (
    <div
      style={{
        position: 'absolute',
        inset: '92px 60px 134px 60px',
        display: 'grid',
        gridTemplateColumns: '1.05fr 0.95fr',
        gap: 44,
        alignItems: 'center',
        fontFamily: FONT_SANS,
      }}
    >
      {/* 左：杂志封面级冲击大字排版 */}
      <div style={{display: 'flex', flexDirection: 'column', gap: 22}}>
        <div
          style={{
            alignSelf: 'flex-start',
            backgroundColor: P.orange,
            color: P.white,
            border: P.border,
            boxShadow: P.shadowSm,
            padding: '8px 18px',
            fontFamily: FONT_MONO,
            fontSize: 20,
            fontWeight: 900,
            transform: 'rotate(-2deg)',
          }}
        >
          真实事故 · YESTERDAY 23:40
        </div>

        <div style={{fontSize: 92, fontWeight: 900, color: P.ink, lineHeight: 1.06, letterSpacing: -2}}>
          昨天刚发视频，
          <br />
          <span
            style={{
              backgroundColor: P.yellow,
              padding: '0 14px',
              borderBottom: '6px solid #121212',
            }}
          >
            封面直接翻车
          </span>
        </div>

        <div style={{fontSize: 28, fontWeight: 700, color: P.inkSub, lineHeight: 1.5, maxWidth: 720}}>
          3:4 封面传上去被横裁掉一半标题，第 0 帧还一片惨白——折腾三小时返工，最后还是漏了。
        </div>

        <div style={{display: 'flex', gap: 16, marginTop: 6}}>
          <div
            style={{
              backgroundColor: P.white,
              border: P.border,
              boxShadow: P.shadowSm,
              padding: '12px 20px',
              fontFamily: FONT_MONO,
              fontSize: 22,
              fontWeight: 900,
              color: P.orange,
            }}
          >
            ✕ 封面被横裁
          </div>
          <div
            style={{
              backgroundColor: P.white,
              border: P.border,
              boxShadow: P.shadowSm,
              padding: '12px 20px',
              fontFamily: FONT_MONO,
              fontSize: 22,
              fontWeight: 900,
              color: P.ink,
            }}
          >
            ✕ 首帧发白
          </div>
        </div>
      </div>

      {/* 右：被红虚线拦腰裁坏的拍立得事故现场 */}
      <div style={{position: 'relative', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
        {/* 底层拍立得：惨白第 0 帧 */}
        <div
          style={{
            position: 'absolute',
            left: 16,
            top: 26,
            width: 390,
            height: 290,
            backgroundColor: P.white,
            border: P.border,
            boxShadow: P.shadow,
            padding: '14px 14px 44px 14px',
            transform: 'rotate(-6deg)',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
          }}
        >
          <div
            style={{
              flex: 1,
              backgroundColor: '#F8FAFC',
              border: '2px dashed #CBD5E1',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontFamily: FONT_MONO,
              fontSize: 22,
              fontWeight: 800,
              color: '#94A3B8',
            }}
          >
            FRAME #0 · BLANK WHITE
          </div>
          <div style={{fontFamily: FONT_MONO, fontSize: 16, fontWeight: 800, color: P.ink, marginTop: 10}}>
            FIG.01 — 默认首帧发白事故
          </div>
        </div>

        {/* 上层拍立得：被红剪刀裁坏的封面 */}
        <div
          style={{
            position: 'relative',
            marginLeft: 130,
            marginTop: 130,
            width: 560,
            backgroundColor: P.white,
            border: P.border,
            boxShadow: '12px 12px 0px #121212',
            padding: '16px 16px 46px 16px',
            transform: `rotate(${3 + wobble * 0.4}deg)`,
          }}
        >
          <div style={{position: 'relative', height: 310, overflow: 'hidden', border: '2px solid #121212'}}>
            <Img
              src={staticFile('assets/proof_auto_cover.jpg')}
              style={{width: '100%', height: '100%', objectFit: 'cover', filter: 'grayscale(35%)'}}
            />
            {/* 红色横裁警戒遮罩 */}
            <div
              style={{
                position: 'absolute',
                left: 0,
                right: 0,
                top: 0,
                height: 92,
                backgroundColor: 'rgba(255, 92, 53, 0.72)',
                borderBottom: '4px dashed #121212',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: P.white,
                fontFamily: FONT_MONO,
                fontSize: 24,
                fontWeight: 900,
              }}
            >
              ✂ CLIPPED BY PLATFORM (标题被裁!)
            </div>
          </div>
          <div style={{fontFamily: FONT_MONO, fontSize: 17, fontWeight: 900, color: P.ink, marginTop: 12}}>
            FIG.02 — 小红书 3:4 封面居中横裁现场
          </div>
        </div>

        {/* 亮橙色旋转警告贴纸 */}
        <div
          style={{
            position: 'absolute',
            right: 8,
            top: 44,
            backgroundColor: P.lime,
            color: P.ink,
            border: P.border,
            boxShadow: P.shadowSm,
            padding: '12px 22px',
            fontFamily: FONT_MONO,
            fontSize: 24,
            fontWeight: 900,
            transform: 'rotate(8deg)',
          }}
        >
          3 HOURS WASTED!
        </div>
      </div>
    </div>
  );
};

/* ============================================================================
 * SHOT 2: 返工死循环（对角线手绘折线串起 5 张散落便签 + 鲜红大印章）
 * ========================================================================== */
const Shot2ReworkHell: React.FC<{localT: number}> = ({localT}) => {
  const notes = [
    {n: '01', text: '重录整段配音', bg: P.white, rot: -4, x: 40, y: 260},
    {n: '02', text: '逐句重对字幕', bg: P.yellow, rot: 3, x: 380, y: 150},
    {n: '03', text: '重拉 6 条切点', bg: P.white, rot: -3, x: 740, y: 270},
    {n: '04', text: '重新渲染导出', bg: P.paperDark, rot: 4, x: 1100, y: 140},
    {n: '05', text: '手改双平台封面', bg: P.orange, rot: -5, x: 1410, y: 270, white: true},
  ];
  const stampScale = 1 + Math.sin(localT * 5) * 0.025;

  return (
    <div
      style={{
        position: 'absolute',
        inset: '92px 54px 134px 54px',
        fontFamily: FONT_SANS,
      }}
    >
      <div style={{display: 'flex', alignItems: 'baseline', justifyContent: 'space-between'}}>
        <div style={{fontSize: 64, fontWeight: 900, color: P.ink, letterSpacing: -1.5}}>
          只改<span style={{backgroundColor: P.orange, color: P.white, padding: '0 14px', margin: '0 8px'}}>1 句台词</span>，
          人肉返工链条直接爆炸
        </div>
        <span style={{fontFamily: FONT_MONO, fontSize: 20, fontWeight: 900, color: P.inkSub}}>
          THE REWORK DOMINO
        </span>
      </div>

      {/* 手绘粗黑连线 SVG */}
      <svg
        width="1812"
        height="580"
        viewBox="0 0 1812 580"
        style={{position: 'absolute', left: 0, top: 80, pointerEvents: 'none'}}
      >
        <path
          d="M 190 310 C 290 310, 320 200, 440 200 C 570 200, 620 320, 800 320 C 960 320, 1020 190, 1180 190 C 1320 190, 1360 320, 1520 320"
          fill="none"
          stroke="#121212"
          strokeWidth="6"
          strokeDasharray="16 12"
        />
      </svg>

      {/* 5 张倾斜便签贴纸 */}
      {notes.map((nd) => (
        <div
          key={nd.n}
          style={{
            position: 'absolute',
            left: nd.x,
            top: nd.y,
            width: 320,
            backgroundColor: nd.bg,
            color: nd.white ? P.white : P.ink,
            border: P.border,
            boxShadow: P.shadow,
            padding: '22px 24px',
            transform: `rotate(${nd.rot}deg)`,
          }}
        >
          <div style={{fontFamily: FONT_MONO, fontSize: 20, fontWeight: 900, opacity: 0.75}}>
            STEP {nd.n}
          </div>
          <div style={{fontSize: 32, fontWeight: 900, marginTop: 8}}>{nd.text}</div>
        </div>
      ))}

      {/* 右下巨幅红色斜印章 */}
      <div
        style={{
          position: 'absolute',
          right: 60,
          bottom: 24,
          border: '6px solid #FF5C35',
          color: '#FF5C35',
          padding: '12px 32px',
          fontFamily: FONT_MONO,
          fontSize: 44,
          fontWeight: 900,
          transform: `rotate(-8deg) scale(${stampScale})`,
          backgroundColor: 'rgba(246, 242, 233, 0.9)',
        }}
      >
        HUMAN ERROR GUARANTEED
      </div>
    </div>
  );
};

/* ============================================================================
 * SHOT 3: 胶片条局部替换隐喻（6 格胶片中 5 格盖 SKIP 邮票，1 格抽出交给 3060）
 * ========================================================================== */
const Shot3FilmstripDiff: React.FC<{localT: number}> = ({localT}) => {
  const frames = [
    {id: '01', title: '翻车开场', dirty: false},
    {id: '02', title: '返工痛点', dirty: false},
    {id: '03', title: '已修改这句 ★', dirty: true},
    {id: '04', title: '门禁体检', dirty: false},
    {id: '05', title: '草稿闭环', dirty: false},
    {id: '06', title: '清单收尾', dirty: false},
  ];
  const cursorPct = ((localT * 0.25) % 1) * 100;

  return (
    <div
      style={{
        position: 'absolute',
        inset: '92px 54px 134px 54px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        fontFamily: FONT_SANS,
      }}
    >
      {/* 顶部标题 + 实体 3060 邮票 */}
      <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
        <div>
          <div style={{fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, color: P.cobalt}}>
            LIVE DEMO // SINGLE-CHUNK HASH DIFF
          </div>
          <div style={{fontSize: 56, fontWeight: 900, color: P.ink, letterSpacing: -1.5, marginTop: 4}}>
            只改 1 句台词：跳过其余 5 句，只重录这 1 格
          </div>
        </div>
        <div
          style={{
            backgroundColor: P.ink,
            color: P.lime,
            border: P.border,
            boxShadow: P.shadowSm,
            padding: '16px 26px',
            fontFamily: FONT_MONO,
            textAlign: 'right',
            transform: 'rotate(2deg)',
          }}
        >
          <div style={{fontSize: 22, fontWeight: 900}}>RTX 3060 · CosyVoice3</div>
          <div style={{fontSize: 17, color: P.white, marginTop: 4}}>本地推理 · ¥0 API 费</div>
        </div>
      </div>

      {/* 中央横贯屏幕的 6 格实体胶片条 */}
      <div
        style={{
          backgroundColor: P.ink,
          padding: '22px 24px',
          border: P.border,
          boxShadow: P.shadow,
          display: 'grid',
          gridTemplateColumns: 'repeat(6, 1fr)',
          gap: 16,
          position: 'relative',
        }}
      >
        {frames.map((fr) => (
          <div
            key={fr.id}
            style={{
              backgroundColor: fr.dirty ? P.orange : P.paper,
              color: fr.dirty ? P.white : P.ink,
              border: '3px solid #121212',
              padding: '20px 16px',
              height: 220,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              transform: fr.dirty ? 'translateY(-28px) rotate(-3deg)' : 'none',
              boxShadow: fr.dirty ? '10px 10px 0px #B9F94E' : 'none',
            }}
          >
            <div style={{display: 'flex', justifyContent: 'space-between', fontFamily: FONT_MONO, fontSize: 16, fontWeight: 900}}>
              <span>CHUNK_{fr.id}</span>
              <span>{fr.dirty ? 'NEW' : '0.0s'}</span>
            </div>
            <div style={{fontSize: 24, fontWeight: 900}}>{fr.title}</div>
            <div
              style={{
                alignSelf: 'flex-start',
                backgroundColor: fr.dirty ? P.ink : P.lime,
                color: fr.dirty ? P.lime : P.ink,
                border: '2px solid #121212',
                padding: '4px 10px',
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 900,
              }}
            >
              {fr.dirty ? '3060 重录中' : 'CACHE SKIP ✓'}
            </div>
          </div>
        ))}
      </div>

      {/* 底部极简磁吸音轨与转场针 */}
      <div
        style={{
          backgroundColor: P.white,
          border: P.border,
          boxShadow: P.shadowSm,
          padding: '18px 26px',
          display: 'flex',
          alignItems: 'center',
          gap: 24,
        }}
      >
        <div style={{fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, color: P.ink, flexShrink: 0}}>
          ALIGN_ZH
          <div style={{color: P.cobalt, fontSize: 15}}>自动磁吸锁帧</div>
        </div>
        <div style={{flex: 1, height: 64, position: 'relative', display: 'flex', alignItems: 'center', gap: 5}}>
          {Array.from({length: 52}).map((_, i) => {
            const h = 14 + Math.abs(Math.sin(i * 0.52 + localT * 2)) * 42;
            const cut = i === 12 || i === 26 || i === 40;
            return (
              <div
                key={i}
                style={{
                  flex: 1,
                  height: cut ? 60 : h,
                  backgroundColor: cut ? P.orange : P.ink,
                }}
              />
            );
          })}
          <div
            style={{
              position: 'absolute',
              left: `${cursorPct}%`,
              top: -4,
              bottom: -4,
              width: 4,
              backgroundColor: P.cobalt,
            }}
          />
        </div>
        <div
          style={{
            backgroundColor: P.lime,
            border: '2px solid #121212',
            padding: '8px 16px',
            fontFamily: FONT_MONO,
            fontSize: 17,
            fontWeight: 900,
            flexShrink: 0,
          }}
        >
          -14.3 LUFS ✓
        </div>
      </div>
    </div>
  );
};

/* ============================================================================
 * SHOT 4: 热敏质检小票 + 纸胶带拍立得真机产出（彻底去表格感）
 * ========================================================================== */
const Shot4ReceiptGate: React.FC<{localT: number}> = ({localT}) => {
  const pulse = Math.sin(localT * 4) * 1.5;
  return (
    <div
      style={{
        position: 'absolute',
        inset: '92px 54px 134px 54px',
        display: 'grid',
        gridTemplateColumns: '0.82fr 1.18fr',
        gap: 36,
        fontFamily: FONT_SANS,
      }}
    >
      {/* 左侧：复古热敏质检小票 + 绿色大印章 */}
      <div
        style={{
          height: '100%',
          minHeight: 0,
          backgroundColor: P.white,
          border: P.border,
          boxShadow: P.shadow,
          padding: '28px 30px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          position: 'relative',
          transform: 'rotate(-1.2deg)',
          boxSizing: 'border-box',
        }}
      >
        <div style={{borderBottom: '3px dashed #121212', paddingBottom: 16}}>
          <div style={{fontFamily: FONT_MONO, fontSize: 16, fontWeight: 900, color: P.orange}}>
            AUDIT_V3 // PRE-FLIGHT RECEIPT
          </div>
          <div style={{fontSize: 38, fontWeight: 900, color: P.ink, marginTop: 6}}>
            出片前自动抓包反杀
          </div>
        </div>

        <div style={{display: 'flex', flexDirection: 'column', gap: 16, fontFamily: FONT_MONO}}>
          {[
            {k: '01 首帧发白检测', v: '拦停并修复 ✓'},
            {k: '02 封面横裁防线', v: '16:9 无裁切 ✓'},
            {k: '03 小红书防封词', v: '0 风险通过 ✓'},
            {k: '04 音画与响度', v: '-14.3 LUFS ✓'},
          ].map((row) => (
            <div
              key={row.k}
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                borderBottom: '1.5px dotted #94A3B8',
                paddingBottom: 12,
                fontSize: 21,
                fontWeight: 800,
              }}
            >
              <span style={{fontFamily: FONT_SANS, color: P.ink}}>{row.k}</span>
              <span style={{backgroundColor: P.lime, padding: '2px 10px', border: '2px solid #121212'}}>
                {row.v}
              </span>
            </div>
          ))}
        </div>

        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderTop: '3px dashed #121212', paddingTop: 16}}>
          <span style={{fontFamily: FONT_MONO, fontSize: 20, fontWeight: 900}}>TOTAL ERRORS: 0</span>
          <span
            style={{
              backgroundColor: P.ink,
              color: P.lime,
              padding: '8px 18px',
              fontFamily: FONT_MONO,
              fontSize: 22,
              fontWeight: 900,
              transform: `rotate(${-6 + pulse * 0.5}deg)`,
            }}
          >
            APPROVED ✓
          </span>
        </div>
      </div>

      {/* 右侧：两张纸胶带拍立得真机证据（严格 grid 防溢出） */}
      <div
        style={{
          height: '100%',
          minHeight: 0,
          display: 'grid',
          gridTemplateRows: '1fr 1fr',
          gap: 20,
          overflow: 'hidden',
        }}
      >
        <div
          style={{
            minHeight: 0,
            backgroundColor: P.white,
            border: P.border,
            boxShadow: P.shadowSm,
            padding: '12px 14px',
            display: 'flex',
            flexDirection: 'column',
            gap: 8,
            overflow: 'hidden',
            boxSizing: 'border-box',
          }}
        >
          <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexShrink: 0}}>
            <span style={{backgroundColor: P.yellow, border: '2px solid #121212', padding: '2px 10px', fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900}}>
              REAL PROOF #1 · 自动 8 帧体检图（含第 0 帧）
            </span>
            <span style={{fontFamily: FONT_MONO, fontSize: 14, fontWeight: 800}}>check/final_sheet.jpg</span>
          </div>
          <div style={{flex: 1, minHeight: 0, overflow: 'hidden', border: '2px solid #121212'}}>
            <Img
              src={staticFile('assets/proof_audit_sheet.jpg')}
              style={{width: '100%', height: '100%', objectFit: 'cover', objectPosition: 'center top'}}
            />
          </div>
        </div>

        <div
          style={{
            minHeight: 0,
            backgroundColor: P.white,
            border: P.border,
            boxShadow: P.shadowSm,
            padding: '12px 14px',
            display: 'flex',
            flexDirection: 'column',
            gap: 8,
            overflow: 'hidden',
            boxSizing: 'border-box',
          }}
        >
          <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexShrink: 0}}>
            <span style={{backgroundColor: P.lime, border: '2px solid #121212', padding: '2px 10px', fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900}}>
              REAL PROOF #2 · 自动生成 16:9 无裁切封面
            </span>
            <span style={{fontFamily: FONT_MONO, fontSize: 14, fontWeight: 800}}>B站 + 小红书同源</span>
          </div>
          <div style={{flex: 1, minHeight: 0, overflow: 'hidden', border: '2px solid #121212', backgroundColor: '#F1F5F9', display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
            <Img
              src={staticFile('assets/proof_auto_cover.jpg')}
              style={{width: '100%', height: '100%', objectFit: 'contain'}}
            />
          </div>
        </div>
      </div>
    </div>
  );
};

/* ============================================================================
 * SHOT 5: 杂志跨页大反转（一秒剪映都没开 + 双平台草稿贴纸）
 * ========================================================================== */
const Shot5ZeroJianying: React.FC<{localT: number}> = ({localT}) => {
  const tilt = Math.sin(localT * 3) * 1.2;
  return (
    <div
      style={{
        position: 'absolute',
        inset: '92px 60px 134px 60px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        fontFamily: FONT_SANS,
      }}
    >
      {/* 顶部双平台草稿贴纸 */}
      <div style={{display: 'flex', justifyContent: 'center', gap: 28}}>
        <div
          style={{
            backgroundColor: P.white,
            border: P.border,
            boxShadow: P.shadowSm,
            padding: '14px 26px',
            fontSize: 24,
            fontWeight: 900,
            transform: 'rotate(-2deg)',
          }}
        >
          B 站稿件草稿 <span style={{color: P.cobalt}}>已自动填好 ✓</span>
        </div>
        <div
          style={{
            backgroundColor: P.white,
            border: P.border,
            boxShadow: P.shadowSm,
            padding: '14px 26px',
            fontSize: 24,
            fontWeight: 900,
            transform: 'rotate(2deg)',
          }}
        >
          小红书笔记草稿 <span style={{color: P.orange}}>防封校验通过 ✓</span>
        </div>
      </div>

      {/* 居中杂志海报级巨幅核心反转 */}
      <div
        style={{
          backgroundColor: P.lime,
          border: '4px solid #121212',
          boxShadow: '14px 14px 0px #121212',
          padding: '54px 48px',
          textAlign: 'center',
          transform: `rotate(${-1 + tilt * 0.3}deg)`,
        }}
      >
        <div
          style={{
            display: 'inline-block',
            backgroundColor: P.ink,
            color: P.yellow,
            padding: '6px 20px',
            fontFamily: FONT_MONO,
            fontSize: 22,
            fontWeight: 900,
            marginBottom: 20,
          }}
        >
          PLOT TWIST // FROM CRASH TO SHIP
        </div>
        <div style={{fontSize: 112, fontWeight: 900, color: P.ink, lineHeight: 1.04, letterSpacing: -3}}>
          我一秒剪映都没开。
        </div>
        <div
          style={{
            display: 'inline-block',
            marginTop: 24,
            backgroundColor: P.orange,
            color: P.white,
            border: P.border,
            padding: '10px 26px',
            fontSize: 32,
            fontWeight: 900,
          }}
        >
          你现在看的这条片子，就是这套工程自己跑出来的
        </div>
      </div>

      <div style={{textAlign: 'center', fontFamily: FONT_MONO, fontSize: 20, fontWeight: 900, color: P.inkSub}}>
        ONLY FINAL HUMAN CLICK: PUBLISH BUTTON
      </div>
    </div>
  );
};

/* ============================================================================
 * SHOT 6: 杂志封底海报收尾（3h 划红线 -> 3m 荧光绿 + 置顶评论钩子）
 * ========================================================================== */
const Shot6PosterOutro: React.FC<{localT: number}> = () => {
  return (
    <div
      style={{
        position: 'absolute',
        inset: '92px 60px 134px 60px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        fontFamily: FONT_SANS,
      }}
    >
      <div style={{display: 'grid', gridTemplateColumns: '1.1fr 0.9fr', gap: 40, alignItems: 'center', flex: 1}}>
        {/* 左：巨幅印刷对比 */}
        <div style={{display: 'flex', flexDirection: 'column', gap: 18}}>
          <div style={{fontFamily: FONT_MONO, fontSize: 20, fontWeight: 900, color: P.cobalt}}>
            ANTI-CRASH VIDEO PIPELINE
          </div>
          <div style={{display: 'flex', alignItems: 'center', gap: 28}}>
            <span
              style={{
                fontFamily: FONT_MONO,
                fontSize: 120,
                fontWeight: 900,
                color: '#94A3B8',
                textDecoration: 'line-through',
                textDecorationColor: P.orange,
                textDecorationThickness: 12,
              }}
            >
              3h
            </span>
            <span style={{fontSize: 80, fontWeight: 900, color: P.ink}}>→</span>
            <span
              style={{
                fontFamily: FONT_MONO,
                fontSize: 128,
                fontWeight: 900,
                color: P.ink,
                backgroundColor: P.lime,
                border: '4px solid #121212',
                boxShadow: P.shadow,
                padding: '0 26px',
              }}
            >
              3m
            </span>
          </div>
          <div style={{fontSize: 34, fontWeight: 900, color: P.ink, marginTop: 8}}>
            零订阅费 · 改一句秒重出 · 自动防翻车
          </div>
        </div>

        {/* 右：3 枚杂志硬阴影卖点条 */}
        <div style={{display: 'flex', flexDirection: 'column', gap: 20}}>
          {[
            {n: '01', t: '单句哈希增量配音', s: '本地 RTX 3060 · 改哪句只重录哪句', bg: P.white},
            {n: '02', t: '自动门禁抓包防翻车', s: '首帧发白 / 封面裁切 / 防封词自动拦停', bg: P.yellow},
            {n: '03', t: '多风格防撞车轮换', s: '5 套视觉母版自动避让上期风格', bg: P.lime},
          ].map((item, i) => (
            <div
              key={item.n}
              style={{
                backgroundColor: item.bg,
                border: P.border,
                boxShadow: P.shadowSm,
                padding: '20px 24px',
                transform: `rotate(${i === 1 ? 1.2 : -1}deg)`,
              }}
            >
              <div style={{display: 'flex', alignItems: 'center', gap: 14}}>
                <span style={{fontFamily: FONT_MONO, fontSize: 22, fontWeight: 900}}>{item.n}</span>
                <span style={{fontSize: 28, fontWeight: 900, color: P.ink}}>{item.t}</span>
              </div>
              <div style={{fontSize: 18, fontWeight: 700, color: P.inkSub, marginTop: 6}}>{item.s}</div>
            </div>
          ))}
        </div>
      </div>

      {/* 底部亮橙色硬阴影指引贴纸条 */}
      <div
        style={{
          backgroundColor: P.orange,
          color: P.white,
          border: P.border,
          boxShadow: P.shadow,
          padding: '18px 34px',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          fontSize: 26,
          fontWeight: 900,
        }}
      >
        <span>[PIN] 置顶评论：防翻车代码视频工程清单已放好</span>
        <span style={{backgroundColor: P.ink, color: P.lime, padding: '6px 16px', fontFamily: FONT_MONO, fontSize: 22}}>
          同款产线欢迎交流 →
        </span>
      </div>
    </div>
  );
};

export const CodeVideoPipeline014: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const rf = resolveStageFrame(timeline, t, 0.3);
  const segIndex = Math.max(0, rf.segIdx);
  const seg = rf.seg;
  const localT = Math.max(0, rf.localSec);
  const cueAny = rf.cue as unknown as {text?: string; keywords?: string[]; highlights?: string[]} | null;
  const cueKw = cueAny?.keywords || cueAny?.highlights || [];

  const renderScene = () => {
    switch (seg.scene) {
      case 'shot1_real_crash':
        return <Shot1RealCrash localT={localT} />;
      case 'shot2_rework_hell':
        return <Shot2ReworkHell localT={localT} />;
      case 'shot3_filmstrip_diff':
        return <Shot3FilmstripDiff localT={localT} />;
      case 'shot4_receipt_gate':
        return <Shot4ReceiptGate localT={localT} />;
      case 'shot5_zero_jianying':
        return <Shot5ZeroJianying localT={localT} />;
      case 'shot6_poster_outro':
      default:
        return <Shot6PosterOutro localT={localT} />;
    }
  };

  return (
    <AbsoluteFill>
      <PaperBackdrop t={t} segIndex={segIndex} />
      {renderScene()}
      <StickerSubtitle text={cueAny?.text} keywords={cueKw} />
      {timeline.hasAudio !== false && timeline.audioFile ? <Audio src={staticFile(timeline.audioFile)} /> : null}
    </AbsoluteFill>
  );
};
