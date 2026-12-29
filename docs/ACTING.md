# 同一次接触，下一步怎么演

[船坞](staging/feint.json)里，蓝方刚要把左手送出去，右拳被截住。可以让他收住脚顶回去，也可以让他让出位置，等对方先站稳。[小站](staging/handoff.json)里，两人已经一起托住布包，递出的人还能改主意。两场都沿用原来的接触起点和镜头时长。

## 直接对照

在仓库根用 Python 3.11 或更高版本运行。每次导出选一个新目录。打开各目录的 `stage.html` 逐格看，或直接核对 `bundle.json`。这四条命令不调用生成模型。

```sh
python _lib/studio.py . stage docs/staging/acting/resist.json --size 360 640 --drawings 40 --out out/resist
python _lib/studio.py . stage docs/staging/acting/yield.json  --size 360 640 --drawings 40 --out out/yield
python _lib/studio.py . stage docs/staging/acting/accept.json --drawings 40 --out out/accept
python _lib/studio.py . stage docs/staging/acting/refuse.json --drawings 40 --out out/refuse
```

下表来自两组原创人偶的三维解算。每组 72 帧、每秒 24 帧、40 张原画。帧号从 0 起，坐标为世界坐标，单位米。

| 看哪一刻 | 选择一 | 选择二 |
| --- | --- | --- |
| 船坞 F42–47，两只手套沿同一条轨迹抵住 | [顶住](staging/acting/resist.json)的蓝方双脚留在 F42 的位置，F47 髋中心 x 约 −0.467 | [退让](staging/acting/yield.json)保留原来的两步后撤，F47 髋中心 x 约 −0.661 |
| 船坞 F53，再看 F59 | 蓝方先恢复原来的左手动作，红方晚 6 帧 | 红方先恢复，蓝方晚 6 帧 |
| 小站 F30 接触，F34 一起试托，F44 仍共持 | [放手](staging/acting/accept.json)时布包往接收者一侧移，F45 起跟紫方左腕 | [不放](staging/acting/refuse.json)时紫方撤手，布包留在橙方右腕 |
| 小站 F71 | 包中心 x 为 0.244 | 包中心 x 为 −0.346 |

船坞示例一起改变了抵抗方向、落脚和恢复顺序。在上述 360 × 640 的输出里，F47 两版蓝方颈点的横坐标相差约 43.55 像素。要单独看抵抗方向，可复制一份 `yield.json`，只把 `choice` 改成 `resist`。此时脚步相同，比较 F46 的肩髋。要看原手编版本，直接把命令中的配置文件换成对应的完整场景。播放器里的「约束前」只撤掉双腕接触校正，仍保留本次表演。

### 机位里的差异

下表是这四份配置直接导出的无特效 WebGL 校准帧。给命令分别追加 `--stills 47` 或 `--stills 71` 即可复现。竖版观察蓝方躯干相对脚跟的位置，横版观察金色占位物留在哪一侧。物件以球形代替，未模拟手指抓握、衣服和布料。静帧无法说明观众看到动作时会如何理解。

| 顶住 · F47 | 退让 · F47 |
| --- | --- |
| ![蓝方抵住，后脚保持](staging/acting/resist-F47.png) | ![蓝方向后退让](staging/acting/yield-F47.png) |

| 放手 · F71 | 收回 · F71 |
| --- | --- |
| ![物件到了紫方](staging/acting/accept-F71.png) | ![物件仍在原持有者手中](staging/acting/refuse-F71.png) |

给同一条命令追加 [`--guides`](STAGE_GUIDES.md) 后，选择会带入逐镜换张表和轨迹。`accept` 与 `refuse` 的首镜可复用，第二镜共持状态和第三镜附件归属会变。生成请求的 `shot.acting` 给出实际选择、空手和镜内恢复帧，未提供文字分镜时还会把结果写进动作提示。若给了 `--brief`，程序保留作者原文，须核对文字与选择一致。

## 自己编排

在 [Stage 场景](STAGING.md)顶层加入一个 `acting` 对象，或像下面这样另存一份小配置。命令行的 `base` 从工程根目录算起，只能引用工程内的完整场景。调用 Python 的 `compile_stage` 时直接传完整场景。

```json
{
  "base": "docs/staging/handoff.json",
  "acting": {"event": "keepsake", "choice": "refuse", "reaction": 4, "wait": 3}
}
```

每个场景可选一个双人事件。用 `event` 绑定唯一的事件 ID，`normal` 由腕 `a` 指向腕 `b`。删掉事件、改成挥空或给错动作种类会报错。删掉配置即可回到原手编动作，原稿写死的后撤仍在。

| 字段 | 表演含义 |
| --- | --- |
| `choice` | `block`、`hit`、`slide` 可选 `yield` 顺势退让或 `resist` 反向顶住。双方压低髋部，躯干沿受力方向后仰或迎上去，空闲腕逐渐停在接触时相对髋的位置。接触腕继续遵守共同点。 |
| `plant` | 仅限对抗，默认关闭。开启后，`b` 从接触起至片尾取消原定的水平移步，保留上下起伏和相对髋的手势。要求两踝在接触前后静止、贴近平地，后续 `stance` 固定。只在确实要取消后续脚步时使用。 |
| `choice` 与 `wait` | `handoff` 里，`accept` 让物件从 `a` 交给 `b`，`refuse` 让 `a` 保留它。两人先托高，再往选定一侧带，空手向下撤。非负整数 `wait` 延长共持，默认 0 帧。 |
| `reaction` | 从接触起到反应峰值的正整数帧数，默认约 1/6 秒。交接的峰值要落在共持期内。 |
| `recover`、`partner_recover` | 分别控制 `b`、`a` 回到原手势所需的帧数，均为至少 2 的整数，默认约 1/3 秒。各自的 `ready` 等于峰值帧与最后共持或接触帧中较晚的一帧，再加恢复帧数。 |

`bundle.acting` 给出 `start`、`peak`、`end` 和两人的 `ready`。交接的 `bundle.events` 里，`end` 已含等待时间，指第一帧不再共持的画面。`transfer` 等于该帧表示此后归 `b`，显式 `null` 表示一直归 `a`。旧场景缺少这个字段时仍在 `end` 换手。`transfer` 由求解器填写。交接的 `point` 记录试托调整后的目标，接触报告里的 `shift_m` 相对该目标测量。

反应峰值和恢复帧会保留原画。对抗检查髋部取景，交接检查共持物件和恢复后空手与物件的投影间隙。解算同时检查分手至双方恢复期间两腕及空手与物件的直线路径，包括减少原画后跨过的帧。若放手被切镜截断、肢体够不到、两次手势抢同一只腕或恢复时间超出片长，缩短等待、调整姿势或移动切点。总时长不会自动延长。

## 用在哪种制作流程

- 有双人姿态控制时，用 `pose/*_keypoints.json` 核对关节和恢复时机。COCO-18 骨架没有道具，交接还应带上能看到物件的排练画面。只接收关键帧的工具优先给共持、分手、空手撤回三张。
- 只有文字时，明确写出哪只手最后为空、谁先站稳。`--brief` 只核镜头时间，改了选择要同步改描述。参见[按输入选工具](staging/ToolChoices.md)。
- `ready` 描述局部手势恢复，胜负仍由作者安排。这里没有测力、重心稳定性仿真、手指抓握或全身碰撞求解。自动选镜、原画分配和可选的全段肘部平滑会连带影响邻帧。严格逐帧比较可固定镜头、使用 `elbows: "authored"` 并省略 `--drawings`。

## 设计依据与复验

[Orange 的制作拆解](https://cgworld.jp/article/202508-bfs-3.html)记录了给受力方补一瞬抵抗的做法。[格斗游戏的帧数调整表](https://en.bandainamcoent.eu/tekken/news/tekken-7-patch-notes-321)显示同一招命中后谁先恢复可以改变。[Döhring 等人的交接实验及图 3、5](https://pubmed.ncbi.nlm.nih.gov/33361768/)分别观察双方握力、接触和释放。本模块借用了这些动作区分，具体幅度与时长是可复现的排练设定。尚未验证商业模型遵循度或观众理解。

```sh
python -m unittest discover -s _lib -p "test_stage_acting.py"
```
