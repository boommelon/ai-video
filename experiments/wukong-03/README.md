# 03 交锋镜头的三种剪法

需要分清两种情况。受方的反应可能已经被加速跳掉，也可能仍在原片里，却被冲击线、推镜或震动盖住。工具按照[采样与合成的区别](https://helpx.adobe.com/in/premiere/desktop/edit-projects/change-clip-speed/apply-time-interpolation-methods-to-adjust-clip-speed.html)把两个变量分开。直接选择已有帧，不补画受力动作。先在原片标记实际接触和第一处受力变形，再选版本。

在独立的工作目录运行。准备素材和依赖见[项目制作说明](../../docs/ACTION_PRODUCTION.md#03-用同一帧表剪辑混音和验收)。下列命令采用从零开始的帧号，假设 raw_s3 F0 是首次接触。替换片源时用 `--hit-source` 校正，`--contact X Y` 标出原画上的接触位置。

| 选项 | 冲击效果 | 反冲最先六格取自 raw_s3 | 要复查的地方 |
|---|---|---|---|
| 原版 | 墨线、推镜、震动 | 1、2、4、5、7、8 | 是否在命中时丢失双方轮廓 |
| `--clean-impact` | 关闭 | 1、2、4、5、7、8 | 能否看清碰到哪里 |
| `--readable` | 关闭 | 1、2、3、4、5、6 | F3 和 F6 的动作是否必要，后段加速能否接受 |

三版都保留接触的三格定格和原来的 66 格反冲。可读版用 0.25 秒试验连续六格，后面 60 个步长均摊剩余 90 格源帧距离，最多一次前进两格。原版和可读版在这 66 格中有 48 个取样位置不同。两条剪辑的命中点、收尾切点、时长和源片尾帧保持不变。六格只是这次试剪的选择。

```sh
python src/finish.py --plan --readable
python src/short.py --plan --rescue raw_s4 4 --rescue raw_s4 5
python src/short.py --compare --clean-impact
python src/short.py --compare --readable --rescue raw_s4 4
python src/short.py --readable --rescue raw_s4 4 --mix "approved mix.wav"
```

- `--plan` 只需标准库。`changes` 列出每次替换的输出帧与前后源帧。`gained` 和 `lost` 分别列出新入选和被挤出的源帧。例如短版只指定救回 raw_s4 F4，输出 F166、F167 将从 5、7 换成 4、6。若 F5 也很重要，一起传给 `--rescue`。`--keep` 仅检查最后的剪法，缺帧时退出报错。
- `--rescue` 对一镜里的标记一起求解，固定该镜首尾与格数，逐格前进，步长不超过原倍率向上取整。动态规划最小化各格偏离当前剪法的源帧数平方和。剪掉的区间、无法确定镜头归属或约束冲突时会拒绝。原片未拍到碰撞时，需要重新选片或生成。
- `--compare` 只输出无声静帧表。默认比较选中的原画与特效。加选项后同列对齐同一输出帧，BASE 为原版，NEW 为新剪法。同时改变效果与取样时，中间另列 CLEAN 作为去除特效的原取样。每页最多八列，按命令打印的路径读取本轮页面。格数不足时，检查两版需要的最大源帧。
- 交付试剪时用 `--mix` 传入与该版时长匹配的 48 kHz 立体声 WAV，便于固定声音做比较。默认剪辑仍能使用制作端的原混音入口。变体文件名会加上 `clean_`、`readable_` 或 `rescue_`，相同选项组合再次导出会覆盖同名前缀文件。校准片测试仅验证选帧、编码和锚点，打击感要用有权使用的原片与实际混音连看听审。
