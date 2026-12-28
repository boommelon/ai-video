# 按整镜约束构图

[AutoFlip](https://research.google/blog/autoflip-an-open-source-framework-for-intelligent-video-reframing/)把切镜、主体跟踪、构图路径和必要留边分开处理。[虚拟摄影与时间平滑研究](https://web.cs.ucla.edu/~dt/papers/mig17b/mig17b.pdf)讨论了如何同时考虑多个构图目标与时间连续性。这里直接使用作者提供的几何范围，省去内容检测和训练。要求入画的区域属于硬约束，焦点位置只表达偏好。

## 最小调用

从 `_lib` 运行 Python，生成可序列化的计划。

```python
from framing import plan_framing

plan = plan_framing({
    "source": [1600, 900], "target": [1080, 1920],
    "safe": [0.05, 0.06, 0.85, 0.8], "zoom": 1, "max_pan": 24,
    "frames": [
        [{"id": "speaker", "box": [600, 100, 820, 720], "anchor": [0.35, 0.45]}],
        [{"id": "speaker", "box": [620, 100, 840, 720]},
         {"id": "caption", "box": [540, 740, 1070, 785], "padding": 12, "min_height": 32}],
    ],
})
if not plan["ok"]:
    raise ValueError(plan["errors"])
```

数组索引从第 0 帧开始。每帧传入该帧全部必须保留的框，包括运动扫过的范围、笔触或阴影。空数组表示该帧没有要求，求解器不会猜测主体是否消失。源坐标以左上角为原点，框顺序为左、上、右、下，可使用浮点像素边界。每帧内 id 唯一。

- `safe` 使用目标画幅比例，默认整幅。每个框的 `padding` 和 `min_height` 均用目标像素，默认 0。只有实际随底图移动的字才进入源坐标框，固定字幕留在后置层，用安全区为它预留空间。
- `anchor` 是希望框中心落到的目标画幅比例，默认安全区中心。`weight` 默认为 1，设为 0 仍然必须入画。
- `zoom` 默认为 1，表示优先铺满画面。`allow_padding` 默认为真。禁止留边或要求文字最小高度时会抬高倍率下限。`max_pan` 是每轴每帧最多能移动的源像素，默认源长边的 2%，0 表示锁定。按实际帧率把每秒速率换成每帧速率。
- `cuts` 是新镜头开始的帧号，例如 `[48, 90]`，切点两侧可换倍率与机位。每个镜头的 `start` 包含、`end` 不包含。

## 输出和消费

成功时 `views[f]` 含源坐标的机位中心 `cx, cy` 与每源像素占用的目标像素数 `z`。映射公式为 `X = 目标宽 / 2 + z * (x - cx)`，纵轴同理。`shots` 给出实际倍率、偏好倍率及横纵两轴各自最宽的单边留白像素数 `max_padding`。

```js
const stage = CanvasStage.create({
  width: plan.target[0], height: plan.target[1], fps: 30,
  events: [], state: (events, t, f) => f, framing: plan, matte: '#181818',
  skins: {picture: (ctx, f) => ctx.drawImage(sourceFrames[f], 0, 0)}
});
stage.paint(ctx, 1, 'picture');
```

底图使用原始源坐标，Canvas 可按相同比例缩小预览。旧 `camera` 回调与 `framing` 互斥。计划只按帧号取值，消费端应保持同一帧率。画面内容须在源边界内绘制。

## 求解与退让

每个候选倍率都把各框投影约束转成每轴可用的机位区间。从末帧往前逐帧合并下一帧的可达区间，避免前面走得太迟，后面突然甩镜。先求整镜可用的固定倍率，再在该倍率下逐轴压低最大留边与峰值速度。能锁机位就取整镜加权中心，否则用前后各六帧的偏好中心，在可达区间内选点。固定倍率能防止一帧误差引起反复推拉，代价是极端动作可能使整镜变小。速度有上限，未限制加速度。未提供遮挡、景深、三维透视和对焦判断。

结构错误抛出 `ValueError`。已出源图、边距吃满安全区、禁止留边却要求贴边物体内缩、速度与最小倍率不相容，分别会给出 `outside_source`、`padding_exhausts_safe`、`edge_needs_padding`、`scale_or_pan_conflict`。最后一种报告反向搜索中首次无法接续的帧和轴。任何镜头冲突都会清空整段 views，避免使用截短计划。应先定位出界的主体、检查最小字号与切点，再考虑扩大源图或改为后置字幕。

运行 `python _lib/test_framing.py`。测试覆盖一帧出现的道具、稀疏帧、切镜、最小字高、贴边、偏好让位和 Canvas 实际变换调用。没有渲染分集或评判美术效果。

## 把取景计划用于原生素材合片

`production_media.render_picture` 可直接接收上面求出的完整计划。传入已锁定源文件、起点和帧数的 `board`、项目目录 `root` 及暂存目录内尚不存在的文件路径 `dest`。上面的两帧示例仅适用于剪辑后恰好两帧的时间线。

```python
from production_media import render_picture

frames = render_picture(board, root, dest, tuple(plan["target"]), framing=plan)
```

- `board["aspect_ratio"]` 和 `board["fps"]` 描述原片。每段素材必须具有相同的源像素宽高并与 `plan["source"]` 完全一致。即使画幅比例相同，位置标注也不能直接套用到另一种分辨率。解码时逐帧核对尺寸和时间戳。
- `views` 从剪辑后的第 0 帧连续编号，数量等于各镜头 `duration_frames` 之和。每段素材先从 `src_start_frame` 取原帧，再按整片机位变换。需要在剪辑处换机位时，求解前把该点加入 `cuts`。调整剪辑后应同步更新逐帧标注再求解，帧数相同无法证明标注仍与画面对应。
- 输出尺寸必须等于 `target`，宽高为正偶数。可以把横屏素材直接重构为竖屏。图内窗口按浮点边界用 Lanczos 重采样，超出原图的区域留黑边。越界窗口缩小时先用 Lanczos 预滤，再用双三次插值按实际视口取景。随后按目标画幅合成 `post_layers`，贴图中心用目标宽高的比例，像素尺寸保持不变，起止帧在各自镜头内计数。固定字幕可以落在留边上。
- 输出为无声 MP4，保持原片帧率，函数返回核验后的总帧数。省略 `framing` 时沿用原画幅等比例缩放，允许各段原片分辨率不同。

运行 `python _lib/test_production_media.py` 可用临时色块复验横转竖、跨镜取景、留边上的单帧贴图和错误计划拦截。

## 少量关键框驱动整段取景

可把逐帧 `frames` 换成这组字段。示例是一个在 90 帧内移动的标签。

```json
{
  "source": [1600,900], "target": [1080,1920],
  "safe": [0.05,0.06,0.85,0.80], "frame_count": 90,
  "tracks": [
    {"id":"label","padding":2,"min_height":32,
     "keys":[{"frame":0,"box":[600,100,820,720]},{"frame":89,"box":[740,110,960,730]}]}
  ]
}
```

每条轨迹的首尾关键帧都可见。单个关键帧只出现一帧。四条框边在相邻关键帧之间按帧线性插值，急转或遮挡要补关键帧。主体消失再出现时，用同一 ID 写多段互不重叠的轨迹。跨切镜插值会被拒绝。

`studio.py PROJECT frame-plan regions.json --out views.json` 可以单独求解供 Canvas 使用。传入 `production picture --regions regions.json` 时使用原始框，自动从已选镜头推导切点。若手写了 `cuts`，它必须与整片切点一致。命令和版本规则见[共享制作流程](INFRA.md)。
