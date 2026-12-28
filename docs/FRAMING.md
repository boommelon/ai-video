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

## 已有原片，给一次框再跟随

同一个标签从左侧移到右侧又回来，首尾框完全相同。只在端点之间插值会漏掉中间的动作。可以让 `production track` 先从原片追踪一处稳定细节，把每次变向转成可编辑的关键框，再由整镜求解器决定是否需要移动镜头。适合讲解里的活动标签、平移的产品或道具。人物转身、拉近和被遮挡时仍应拆段标注。

先按[共享制作流程](INFRA.md)选好各镜原片，安装[扩展依赖](../CONTRIBUTING.md)。以下是两镜工程的 `seeds.json`，按实际镜号与源画面填写。

```json
{
  "source": [1600, 900], "target": [1080, 1920],
  "safe": [0.05, 0.06, 0.85, 0.80], "max_pan": 24,
  "by_shot": {
    "a": [
      {"id":"label", "box":[600,100,820,220], "feature":[615,115,655,155], "radius":48},
      {"id":"title", "box":[500,720,940,780], "radius":0, "min_height":32}
    ],
    "b": [
      {"id":"label", "frame":2, "box":[80,300,264,420], "feature":[92,312,132,352]}
    ]
  }
}
```

```sh
python _lib/studio.py P production track --regions seeds.json --out regions.json
python _lib/studio.py P frame-plan regions.json --out views.json
python _lib/studio.py P production picture --regions regions.json --size 1080 1920 --out public/vertical.mp4
```

结构化动作在 `track` 和 `picture` 两步都要传同一份 `--reviews review.json`。中间一步可省略，也可将输出交给 Canvas。跟踪和重构图均不会领取新的生成任务。

- `by_shot` 为每个镜号写一个列表，无保护要求的镜头写 `[]`。每次切镜后重新标首框。镜内可同时跟随多个主体，沿用 `anchor`、`padding`、`weight` 和 `min_height`。
- `frame` 从**选中区间**的第 0 帧开始，默认为 0。`end_frame_exclusive` 默认到该镜结束，不含终点。比如镜内 F12–F15 遮挡，可将前段终点设为 12，使用相同 id 从 F16 另起一段。空档不承诺保留主体。
- `box` 是该段第一帧要完整保留的框。`feature` 是框内随主体一起移动的图案，默认整个框。两者都用**原图整数像素边界**。优先选有辨识度的小图案，避开背景或重复纹理。框随图案等量平移，宽高固定。
- `radius` 为相对上一帧的每轴搜索半径，默认取源长边的 4% 四舍五入、至少 8 像素。0 表示该框固定。搜索半径控制能追多快，`max_pan` 控制镜头能移多快。大模板与大半径会增加耗时和内存。
- 输出使用**全片帧号**。匀速段保留首尾，转折处保留关键框。可直接编辑 `tracks` 再求解。`source_edit` 绑定帧率、镜序、镜号、原片摘要、入点和长度，`production picture` 会拦截错版。改剪点后先核对起始框，再输出到新文件。单独的 `frame-plan` 没有原片信息，只计算几何。

### 如何判断是否跟丢

借鉴 [Premiere 的可编辑路径](https://helpx.adobe.com/uk/premiere/desktop/add-video-effects/commonly-used-effects/add-auto-reframe-effect-to-a-clip.html)以及 [Kalal 等人的前后向一致性检验](https://dspace.cvut.cz/bitstream/handle/10467/9553/2010-forward-backward-error-automatic-detection-of-tracking-failures.pdf)。本地通过 [SciPy 互相关](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.correlate.html)计算[模板平方差](https://docs.opencv.org/4.x/de/da9/tutorial_template_matching.html)。每帧和起始图案匹配，再用新位置的画面回查上一帧。镜内不更新模板，以减少累积漂移。

8 位 RGB 均方根误差超过 24、最优和次优差距小于 1、反查任一轴偏移超过 1 像素或保护框出界时，命令报镜内、原片和全片帧号并停止，不写残缺轨迹。这些阈值是工程选择，不代表识别准确率。相似图案交叉或目标移出搜索范围仍可能跟错。应复看转向、遮挡与切点，必要时换细节或手改关键框。

![第一镜同帧对照，首尾插值在 F4 丢失白色标记，局部跟踪保留标记](framing-comparison.png)

运行 `python _lib/test_framing_tracking.py` 复现。临时标记在两镜内往返，160×90 转 90×160。仅用首尾框时，第一镜 F4 解码后红通道大于 180 的像素数为 0。给每镜一个初始框后，生成 6 个关键框，14 帧中每帧都超过 300 个亮像素。两个版本共用两次领取。该测试检验标记是否入画，不能评价人物识别或观感。
