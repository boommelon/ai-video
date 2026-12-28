# 从本地回片提取二维关节

在仓库根目录用 Python 3.11+ 调用。可选环境需有 NumPy、带 FFmpeg 和 DNN 的 OpenCV、CPU 版 ONNX Runtime。调用方显式传入可信的单文件 RTMO-S ONNX。模块不寻找或下载模型，不使用 Body 包装器，可由 Studio 的 `pose-read` 调用。

```python
import json
from pathlib import Path
from _lib.stage_detect import detect

model = Path("models/rtmo-s.onnx")
result = detect(Path("return.mp4"), model)
# 连号图片改用 result = detect(Path("frames"), model, fps=24)
print(result["detection"]["people_per_frame"])
print(result["detection"]["empty_frames"])
payload = json.dumps(result, ensure_ascii=False, allow_nan=False)
```

将返回的字典交给回片对照程序。顶层提供 `width`、`height`、`fps`、`poses` 和诊断信息 `detection`。请保留完整结果，先核对素材、帧率、帧数和各帧人数，再看动作偏差。

## 时间与输入

- PNG 目录必须声明正帧率。按文件名最后一组数字排序，允许从任意编号开始，如 `F00016-beauty.png` 对应输出第 0 帧。同目录的 PNG 须前后缀一致、连续且无重号。断号、坏图、尺寸变化均报错。帧率取自调用方，图片本身无法证明原始时间。
- 视频仅接受本地独立文件，检查 MP4/MOV 的 `ftyp`、MKV/WebM 或 AVI 文件头。OpenCV 通过 FFmpeg 顺序读取，保留报告的帧率。可传 `fps` 校验，不能用它改速。无法读取、帧数与报告不符、时间戳不递增或相对首帧偏离等间隔网格超过 2 毫秒时中止。
- **无法保证排除变帧率**。OpenCV 可能推算时间戳或估算总帧数，故视频标记为 `opencv_timestamps_cfr_unverified`。来源时钟不明时，请先独立核对原始逐帧显示时间。不能据帧号差直接判动作提前或滞后。

## 怎样读检测结果

每个输出时刻都保留一条 OpenPose 1.3 记录。`people` 中的 `person_id` 仅为该帧按检测分数排列的序号，不能跨帧认人。`score` 是人体框分数。`pose_keypoints_2d` 按 COCO-18 顺序展开成 54 个数，每组为左上原点的像素 x、y 和 0 到 1 的关节置信度。画外点置零。颈点取双肩中点和两侧较低置信度，任一肩不可用时颈点置零。

采用 RTMO-S 的 640×640 导出约定，与 rtmlib 0.0.16 的 RTMO 输入和双输出格式对应。原始 BGR 等比缩放，右侧和下方补 114，按 NCHW float32 输入。读取 `dets[1,N,5]` 和 `keypoints[1,N,17,3]`，按缩放比例还原。CPU 推理使用单线程。

只保留人体框分数严格大于 `threshold`（默认 0.45）的候选，按 IoU 0.45 去重。关节分数独立保留。无人检出时保留 `people=[]` 并记录零基帧号。超过两人时，原始候选保留在该帧的 `unassigned`，`people` 留空，帧号记入 `crowded_frames`。避免为凑满两人丢掉第三个候选或整条记录。双人镜头只检出一人时，须结合 `people_per_frame` 复核遮挡、漏检和身份交换。不会复制上一帧补人。

`detection` 记录模型和来源的 SHA-256、阈值、运行库版本、时间依据及人数。模型与视频直接散列文件字节，PNG 序列按顺序拼接各文件的 32 字节 SHA-256 摘要后再计算 SHA-256。摘要用于比对内容，不能证明文件可信、关节正确或审片通过。只处理可信且获授权的本地资料。

## 小回归

```sh
python -m unittest -v _lib.test_stage_detect
```

回归使用临时 PNG、模拟检测头和模拟视频时钟，无需权重。真实输入另按下列方式验证。

## 用真实生成结果判断哪里不能自动审核

[VideoPhy-2 公开评分表](https://huggingface.co/datasets/videophysics/videophy2_test/blob/90b81ffa54f565d9e40e83b7a2c247ba1dccfa2b/videophy2_test.csv)中，按[动作分组工具](../tools/motion_evidence.py)里 `punching bag` 的三条同题提示、五个模型各一份，取 15 条无声输出。保留各自的原生帧率和画幅，共 972 帧。每段另抽 5 帧目视核验题材。没有用这些片段训练模型，也没有重新调用生成服务。

用 [RTMO-S](https://github.com/open-mmlab/mmpose/tree/main/projects/rtmo) 的 640×640 Body7 导出版本。参考实现为 [rtmlib](https://github.com/Tau-J/rtmlib) 0.0.16。单文件 `end2end.onnx` 的 SHA-256 为 `d0703d40d19f3921da51ae725402d5fdae4d2478c7442072d3101bd396f370d8`。使用自己有权使用的本地模型和素材。依赖不随仓库分发。

| 人体框阈值 | 有检测框的帧 | 每段先算比例再等权平均 |
| --- | ---: | ---: |
| 0.30 | 823 / 972 | 82.56% |
| 0.45 | 705 / 972 | 69.24% |
| 0.65 | 551 / 972 | 56.60% |

没有逐帧人体标注，检出率不能换算成准确率。默认 0.45 下，找到同侧肩腕、两点在画内且关节分数均至少 0.30 的共 633 帧，含一个超过两人的候选帧。编号 2280 的 F55 检出三个候选，角色对照时这一帧标为未知。三个阈值用参考实现测量。中间一行另用本库的 `pose-read` 逐条实跑，各段的帧数、有检测框的帧数、至少两框的帧数、有同侧肩腕的帧数都与参考计数一致。没有比较每个关节的坐标是否完全相同。

**两个相反的误判。** 数据表从 1 开始计记录，1527 的语义和物理人评均为 5，抽样显示拳套与沙袋的局部。49 帧中只有 1 帧检出人，没有一帧满足同侧肩腕条件。3396 的 32 帧都有同侧肩腕，但抽样画面是两人交手，未见要求的沙袋，语义人评只有 1。近景看物件而非全身动作，先确认目标真的出现，再用关节数据定位可能的偏差。

## 跑一轮完整对照

在仓库根目录执行。首次导出参考动作请先按[预演说明](STAGING.md)准备渲染环境。`models/rtmo-s.onnx` 替换为可信权重路径。训练人偶只校准管线，测试真实回片时用自己的同构图、同帧率回片替换 `beauty.mp4`。

```sh
python _lib/studio.py . stage docs/staging/parry.json --brief docs/staging/exchange-brief.json --size 640 360 --drawings 40 --passes beauty --out out/cal
python _lib/studio.py . pose-read out/cal/beauty.mp4 --model models/rtmo-s.onnx --out out/read
python _lib/studio.py . pose-diff out/cal/bundle.json out/read/observed.json --out out/review
```

在上述人偶的无特效画面上，默认阈值下有 37 帧检出两人，23 帧只检出一人，12 帧没人。第一镜允许复核 F16 的双腕，第二镜 F32 和第三镜 F49 关节不齐，保留为未知。二维重叠不证明身体接触。虚拟机位切换、机器人造型和遮挡可能让真人姿态估计失效，不能把未知当成角色没完成动作。
