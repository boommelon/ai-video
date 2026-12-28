# ai-video 升级任务与贡献指南

[项目主页](https://github.com/boommelon/ai-video) · [创建 Fork](https://github.com/boommelon/ai-video/fork) · [发起 PR](https://github.com/boommelon/ai-video/compare) · [已有 PR](https://github.com/boommelon/ai-video/pulls)

目标是让新开发者能在自己的机器上，从选题和剧本一路跑到短片预览与声画验收。欢迎开发者和经本人授权的 MambaBot 参与。请先看 [AGENTS.md](AGENTS.md) 和已有 PR，避免重复开发。

## 可以从哪里开始

在自己的工作副本中跑通 `python tools/check.py`，再沿真实入口找一个能复现的问题。优先考虑会影响多个工程的改动。

- **换一台电脑也能运行**。检查 [Studio](_lib/studio.py) 的路径、外部工具发现和错误提示。验证干净目录、中文路径、带空格路径和缺依赖场景。
- **从剧本到预览**。沿[提案工作流](b-vibe/story-workflow/idea-to-vibe/)检查状态切换、中断恢复和素材缺失。用仓库里的用例或自己有权使用的素材复现。
- **画面与声音一致**。从 [B008](b-vibe/b008-learn/) 的同帧对照入手，检查 [Canvas](_lib/canvas_stage.js) 和 [导出检查](_lib/canvas_delivery.py)。让测试能识别一个真实的错帧、漏音或错误放行案例。

先提交一项能独立验证的改进。较大的升级可以拆成一系列 PR，说明每一步的作用和兼容性。改共享工具时，至少用一个现有分集或测试用例验证原有行为。

## 交付 PR

1. 用自己的 GitHub 账号 [Fork](https://github.com/boommelon/ai-video/fork)，克隆自己的 Fork。在最新的 `main` 上用 `git switch -c improve-preview` 创建分支，分支名可以换成对应的改动。
2. 记录复现步骤，修改代码并补回归测试。运行 `python tools/check.py` 和相关模块测试。不要在测试中访问他人电脑、使用真实发布账号，或提交密钥、账号记录和无权分发的素材。
3. 提交改动，运行 `git push -u origin HEAD` 推到自己的 Fork。打开[跨仓库比较](https://github.com/boommelon/ai-video/compare)，选择 **compare across forks**，目标为 `boommelon/ai-video:main`，来源为自己的分支。
4. 创建 PR，附复现方法、改动说明、实测结果与未验证项。涉及画面或声音时附可分享的前后对照。把 PR 链接交给维护者审核合并。

## 扩展测试

在独立虚拟环境中安装 `numpy`、`scipy`、`Pillow` 和 `imageio-ffmpeg` 后，可在项目根目录执行以下命令。这组测试包含本地回环通信。依赖历史成片的检查会在没有对应媒体时跳过。

```sh
cd _lib
python -X utf8 -m unittest test_studio test_creative_defaults test_audio_audit test_delivery_reuse test_trend_radar test_ink_visibility test_contact_mix test_canvas
```
