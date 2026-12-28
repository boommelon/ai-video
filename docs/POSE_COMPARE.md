# 双人动作回片对照

预演写明 F6 攻方右腕贴到受方左肩。回片里两人都偏右、只有腕落低、受方提前退，这三种情况要改的地方不同。用 [compare](../_lib/pose_compare.py) 对照同一镜头的二维轨迹，先找需要回看的帧，再决定调整构图、出手还是反应。只返回证据，不自动验收。

## 接入

Python 3.11+，只用标准库。在仓库根目录用[原创校准人偶](../_lib/test_pose_compare.py)复现。

```sh
python3 -B -m unittest -v _lib.test_pose_compare
python3 -B - <<'PY'
from _lib.pose_compare import compare
from _lib.test_pose_compare import shot

hit = dict(id="block", frame=6, a=[0, 4], b=[1, 5])
observed = shot(reaction=-2)
for people in observed[::2]:
    people.reverse()
report = compare(shot(), observed, events=[hit])
event = report["events"][0]
print(event["original"], event["relative_lag"], event["shared_lag"])
PY
```

`compare(reference, observed, *, events=(), max_lag=3)` 接收两个帧列表，时钟、裁切和坐标系须一致。每帧零至两人，漏检整帧保留 `[]`。参考人物按固定槽位排列，缺席用全零置信度人偶占位，检测人物每帧可任意换序。每人 18 个 `[x, y, confidence]`，均为有限数。左上原点，向右向下为正，两个轴都除以画布高，横屏 x 可大于 1。按 [OpenPose 输出说明](https://github.com/CMU-Perceptual-Computing-Lab/openpose/blob/master/doc/02_output.md)读取 0 到 1 的置信度，按 [COCO_18 源码](https://github.com/CMU-Perceptual-Computing-Lab/openpose/blob/master/src/openpose/pose/poseParameters.cpp)排点，勿混入 BODY_25 或 COCO 17 点。

事件用字符串 `id`、从零起的参考帧 `frame` 和两端 `a`、`b`。每端为参考人物序号和关节序号，两者都从零起。程序不读文件，不运行检测器，也不需要分镜、渲染或剪辑模块。

## 何时回看原帧

`timing.lag` 为正表示回片较晚。它为 `null` 时，`applied_lag=0` 只表示按原帧号回看，不能据此认定同步。事件的 `original` 始终保留原始帧号，`window` 按实际采用的时差取样。身份不足时，`mapping` 对应槽位为 `null`，事件样本标明 `unknown`，不填写间距和残差。相邻位移也会跳过缺失端点。

| 校准场景 | 复核依据 | 应看到的结果 |
| --- | --- | --- |
| 躯干上下错开 0.07，回片提前两帧交叉 | 在镜头内按搜索跨度检查参考躯干相对位置。方向转过至少 90° 且连线距原点不超过画高的 0.10 时，保守地将这段身份标为未知 | F1 为 `ambiguous`，不拿另一对手腕报零间距。上下相隔 0.32 的错身和单纯检测换序仍可配对 |
| 入镜时 A 的手已在动，B 准时 | 确认时差至少需要三个区间。若只有一个合格候选，另一个候选有同一关节连续两段位移、覆盖至少 65% 的参考运动量，且拟合误差至多高 0.05，就不能确认时差 | 四帧时 `role_lags=[null,0]`，原帧 F3 间距 0.03。补到五帧后为 `[1,0]`，`relative_lag=-1`，整体为 `conflicting_motion` |
| B 漏检，A 旁多出一个假人 | 若单人匹配比完整分配的两条边都好超过 0.02，检查相邻帧能否支持同一双人平移。用颈、肩、髋核对，忽略检测序号和手腕 | 首尾位置稳定时保留 A，B 为 `observed_b`。孤立一帧无法消歧时两人均未知。连续的双人共同平移仍可测量 |

这些阈值用于二维预演。近距离交叉可能使整段短镜头都缺少身份依据。持续的误检也可能模拟双人平移，仍需结合原画复核。

## 为何分开看归属和局部误差

[Xiao 等，ECCV 2018，表 5](https://openaccess.thecvf.com/content_ECCV_2018/papers/Bin_Xiao_Simple_Baselines_for_ECCV_2018_paper.pdf#page=12)在 PoseTrack 上比较逐帧匹配方法，多帧光流相似度 b6 比框匹配 b3 高 0.8 个 MOTA 点。这里没有图像或光流，只能枚举至多两人的空间配对，重叠时不能保证身份延续。

[Ronchi 和 Perona，ICCV 2017，图 9](https://openaccess.thecvf.com/content_ICCV_2017/papers/Ronchi_Benchmarking_and_Error_ICCV_2017_paper.pdf#page=7)分析 COCO 上的定位、错配和漏检，可见点少于 5 个时漏掉超过 30% 的标注。借鉴 [HOTA 对检测、关联和定位的拆分](https://arxiv.org/abs/2009.07736)，分别保留可比点、分配原因和位置差。这些研究没有验证动画上的检测效果或本工具的阈值。
