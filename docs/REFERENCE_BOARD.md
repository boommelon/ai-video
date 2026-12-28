# 逐镜参考图

把本镜需要的授权静态图列在一起。相邻镜头沿用同一字母指代同一主体。两种板都只给创作者和生成模型认图，均不进入时间线，不占片长。

| 需要解决的问题 | 调用 | 读图方式 |
| --- | --- | --- |
| 谁拿什么、在哪儿、参考什么画风 | `build_board` | 每格独立等比放大或缩小，按字母和行列认图。格内大小没有物理含义 |
| 换镜后角色和道具的相对大小漂移 | `build_scale` | 整组只用一个比例，底端落在同一条基线上。看轮廓高度，数字供核对 |

普通板借鉴懒贝把角色、道具、地点集中展示并把认图与正片分开的做法。[Mr.Iancu 的访谈](https://thegenerated.com/stories/mr-iancu-on-ai-anime-draw-the-size-or-the-model-guesses)记录了只写高度仍会漂移、画出大小对照后有所改善的个案。可在同尺板中放一个熟悉的角色作参照，逐镜检查结果。模型未必能准确读数或保持比例。

## 一个镜头的用法

使用仓库的 Python 和 Pillow（支持 `ImageFont.load_default(size=...)` 的版本）。导入路径包含 `_lib`。以下文件名是示例，替换为自己的素材。每次调用选择 1 至 6 张，按输入顺序从左到右、从上到下排。

```python
from reference_board import build_board, build_scale

items = [
    dict(id="A", role="character", description="橙色人偶", file="橙.png", height_m=1.8),
    dict(id="B", role="prop", description="蓝色圆盘", file="圆盘.png", height_m=0.6),
    dict(id="C", role="place", description="向右上升的缓坡", file="坡.jpg"),
]
board = build_board(items, "assets", "shot03.png")
scale = build_scale(items[:2], "assets", "shot03-scale.png")
prompt = board["prompt_prefix"] + scale["prompt_prefix"] + "A 在坡底接住从右侧滚来的 B。"
```

本例同时送两张板，按普通板、同尺板的顺序附图。只送其中一张时取对应的 `prompt_prefix`。下一镜若只拍圆盘，沿用 B 并只传 `[items[1]]`。相同组合可直接复用已有 PNG 与清单。别把上一镜的位置描述沿用到重新排过的板上。

- `id` 为板内唯一的大写英文字母。角色用 `character`，道具用 `prop`，景位用 `place`。用 `style` 时前缀会注明仅参考画风，可在中文短描述中进一步限定光色或笔触。描述只进入清单和前缀。
- `file` 是素材根目录下的相对路径。建议一图一个完整主体。图像按 EXIF 转正，透明部分合成到浅色底，原图保持不变。
- **调用同尺板即表示已核实完整主体并裁净上下留白。** 每项提供正有限数 `height_m`，单位米，对应图中竖直方向的真实高度。不要用横放物件的长度代替高度。优先使用正视、无投影的透明底全身图。普通板忽略高度。
- 目标是已有目录中尚不存在的 `.png`，默认 `size=(1600, 900)`。函数不写旁文件，不执行送模。已有目标会报 `FileExistsError`。缺图、越界路径、重复字母、损坏或全透明图片都会中止生成。

## 清单与复核

返回可直接序列化的字典。`kind` 为 `board` 或 `scale`，另含 `width`、`height`、`prompt_prefix` 和有序的 `regions`。每个区域保留字母、用途、描述和相对文件名，另含原文件 `sha256`、转正后尺寸 `source_size`、中文位置 `position` 和实际贴图矩形 `box=[左, 上, 右, 下]`。坐标以左上角为零点，向右向下为正，右边和下边不计入，包含源图自身的透明部分。

同尺板另有 `pixels_per_meter` 和 `baseline_y`。各图下边等于基线坐标，高度等于 `height_m × pixels_per_meter` 四舍到最近整数像素，误差至多半像素。遇到超宽图时整组缩小。若标注放不下或主体尺寸会舍入为零，请增大画布或减少同板对象。

程序可发现文件解码失败、透明空行及部分纯色留边。它无法判断原图是否缺脚、断尖、被遮挡或带有透视缩短，也可能把纯色外框当作留白。送模前核对原图和两张板，再看相邻镜头中同一物体与角色的大小关系。

在仓库根目录运行 `PYTHONPATH=./_lib python -B -X utf8 -m unittest _lib/test_reference_board.py`。测试在临时目录绘制人偶和色块，覆盖两种板各 1 至 6 张、宽图、方向、透明、错误输入和防覆盖。
