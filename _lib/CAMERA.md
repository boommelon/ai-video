# A 线运镜与定向修复

有锁帧时间线的 A 线 16:9 工程通过 studio.py render 默认先产出 .source.mp4，再从它生成主片和 .edl.json。B 线不启用。旧工程可在 episode.json 设 camera 为 false。帧预览仍看 Remotion，最终 QA 从编码后视频解码。已有缓存需要在实验副本重渲。cue.camera 可提供 action、归一化 focus [x,y]、code 字符串数组，或相对输出目录的 clip、left_clip、right_clip。素材仅使用审核过的本地文件。缺少素材时保留原片，用推拉、画中画或明暗构图。cue.camera 的动作以该条字幕期间的最近计划切点触发。

在 ai-video 根目录，用同一份锁帧时间线复测 017。运行以下命令前确认 017-v2/out 下已有两个 Evidence MP4、quota.png 及原片的 before.surgery.json。

```bash
P=~/.venvs/tools/bin/python
O=017-multi-agent-quota-relay
V=017-v2/out
$P _lib/camera_engine.py "$O/out/017_multi_agent_quota_relay.mp4" "$V/replay.mp4" --timeline "$O/src/timeline.json" --stamps "$O/audio/char_stamps.json" --sheet "$V/before.surgery.json" --shots 017-v2/shots.json
$P _lib/audit_v3.py "$V/replay.mp4" --timeline "$O/src/timeline.json" --profile a_line_16x9 --strict --skip-asr --out "$V/replay.json"
```

手术单中的 static 是按 10 fps 采样、每秒聚合的实测区间，和开场无切镜范围分开。局部修复仅在 edits 的左闭右开区间合成，编码会影响全片像素和音频。全片多样性不达标时允许全局重排。--shots 是按顺序覆盖动作及文案的人工分镜，保留手术单的时间和拟音。仅传 --sheet 使用通用构图。017 的演示内容和数值专用于该片。未传手术单则自动规划。切点优先落在节拍窗内最近的关键词、延长字、反转或气口上，找不到时用 clock 并记录。最后一个镜头可能短于 2.5 秒。重音使用字长和关键词估计。拟音为合成音。特写为数字变焦。

原语测试在 017-v2 下用 bash evidence.sh 复跑，relay.py 只运行无外部副作用的本机任务分流示例。record.py 读取伪终端实测输出及到达时间并排版回放。不是实际发送邮件或线上切号的证据。运行同目录的 sheet.py 可从两个 MP4 取同时间码对照帧。
