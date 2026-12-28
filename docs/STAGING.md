# 双人动作从分镜到回片

纸坊里的比试只看最后一挡。谁能保持接触，把自己的手套压过中线，谁赢。悬在中线上的纸签很容易分散注意力。让第一次格挡发生在纸签下方，让第二次虚招碰到纸签却落空，最后两人贴手越线。这样三个动作能回答三个不同的问题。

![原创训练人偶，约束前后、手套擦签与反挡的三维实渲对照](staging/interaction.jpg)

这是一套拍摄参考。服装、表情和最终画面交给创作者，工具只替你算出在指定姿势、镜头和时长下哪些动作能同时成立。先看[同行怎么处理打戏和错误](staging/CREATORS.md)，再看[哪里需要返工](SHOT_PRACTICE.md)。

### 看数据或改分镜

[打开研究资料索引](staging/research/README.md)，可取离线交互页、Excel、CSV 和三组可编辑提示。用[跨平台案例](staging/CrossPlatform.md)定位该改哪一步，再看[相同结尾如何改写成不同输入](staging/ToolChoices.md)。遇到分镜与回片看起来都对、连起来却讲不清的情况，参照[返工复盘](staging/RehearsalLessons.md)核对判据、遮挡和时序。

## 三条命令试用

在仓库根目录使用 Python 3.11 或以上版本。下列命令无需 Node、媒体、模型和账号，使用仓库内已有的 Three.js MIT 发行文件。每次导出使用一个新目录。

```sh
python _lib/studio.py . direct docs/staging/exchange-brief.json
python _lib/studio.py . stage docs/staging/parry.json --brief docs/staging/exchange-brief.json --drawings 40 --out out/desk
python _lib/shotlist_gate.py --validate out/desk/shotlist.json --strict
```

在支持 WebGL 的浏览器里打开 `out/desk/stage.html`，离线即可。点动作名，切换约束前后，用左右键或按钮看相邻帧。主方案和备选机位使用同一组原画，方便区分摄影问题和动作问题。逐格播放宁可慢也不跳过动作。判断真实播放速度请用下文的编码输出。

| 要改的东西 | 从哪里动手 |
| --- | --- |
| 只有角色、故事和胜负条件 | 编辑[纸坊分镜](staging/exchange-brief.json)，用 `direct` 输出短版和逐镜版。两版都写明谁做了什么、谁受影响和最后要看见什么。 |
| 同一个动作想看不同景别，或者横转竖 | 编辑[三维排练](staging/parry.json)的 `cameras` 和 `directing`。加 `--size 360 640` 重新选镜。画面变窄可能需要退机位，原画数相同时选中的姿势也可能改变。 |
| 手没够着、接触滑开、反应跳动 | 先看 `limits` 和每次接触的 `shift_m`，再对照[双臂约束](PAIR_MOTION.md)和[肘部轨迹](BEND_PATH.md)。校准人偶不能代替布料与整身碰撞仿真。 |
| 多次生成，只记住最好的一条 | [配对记录](TAKE_STUDY.md)保留实际版本、全部结果、已知费用、失败和未评。已有回片可直接走[本地关节检测](STAGE_DETECT.md)和[姿态对照](POSE_COMPARE.md)。 |

### 同样三秒，两种不同的动作

```sh
python _lib/studio.py . stage docs/staging/feint.json --brief docs/staging/feint-brief.json --size 360 640 --drawings 40 --out out/footwork
python _lib/studio.py . stage docs/staging/handoff.json --brief docs/staging/handoff-brief.json --drawings 40 --out out/station
```

看船坞练拳时，留意谁骗出了抬手，谁最终站住脚。看小站送行时，先看东西最后到了谁手里，再想递出的人为什么重新伸手。[这两场的创作取舍](CREATIVE_VARIANTS.md)给了另一个只改目光的试法。两者是原创排练方案，校准模型以彩色人偶和球形占位物表现，没生成车站、服装或人物表情。

## 把你自己的镜头交给制作端

分镜文字和三维场面可以分别编写。程序不会凭自然语言臆测出准确的世界坐标。`--brief` 和三维计划同用时，逐镜帧段必须一致。若使用自由选镜，先不填 `--brief`，看实际切点再配文。输出中的 `shotlist.json` 使用仓库时间线，尚未绑定正式片源。分镜严格检查只检查计划，不批准预演、分镜或最终画面。

### 参考图和提示词

```sh
python _lib/studio.py . direct docs/staging/exchange-brief.json --out out/words
python _lib/studio.py . take-study out/words/trial.json
```

`open.txt` 用于探索，`guided.txt` 对齐切镜、同时动作和镜尾状态。检查实际素材和生成工具的输入能力后再使用。有权使用的图像可以按[设定板说明](REFERENCE_BOARD.md)写成 JSON 数组，文件路径相对工程。给 `direct` 加 `--refs refs.json` 导出带定位语句的板。所有参考都是同一朝向且已裁好的完整主体时，再加 `--scale` 按真实高度合成同尺图。使用两张板时不要把独立缩放的格子当作大小证据。两张板都不进正片。

`trial.json` 是一份空表。未填写时结果明确排除。若进行了真实试做，按[记录约定](TAKE_STUDY.md)补全每次尝试，确保两组唯一改动是你要比较的因素。不能据公开模型排行、平台热度或最顺手的一条推算成功率。参见[同题模型对照](MOTION_BENCHMARKS.md)和[观众如何判断碰撞](ACTION_PERCEPTION.md)。

### 编辑三维场面

- **时钟**　整数 `fps`、总帧数 `frames`，从 0 开始，区间含起点不含终点。坐标单位米，Y 轴向上，正 Z 方向的机位看向场地。每条轨迹可写固定三元组，或按时间升序写 `[[0,[x,y,z]],[7,[x,y,z],"reach"]]`。曲线写在到达的那一帧，首尾之外保持端点值。
- **角色**　`actors` 的键是角色名。`root` 为髋中心，`body` 为偏航、前倾、侧倾的角度。可另给 `face` 和 `stance` 控制头部与脚下朝向。左右按角色自身，四个手脚目标为 `RWrist`、`LWrist`、`RAnkle`、`LAnkle`。脚踝位置和站姿都固定时，脚下能保持不滑。尺寸倍率 `size` 默认 1，颜色为十六进制 RGB。可选 `elbows: "relax"` 修正自由弯转带来的肘部跳变，默认保留原姿势。
- **动作**　`events` 用 `a`、`b` 点名两只腕，`normal` 从第一只指向第二只。`point` 是希望两只手套表面共同到达的位置。默认只允许共同点移动 5 厘米，改用 `max_shift` 显式放宽。`blend` 是前后过渡帧数。事件种类有撞击、格挡、滑动、挥空、交接，分别为 `hit`、`block`、`slide`、`miss`、`handoff`。交接物宽 `width` 按米填。挥空不拉齐手套，不触发撞击声。对原始轨迹和实际换张后的轨迹均检查相邻姿势的直线运动有没有相碰，并淘汰会把闪避投影成重叠的机位。对接触前一格也要看清间隙时，用 `show_approach: true`。
- **后果**　可选 [witness](STAGE_WITNESS.md) 放置悬挂物，以它的位移辨认是否擦过。三维人偶关节、签尾和视线都可单独核验。纸签摆动不表示另一人被击中。
- **时序**　`linear`、`smooth`、`minimum_jerk` 为解析曲线，另外四种来自[180 次公开动作记录](staging/TIMING.md)。用 `pins` 保护落脚等不能晚到的姿势。`--drawings` 指定画多少张，仍按同一时钟输出。不指定时逐帧绘制。每张最多保持 `--max-hold` 格，默认 3。预算不够时会指出最低张数。三份样例在默认保持上限下分别至少需要 38、33、30 张。
- **镜头**　[摄影选位](STAGE_CAMERA.md)中的 `cameras` 按名字列出眼点、注视点和垂直视场角。`directing.focus` 列出持续在画内的点，`axis` 可标出双方轴线，`bodies` 用线段与半径近似遮挡物。`beats` 是额外保护窗。指定 `shots` 则锁定切点并逐镜给候选，省略则按最短镜长、机位成本和切换成本排镜。错误中的拒绝原因可用来区分裁掉、挡住和切点冲突。

### 输出 AI 控制参考

扩展选项按需加载。图像需要 Pillow 10.1+，声音需要 NumPy，静帧和 WebGL 图层使用 Playwright 与本地 Chromium。可用 `CHROME_PATH` 指定浏览器。遮罩菜单和 `mask-0.mp4` 等文件按 `actor_order` 对应。导出时若丢失 WebGL 上下文会报出帧号和图层，可在本次命令的环境中设置 `STAGE_SOFTWARE_GL=1` 让 Chromium 使用 SwiftShader 后重试。编码需要 FFmpeg 或 imageio-ffmpeg，宽高用偶数。按使用者环境安装，命令本身不会安装依赖。

```sh
python _lib/studio.py . stage docs/staging/parry.json --brief docs/staging/exchange-brief.json --size 640 360 --drawings 40 --out out/layers --stills 16 33 35 52 --maps 16 33 52 --sound --passes beauty pose depth masks effects
```

| 文件 | 能拿它做什么 |
| --- | --- |
| `bundle.json`、`pose/*_keypoints.json` | 按同一个时钟保存姿态、摄影、原画映射和目标事件。新导出用 `actor_order` 固定 COCO-18 角色顺序，旧版需保持 `actors` 原来的键顺序。只写出 14 个已建模关节，眼耳四点空缺。1 代表投影在画内，不能证明无自遮挡。 |
| `map-*.png` 和同名 JSON | [俯视调度图](BLOCKING_MAP.md)按髋中心投影报告画外时段、地面路程和镜头位置。适合核查人物失去画面后从哪里回来。 |
| `beauty.mp4`、`effects.mp4` | 无声彩色排练，后者加[可选动势层](MOTION_TRAILS.md)。姿态和手套接触都来自三维轨迹。 |
| `depth.mp4`、`mask-0.mp4` 等 | 近亮远暗的相对深度与各人可见遮罩。遮罩顺序按角色登记。H.264 有损，需二值图时解码后按中灰阈值分开。深度为镜头相对值，不能还原真实距离。 |
| `pose.mp4` | 依 COCO-18 画的骨架参考。不同工具的颜色、关节数、时间基和遮罩协议会不同，按实际后端转接。未验证任一商业模型能直接照做。 |
| `contacts.wav`、`contacts.json` | 按接近速度、材质和画面左右渲染[独立拟音](IMPACT_SOUND.md)，保留瞬态位置。无配乐、无对白，不是最终混音。 |

## 回片与检查

```sh
python _lib/studio.py . pose-read out/layers/beauty.mp4 --model models/rtmo-s.onnx --out out/observed
python _lib/studio.py . pose-diff out/layers/bundle.json out/observed/observed.json --out out/inspection
python tools/check.py
python tools/check_staging.py
python tools/check_staging.py --media
```

真实回片要先对齐画幅、裁切、帧率、长度和切点。检测器从本地可信 ONNX 读姿态，另需 OpenCV 和 ONNX Runtime。也可直接提供含 `fps`、`width`、`height` 与逐帧 `poses` 的 COCO-18 文件。打开 [回片核对页](POSE_SHEET.md) 所述的 `out/inspection/review.html`，从每个事件跳到邻帧。时差在每镜内估计，保留原始值。对齐不改视频，身份或证据不够时回到原片。看不见完整人体的镜头，先看物件反应。[实际检测范围和误判案例](STAGE_DETECT.md)列出适用边界。
