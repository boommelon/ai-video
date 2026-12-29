# 把三秒的剪辑交给四秒起步的制作端

一个镜头只需要 18 帧，制作端最短却是 96 帧。可以让演员提前进入、完成动作后继续演，也可以把连续三镜放进一份有切点的请求里。两种做法都保留原片速度和原定剪辑长度。先检查拍摄计划，再按回片中实际发生的时刻选段。

## 跑通一次多镜计划

下面的档案为演示用，假定本地执行器支持三个运动输入和多镜。它不代表任何商业服务。跟着操作只会写本地文件，不会发出模型请求。所有路径相对项目，重复时另换输出目录。

```sh
python _lib/studio.py . stage docs/staging/parry.json --brief docs/staging/exchange-brief.json --drawings 40 --guides --out out/roll
python _lib/studio.py . production --spec out/roll/base.json init --board out/roll/shotlist.json --guides out/roll/guides.json --handles 0 0
```

在项目根目录执行这段 Python，写一份带后端能力的独立配置。

```python
from pathlib import Path
import json

folder = Path("out/roll")
spec = json.loads((folder / "base.json").read_bytes())
spec["backends"]["local"] = {
    "revision": "example-1", "fps": [24], "aspects": ["16:9"],
    "controls": ["motion"], "durations_s": [4, 6, 8],
    "max_shots": 3, "limits": {"motion": 3}
}
for shot in spec["shots"].values():
    shot["backend"] = "local"
with (folder / "jobs.json").open("x", encoding="utf-8") as f:
    json.dump(spec, f, indent=2, ensure_ascii=False)
```

```sh
python _lib/studio.py . production --spec out/roll/jobs.json plan
python _lib/studio.py . production --spec out/roll/jobs.json roll S01 S02 S03
```

上面两条命令只读。第二条返回一份多镜提示及每个拍摄区间、动作事件、控制和参考，附 `plan_sha256`。对照数字先决定哪条路值得拍。

| 路径 | 计划原片帧 | 成片帧 | 代价 |
| --- | ---: | ---: | --- |
| 严格要求镜长一致，旧配置不填 handles | 三镜均不满足档案 | 26 + 18 + 28 | 无请求可领取 |
| 三镜分别留余量 | 96 × 3 | 72 | 有更多可挑的前后表演，也便于逐镜修改 |
| 一次多镜 | 96 | 72 | 只保留原片 [12,38)、[38,56)、[56,84)，需要核实实际切点 |

这是排程长度。生成耗时、计费、遵循度和可用率均未测量。若要逐镜精确控制、上镜的实际回片是下镜参考，或原生模式不能传递多个局部引导，继续用单镜。参考视频是有效表演区间的时钟，额外进入和退场并未由排练器生成。执行端必须支持这一映射，不能把短参考拉伸到整条原片。

## 领取、入剪与局部返工

```sh
python _lib/studio.py . production --spec out/roll/jobs.json roll S01 S02 S03 --claim --expect PLAN_SHA
python _lib/studio.py . production --spec out/roll/jobs.json history
```

将 `PLAN_SHA` 替换为刚才的摘要。`--claim` 在一次 SQLite 事务中预约三个镜号，按三次镜头领取扣减本地上限。失败时不做部分预约。一次合拍的完整请求在返回值和历史中首个任务的 `request.roll.packet`。原始开发接口只处理本地账本。不要把每个任务单独发给提供方。

- 只允许配置过 `max_shots` 的同一模式、相邻且可领取的镜头。默认上限 1。重新核对合并后的全部参考、模式时长、互斥项和控制限制。每镜须显式配置 `handles`。依赖尚未返回时不能越过等待关系。
- 单镜用 `claim S01`。没写 `handles` 时维持严格镜长。写 `"handles":[2,4]` 要求计划至少留头 2 帧、尾 4 帧。优先选满足约束的最短整帧时长，剩余空间两侧平分，奇数多给尾部。含身份图等素材时用对应 `reference_durations_s`。超过最长档案时明确告知，长镜仍需作者决定拆点。
- `first` 或 `last` 分别锁住原片首尾。两端都锁且有剩余时间时，只在多镜之间分配余量。单镜不能丢掉已锁的端点。原生 `overlays` 会按计划入点换算时码，不能单独滑动入点改变它的相对位置。需要移动时采用 `post_layers`。
- 单镜请求的 `duration_frames`、`shot` 和 `action` 仍描述入剪内容。存在 `request.capture` 时，执行端要用其中的原片长度、提示、事件和原生叠层。合拍用整组请求的 `duration_frames` 和 `shots`。所有区间从零起，含头不含尾。
- 在活动期间，改动某一镜制作输入会让整组尚未验收的任务过期。已确认可用的镜头仍可逐镜复用。只退回一镜不会让同一次拍摄的其它镜头失效。未送达、失败、撤回及次数约定见[制作流程](INFRA.md)。

拿到自己有权使用的回片，再以同一个文件逐镜登记。请替换任务号、文件名、事件名和实际观察值。下例假设三镜的实际剪点都比原计划晚两帧。

```sh
python _lib/studio.py . production --spec out/roll/jobs.json accept JOB_1 takes/return.mp4 --start 14 --note "首镜从原片 F14 开始"
python _lib/studio.py . production --spec out/roll/jobs.json accept JOB_2 takes/return.mp4 --start 40 --note "已核对签尾和手部位置"
python _lib/studio.py . production --spec out/roll/jobs.json accept JOB_3 takes/return.mp4 --start 58 --note "已看清双方收手"
python _lib/studio.py . production --spec out/roll/jobs.json picture --size 640 360 --out out/roll/edit.mp4
```

也可以用 `--match 事件名 原片帧` 代替 `--start`。例如镜内 F6 过线，原片 F50 才过线，入点就是 F44。多个 `--match` 要求结果一致，偏差不同需换段或修改剪法。重名事件须核对原片后手工指定入点。单镜默认采纳计划入点，合拍要求逐镜提供实测入点或事件。余量是计划目标，收到不同长度的实际素材时以可完整覆盖的真实区间为准。

上面是真实合片入口。三镜共用一个文件时只允许互不重叠的正向区间。结构化四拍动作仍须 `action-form` 和填写后的 `--reviews`，接触和切点复算必须等于登记窗口。普通选片器仍拒绝重复文件。调整现有入点用 `revise JOB --match 事件名 原片帧 --note "复核依据"`，无需重新领取。遇到旧账本中裁掉已锁首帧的情况，`retrim` 保留原片与次数，改好入点再继续。

## 回片帧率或画幅不同

```sh
python _lib/studio.py P production ingest raw/take.mp4 --from-fps 16 --fps 24 --size 640 360 --pin 0 30 60 --out out/native.mp4
```

显式转换生成一份静音入剪底片和 `native.ingest.json`。原始文件留在原处。不能用这条命令取得成片音轨。若要保持原始声音，可使用独立的对齐混音。原片要从零起、方形像素、实际恒定帧率，支持明确给出 `24000/1001` 之类的输入。检测到错报或不连续时间戳时中止。按原比例缩放，剩余空间留边。竖横转换需要主动构图时继续使用[保护框](FRAMING.md)。

按真实时长向下取整到完整输出帧。每个显示区间按中心采样，升帧时给剩余源帧保留位置，降帧时允许用 `--pin` 指定必须在画面中保留的原始帧。每个选中帧与原片显示区间须有交集，若两个关键姿势只能落在同一格则拒绝这组约束。只改变采样节奏，未合成新动作。高运动镜头仍可能有抖动或跳步。

`source_ordinals[j]` 可回到原片。每个 `pins` 项给出新片的连续区间。之后用 `--match` 要填新片中实测到的帧号。对上例的 61 帧原片，输出为 91 帧。单独保留 F30 是为了复看这个时刻，不能证明表演到位。

## 依据、复算与边界

[Google 的模式时长说明](https://docs.cloud.google.com/gemini/platform/models/veo/3-1-generate)区分一般与参考图模式。[字节跳动的多镜说明](https://seed.bytedance.com/en/blog/one-take-creation-flexible-referencing-introducing-seedance-2-5)描述分段调度的可能性。[CHIHIRO 的实作记录](https://note.com/chihirodesign/n/n5f59583c620d)同时涉及单条多镜和多条拼接。[CutCraft 预印本](https://arxiv.org/abs/2609.08275)记录自动切镜位置不稳定等问题。于是合拍需要显式声明，验收保留实测，制作端没有预设任何服务档案。[OpenTimelineIO 的区间说明](https://opentimelineio.readthedocs.io/en/latest/tutorials/time-ranges.html)与 [FFmpeg 的变帧率处理](https://ffmpeg.org/ffmpeg-filters.html#fps-1)分别用于区分素材、成片坐标，理解采样损失。

- [三组排练](STAGING.md)在 640×360 和 360×640 下都经过实际 Studio CLI，拿到连续三镜的上述 288 → 96 帧计划，三镜总长各 72 帧。另用 96 帧灰阶校准片在 F30、47、63 放标记，实测入点为 F14、40、58，合片解码命中 F16、33、49。
- 重用[上轮的 15 条公开无声回片](STAGE_DETECT.md)，共 972 个原始帧。它们的四种分辨率全部不等于 16:9，12 条帧率也不等于 24。转换为 640×360、24 fps 后 15 条均可按该时钟解码，1,596 帧的映射覆盖全部 972 个原始帧。每个输出帧与对应原片都按相同方法适配画幅，缩到 160×90 RGB 后逐通道计算平均绝对差，全部比与前后可用的邻帧比较更接近映射帧。均值 1.14，较近邻帧均值 14.69，范围 0–255。它们来自三条题目、五种生成器。这里比较的是技术保真，未收集新的观众判断。
- 在 `_lib` 目录执行 `python -m unittest test_capture test_cadence test_shot_roll test_stage_guides test_shot_events`。媒体扩展环境再执行 `python -m unittest test_take_ingest test_picture_workflow test_action_select`。涉及解码的命令需要 Pillow 和 FFmpeg 或 imageio-ffmpeg。真实三维预览、听审和模型结果仍需单独复看。
