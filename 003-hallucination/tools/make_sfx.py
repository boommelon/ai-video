"""按 timeline.json 生成音效表 sfx.json（时间点和画面里的动画对齐，规则与 src/Hallucination.tsx 一致）。
用法：python tools/make_sfx.py audio/timeline.json Kenney音效目录 audio/sfx.json
"""
import json, os, sys

tl, sfxdir, out = sys.argv[1:4]
S = json.load(open(tl, encoding='utf-8'))['segments']
ss = lambda i: S[i]['start']
se = lambda i: S[i]['end']


def wt(i, w, nth=0):
    hit = [x for x in S[i]['words'] if w in x['w']]
    return (hit[nth] if len(hit) > nth else (hit[0] if hit else {'t': ss(i)}))['t']


def f(name):
    """name 如 'impact/impactPunch_heavy_000'、'ui/click_001'"""
    pack, base = name.split('/')
    d = {'impact': 'impact-sounds/Audio', 'ui': 'interface-sounds/Audio'}[pack]
    p = os.path.join(sfxdir, d, base + '.ogg')
    assert os.path.exists(p), p
    return os.path.abspath(p)


ev = []
add = lambda t, name, gain=-8: ev.append(dict(t=round(max(0, t), 3), file=f(name), gain=gain))
# 场景切换：轻“刷”一下
scenes = []
for s in S:
    if not scenes or scenes[-1] != s['scene']:
        scenes.append(s['scene'])
        if s['i'] > 0: add(s['start'] - 0.25, 'ui/maximize_006', -12)
# ① 钩子
add(0.0, 'ui/maximize_002', -8)
add(ss(1) - 0.6, 'ui/pluck_001', -8)
a, b = wt(1, '张口') - 0.2, wt(1, '回') + 0.1
for k in range(6): add(a + (b - a) * k / 6, 'ui/click_002', -16)
add(ss(2), 'impact/impactPunch_heavy_000', -3)
add(ss(2) + 0.05, 'ui/error_004', -10)
add(wt(2, '倒拔'), 'ui/confirmation_002', -8)
# ② 标题
add(ss(3), 'impact/impactSoft_heavy_000', -6)
add(wt(3, '为什么'), 'impact/impactSoft_heavy_002', -6)
# ③ 接龙机
add(ss(4), 'ui/drop_001', -9)
add(wt(4, '而是'), 'ui/scratch_002', -6)
add(wt(4, '文字'), 'ui/toggle_002', -8)
for w in ['猜', '下', '一个', '字']: add(wt(5, w), 'impact/impactWood_light_001', -6)
# ④ 概率条
for k in range(4): add(wt(6, '候选') + k * 0.12, 'ui/tick_002', -12)
for w in ['好', '热', '紫']: add(wt(7, w), 'ui/select_002', -10)
add(ss(8), 'ui/confirmation_001', -8)
r2 = wt(8, '再')
for k in range(4): add(r2 + k * 0.12, 'ui/tick_002', -12)
add(wt(8, '一句话'), 'ui/confirmation_001', -8)
# ⑤ 砖块路：每一跳落地
for t in [wt(9, '训练'), wt(9, '无数'), wt(9, '每')]: add(t + 0.4, 'impact/impactGeneric_light_002', -8)
for k, t in enumerate([ss(9) + 0.3, wt(9, '训练'), wt(9, '无数'), wt(9, '每')]): add(t - 0.2, 'ui/pluck_002', -12)
# ⑥ 悬崖
for t in [wt(10, '的', 1), wt(10, '生日')]: add(t + 0.4, 'impact/impactGeneric_light_002', -8)
add(wt(10, '悬崖'), 'ui/glitch_002', -5)
add(wt(10, '悬崖') + 0.1, 'ui/error_006', -8)
for k in range(4): add(ss(11) + k * 0.12, 'ui/tick_002', -12)
add(wt(11, '挑'), 'ui/select_004', -9)
add(wt(11, '往下'), 'ui/drop_002', -8)
add(wt(11, '往下') + 0.6, 'impact/impactGeneric_light_002', -8)
add(wt(11, '自信'), 'ui/confirmation_003', -9)
# ⑦ 考试
add(wt(12, 'OpenAI'), 'ui/open_002', -8)
add(wt(13, '蒙'), 'ui/click_004', -6)
add(wt(13, '可能'), 'ui/pluck_001', -8)
add(wt(13, '空着'), 'ui/back_002', -8)
add(wt(14, '三百六十五'), 'impact/impactBell_heavy_001', -10)
add(wt(14, '保证'), 'impact/impactSoft_medium_001', -6)
for k in range(3): add(ss(15) + 0.4 + k * 0.25, 'ui/switch_002', -12)
add(wt(15, '打分'), 'ui/error_002', -9)
add(wt(16, '不会'), 'impact/impactPunch_heavy_002', -4)
# ⑧ 数据
for i, ws in [(18, ['弃权', '答对', '答错']), (19, ['不', '答对', '答错'])]:
    for w in ws: add(wt(i, w), 'ui/switch_004', -10)
add(wt(20, '胡说'), 'impact/impactBell_heavy_002', -10)
# ⑨ 建议 + 结尾
add(ss(21), 'impact/impactSoft_heavy_001', -6)
add(wt(21, '打分'), 'impact/impactSoft_medium_002', -7)
a, b = wt(22, '不'), se(22)
for k in range(8): add(a + (b - a) * k / 8, 'ui/click_002', -16)
add(ss(23), 'ui/select_002', -9)
add(ss(24), 'ui/bong_001', -8)
add(wt(24, '评论区'), 'ui/confirmation_004', -8)
ev.sort(key=lambda e: e['t'])
json.dump(ev, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(len(ev), '个音效 →', out)
