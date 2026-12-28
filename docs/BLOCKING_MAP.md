# 俯视调度卡

先看画外的人能走多远，再看哪只手会提前露出来。读图时用同一处地标对齐换位前后两张卡。空间比例的做法参考 [Mr. Iancu 访谈](https://thegenerated.com/stories/mr-iancu-on-ai-anime-draw-the-size-or-the-model-guesses)，把双方同时行动与观众看到的时刻分开核对，参考[动作分镜教程](https://github.com/BenBenHS/maimai-tangtang/blob/main/tutorials/observatory-01/battle-storyboard.md)。卡片只供预演，无审片或授权含义。

## 取一帧

在可导入 `_lib` 的调用端运行。仅需 Pillow 和标准库，函数不写文件。

```python
from blocking_map import layout

card, info = layout(bundle, 18)
print(info["actors"]["jade"]["offscreen"])
```

返回 1600×900 RGB 图和可直接转 JSON 的摘要。适用一至两人、每镜固定机位。输出帧从 0 起算，按 `shots` 的 `[start, end)` 选镜，按 `exposure[frame]` 取 `frames` 的原画。省略曝光表时逐帧对应。可给调用端的副本加固定地标，如 `dict(bundle, landmarks={"Gate": [2, 0, -1]})`，坐标支持米制 XYZ 或 XZ。

## 看卡

- 主图向右为 +X，向下为 +Z。标尺长一格，同镜固定比例。金色菱形是地标。A、B 按角色字典顺序固定，换位后跟着人走。白点是当前 Hip，方框是本镜起点，实线走到当前，点线延至本镜最后一帧的空心圆。往返重叠时看右栏路程。
- 白三角取头心指向鼻尖的地面方向，缺失时用肩线推算，再缺则省略。L、R 按人物自身左右。右栏分别给髋点和腕心判断，手套边缘可能先入画。`actions` 列出当前原画事件及所涉关节的出画方向。
- 右上小图以蓝方块标机位，线指向取景目标。两图蓝区均为视锥在当前平均髋高 `slice_y` 的水平截面，经图界裁切。取景用原画幅宽高比与垂直视角，含俯仰。各关节按自身高度判定，高低不同可与截面有出入。
- 出画只看 Hip 中心。正深度且投影落在归一化横纵坐标 `[-1, +1]` 内含边界即在画内，忽略遮挡。相机平面及机后记为 `behind`。`outside` 为方向或 `null`。时间条金段为出画，白线是当前帧。卡面最多列当前附近三段，摘要保留全部。

## 核对路程

`actors[名字].path_m` 是整镜相邻输出帧的 Hip 在 XZ 平面上的折线路程。抬手、下蹲不增加路程。曝光停格增加时间，跳帧只计两次显示位置之间的直线。

`offscreen` 每段从首个出画帧起，至首个回画帧或切镜前止。开镜已出画时从开镜算。`seconds` 是段长除以帧率。表中 OUTSIDE 即段内 `path_m`，仅累计两端都在该段的步长。单帧出画记 0 米。`to_return_m` 另含回画那一步。切镜前未回画显示 CUT，`return_frame` 和 `to_return_m` 均为 `null`。不推测帧间越界点。

例如出画三帧的 X 依次为 3、5、3 米，Z 不变，下一帧回到 0。画外已走 4 米，算到回画共 7 米。原创人偶案例用 1080×1920、全段 wide 机位、逐帧曝光时，F018 的 jade 髋点出右边界，接挡双方腕心仍在画内。

在仓库根目录跑 `PYTHONPATH=./_lib python -B -m unittest -v test_blocking_map`。装有调度模块和 parry 案例时同时核对两种画幅的真实投影，缺失时该项显示跳过。
