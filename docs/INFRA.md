# 共享制作流程与返工边界

现在可以从两类输入开始。已有分镜用 `board`，解说、对白、按帧切片或 Vibe 节拍表用 `timeline`。制作记录归项目，生成方式归镜头。机位、叠层、配音、字幕和封面能分别改动。已有工程不会自动切换制作方式。

需要分开生成时长和剪辑时长时，参见[回片取段与合拍](CAPTURE.md)。需要让运动参考随表演改变时，参见[逐镜引导](STAGE_GUIDES.md)。

## 从已有素材继续

| 需要 | 入口 | 审核与复用 |
| --- | --- | --- |
| 收到已审预演，想调中间一镜 | [预演交接](VIBE_BRIDGE.md) | 送审时保留文件和清单两项摘要。旧回执重新审核后再交接。试剪独立保留原片。 |
| 台词顺序变了 | [按句重剪](RECUT.md) | 原速同步移动声音、画面和字幕，不消耗生成次数。 |
| 横转竖后运动主体出界 | [跟踪取景](FRAMING.md) | 每镜给一次初始框，遇到遮挡或相似细节先停下来标注。 |
| 对白太长或与音效冲突 | [字幕分页](CAPTIONS.md) | 保留原句时码，报告哪些分页用了估时、哪些页面可能来不及读。 |

## 为什么先拆这几处

| 观察依据 | 原流程的缺口 | 选择、成本与适用范围 |
| --- | --- | --- |
| [中国网络视听节目服务协会转述《短视频蓝皮书》](https://www.cnsa.cn/art/2026/3/15/art_1955_48585.html)列出 2024 年底全国日上线短视频突破 1.3 亿条，另提及短纪录、微综艺等形态。[YouTube 留存说明](https://support.google.com/youtube/answer/12942217)提示，重看也可能由没看懂引起。 | 供给规模无法说明某个项目需要更多候选。播放变化与剪辑版本没有对应关系。 | 优先降低修改一次的成本。按版本、帧区间关联观众数据，保留跨切点歧义。没有真实用户实验，不能据此声称完播率上升。 |
| [Google Flow](https://blog.google/innovation-and-ai/products/google-flow-veo-ai-filmmaking-tool/)分开处理重复使用的主体、场景和机位。[Seedance 2.0](https://seed.bytedance.com/en/blog/seedance-2-0-official-launch)描述了多模态参考。[Veo 模型说明](https://docs.cloud.google.com/gemini/platform/models/veo/3-1-generate)与 [Runway 输入说明](https://docs.dev.runwayml.com/assets/inputs/)按模式约束输入。 | 只看模型名字与提示词，难以知道参考、时长、首尾帧能否同时兑现。 | [能力表](GENERATION_PLAN.md)按具体模式和版本登记。参考文件、角色、上限和冲突可追踪。需要接入方实测后填表，厂商演示不等于可用性保证。 |
| [T2V-CompBench](https://openaccess.thecvf.com/content/CVPR2025/papers/Sun_T2V-CompBench_A_Comprehensive_Benchmark_for_Compositional_Text-to-video_Generation_CVPR_2025_paper.pdf)分测属性绑定、动作绑定、物体交互等项。[VBench 2.0](https://arxiv.org/abs/2503.21755)区分可控性、物理与常识。[Motion Prompting](https://openaccess.thecvf.com/content/CVPR2025/papers/Geng_Motion_Prompting_Controlling_Video_Generation_with_Motion_Trajectories_CVPR_2025_paper.pdf)用轨迹表达运动约束。 | 画风稳定仍可能做错动作。改镜头焦距不能直接解决身份错位。 | 返工原因决定需要变动的输入。动作片保留人工观测接触与受力，支持修入点。轨迹可交给有能力的后端，软件本身没有训练视频模型或推断真实物理。 |
| [Runway Edit Studio](https://help.runwayml.com/hc/en-us/articles/51683104370451-Creating-with-Edit-Studio)以现有镜头为修改对象。[OpenUSD](https://openusd.org/dev/glossary.html)将引用、时间偏移与叠加组合分开。 | 细小标签、图形位置或品牌标识变化会牵连底片。 | 透明层固定到镜内显示帧，在裁切后按目标像素合成。可保证已有标识不再由模型重绘。透视、遮挡、跟随手部的贴图仍需专门跟踪。 |
| [OpenCue](https://docs.opencue.io/docs/concepts/glossary/)区分层与帧的依赖。[Temporal](https://docs.temporal.io/activities)提醒重试要避免重复副作用。 | 旧镜头的执行中状态和失败信息无法被其他制作入口利用。 | 本地 SQLite 事务保留领取、请求快照与失败原因。等待关系由作者声明。只承诺共用同一项目库的进程互斥，跨机器复制数据库会形成两份独立队列。 |
| [OpenTimelineIO](https://opentimelineio.readthedocs.io/en/latest/tutorials/architecture.html)分离媒资和剪辑时间。[Stanford 对白剪辑研究](https://graphics.stanford.edu/papers/roughcut/)探索从多条表演中重剪。[AutoFlip](https://research.google/blog/autoflip-an-open-source-framework-for-intelligent-video-reframing/)整镜求取景路径。 | 早期插片固定采样会错过单帧信息。只按画面中心裁竖屏会丢掉边缘文字和动作。 | 区分源片入点、镜内帧和全片帧。以保护框和安全区约束取景，必要时牺牲满屏。关键框由作者提供，未覆盖的物体没有入画保证。 |
| [Premiere 自动闪避](https://helpx.adobe.com/premiere/desktop/add-audio-effects/adjust-volume-and-levels/automatically-duck-audio.html)按对白调节背景。[W3C 字幕说明](https://www.w3.org/WAI/WCAG22/Understanding/captions-prerecorded.html)包括理解内容所需的非言语声音。 | 旁白、音乐、字幕、审片回执共用文件名，换源或静音后可能继续使用旧附件。 | 语音按句复用，背景有预降、保持和释放，音效说明绑定事件，交付看实际文件版本。阈值和文字表达仍需听审。 |

以上链接用于解释工程取舍。本仓库未引入这些服务的 SDK，也没有跑厂商横评。比较实际效果时应固定参考、任务难度与时长，记录每个原因的首次可用率、实际请求次数、返工耗时和人工盲评。领取次数包含离线任务，不能折算成真实费用。

## 从现有工程开始

下文的 `P` 是工程目录。所有生产输入和输出路径相对该目录，原片、角色参考、任务文件与审片记录应存放在本地。只读的 `plan` 不创建队列。初始化不会覆盖旧配置。

```sh
python _lib/studio.py P production init --board shotlist.json
# 或从横屏时间线初始化
python _lib/studio.py P production init --timeline src/timeline.json --aspect 16:9
python _lib/studio.py P production plan
```

结构化动作、参考图和锚点必须走原始 `board`，避免在转换时丢失。带已选原片的分镜请取选片前的版本。纯剪辑时间线导入保留场景参数和镜内事件，字幕、对白文本改字不会触发重做底片。需要口型同步时，应将对应声音登记为生成参考。时间线缺少动作描述的镜头要填 `prompt`。缺省镜号按顺序生成，后续可能插镜时应先赋稳定 ID。

`init` 只填镜号和可编辑的领取上限。初始每镜两次，全项目两倍镜数。可在 `limits` 中改动或移除上限。接入者必须指定后端。下面展示一个有源文件的本地程序化工程配置，能力表仅作示例。用项目内真实入口或自包含包替换文件名和镜号。

```json
{
  "board":"shotlist.json",
  "backends":{"local":{"revision":"1","fps":[24],"aspects":["16:9"],"controls":["source","camera"],"required":["source"]}},
  "assets":{
    "renderer":{"file":"src/index.js","role":"source"},
    "unit":{"file":"assets/unit.png","role":"overlay"}
  },
  "shots":{
    "a":{"backend":"local","refs":["renderer"],"controls":{"camera":"fixed"}},
    "b":{"backend":"local","refs":["renderer"]}
  },
  "depends_on":{"b":["a"]},
  "post_layers":{"b":[{"asset":"unit","frame":4,"end_frame_exclusive":9,"x":0.5,"y":0.4}]},
  "limits":{"total":4,"per_shot":2}
}
```

后期层只用单张 RGBA 图，中心为目标画幅比例，保持图片本身像素尺寸。上例中图层仅显示在第二镜 F4 至 F8。画幅不够会报错。后端原生叠层另用 `shots.<id>.overlays`，会进入生成请求。程序化多文件依赖要逐项登记或固定为一个包。

## 领取、修正与复用

```sh
python _lib/studio.py P production claim a
python _lib/studio.py P production history
python _lib/studio.py P production accept JOB_ID takes/a.mp4 --start 2 --note "F2 起保留完整动作"
python _lib/studio.py P production revise JOB_ID --start 3 --note "对准实际接触帧"
```

`claim` 返回唯一任务号及制作请求，**不会调用模型或启动付费任务**。用本地制作器或已获授权的外部执行器完成后再登记。重新打开项目可以从 history 找回请求，避免进程中断后重复提交。真实执行器也应使用任务号去重。队列在 `.production/jobs.sqlite3` 中，含本地路径、文本与审片记录，默认被 Git 忽略。不同配置指向同一项目时共用镜号和次数。

| 状态 | 后续处理 |
| --- | --- |
| ready | 此镜可领取。顶层 ready 表示所有底片已登记、没有已知后期缺项。结构化动作仍要填审表。 |
| active / superseded | 已领取或任务输入已变化。不要重新发送。先在原执行器确认结果，旧回执不能替换新版本。 |
| blocked | 修正能力表、缺失参考、身份不一致，或等依赖镜头有可复用的原片。 |
| revise | 查看失败观察和修复建议。同一类问题需要改变对应输入。仅更换种子不会解除。 |
| reuse / restore | 保留已选内容。源片原位被换掉时先恢复；确认需要重做时可撤回。 |
| limit | 达到主动设置的领取上限，核实消耗和原因后再决定是否改动配置。 |

未完成任务用 `production fail JOB_ID identity --note "角色外套变色"`。已登记素材用 `production revise JOB_ID --reason identity --note "角色外套变色"`。也可选择 motion、framing、timing 或 content。只在确认原任务已停止或未送达后使用 transport。任务不会自动超时重领。规则能验证输入是否变化，无法判断理由真假、识别所有提示词同义改写或保证修复成功。

项目启动后先看 `plan`。上游的原片摘要、入点和终点进入下游请求。若只把前一镜加长，其他独立镜头可以平移复用。已登记原片保留独立审片要求。验收时解码实际帧序、画幅、时间戳与长度，短片不会补尾帧。原片入点可调整且不消耗领取次数。所有帧区间均含起点、不含终点。

## 合片与交付

```sh
# 所有镜头已有可用素材后，结构化动作镜先生成空白审表
python _lib/studio.py P production action-form --out review.json
# 据实填写后再绑定。无结构化动作时省略 --reviews
python _lib/studio.py P production conform --reviews review.json --out selected.json
python _lib/studio.py P production picture --reviews review.json --size 1920 1080 --out public/base.mp4
# 同一组横屏底片，按手工标出的主体和文字区再制竖屏
python _lib/studio.py P production picture --reviews review.json --regions regions.json --size 1080 1920 --out public/vertical.mp4
```

- `conform` 生成可再检查的分镜。结构化动作由[已有选片器](../_lib/ACTION_BOARD.md)复算镜内接触点、进出姿势和相邻镜匹配。审表绑定整个动作计划，剪点改动后应按新计划核对。若真实接触帧和计划有偏移，核对原片后用 `revise --start` 修正。程序不会用计划帧代填观察。
- `picture` 从原片按显示帧取段，合成无声画面和同名 `.picture.json`。可直接执行，无需读取前一步导出的 JSON。重复写入需显式 `--replace`，且原输出必须匹配已有回执。源片有变速帧率、非方形像素或不足长时，先在剪辑环境处理。原片音轨不自动带入。
- [构图](FRAMING.md)支持逐帧框或少量关键框。横转竖要求输入素材共用源尺寸和原帧率。切点由选片结果决定。构图失败时修改框、留边策略或镜头切点。构图发生在底片登记之后，不会触发模型领取。
- 下例为 `episode.json` 顶层字段。横版未用 `regions` 时移除该字段。没有结构化动作时移除 `reviews`。保留原有 `id`、`width`、`height`、`fps` 等设置，需匹配合片。

```json
{
  "production": {
    "mode": "direct", "spec": "production.json", "picture":"public/vertical.mp4",
    "regions":"regions.json", "reviews":"review.json"
  }
}
```

默认 `direct` 让 `studio.py P render` 直接接收底片，无需 Remotion 入口。它支持独立的 `src/timeline.json`，按 `hasAudio` 和相对 public 的 `audioFile` 挂接 48 kHz 双声道 WAV，复用 Canvas 的响度处理与封装时钟检查。超长裁掉，短音轨停止，不填末尾静音。无音频时保留无声画面，此状态仍可能无法通过有声交付的验收。切勿把旧 A 线 `camera:true` 和 direct 合用。

显式 `mode: "composition"` 保留已有 Remotion 入口，项目须在合成代码里实际引用对应的 `staticFile("vertical.mp4")`。Studio 能校验输入文件、合片记录、最终渲染和审计记录，无法证明自定义组件把文件画在了正确的位置。没有 `episode.production` 的旧工程保持原渲染路径。

`next`、`render`、`audit` 与草稿预检会核对启用后的制作状态。用新底片接管旧工程时，即使旧 MP4 在目录里仍需生成当前渲染回执。实际审计在两版输出上执行，预览和母版分别要求通过。新封面回执绑定底图与各平台实际输出。队列、图片与音频回执是技术证据，不能代表审美认可或外发授权。

## 一条剪辑时间线，多种用途

```sh
python _lib/studio.py P edit-map --timeline src/timeline.json --compare previous.json
python _lib/studio.py P edit-map --timeline src/timeline.json --states states.json --retention buckets.json
python _lib/studio.py P captions --timeline src/timeline.json --sounds sounds.json --out out/captions.vtt
```

- `edit-map` 接受 `segments`、`cuts`、带时码或帧边界的 `shots`、Vibe 分镜节拍。镜号用于对照平移、时长变化、镜内事件、文字和字幕时机。旧 003 的逐词格式按原工程时钟还原为整句和场景。A 线场景用实际首次显示帧，Vibe 预览逐镜取整，常规秒数分镜按累计边界取整。
- 连续性记录如 `{"a":{"位置":{"in":"左","out":"左"}},"c":{"位置":{"in":"右","reason":"已过街"}}}`。中间的空镜不清除已知状态。未说明的差异会指向两侧帧，作者仍需判断是否合理。
- 本地观看数据格式为 `{"timeline_sha256":"上一步返回的摘要","buckets":[{"start":0,"end":30,"ratio":1.05}]}`。帧区间必须有序且不重叠。根据 [YouTube 指标定义](https://developers.google.com/youtube/analytics/metrics)，存在重看时相对播放量可能高于 1。跨镜保留所有候选镜号，缺段不插值，换版拒绝套用旧数据。未自动抓取任何平台数据。
- 字幕沿用 `cues`、`subtitles` 或 `dialogue`。可选音效表如 `[{"event":"click","duration_s":0.4,"text":"按键声"}]`，引用时间线 `events.click`。也可显式写秒数 `t0,t1,text`。输出为独立 WebVTT，播放器或平台需另行加载。
- [语音批次](SPEECH_BATCH.md)支持同表演复用、按句重做。只改一句时保留未变 WAV，重新对齐和混音。用 `audio.ducking` 调整 `attack_ms`、`hold_ms`、`release_ms` 和 `threshold`，用 `audio.duck_depth` 设深度。专用分集脚本可直接调用 `dialogue_duck.background_gain`。
- Remotion 静帧共享浏览器和打包，带自定义配置的项目保留 CLI 路径。镜头导出检查取实际视频帧，包含首末帧。A 线插片依据实际剪辑表抽样，渲染检查图与草稿分开记录。八个抽样位置不能覆盖所有短暂事件。

## 可重复的差异

| 复现条件 | 过去可能发生 | 本轮验证和范围 |
| --- | --- | --- |
| 两个进程同时取同一镜，或旧任务延迟回来 | 重复提交，迟到结果覆盖 | 本地只有一个活动任务，已关闭任务回执被拒绝。见 [队列测试](../_lib/test_production.py)。 |
| 同一素材入点改变一帧 | 依赖镜头接到旧姿势 | 改入点不计新任务，依赖镜头重新取上游区间。独立镜头仍复用。 |
| 横版改竖版，再挪动一个单帧标记 | 重新生成或直接居中裁，漏掉边缘 | [实际命令测试](../_lib/test_picture_workflow.py)登记两段校准素材，叠层改版及竖版输出后仍只有两次领取。[像素测试](../_lib/test_production_media.py)解码检查保护框和叠层生效帧。 |
| 插片事件在原片 F7 与 F126 | 低频抽样或四秒截断会漏事件 | [相机测试](../_lib/test_camera_footage.py)按 30 fps 在 F6 插入，两次事件分别落在输出 F13 和 F132。 |
| 语音传输截断、改稿或审计中换源 | 残缺文件、错版回执进入下游 | [语音](../_lib/test_speech_batch.py)用本地传输替身。[交付](../_lib/test_studio_delivery.py)用临时文件复现换源、失效及回滚，未操作真实账号。 |

运行 `python tools/check.py` 可做标准库检查。在[扩展依赖](../CONTRIBUTING.md)环境中运行 `python tools/check.py --extended` 加入临时校准素材和本地编解码。测试不产生可发布作品。没有联网推理、真实音色与最终观众数据时，不能据此推断模型的有效成片率。

## 恢复与审片失败时

- Canvas 的 `resume` 只补缺。缺审计时若已有母版、预览或将写入的其他交付物，先停止。即使另一进程在编码期间新建交付文件，恢复也不能替换它。检查旧文件后再决定是否显式重建。详见[恢复说明](TECH_TOOLS.md#canvas-中断恢复)。
- Studio 初始化的工程须有匹配的整片渲染回执。编码、抽帧或保存失败后，孤立 MP4 不会让 `next`、直接审计或草稿预检跳过渲染。独立导入且从未由 Studio 管理渲染的旧母版仍可单独审计。
- 普通视觉审片要求抽到所有指定帧。先按实际画面计数，按显示帧序抽取并记录原时间戳。过短的素材需调小 `--frames`。任意步骤失败时不发布本次拼图与报告。旧文件如存在，仍是一套旧结果。核对 `visual_review.json` 的 `video_sha256`、`timeline_sha256` 与 `sheet_sha256` 后再使用。Studio 和动作审片也按原始帧序抽图，时钟与计划不符会停止。

### 重混及失败恢复

`audio` 遇到已有外部剪辑或队列引用的时间线时，保留镜号、边界、字幕及事件，核对画面时钟和混音覆盖。两方都改了分段、字幕或重音并发生冲突时先核对原剪辑。已登记的 Studio 音源、增益或旁白发生变化后，按 `next` 重新制作，再复核当前母版与预览。没有 Studio 记录的手工母版仍可独立审计。

文件分组提交失败会逐项恢复。若文件锁阻止恢复，先关闭占用程序，按报错中的原件路径找回旧版并复核整组。不要清空 `.recovery-*`。单个文件替换是原子的，多文件提交不保证断电恢复或多个覆盖任务互斥。
