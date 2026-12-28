# 技术速查

项目根目录使用 `python`。建工程和旧选项见 [共享工具](../_lib/README.md)。下列命令按需选用。

## 分镜与音频

双人动作可用[动作分镜](../_lib/ACTION_BOARD.md)标注攻方、受方、姿势和画面方向，已有分镜可以不填。用[交锋复盘](ACTION_PRODUCTION.md)里的 02 预演和 03 对照命令分别检查空间和剪辑。

`shotlist_gate.py --init` 输出空白表，`--example` 才填示例。默认不限镜长。未绑定源时间的分镜可用 `fps` 和每镜 `duration_s` 生成按帧对齐的新计划。

```bash
py=python
"$py" _lib/audio_anatomy.py snap groove.wav --plan shotlist.json --out synced.json
"$py" _lib/shotlist_gate.py --validate synced.json --strict
"$py" _lib/timeline_guard.py synced.json --strict
```

渲染器读取新计划的 `duration_frames`，保留画面总长。音频不够长或找不到可用瞬态会报错。`snap --durations 2.5,2.5` 仅用于诊断。原片已绑定源时间时，另用实际逐帧轨迹执行 `timeline_guard.py trace.json --strict`。仅有分镜无法验证实际播放速率。

- 波形与音频剪裁用 `audio_anatomy.py analyze` 和 `cut`，参数见各子命令的 `--help`。
- 配乐、口播和拟音按需查 `_lib/ace_step_pro.py`、`_lib/studio.py tts`、`../video-ops/bakeoff/sfx/`。在自有渲染机上执行推理、渲染和编码。

## 创意定稿后先复用

单片只写画面、动作和混音特有的逻辑。公共能力有缺口时改共享入口并加回归用例。Windows 工作副本保持工程与 `_lib` 相对位置，至少同步 `canvas_delivery.py`、`canvas_audio.py`、`audit_v3.py`、`media_tools.py`。Canvas 再带 `canvas_render.py` 和 `canvas_stage.js`，有源时间映射时带 `timeline_guard.py`。

| 已有输入 | 使用入口 |
|---|---|
| Canvas 场景与事件表 | [Batch](../_lib/canvas_render.py) 负责试图、导出、复验。可传 `tolerance_ms=15` 和 `reference=lambda i: ...`。单片保留剧情断言。 |
| 任意渲染器的 1080p 恒帧率画面、48 kHz 双声道 WAV | [export_cut](../_lib/canvas_delivery.py) 同时生成双版、听审 MP3 和测量记录。只需双版用 `export_pair` 或下方命令。 |
| 接触点与拟音、文字遮挡 | [contact_mix](../_lib/contact_mix.py) 按对象及接触序号混音，[ink_visibility](../_lib/ink_visibility.py) 按图层透明度检查可见性。 |

Windows 例子（帧数、帧率按本片填写，横屏加 `--landscape`）。导出默认保护已有文件，画面直接封装，音频只编码一次。预览和母版共享 AAC。旧版分别编码音频的作品用下方 `audit_v3` 复核。完整审计还依赖制作端的 `video-ops` 模块。公开版可运行 `canvas_delivery.py check` 复测新双版的时钟、声音和逐帧画面差异，不能据此标记完整审计通过。

```text
python _lib/canvas_delivery.py export out/master.mp4 out/preview.mp4 --video picture.mp4 --mix mix.wav --frames 216 --fps 24
python _lib/canvas_delivery.py check out/master.mp4 out/preview.mp4 --frames 216 --fps 24 --events proof/events.json --reference reviewed.wav
```

`--events` 读 `{"anchors":[24,48,72]}`，也可直接用 `--anchors 24 48 72`。只给离散瞬态填锚点。导出有锚点时默认对照混音输入，可显式传同一时钟的已听审参考。复验不传参考只查峰值时序。波形对照在每个锚点前后各 60 ms 内计算原波形和 0.25 ms 均值波形的相似度，邻近窗口以中点分界。最高相似度低于 0.70 时复查。它能查换段，不能判断音效含义、发现原混音中已有的错误或代替听审。重新配乐需要新的参考。

## 验收

```bash
py=python
"$py" _lib/audit_v3.py master.mp4 --preview preview.mp4 --profile tier1_only --strict --skip-asr --out delivery.json
"$py" _lib/repo_hygiene.py --strict
```

- 双版分别测第一音轨响度及真峰值，查母版分辨率、预览大小和 faststart，比较画幅、时长。另核实际切点与字幕安全区。边缘密度只能提示遮挡风险。
- `studio.py <工程> audit --strict` 读取已指定的 `preview_mp4` 或同目录同名前缀的 `*_preview.mp4`，可用 `--preview` 指定其他文件。单文件通过仅记母版。任一版换文件后用 `next` 核对是否需重验。
- 节奏诊断按需用 `visual_ecg.py`。入口检查加 `--handoff-dir <目录>` 可比较从 Windows 回读的两份交接单。普通检查不联网。


## 审片与发布预检

有 `episode.json` 的工程先运行 `python _lib/publish_waymark.py 工程目录 --platform bilibili --dry-run`。已有 Studio 审计若失败、母版或预览过期，先重验。仅预检不联网。

独立审片完成后，用相同工程与平台参数，把 `--dry-run` 换成 `--record-review 快照值 制作者代号 审片人代号 "实际复看意见"`。快照取审片前预检输出的 `snapshot`。只在本地登记，代号由人声明，不验证真实身份，不代表发布授权。改视频、预览、封面或文案后原记录失效。旧项目缺记录时提示，`episode.json` 设置 `"require_release_review":true` 后缺记录亦拦截。

## Canvas 中断恢复

B008、B009 和旧实验的 Batch 原先仅以帧数判断能否复用中间画面。两个不同版本恰好同长时会给旧画混入新声。以前的工程先用原有 verify 检查存档。要继续剪或混，先在独立目录用 movie 生成一次带记录的画面。

- `Batch.picture(page, i, path)` 以两倍画幅编码，返回此画面对应的事件。写入 `*.picture.json` 记录实际 JS 源、镜头标识、帧率、帧数、画幅、传帧方式、事件和视频摘要。画面或全程验证失败时保留旧中间稿。B009 的文字边界检查在提交画面之前完成。
- `Batch.checkpoint(i, path)` 离线读取本次事件。场景或文件改变就拒绝复用。外部依赖的变化须反映到 source() 返回的内容。字体和操作系统环境没有逐项登记。
- `resume` 发现未交付且记录不符的中间稿会重新渲染。已有审计时只复核，不替换文件。缺审计但母版、预览、试听或其他写入目标已存在时停止。先检查并保管旧交付，再决定是否明确执行会替换交付物的 `finish` 或 `movie`。verify 可以复查旧文件的交付质量，不能证明它来自当前脚本。
- `TEST_REAL_CANVAS=1 python _lib/test_canvas_checkpoint.py` 在安装 Playwright 与本地 Chromium 后，运行 B008 实际场景的三帧测试，复现第二次全程验证失败并确认旧画保留。
