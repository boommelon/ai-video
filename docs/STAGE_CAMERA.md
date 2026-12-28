# 渲染前选机位和剪点

同一记格挡在正机位完整入画，仍可能被前景肩背遮住。给出逐帧三维点、身体体积和可用相机，[stage_camera.py](../_lib/stage_camera.py) 会选出一条覆盖全场的摄影方案和至多一条备选。每镜交付世界坐标下的机位、目标、垂直视场和帧区间。换机位能改变透视和遮挡关系。

[A 线排剪点](../_lib/camera_plan.py)用字幕和音频事件，[后期引擎](../_lib/camera_engine.py)对已成像画面做变换。[02 现有渲染入口](../experiments/wukong-02/src/shot.js)直接按帧设相机。这里把选机位提前到三维预演，独立使用 Python 3.11+ 标准库，无须先装其他动作工具。旧入口保持原样。

## 复现两次交手

在仓库根目录运行。用[测试里的原创校准场景](../_lib/test_stage_camera.py)固定动作、三台相机和竖屏画幅。两人向右移动，两个末端在 F5 和 F18 碰合。前景第三人的躯干用半径 0.34 米的竖直胶囊表示。两次各保留前后两帧，最短镜长五帧。第一轮只在规划时省略躯干，两轮都对同一个有躯干的场景复算视线。

```sh
python -B -m unittest -v _lib.test_stage_camera
python -B - <<'PY'
from _lib.stage_camera import plan, project
from _lib.test_stage_camera import exchange, contact_clearance, signature

frames, cameras, options = exchange()
for bodies in ([], options["bodies"]):
    result = plan(frames, cameras, **(options | {"bodies": bodies}))
    assert result["plans"], result
    for edit in result["plans"]:
        gaps = list(contact_clearance(edit, frames))
        print(signature(edit), round(edit["cost"], 6),
              sum(g <= 0 for g in gaps), len(gaps), round(min(gaps), 6))
    for shot in result["plans"][0]["shots"]:
        print(shot["camera"], shot["costs"])
        for t in range(shot["start"], shot["end"]):
            if t in (5, 18):
                print(t, project(frames[t]["left"], shot["camera"], options["aspect"]))
PY
```

| 规划条件 | 机位及帧区间 | 两个窗口内有末端被挡 | 最小净距 | 方案代价 |
|---|---|---:|---:|---:|
| 省略躯干 | front [0,24) | 10/10 帧 | −0.109501 米 | 9.705616 |
| 加入躯干 | west [0,12) → east [12,24) | 0/10 帧 | +0.323088 米 | 11.689372 |
| 加入躯干的次优项 | 同机位顺序，改在 F13 或 F11 切 | 0/10 帧 | +0.323088 米 | 11.724939 |

净距由独立的水平截面计算。取相机到每个末端的视线段与躯干中轴的最短距离，减半径，每帧取较小值。测试还核对最近点落在有限线段和躯干高度内。负值表示穿入。F5 正机位接触点投影约为 (0.353, 0.556)，仅看画幅会漏掉遮挡。

有躯干时，F12 切镜的主体包围框中心位移为 0.00804，F13 切为 0.00765。F12 的累计构图偏移从 F13 方案的 2.3187 降到 2.2873，镜别误差也更低。F11 与 F13 对称同分，只返回其中一条。不同约束下的总代价不可直接比较。入选方案在窗口外仍有普通主体点受挡，两个镜头的遮挡代价各 0.5。

## 接到自己的场景

公开接口只有两个。帧号从 0 开始，世界单位为米，Y 向上。相机在正 Z 轴朝原点看时，正 X 向画面右侧。下例在根目录的 Python 中可直接运行。

```python
from _lib.stage_camera import plan, project

frames = [{"dial": [0, 0, 0], "stand": [0, 0, 2]} for _ in range(8)]
cameras = {
    "front": {"eye": [0, 0, 4], "look": [0, 0, 0], "fov": 50},
    "side": {"eye": [2, 0, 4], "look": [0, 0, 0], "fov": 50},
}
result = plan(frames, cameras, 16/9, focus=["dial"],
              bodies=[["stand", "stand", 0.1]],
              beats=[{"frame": 4, "points": ["dial"], "before": 2, "after": 1}])
if not result["plans"]:
    raise ValueError((result["failure"], result["rejected"]))
for shot in result["plans"][0]["shots"]:
    for t in range(shot["start"], shot["end"]):
        print(t, shot["name"], project(frames[t]["dial"], shot["camera"], 16/9))
```

**产品演示反例**　正机位下，旋钮与支架中心都落在 (0.5, 0.5)。支架 Z 为 2 米时挡住旋钮，上例全程选 side。改成 −1 米后支架在旋钮背后，正机位也可用。改成 5 米后支架在相机背后，同样不能误判。产品单点没有双人轴线，无须传 `axis`。若要比较特写与全景，可给 `focus` 加上产品上下边缘点。

- `project(point, camera, aspect)` 返回 `(u, v, depth)`。左上 (0,0)，右下 (1,1)，超框不截断。`depth` 为沿视向的有符号距离，负值在机后，眼平面上无法投影并抛出 `ValueError`。垂直俯仰到正上或正下时取世界正 X 为画面右侧。
- `plan(frames, cameras, aspect, *, focus, axis=None, bodies=(), beats=(), clearances=(), shots=None, size=0.65, min_frames=1, cut_cost=1.5)` 接收非空帧列表，每帧是任意字符串点名到三维坐标的字典。`cameras` 用名字索引静态相机，每台只含 `eye`、`look`、`fov`。前两者为不同的世界坐标，后者为大于 0 小于 180 的垂直视场角度。两接口的 `aspect` 均为宽除以高。
- `focus` 列出每帧必须在画内且正深度的主体点，至少一个。`axis` 可给两个不同的点名，表示随帧变化的角色连线。身体用 `bodies` 的每项 `[端点名, 端点名, 半径米]` 表示，端点相同即球体。三者引用的点必须全程存在。视线与胶囊相交或相切算遮挡，跳过以目标点本身为端点的胶囊。
- `beats` 每项必填 `frame` 和非空 `points`。可加 `before`、`after` 和 `radius`，默认均为零。前后帧数包含在保护区内，不能越出素材。窗口内禁止换机，所列点逐帧必须有无遮挡的中心视线，且以各点为中心、半径为 `radius` 米的球须完整入画。重叠窗口合并限制，同点取较大半径。半径用于留边，物体轮廓的遮挡需另给多个采样点。接触帧由调用方提供。
- 默认自动决定镜数和剪点。锁定上面的交手示例可传 `shots=[{"end":10,"cameras":["west"]},{"end":24,"cameras":["front","east"]}]`。从零连续覆盖全片，结束帧不含在内，每个内部边界必须换机，镜内不切。省略某镜的 `cameras` 可用全体候选。每镜含末镜都满足 `min_frames`。若只想锁一个长镜，给一项覆盖全片即可。
- 返回字典的 `plans` 按 `cost` 从低到高排，每条含 `shots`，各镜有 `start`、`end`、`name`、`camera` 和累计 `costs`。`rejected` 记录已检查帧上各不可用机位的首个几何原因。无解时 `plans` 为空，`failure` 指出无法继续的位置或末镜过短。点名缺失、视场非法、时段越界等输入错误抛出 `ValueError`。
- 渲染时按原帧号取所在镜的 `camera`，设置位置、垂直视场和宽高比，朝向 `look`，更新投影矩阵。保持零滚转和原始动作时钟。额外摇移、滚转或后期裁切均须重新复核。

## 让擦过的手套在画面里分开

用 `pose(scene)` 返回的修正后轨迹 `frames`。下例单独比较原创人偶 `parry` 接住前一帧的两个机位，解除原分镜的候选限制。

```python
pair = dict(frame=15, a="ember.RWrist", b="jade.LWrist", ra=.08, rb=.08)
cams = {k: scene["cameras"][k] for k in ("wide", "blocked")}
result = plan(frames[:16], cams, 16/9, focus=scene["directing"]["focus"],
              bodies=scene["directing"]["bodies"], shots=[{"end": 16}], clearances=[pair])
print(result["rejected"])
```

F15 球面相隔 0.06633 米。省略约束时两机都可用。加上约束后，`wide` 的角间隙为 +1.06275°，通过。`blocked` 为 −1.98450°，拒绝记录给出帧号、机位、点对、角间隙和门槛。将 `min_deg` 设为 1.1 时两机都失败。F16 已接住，应撤掉分离要求。

同场的闪避 `dodge` 覆盖 [32, 35)。用原分镜和全部 72 帧逐帧保护这三帧，横屏 16∶9 首选 `high`，最小角间隙 10.571°，竖屏 9∶16 首选 `shoulder`，最小 5.766°。另把机位放到 F33 两腕连线上，即使球面还相距 0.544 米，投影也会重叠，机位被拒。

- 每项只检查指定的 `frame`，同帧各项都要通过。闪避可按 `range(start, end)` 逐帧添加。`a`、`b` 是该帧两个不同的点名，`ra`、`rb` 是各自的正半径（米），手套各取 `0.08 * size`。两球须完整入画，球心视线须通过 `bodies` 检查。约束不锁剪点，也不增加构图代价。
- 从相机到两球心的视线夹角减去两个切锥半角，各半角为 `asin(半径 / 相机到球心距离)`。结果须大于 10⁻¹⁰ 度（防止浮点误差放过相切），且至少为可选的 `min_deg`（默认 0，范围 [0, 180)）。负值表示投影重叠，三维接触仍由动作端判断。角间隙不承诺固定像素数，变焦、缩图或抽帧后需复核实际画面。

Studio 会为 `miss` 的每一格加双手套间隙约束。给要击中的事件加 `show_approach: true` 可以要求前一帧仍能看到空隙。

## 为什么这样排

[Galvane 等的三维连续剪辑研究](https://team.inria.fr/imagine/files/2014/11/continuitystyle.pdf)把镜内动作可见度、跨镜连续性和节奏纳入动态规划，另有 21 人参加的比较实验。[虚拟摄影优化研究](https://web.cs.ucla.edu/~dt/papers/mig17b/mig17b.pdf)将画幅边界与视线遮挡分开处理。[Kachkovski 等的越轴实验](https://pure.hud.ac.uk/ws/files/16045791/Kachkovski_17_180Rule_OA.pdf#page=14)中，实验二的 62 名参与者将越轴与对照剪点标为困惑或失向的比例分别约为 8% 与 6%，实验三未发现偏好改变。对话材料不能直接预测打斗观感。这里允许为看清接触而越轴，以下权重仅供预演调试。

| 代价项 | 计算方式 |
|---|---|
| scale、framing | 主体点包围框宽高各按画幅归一化，取较大值与目标 `size` 的绝对差。单点跳过镜别项。另算框中心到画心的欧氏距离 |
| edge、contact | 主体最小留边不足 10% 时线性加分，到边界为 1。保护点另取到画心的平均距离 |
| occlusion、overlap | 普通主体点被挡比例乘 2。若给定轴线，水平投影间隔低于画宽 18% 时线性加分，完全重合或端点非正深度时为 1 |
| cut、shift、crossing | 每切一次计 `cut_cost`，再加前后帧主体框中心距离。用切入帧的同一条 XZ 平面轴线判断两机是否异侧，异侧加 3。轴线退化或相机在线上时免此项 |

动态规划按当前机位和已持续帧数分组，镜长达到下限后合并更长的状态。每组后续选择相同，保留两条最低代价前缀即可回溯全局前两名。设帧数 F、机位数 C、最短镜长 M，几何计算之外的转移时间为 O(F × C × (C + M))。回归还对 7 帧、3 个机位的 2187 种分配独立计分，最短两帧时剩 63 条，前两名代价为 0.45 和 0.50。

**验证边界**　以上为纯坐标自动测试。只比较给定机位，未搜索连续相机轨迹。胶囊和点不能覆盖未标注的网格、布料、透明材质和特效。未渲染成片，未连看或听审，也未测观众理解或偏好。上层复核可固定动作，先比 F5、F18 的实际轮廓，再原速连看 F11–13 的接缝。
