# ai-video

用代码制作视频的 Python 和 JavaScript 工程。A 线用 Remotion 做横屏讲解，B 线以竖屏短片为主。两条线共用镜头、音频、时间轴和导出工具。

**[开发任务与提 PR 说明](CONTRIBUTING.md)** · [Fork 到自己的账号](https://github.com/boommelon/ai-video/fork) · [查看已有 PR](https://github.com/boommelon/ai-video/pulls)

[动作与镜头工作台](docs/STAGING.md) · [同类作品与作者拆解](docs/staging/CREATORS.md) · [真人动作时序实测](docs/staging/TIMING.md) · [AI 回片对照](docs/STAGE_DETECT.md)

[动作研究台、九张分析表与实操手册](docs/staging/research/README.md) · [跨平台案例](docs/staging/CrossPlatform.md) · [选工具和写提示词](docs/staging/ToolChoices.md) · [返工复盘](docs/staging/RehearsalLessons.md)

## 跑通第一组检查

准备 Python 3.11 或以上版本和 Node.js 22 或以上版本。在终端执行以下命令。Windows 也可以用 `py -3` 启动 Python。

```sh
git clone https://github.com/boommelon/ai-video.git
cd ai-video
python tools/check.py
```

默认运行离线检查，只需 Python 与 Node.js 标准库。覆盖工程入口、热点解析、缓存、动作分镜、剧本、预览恢复，以及 [B008](b-vibe/b008-learn/) 双画面 450 帧、悟空 02 的 192 帧机位和悟空 03 两版的 438 帧选帧逻辑。无需登录或下载媒体。

## 用同一场戏试不同结果

[顶住、后撤、松手和收回](docs/ACTING.md) · [逐镜运动参考](docs/STAGE_GUIDES.md) · [多镜合拍、回片转换与对准](docs/CAPTURE.md) · [事件和复用](docs/SHOT_EVENTS.md)

```sh
python _lib/studio.py . stage docs/staging/acting/refuse.json --drawings 40 --guides --out out/return
python _lib/studio.py . production --spec out/return/jobs.json init --board out/return/shotlist.json --guides out/return/guides.json --handles 0 0
```

先看 `out/return/guides/S02.svg` 和 S03 的持物变化，再在 jobs.json 里填写实际制作端的能力。所有生成与外发操作仍由使用者决定。

## 共享制作入口

[调研依据、迁移与命令](docs/INFRA.md) · [生成能力与参考](docs/GENERATION_PLAN.md) · [跨画幅构图](docs/FRAMING.md) · [语音批次](docs/SPEECH_BATCH.md)

[按台词或镜号重剪](docs/RECUT.md) · [从已审预演接入试剪](docs/VIBE_BRIDGE.md) · [横竖版字幕](docs/CAPTIONS.md)

已有工程可先只读查看剪辑。需要按镜头分工时再初始化制作配置，登记实际后端能力和素材。领取、退回、修正入点、合片均在本地执行，不自动调用生成服务。

```sh
python _lib/studio.py 010-whiteboard-euler edit-map --timeline src/timeline.json
python _lib/studio.py 010-whiteboard-euler recut --cues c3 c1 c2
python _lib/studio.py . production --help
```

## 动作与预览工具

- [实际动作对照](docs/ACTION_PRODUCTION.md#02-复测机位与动作)和[无配乐动作声](experiments/wukong-02/FOLEY.md)可用公开代码重现。
- [镜头选择和连排](_lib/ACTION_BOARD.md#从多个候选剪出一段能接上的交锋)根据人工标记找一组能接起来的候选，保留首尾和接触姿势。
- [三版对照](experiments/wukong-03/README.md)比较原剪辑、关闭特效、改变速度三种处理。需要自备原片。
- [Canvas 中断恢复](docs/TECH_TOOLS.md#canvas-中断恢复)核对实际场景和声音来源。历史成片请用原先的 verify 复验。

## 先排一场动作戏

[动漫交锋镜头制作与复盘](docs/ACTION_PRODUCTION.md)整理了观众研究、动画制作案例、生成工具和可复现的对照。下列三条命令可在没有原片、模型或浏览器的环境中试用。

```sh
python _lib/shotlist_gate.py --action-brief reference/MultiShot_VideoAgent/shotlist_example.json
python experiments/wukong-02/src/check.py
python experiments/wukong-03/src/short.py --plan --keep raw_s4 5
```

依次查看原创三镜交锋的拍摄提示、检查棍尖是否出框和贴掌、查看变速剪辑是否留下指定姿势。生成前的计划与原片核对分别进行。实渲、无特效预演、接触帧和导出复测见上文链接。

## 扩展回归

在独立的 Python 环境安装 `numpy scipy Pillow imageio-ffmpeg opencv-python-headless`，在 `_lib` 目录运行 `npm ci`。然后回到项目根目录。

- `python tools/check.py --extended` 加跑共享模块、实际 FFmpeg 错帧检查和合成素材的冲击特效对照。缺少历史成片、样本或曲库时对应检查会提示跳过。
- `python tools/check.py --full` 还导出 02 六个锚点的校准片、03 两个原剪辑和救帧版 1080×1920 校准片，并用 Remotion 实渲 8 秒粗片、返工其中一镜。预先装好 Chrome 或 Chromium，找不到时用环境变量 `CHROME_PATH` 指向本地可执行文件。需要允许创建目录链接。测试只在临时工作目录制作媒体，保留项目原件。

## 选一个入口

| 开发方向 | 源码 | 如何验证 |
| --- | --- | --- |
| 选题与剧本 | [工作流](b-vibe/story-workflow/idea-to-vibe/workflow.py)、[剧本审核](b-vibe/story-workflow/story_gate.py) | [用例](b-vibe/story-workflow/cases/) |
| 工程管理 | [Studio](_lib/studio.py)、[016 示例配置](016-why-ai-voice-sounds-robotic/episode.json) | [工程测试](_lib/test_studio.py) |
| 画面与镜头 | [Canvas 时钟](_lib/canvas_stage.js)、[React 组件](_lib/src/) | [Canvas 测试](_lib/test_canvas.py) |
| 声画对齐与交付 | [音频分析](_lib/audio_anatomy.py)、[双版导出](_lib/canvas_delivery.py) | [音频检查](_lib/test_audio_audit.py)、[交付测试](_lib/test_delivery_reuse.py) |

更多细节见[共享工具](_lib/README.md)、[技术速查](docs/TECH_TOOLS.md)和 [B 线说明](b-vibe/README.md)。

## 公开版范围

这里提供工具、测试、工作流和分集示例源码。原始素材、成片、音乐库、账号、研究样本和制作记录由各自的制作环境保管。历史脚本可能引用外部文件、Windows 路径或示例主机名。请先检查配置，再在自己的环境中运行。部分旧片需要另备素材、字体、FFmpeg 和浏览器才能完整渲染。

离线检查只验证代码行为。画面、声音和发布效果需要结合实际作品另行验证。
