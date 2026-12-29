# 把排练交到每一镜

先打开 `guides/S02.svg` 看交接。F30 两只手一起握住物件，F42 递出方松手。再对照 S02 最后一格和 S03 第一格，机位已经改变，物件仍在接收方左手。要指导摄制可直接使用这两张换张表。要把动作带进制作请求，选择同次导出的 JSON 或静音视频清单，每镜占一个 `motion` 输入。

## 本地复现

在仓库根目录用 Python 3.11 以上版本运行。所有输入、输出和清单名都相对项目根目录。每次选一个新目录。

```sh
python _lib/studio.py . stage docs/staging/handoff.json --brief docs/staging/handoff-brief.json --drawings 40 --guides --out out/pass
python _lib/studio.py . stage docs/staging/feint.json --size 360 640 --drawings 40 --guide-video --out out/foot
```

- `--guides` 用标准库输出 `guides.json` 和每镜的 JSON、SVG。SVG 从左到右逐张排列，F 为全段帧，+ 为镜内帧，× 为保持格数。手套白芯为角色右手，深色芯为左手，薄荷色标记物件或悬签。
- `--guide-video` 包含上述输出，另加 `guides-video.json` 和每镜一份无字、无声的 H.264 MP4。需要 Pillow 和 FFmpeg 或 imageio-ffmpeg，宽高用偶数。它沿用 [Stage 编码器](../_lib/stage_render.py) 的帧率、换张保持和 faststart，直接画投影骨架，无需 WebGL。视频注释保存本镜 JSON 摘要，低于一像素或只改变语义的修改也可追溯。
- 省略两个选项，旧命令和分镜格式保持原样。整个导出沿用 Stage 的临时目录和原子改名，失败不留半套参考。

## 显式绑定

以下命令用现有 `production init --board` 创建空配置，再通过 [bind_guides](../_lib/stage_guides.py) 绑定并另存。也可以在初始化过程中，构造好 `spec` 后、写盘前直接调用同一函数。这里的调用不要求制作命令已接入额外选项。

```sh
python _lib/studio.py . production --spec out/pass/initial.json init --board out/pass/shotlist.json
python -B - <<'PY'
from pathlib import Path
from _lib.file_delivery import stage_outputs
from _lib.stage_guides import bind_guides
from _lib.vibe_preview import encoded, read

root = Path.cwd().resolve()
spec = read(root/"out/pass/initial.json")
board = read(root/spec["board"])
bind_guides(root, board, spec, "out/pass/guides.json")
dest = root/"out/pass/bound.json"
with stage_outputs([dest]) as staged:
    staged[dest].write_bytes(encoded(spec))
PY
python _lib/studio.py . production --spec out/pass/bound.json plan
```

要选静音视频，将上例中的 `out/pass` 全部换成 `out/foot`，清单名换成 `guides-video.json`。看每镜的 `request.references`。未登记后端时状态应为 `blocked`。使用者须确认实际执行端能解释所选格式，再按[能力表](GENERATION_PLAN.md)登记。只支持文字的模式不能消费这份参考。

清单内的文件名相对清单所在目录。绑定时从内存分镜和目录下的实际文件按固定镜号重建清单，用 [frame_ranges](../_lib/action_board.py) 核对绝对切点，核对分镜、清单和素材摘要。分镜顶层的 `stage_guides` 固定本次清单，即使同一份文字和切点配了不同排练，也能拒绝错版。请使用原始导出分镜，文字微调可写在制作配置的 `shots.S02.prompt`。变更排练或切点后要重新导出和绑定。

校验全部通过才原位更新 `spec.assets` 和 `spec.shots[sid].refs`，保留其他引用。每镜只绑定自己的项目相对路径、角色和 SHA-256。整段摘要留在分镜顶层，不进各镜的[制作复用键](../_lib/production_spec.py)。绑定后再改已选文件，制作端会指出对应镜头的摘要不符。未绑定的图表和另一个格式不参与制作检查。摘要能发现版本混用，不能证明文件来源可信。

## 读取运动

`guides.json` 的每行给出全段零基的 `[start_frame, end_frame_exclusive)`。镜内 JSON 使用同一 fps，从零起算。给定镜内帧 t，先取 `exposure[t]`，再按 `frame` 查 `drawings`。不要把原画编号当作列表下标，或在保持格之间补间。

```python
from pathlib import Path
from _lib.vibe_preview import read

guide = read(Path("out/pass/guides/S02.json"))
poses = {d["frame"]: d for d in guide["drawings"]}
for t in (11, 12, 23, 24, 29):
    d = poses[guide["exposure"][t]]
    print(t, d["props"]["prop.keepsake"]["grips"], d["points"]["prop.keepsake"]["xy_px"])
```

| 字段 | 怎样使用 |
| --- | --- |
| `camera`、`actor_order`、`actors` | 主方案眼点、朝向目标、垂直视场角，角色顺序、颜色和大小与全段一致。 |
| `points` | 每个关节、脚趾、髋中心、物件共用世界坐标 `xyz_m` 和画面坐标 `xy_px`。米制 Y 向上，像素左上为原点。画外坐标不截断，眼平面及机后投影为空。正向深度见 `depth_m`。 |
| `in_frame`、`blocked_by` | 前者只查中心入画。有身体胶囊时对画内点记录第一条挡住视线的胶囊端点，空值表示未查到，缺字段表示未检查。沿用[摄影选位](STAGE_CAMERA.md)的近似，不能推断布料、手指或真实遮挡。 |
| `events`、`interactions` | 镜内半开区间、腕名、单位法线以及每张原画的手套表面间距。接触给出解算后共同点和约束残差，交接时共同点为物件中心，两手间距应接近物宽。挥空保留实际距离，不造接触点。 |
| `props`、`witness` | 交接物按事件名索引，`width_m` 为直径。`attached_to` 是[驱动物件的腕](../_lib/stage_pose.py)，`grips` 列出计划持握的全部腕。悬签另给上端、宽、摆角和接触者，签尾在 `points["prop.strip"]`。 |

SVG 使用 [W3C 的嵌套视口](https://www.w3.org/TR/SVG2/coords.html) 保留各格构图。图表和视频按线段中点深度绘制，球半径按中心深度近似。精确接触、间距和物件归属以轨迹为准。这是通用排练参考。[LTX 运动控制模型卡](https://huggingface.co/Lightricks/LTX-2.3-22b-IC-LoRA-Motion-Track-Control)要求彩色样条和二分之一参考分辨率，本工具未实现该模型的输入协议。

## 实际对照

```sh
cd _lib
python -B -m unittest test_stage_guides test_stage_cli test_stage_camera test_stage_bundle test_stage_witness test_generation_plan test_production
```

[定向用例](../_lib/test_stage_guides.py)在临时工程调用 Studio、初始化 API 和 `production.inspect`。以下使用原创校准人偶，每段 72 帧、24 fps，除注明外用 40 张原画。比较的是实际请求的复用键和动作、时序修订键。

| 操作 | 观察 |
| --- | --- |
| 交接物 F35 高度 1.10 改为 1.16 米 | 640×360 和 360×640 各有 9 帧投影变化，都只有 S02 的键改变。 |
| F42 后仍按递出方手腕偏移推算物件 | 在切点 F47、F48 与正确参考相差约 85、88 像素，竖屏约 62、71 像素。 |
| 格挡 F20 受方髋 X 从 0.71 改为 0.57 米 | F16 到 F20 的移动反向，接触仍成立。使用原始肘势只影响 S01。默认样例启用松肘，S02 首帧右肘仍相差约 3.34 厘米，两镜都变，S03 保留。 |
| 虚招逐帧绘制，只加大第二镜视场角 1 度 | 只有 S02 变化。再试 40 张原画或改为 25 fps，三镜都变。 |
| 320×180 静音交接参考 | 实际解码 18、30、24 帧，逐帧核对时间戳、物件中心色和音轨缺省。 |

另测了错版、串镜、目录越界、换张保持、空挥擦签和导出中断。抽看了交接及切点附近的校准画面。未接入生成服务，未制作、连看或听审成片，未验证生成成功率。
