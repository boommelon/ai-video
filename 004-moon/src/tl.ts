// 文案与时间轴（无配音：纯音乐 + 字幕，节奏照标杆“每句 3–4 秒、每句一个关键词着色”）
// v2：开头 0–3.2 秒先演结局（日全食→只剩金环）当钩子，后面 v1 的内容整体后移 3.2 秒
// v3：日食段缩到 4.5 秒换地平线仰望视角；最后一句做金句 2 的小字副标题；结尾地月远景 + 约 1.3 秒黑屏
// v3.1：小字副标题和金句 2 同时淡出（50.6–51.1 秒），之后只留地月远景
export const FPS = 30;
export const W = 1080;
export const H = 1920;
export const HOOK = 3.2;
export const TOTAL = 54.0; // 秒
export const DURATION = Math.round(TOTAL * FPS);

export type Line = {s: number; e: number; text: string; key?: string; big?: boolean; small?: boolean};

const D = HOOK;
export const LINES: Line[] = [
  {s: 0, e: 3.2, text: '再过 6 亿年\n地球上再也看不到日全食', key: '日全食'},
  {s: 3.4, e: 3.6 + D, text: '因为月亮，正在离开地球', key: '离开'},
  {s: 3.6 + D, e: 6.8 + D, text: '每一年，远 3.8 厘米', key: '3.8 厘米'},
  {s: 6.8 + D, e: 10.0 + D, text: '差不多是指甲一年长出的长度', key: '指甲'},
  {s: 10.2 + D, e: 13.4 + D, text: '没有争吵，也没有告别', key: '告别'},
  {s: 13.4 + D, e: 16.8 + D, text: '只是每一年，都比去年远一点', key: '远一点'},
  {s: 17.2 + D, e: 20.6 + D, text: '推远它的，正是它掀起的潮汐', key: '潮汐'},
  {s: 20.6 + D, e: 24.2 + D, text: '地球转得比月亮快\n把隆起的潮水带到了它前面', key: '前面'},
  {s: 24.2 + D, e: 27.8 + D, text: '潮水拽着月亮往前跑\n它就被一点点甩远', key: '甩远'},
  {s: 28.0 + D, e: 31.4 + D, text: '地球也在付出代价\n一天，正在变长', key: '变长'},
  {s: 31.4 + D, e: 34.4 + D, text: '每过一百年，约长 2 毫秒', key: '2 毫秒'},
  {s: 34.8 + D, e: 38.6 + D, text: '一个转得太快\n一个追得太慢\n引力把彼此推远', key: '推远', big: true},
  {s: 39.0 + D, e: 41.3 + D, text: '今天，它刚好能遮住太阳', key: '遮住'},
  {s: 41.3 + D, e: 43.3 + D, text: '等它再远一点\n就只剩一圈金环', key: '金环'},
  {s: 43.4 + D, e: 47.4 + D, text: '所有的渐行渐远\n开始时都只有几厘米', key: '几厘米', big: true},
  {s: 45.0 + D, e: 47.9 + D, text: '趁月亮还在，多抬头看看它', key: '月亮', small: true},
];

// 场景切换点（秒），转场用镜头推拉 + 模糊，不用硬切
export const SC = {
  hook: [0, D],
  space: [D, 10.2 + D],
  orbit: [10.2 + D, 17.0 + D],
  tide: [17.0 + D, 28.0 + D],
  day: [28.0 + D, 34.6 + D],
  quote1: [34.6 + D, 38.8 + D],
  eclipse: [38.8 + D, 43.3 + D],
  quote2: [43.3 + D, 47.3 + D],
  end: [47.3 + D, 49.4 + D], // 之后约 1.4 秒黑屏留余音
} as const;
