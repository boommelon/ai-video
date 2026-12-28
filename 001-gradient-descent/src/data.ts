// 损失函数（山的形状）、梯度下降路径、字幕时间轴。字幕全部卡在 3 秒一小节的小节线上。
export const f = (x: number) => 0.55 * (x - 0.35) ** 2 + 0.02 * Math.sin(7 * x) + 0.12;
export const df = (x: number) => 1.1 * (x - 0.35) + 0.14 * Math.cos(7 * x);
export const X0 = -0.86;
export const toPx = (x: number, fx: number) => ({px: 260 + ((x + 1) / 2) * 1400, py: 880 - fx * 470});

export const descend = (x0: number, lr: number, n: number) => {
  const xs = [x0];
  for (let i = 0; i < n; i++) xs.push(xs[i] - lr * df(xs[i]));
  return xs;
};
export const MAIN = descend(X0, 0.09, 40);   // 正常学习率
export const BIG = descend(-0.6, 1.5, 8);     // 步子太大：冲过谷底来回震荡
export const SMALL = descend(X0, 0.012, 40); // 步子太小：半天挪不动

export type Sub = {from: number; to: number; text: string; hl?: string[]};
export const SUBS: Sub[] = [
  {from: 0.4, to: 3, text: '在一座看不见山顶的山上，'},
  {from: 3, to: 6, text: '怎样才能走到最低的地方？', hl: ['最低']},
  {from: 9, to: 12, text: 'AI 学习，就是这样下山。', hl: ['下山']},
  {from: 12, to: 15, text: '它看不见整座山，只摸得到脚下的坡度；', hl: ['坡度']},
  {from: 15, to: 18, text: '往下坡最陡的方向，迈一小步。', hl: ['最陡']},
  {from: 18, to: 21, text: '一步，又一步。'},
  {from: 21, to: 24, text: '步子太大，会冲过谷底；', hl: ['太大']},
  {from: 24, to: 27, text: '步子太小，天亮了还在半山腰。', hl: ['太小']},
  {from: 27, to: 30, text: '这个步子的大小，叫——学习率。', hl: ['学习率']},
  {from: 30, to: 33, text: '它从来不知道终点在哪，'},
  {from: 33, to: 36, text: '却总能抵达。', hl: ['抵达']},
  {from: 36, to: 39, text: '看不清方向的时候，'},
  {from: 39, to: 42, text: '就先走好脚下最陡的那一步。', hl: ['那一步']},
  {from: 42, to: 45, text: '你现在，正在走哪一步？', hl: ['哪一步']},
];
