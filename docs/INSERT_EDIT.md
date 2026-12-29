# 只换画面，保留原声和字幕

一整句台词从 F12 说到 F59，中间两处画面坏了。按镜号删会切断台词，按句抽取只剩 48 帧。用 Studio 的 `recut --inserts` 可以保留全部 72 帧的时钟，只换其中 16 帧。也可以只修一帧。

## 手剪一段

在工程 P 内准备 `src/timeline.json`、对齐全片的 `master.mp4` 和备片 `take.mp4`。先用 `edit-map` 找到动作在时间线上的帧号和事件名，再逐帧找到备片对应动作。下面把备片 F13 的触点放到主片 F32。把这份文件存为 P 下的 `fix.json`。

```json
{
  "fps": 24,
  "inserts": [
    {"file": "take.mp4", "event": "contact", "frame": 32, "source_frame": 13, "before": 10, "after": 5}
  ]
}
```

在仓库根目录执行。所有输入输出参数相对 P，备片路径也相对 P。非默认时间线给每条命令加同一个 `--timeline`。

```sh
python _lib/studio.py P edit-map
python _lib/studio.py P recut --inserts fix.json
python _lib/studio.py P recut --inserts fix.json --video master.mp4
python _lib/studio.py P recut --inserts fix.json --video master.mp4 --expect-plan PLAN_SHA --out out/fixed
```

- 不带 `--video` 可以先做纸面剪辑。已有备片会核对摘要，文件未到且未填摘要时按声明规划，可填 `source_frames` 限制源长度。未声明长度时无法判断源尾是否够用。只加 `--out` 可保存计划与字幕。
- 带 `--video` 但不加 `--out` 会实查本地素材和时钟，不编码。将这次输出的 `plan_sha256` 换入最后一条命令中的 `PLAN_SHA`，保持声画选项相同。可省略 `--expect-plan` 直接导出。也可用 `--expect` 或规格顶层的 `timeline_sha256` 单独锁时间线，每条备片的 `sha256` 锁文件内容。
- 用 `event` 或 `frame` 选锚。两项都写就校验事件位置。重名事件加 `shot` 指明镜号，仍有歧义则只写帧号。事件来自 `edit-map`，沿用它的取整。帧从 0 开始，`frame` 和 `source_frame` 也接受同帧率、从零起算的非丢帧时码，如 F32 写作 `"00:00:01:08"`。
- `before` 和 `after` 各自不含锚帧，均填 0 就只换锚帧。所有区间含起点、不含终点。例中输出 `[22,38)` 取源 `[3,19)`，F38 立即接回主片 F38。输出帧加上 `source_frame - frame` 就是源帧。
- 数组可加多段，按输出起点排序，不能重叠。允许同一备片多次入画，各次源段必须依次前进且不重放。文件改名或复制后仍按内容摘要识别，不能把主片副本当备片。重新编码产生不同摘要，工具无法识别其中的画面重复。
- `--inserts` 与 [按句或镜号重剪](RECUT.md) 互斥。换回原版直接用原工程，需要改切点时另选一个输出目录。

## 选择观众何时看见结果

假定主片在 F32 开始持续显示亮灯，备片只显示开关动作。听响就看见灯亮用 `sync`，先看开关、稍后看灯用 `delay`。在 P 下保存 `sync.json`，再复制为 `delay.json`，只改 `mode`。

```json
{
  "fps": 24,
  "reveal": {
    "file": "take.mp4", "event": "contact", "source_frame": 13,
    "mode": "sync", "window": [22, 44], "bad": [[22, 27], [36, 38]],
    "min_insert": 8, "min_gap": 6, "visible": 4
  }
}
```

```sh
python _lib/studio.py P recut --inserts sync.json --video master.mp4 --mix mix.wav --out out/sync
python _lib/studio.py P recut --inserts delay.json --video master.mp4 --mix mix.wav --out out/delay
```

`window` 限定能改的范围，`bad` 是必须盖住的坏段。每段备片至少 `min_insert` 帧，两段备片之间至少留 `min_gap` 帧主片，默认均为 1。结果首次出现后要在窗口内连续保留至少 `visible` 帧主片。延迟版从事件帧起连续遮住结果，至少遮 `min_delay` 帧，默认 1。若需精确指定切回帧，用手剪数组。

| 模式 | 换掉的输出帧 | 取用的备片帧 | 首见结果 | 至少看满 6 帧时 |
|---|---|---|---|---|
| 同步 | [22,30) 和 [36,44) | [3,11) 和 [17,25) | F32 | F36 已坏，无解 |
| 延迟 | [22,38) | [3,19) | F38 | 可行，连续看到 F43 |

规划器按窗口逐帧做动态规划，分别记录主片、普通插镜和仍在遮住结果的插镜。切入时一次满足最短停留，之后逐帧延长。先最少替换帧，再最少切换，平手选较早揭晓。用坏帧前缀计数检查能否回切，时间和空间随窗口帧数及坏段数线性增长。无解时保留原片，按冲突帧、源长度和窗口检查条件。两种方案共用手剪的原速取段与合片路径。

每份自动规划只处理一个窗口、一条备片、一个动作对应点。其他区域可把计划中的多段来源换算成手剪数组再合并。作者需确认主片何时能看清结果、备片是否泄露答案，以及台词或字幕会不会提前揭晓。程序不推断这些语义。

## 画面帧和声音时刻各走哪一边

切点前一瞬可能已经听到锁扣，画面里的扣合却要到下一镜才出现。24 fps 下，0.99 秒的声音在 A 镜，按最近帧取的画面锚在 B 镜 F24。按镜号把 ABC 重排成 ACB，声轨和它的说明仍在 0.99 秒，视觉锚随 B 移至 F48。只剪出 B，不能给本段添加没响过的锁扣声。

- 按镜或按句重排时，`events` 继续绑定显示帧，`sound_events` 保存实际留下的命名声音秒数。已有声音说明仍用 `{"event":"lock","duration_s":0.2,"text":"咔哒"}`。字幕先查独立声音表。旧输入没有该表时仍读 `events`。纯画面替换不改原表。
- 已有 A 线 `camera_sheet` 与 `cue.camera` 的 `clip` 可选填 `src_start_frame`。双屏 `left_clip`、`right_clip` 可分别填 `left_start_frame` 和 `right_start_frame`，允许左右同时对比同一份素材的不同时间。留空保留原有播放方式。指定入点会按原生帧率检查时钟和长度。30 fps 校准片中 F7 和 F126 的闪烁，分别从 F3 和 F119 起播，左右画面在 F4 和 F7 看到标记。

## 回读与复查

- 默认使用主片内嵌的 48 kHz 双声道声音，沿用原有双流时钟检查。内嵌 AAC 直接复制，其他合规音轨经 PCM 编为 AAC。也可以加 `--mix mix.wav` 换成对齐全片的 48 kHz 双声道 WAV，或用 `--silent` 明确静音。备片声音不参与。带声音时每帧须对应整数个采样。
- 主片与备片须从零起、方形像素、相同画幅比例和相同恒定帧率。主片尺寸为偶数，长度与时间线一致。生产选帧器按原生帧正向读取，画面重新编码，未替换区保留源帧顺序，像素可能有压缩差异。
- `timeline.json` 保留原剧情分镜、事件、台词、拟音与静音区间，有台词时另写 `captions.vtt`。它们与试剪视频 `recut.mp4` 同步。烙在旧画面上的字会随被换掉的画面消失，建议用干净底片和独立字幕。不会重建分集组件或逐字动画。
- 实际画面切点看 `recut.json` 的 `picture`。每段列出输出起止、文件与源起止，插镜另有 `anchor`。按文件名查 `inputs` 的 SHA-256，按 `outputs` 复核导出物。声音来源看 `audio`，整段时钟看 `spans`。所有文件一批暂存，输入变化或目标已存在时停止，不覆盖旧版。

## 复现证据

在仓库根目录运行。媒体测试用已有扩展依赖、临时生成的灰阶帧标记、开关和灯的状态位、无音乐噪声与脉冲。原工程只读取时间线。

```sh
cd _lib
python -X utf8 -m unittest test_insert_edit test_insert_edit_media test_recut test_recut_media
```

- 24 fps 横屏校准片故意从源 F0 开始取，触点落到 F35，晚 125 毫秒。改从 F3 开始后触点在 F32。跨切点的整句字幕保持 F12 至 F59，双声道有效长度 144000 个采样，峰值分别在 64000 和 46000。逐帧比较连续噪声与输入，检查切点附近是否漏音或错位。
- 竖屏两版均解码核查全部 72 帧的来源、坏帧、触点和亮灯状态。两版坏帧均清零，首次亮灯如上表，抽出的 AAC 与主片逐字节一致。另用 200 组八帧窗口穷举每组 256 种切换序列，核对可行性及排序。
- 30 fps 校准画面套用 010 的 1090 帧讲解时间线和 B006 的 1789 帧对白时间线。实测跨镜 F302 与事件 F5 分别对齐采样 483200 和 8000。回读的编辑表和 WebVTT 与原时钟一致。旧逐字解说格式另做无媒体导出验证。
- 以上为自动验证。未渲染分集，未做成片听审、观众理解实验或交付响度验收。

[Final Cut Pro 多机位剪辑](https://support.apple.com/en-my/guide/final-cut-pro/ver23c76c9c/mac)提供了独立切换画面并保留原机位声音的操作参考。[斯坦福对白剪辑研究](https://graphics.stanford.edu/papers/roughcut/)展示了如何组合作者指定的剪辑习惯。这里用明确的帧区间和可见时间表达选择。


切点和同源双屏的测试入口为 `python _lib/test_recut_events.py`、`python _lib/test_camera_footage.py`。24、25、30、60 fps 各测切点前 1–40 毫秒，160 例中重剪后的声音说明与拟音峰值保持一致。该测试验证时码，未验证真人感知。
