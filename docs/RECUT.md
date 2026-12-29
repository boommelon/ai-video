# 按台词或镜号重剪

有一段画面要换，原有对白和时钟都要留，见[局部换画与延迟揭晓](INSERT_EDIT.md)。

想把结论挪到开头，先试一句对白的两个位置，或者从横版中挑一段再交给竖屏剪辑时，可直接用已经对齐的时间线。纯剪辑计划无需素材。带本地视频时可以同步裁出试剪画面、声音和独立字幕。原工程和制作队列不变。

## 跑一个可复现的例子

在仓库根目录运行。第一条列出台词、镜号与时间线摘要。第二条把第三句移到片头，第三条试剪对白。省略 `--out` 只打印结果。

```sh
python _lib/studio.py 010-whiteboard-euler recut
python _lib/studio.py 010-whiteboard-euler recut --cues c3 c1 c2
python _lib/studio.py b-vibe/b006-on-the-way recut --timeline timeline_plan_v2.json --cues L08_nav L01_chen
python _lib/studio.py b-vibe/b006-on-the-way recut --timeline timeline_plan_v2.json --shots S02a_lin_decline S01_entrance_chen
```

在 010 中，第 3 句保留原片 F300–343。它横跨两镜，切换仍发生在这句的第 3 帧。原片 F0–299 移到新版 F44 起。原来 1090 帧的讲解选出 344 帧，旧镜头再次出现时用镜号加原片起点区分，源位置保留在 `origin`。对白例中，按镜号移动的开伞事件从 F5 移至 F82。

## 输出一个独立版本

以下示例需要在 P 里自备对齐的时间线和原片。替换句号 ID 和从列表保存的 `timeline_sha256`。输入路径相对工程目录。目录不要与其他剪辑版本共用，已有同名文件会阻止输出。

```sh
python _lib/studio.py P recut --cues c3 c1 c2 --expect TIMELINE_SHA --out out/opening --video out/master.mp4
python _lib/studio.py P captions --timeline out/opening/timeline.json --layout portrait --out out/opening/portrait.vtt
python _lib/studio.py P edit-map --timeline out/opening/timeline.json
```

- 不加 `--video` 可以只导出 `timeline.json` 和有台词时的 `captions.vtt`。加了会输出 `recut.mp4`。所有文件通过检查后发布到本地目录，`recut.json` 记录来源、各段原片区间、输出起点及文件摘要。可选 `--expect` 用于阻止清单生成后台词或镜号悄悄改版。它不证明所给原片与台词在内容上匹配。
- 按 `--cues` 顺序剪，连续相邻的句子保留原有气口。每段保留包含整句的最小帧区间，首尾不足一帧的相邻声音用静音隔开。按 `--shots` 则完整保留镜头区间及其声音。选区切断其他台词、重复选择或两个不连续选区重用同一帧时，改为成组选取。所有段均按正向原速播放。
- 使用[扩展依赖](../README.md#扩展回归)。默认读项目标准的嵌入声音，要求视频和 48 kHz 立体声两条流，封装时钟连续且画面为方形像素、恒定帧率，长度与源时间线严格一致。可用 `--mix public/mix.wav` 指定单独的 48 kHz 双声道 WAV，或用 `--silent` 明确只做画面。带声音时每帧需对应整数个采样。解码临时文件占用约每分钟 23 MB PCM 空间，另计剪后音画。
- 拟音峰值 `foleyEvents` 和静音区间 `audioDrops` 按保留的音频范围平移，保留原有秒数精度、增益和叠层。跨剪点的静音只保留交集。提前入场的声音若对应画面已剪掉，原镜号记录在 `originShotId`。
- 输出的剪辑表供剪辑分析与字幕使用，保留画面事件帧和台词时码，不自动重建分集自定义组件、嘴形、逐字动画或分轨混音。烙进画面的字幕也会保留。旧逐字时码需要重新对齐。试剪会重编码，剪点处的环境声、呼吸、漏字、画面连贯性与响度仍需听审和复看。没有沿用原片的审批或发布资格。

## 依据和回归

[YouTube 对不同观看场景的说明](https://blog.youtube/news-and-events/neal-mohan-cannes-2025/)提示同一题材可能需要不同长度和开场。[Premiere 的文本剪辑](https://helpx.adobe.com/premiere/desktop/edit-projects/edit-video-using-text-based-editing/overview-of-text-based-editing.html)将选句映射回时间线。[斯坦福的对白驱动剪辑研究](https://graphics.stanford.edu/papers/roughcut/)把表演和剧本逐行对齐。[OpenTimelineIO](https://opentimelineio.readthedocs.io/en/latest/tutorials/time-ranges.html)区分素材和时间线坐标。本实现使用已有台词时码和作者指定的选择顺序。没有自动转写、人物语义判断、多机位择优或平台效果预测。

`python _lib/test_recut.py` 覆盖仓库 20 份时间线与分镜，包含旧逐词解说格式、普通解说、对白和无对白分镜。旧格式按 [tl.ts](../003-hallucination/src/tl.ts) 的 30 fps、提前 0.25 秒入场和片尾 2.5 秒处理，整句口播与逐字高亮效果分开。

`python _lib/test_recut_media.py` 使用 24 fps 六帧明度标记与两声道独立噪声脉冲。重排后画面顺序为原片 F4、F5、F0、F1。外部和内嵌音轨两条路径都解码校验右声道与左声道脉冲分别落在第 1000、5000 个采样附近，容差 150 个采样。少一采样的外部声音和短一帧的画面会被拒绝。
