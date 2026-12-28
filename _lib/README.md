# ai-video 共享工具

创作入口见 [AGENTS.md](../AGENTS.md)，检查与交付命令见 [技术速查](../docs/TECH_TOOLS.md)。

- `studio.py <工程> init --line A|B --id <编号> --title <标题>` 创建空白工程。库内新建工程先检查入口文件。加 `--design adaptive` 可得到空白设计表。
- `design --brief` 查看已填设计，`story-check` 检查脚本及来源字段，`status` 或 `next` 查看当前状态。无脚本时检查通过仅说明当前配置未冲突。
- `promote <目录>` 读取所有者确认过的 B 线预览与分镜，保留审批版本、动作、时间和源文件。
- `tts` 按需派发配音。未选声音或封面时，`audio` 和 `cover` 可跳过。画面渲染和视频编码在 Windows 执行。云机可用 `audit --preview <预览路径> --strict` 验收回传文件。发布需另行授权。

## 渲染与缓存

初始化无需提前建立目录链接。渲染先找工程自己的 Remotion，再找 `_lib/node_modules` 并在需要时链接。Studio、Canvas 和 02 预演均可用 `CHROME_PATH` 指定浏览器。未指定时 Canvas 和 02 优先使用已安装的 Playwright Chromium。完整渲染的检查图从实际母版抽取。单独渲染静帧只更新 `render_frames` 和 `frames_sheet_*`，不会给整片放行。

缓存核对工程源文件、公开素材、渲染配置、共享组件、依赖锁文件和成片内容。首次换版或修改共享组件会保守地重算，改发布文案不会让成片失效。已批准的 B 线粗片还须匹配原始镜头、分镜、合片与审片记录，旧版按[工作流迁移说明](../b-vibe/story-workflow/idea-to-vibe/SKILL.md)重新合片并审阅。

## 旧工程兼容

只有主动使用 `--design preset` 才按选题推荐旧模板。单独指定 `--narrative` 只选叙事，`--style` 会带入该包的配乐及封面。既有工程可用 `style`、`narrative` 查询对应选项，加 `--set` 才写入。旧模板的测试用于验证兼容性。

## 纯代码短片

入口是 [Batch](canvas_render.py)，三个工程的 `render.py` 都只提供片名与帧数、画面入口、配音函数、事件时刻和抽帧位置。共享代码没有默认角色、画风或配器。

- [CanvasStage](canvas_stage.js) 用 `create({width,height,fps,events,state,camera,skins})` 建立一条时钟。事件及每帧状态用普通对象与数组。纯函数 `state(events,秒,帧号)` 产出状态，`camera(状态,秒,events)` 返回镜头队列，`paint(ctx,帧号,皮肤名)` 把只读状态和镜头交给皮肤。换皮不重建事件，见 [单狗的两套画面](../b-vibe/lab-bridge/draw.js)。旧画面也可直接实现 `frameAt(i,t)`。
- `lens(秒,队列,宽,高)` 中每项为 `[进入,稳住,拉回,结束,倍率,中心X,中心Y]`。时间用秒，中心用画布坐标。倍率至少 1，各段平滑叠加后限制取景框不出画布。逻辑尺寸可横可竖，编码用 `size=(540,960)` 或 `(960,540)`，母版长宽均乘 2。
- A 线 [camera_engine.py](camera_engine.py) 继续对已有影像执行剪辑表与 PIL 裁切。Canvas 在绘制时变换坐标。把旧 `push` 的归一化焦点换成某一帧的中心，可按轴算 `中心 = 边长/(2*z) + (边长 - 边长/z)*focus`。同一镜头只推一次。旧接口和启用条件保持原样。
- [canvas_audio](canvas_audio.py) 的 `track(秒数)` 返回双声道缓冲与 `put(秒,单声道波形,增益,声像)`。配乐从画面的事件表取时刻，输出 48 kHz 立体声 WAV。[canvas_delivery](canvas_delivery.py) 以帧数裁音，独立复测两版 LUFS、真峰值、时间戳、AAC 一致性和 faststart，调用 [audit_v3](audit_v3.py) 的同一组音频与交付检查。
- 仅为离散动作传入峰值锚点。按双声道 5 ms RMS 搜索前后 120 ms，邻近时刻在中点分界，同刻计一次。当前复算容差 ±40 ms，静音、无明显峰或错位会报错。持续音可传空列表。峰值只查时序。导出有锚点时还对照混音波形，复验可另传已听审参考。动态因果须连看成片并听审。

### 线稿与高速动作

`Batch(..., frame_format='png')` 通过 PNG 无损传帧给 FFmpeg，适用于细线、字幕和高反差闪帧。最终仍编码为 H.264。PNG 的编码和传输开销通常更高，默认仍用 JPEG。切换格式后用 `movie` 重绘。`resume` 会核对源码、传帧格式、画面摘要和事件，已有成片的输入不一致时停止。若场景返回了 `frame` 字段，导出时逐帧核对它与请求帧号，出现错位立即停止。旧式不返回状态的 `frameAt` 可继续使用。

共享导出要求双声道 48 kHz WAV 覆盖全部画面。长源按画面样本数裁切，短源报错。留白需在混音中明确写入。Studio 先在临时目录生成母版与审片图，Canvas 双版与试听、报告也一起暂存。全部通过才替换目标，移动失败时尝试回滚。需要支持硬链接的本地文件系统。同一路径只运行一个任务，进程被强制中止或断电后需复核摘要。

`Batch.finish` 提交前复核原始画面、收据、声音和参考文件，将试听 MP3 的摘要一起写入交付记录。B009 在同一步制作 48 kHz 双声道试听文件，保留独立封面。旧交付可用 `verify` 复核。缺少试听摘要时，使用 `finish` 从已核实的中间画面与混音重新导出。

### 双版同帧复验

FFmpeg 按 `FFMPEG` 环境变量、用户的 `~/bin`、系统 PATH、`imageio-ffmpeg` 的顺序查找。以下示例从工程目录运行，路径按实际位置调整。

```sh
python ../../_lib/canvas_delivery.py check out/master.mp4 out/preview.mp4 --frames 216 --fps 24 --events proof/events.json
```

- `--events` 可读 `{"anchors":[94]}`，也可读 `{"fps":24,"frames":216,"anchors":[94]}`。帧号从 0 开始。若有帧率或总帧数，先与命令参数核对，防止误用另一剪辑版的事件表。相同时钟的不同版本仍要检查来源。
- `verify_pair` 在时间戳和音频验证之外，解码两版视频，用长边 160 像素的缩图逐帧比较 Y、U、V。任一通道的均方根误差超过 16 就报出首个异常帧。这个经验阈值用于发现明显错帧或换片。小范围动作、两版共有的错误及原始表演质量仍需人工复看。
- `export_cut` 的 `levels.json` 记录两版的 `peaks[].offset_ms`（正数表示声音峰值较晚）和有参考时的局部波形相似度。预览的 `picture` 记录比对帧数和最差帧。使用历史报告且缺少母版时，`picture.frames` 为 0 并标记跳过。
- 在 `_lib` 下运行 `python -m unittest test_canvas test_delivery_reuse test_audio_audit`。有 FFmpeg 时会临时合成 24 帧的双版片。保持原声与时间戳一致，把预览的闪帧从第 12 帧挪到第 13 帧，应在第 12 帧报错。

复算用独立工作副本，保留 `_lib/` 与 `b-vibe/` 同级结构。Windows 装有 Chrome、Playwright、imageio-ffmpeg、NumPy、SciPy、Pillow 和 OpenCV。在原题目录运行以下命令。渲染会写工作副本的 `out/`，`verify.py` 只读。若缺母版会明确标为仅核旧报告。

```text
b-vibe/lab-1221       python render.py movie M
b-vibe/lab-bridge     python render.py movie NYDP
b-vibe/lab-1221-next  python render.py movie G
b-vibe/lab-bridge     python verify.py alpine candy duet step
```

`P` 复用 `M` 的母版音轨。发布前另跑 `python _lib/audit_v3.py <母版> --preview <预览> --profile tier1_only --strict`，检查画面边缘等全片规则。静帧只评构图、主体辨识、安全区和穿帮。
