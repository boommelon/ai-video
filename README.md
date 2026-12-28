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

检查脚本调用仓库内的五组测试，覆盖项目入口、热点数据解析、剧本审核、工作流和双画面时钟。它只使用 Python 和 Node.js 的标准库，无需安装依赖、登录或下载媒体。最后一组检查会对照 [B008](b-vibe/b008-learn/) 两套画面的 450 帧状态。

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
