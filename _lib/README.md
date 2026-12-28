# ai-video 共享工具

创作入口见 [AGENTS.md](../AGENTS.md)，检查与交付命令见 [技术速查](../docs/TECH_TOOLS.md)。

- `studio.py <工程> init --line A|B --id <编号> --title <标题>` 创建空白工程。库内新建工程先检查入口文件。加 `--design adaptive` 可得到空白设计表。
- `design --brief` 查看已填设计，`story-check` 检查脚本及来源字段，`status` 或 `next` 查看当前状态。无脚本时检查通过仅说明当前配置未冲突。
- `promote <目录>` 读取所有者确认过的 B 线预览与分镜，保留审批版本、动作、时间和源文件。
- `tts` 按需派发配音。未选声音或封面时，`audio` 和 `cover` 可跳过。画面渲染和视频编码在 Windows 执行。云机可用 `audit --preview <预览路径> --strict` 验收回传文件。发布需另行授权。

## 旧工程兼容

只有主动使用 `--design preset` 才按选题推荐旧模板。单独指定 `--narrative` 只选叙事，`--style` 会带入该包的配乐及封面。既有工程可用 `style`、`narrative` 查询对应选项，加 `--set` 才写入。旧模板的测试用于验证兼容性。

## 纯代码短片

入口是 [Batch](canvas_render.py)，三个工程的 `render.py` 都只提供片名与帧数、画面入口、配音函数、事件时刻和抽帧位置。共享代码没有默认角色、画风或配器。

- [CanvasStage](canvas_stage.js) 用 `create({width,height,fps,events,state,camera,skins})` 建立一条时钟。事件及每帧状态用普通对象与数组。纯函数 `state(events,秒,帧号)` 产出状态，`camera(状态,秒,events)` 返回镜头队列，`paint(ctx,帧号,皮肤名)` 把只读状态和镜头交给皮肤。换皮不重建事件，见 [单狗的两套画面](../b-vibe/lab-bridge/draw.js)。旧画面也可直接实现 `frameAt(i,t)`。
- `lens(秒,队列,宽,高)` 中每项为 `[进入,稳住,拉回,结束,倍率,中心X,中心Y]`。时间用秒，中心用画布坐标。倍率至少 1，各段平滑叠加后限制取景框不出画布。逻辑尺寸可横可竖，编码用 `size=(540,960)` 或 `(960,540)`，母版长宽均乘 2。
- A 线 [camera_engine.py](camera_engine.py) 继续对已有影像执行剪辑表与 PIL 裁切。Canvas 在绘制时变换坐标。把旧 `push` 的归一化焦点换成某一帧的中心，可按轴算 `中心 = 边长/(2*z) + (边长 - 边长/z)*focus`。同一镜头只推一次。旧接口和启用条件保持原样。
- [canvas_audio](canvas_audio.py) 的 `track(秒数)` 返回双声道缓冲与 `put(秒,单声道波形,增益,声像)`。配乐从画面的事件表取时刻，输出 48 kHz 立体声 WAV。[canvas_delivery](canvas_delivery.py) 以帧数裁音，独立复测两版 LUFS、真峰值、时间戳、AAC 一致性和 faststart，调用 [audit_v3](audit_v3.py) 的同一组音频与交付检查。
- 仅为离散动作传入峰值锚点。按双声道 5 ms RMS 搜索前后 120 ms，邻近时刻在中点分界，同刻计一次。当前复算容差 ±40 ms，静音、无明显峰或错位会报错。持续音可传空列表。峰值只查时序。导出有锚点时还对照混音波形，复验可另传已听审参考。动态因果须连看成片并听审。

复算用独立工作副本，保留 `_lib/` 与 `b-vibe/` 同级结构。Windows 装有 Chrome、Playwright、imageio-ffmpeg、NumPy、SciPy、Pillow 和 OpenCV。在原题目录运行以下命令。渲染会写工作副本的 `out/`，`verify.py` 只读。若缺母版会明确标为仅核旧报告。

```text
b-vibe/lab-1221       python render.py movie M
b-vibe/lab-bridge     python render.py movie NYDP
b-vibe/lab-1221-next  python render.py movie G
b-vibe/lab-bridge     python verify.py alpine candy duet step
```

`P` 复用 `M` 的母版音轨。发布前另跑 `python _lib/audit_v3.py <母版> --preview <预览> --profile tier1_only --strict`，检查画面边缘等全片规则。静帧只评构图、主体辨识、安全区和穿帮。
