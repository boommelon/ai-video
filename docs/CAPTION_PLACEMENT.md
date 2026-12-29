# 让字幕避开动作和图解

在 [Studio 字幕](CAPTIONS.md) 导出时加 `--avoid` 和 `--layout`。传入与画面同版的[取景输入](FRAMING.md)，就能把动作手部、公式、人脸或品牌所在的框留给画面。每页在整个显示区间内保持一个位置。对白、说话人和作者写的音效提示共同占位，最后写入可切换的 WebVTT。省略 `--avoid` 时沿用旧字幕版式。导出只用 Python 3.11+ 标准库。

## 先试一个移动刻度

以下命令在仓库根目录创建一个临时工程。红色刻度的范围从左向右扫过，只有中段经过字幕。横竖版分别以各自目标画幅求解。

```sh
P=$(mktemp -d ./caption-demo.XXXXXX)
python - "$P" <<'PY'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
timeline = dict(fps=10, durationSec=2, cues=[
    dict(t0=0, t1=2, speaker="甲", text="读数 24 mm"),
    dict(t0=.5, t1=1.5, speaker="乙", text="对齐")])
(root/"timeline.json").write_text(json.dumps(timeline))
for layout, target, y in [("portrait", [360,640], 246), ("landscape", [640,360], 282)]:
    spec = dict(source=[640,360], target=target, frame_count=20, tracks=[
        dict(id="dial", padding=3, weight=0, keys=[
            dict(frame=f, box=[x-10,y-10,x+10,y+10]) for f,x in [(0,240),(19,400)]])])
    (root/f"{layout}.json").write_text(json.dumps(spec))
PY
python _lib/studio.py "$P" captions --timeline timeline.json --layout portrait --avoid portrait.json --out tall.vtt
python _lib/studio.py "$P" captions --timeline timeline.json --layout landscape --avoid landscape.json --out wide.vtt
```

Studio 的输入输出都使用工程相对路径，拒绝绝对路径和越界链接。可同时加 `--sounds sounds.json` 和 `--stamps audio/char_stamps.json`。替换旧字幕须显式给出 `--replace`。输入内容在导出期间发生改变、排不下或写入失败都会中止交付。

## 框、时钟和播放器

- `--avoid` 接收 `source`、`target` 加逐帧 `frames` 或 `frame_count + tracks`。框按源图的左、上、右、下像素边界填写，`padding` 是目标像素。缺框的帧没有保护。变向处要补关键框，单帧闪现可以只写一个键。不要只交 `views`，相同机位下物件可以出现在不同高度。
- 用与成片一致的取景参数和 `cuts`。手写输入按 `frame-plan` 原样求解，`production picture` 自动推导的切点也要填回。已有成片按屏幕坐标标框时，设 `source` 与 `target` 同尺寸，保留默认整幅取景、倍率 1，框和边距不能出画。导出字幕不会改变底图，也无法移除已烧录的字。
- 时钟取自 `compile_edit`。保护框覆盖剪辑后全片，帧数必须一致。时间线未填帧率时可在区域文件中给出整数 `fps`，两处都缺省时使用 30。对 `production track` 的 `source_edit` 另核帧率、镜号、镜长、切点以及时间线上已有的素材摘要和入点。只有对白而无对应镜头信息时，需补齐镜头或按最终画面重新标框。字幕工具不读取原片，无法从时长推断素材是否同版。
- 每页按毫秒左闭右开。相交的显示帧全部参与投影，页界落在一帧内部时两页都保护这一帧。两条字幕是否同屏仍按毫秒判断。复用原有关键词、标点、说话人、逐字或估时分页。每页至多两行，同屏至多三条。避让模式对拉丁字母预留更多宽度，可能多分一页。
- 默认先尝试原轨位，然后横移、换行区。每个候选都要通过全页逐帧检查。动态规划保留同屏组合，允许前一句为后来只有一处能放的提示让位。同轨相隔不超过 500 毫秒时，换锚点和移动距离都会增加代价。思路参考 [Mapbox 的多个候选锚点和稳定位置](https://docs.mapbox.com/help/dive-deeper/optimize-map-label-placement/)。
- [WebVTT 定位规则](https://www.w3.org/TR/webvtt/#webvtt-cue-settings)中的 `line` 用顶部百分比，`position` 用水平中心，`size` 用栏宽，文字居中。按短边的 6% 估全角字宽，每行预留短边的 9% 高度，另加内外余量。竖版候选框限制在横向 5%–85%、纵向 4%–80%，横版限制在 5%–95%、4%–96%。取景的 `safe` 约束主体入画，字幕使用上述独立范围。
- `layout.placements` 给出来源、起止毫秒和目标像素预留框，可按页复查。`layout.fast` 仍提示每秒超过 9 个全角字宽的页面。出现 `no safe placement` 时查看条目、时间和冲突对象。候选有限，可能漏掉狭小空隙。请缩短文案、调整提示时间或重新构图。程序不会删句、缩字或把冲突页写成可读结果。

## 先放标牌，再排字幕

在 `production.json` 的 `post_layers` 里给可以换位置的图层加 `"avoid":true`。用同一套保护框执行 `production picture`。标牌中心仍然按目标画幅比例填写，每层显示期间保持一个位置。优先原位，再试镜面对称位置和安全区内的候选。固定图层保持原位，其他自动标牌与字幕都给它让路。

```json
{"post_layers":{"a":[{"asset":"title","frame":0,"end_frame_exclusive":5,"x":0.45,"y":0.65,"avoid":true}]}}
```

```sh
python _lib/studio.py P production picture --regions regions.json --size 1080 1920 --out public/moved.mp4
python _lib/studio.py P captions --layout portrait --avoid public/moved.picture.json --out out/moved.vtt
```

有保护框和贴图时，合片回执的 `screen` 保存每帧投影后的主体框及所有贴图的外接框。用这份回执作为 `--avoid` 输入，字幕会同时避开两类遮挡。会核对对应 MP4 字节和布局摘要。只有 `regions.json` 时只考虑主体。含自动图层时需要传入保护框，找不到位置不会覆盖旧输出。位置变动只影响后期，底片与领取次数保持不变。

[实测](../_lib/test_layer_placement.py)从 320×180 转到 180×320，蓝标牌与红色移动目标在中间帧相遇。两端均可见红块，原位放置的中间帧红色像素为 0，移动后中间帧保留 192 个。保护区域由作者提供，透明贴图按整个矩形估计，可能过于保守。贴图互斥求解针对少量同时在场的图层，候选组合多时开销上升。

## 给其他合成器复用

在 `_lib` 中可以直接运行下例。贴图中心是目标比例，避碰用目标像素外框。例中 240×88 的贴图在中间帧会挡住刻度，求解后整段固定在第二个位置。

```python
from screen_layout import Page, place_pages, project_regions

regions = dict(source=[1920, 1080], target=[1080, 1920], frame_count=5,
               tracks=[dict(id="dial", weight=0, padding=3, keys=[
                   dict(frame=f, box=[x-18,684,x+18,720]) for f,x in [(0,830),(4,1090)]])])
obstacles = project_regions(regions)
boxes = ((366,1204,606,1292), (366,686,606,774))
pages = [Page("plate", 0, 5, boxes, track="measure")]
pick, = place_pages(pages, obstacles, safe=(54,96,918,1536))
assert pick == 1
l, t, r, b = boxes[pick]
xy = dict(x=(l+r)/2160, y=(t+b)/3840)
```

`project_regions` 返回全片逐帧的 `{id: box}`，含目标边距。`Page` 接收标签、开始帧、排他结束帧、按偏好排序的完整外框，以及可选的连续轨名。按开始时间排序后一起求解，返回每页从零起的候选下标，失败抛出 `ValueError`。默认用帧号，相邻页考虑稳定性。显式传 `fps=整数` 时所有页时间改用毫秒。适合少量并发对象，组合数量随同时出现的图层数增加。

接入 `post_layers` 时先将镜内帧号加上该镜在全片的起始帧。按贴图实际像素大小和合成取整计算外框，包含阴影、引线等。把选中的 `xy` 更新到原贴图记录，保留镜内时段、素材和摘要。若字幕已定版，可把每个 `layout.placements` 的预留框加入对应帧的障碍字典。生产合成入口尚未自动调用此接口。

## 实测与边界

```sh
(cd _lib && python -S -m unittest test_caption_placement test_captions test_recut test_edit_map test_framing)
TEST_CAPTION_BROWSER=1 python _lib/test_caption_browser.py
```

第一组在本机通过。用 14 份 A、B 线原始时间线及合成保护框复核 197 条字幕，竖版 253 页，横版 214 页。两版各有 5 页触发读速提醒。逐句核对文字、说话人、毫秒端点和翻页连续性。另测逐字定时在 2.400 秒换区、同机位不同主体高度、同屏抢位、全屏封锁和输入变化时保留旧文件。

第二组需本机已有 Playwright、Chromium、Pillow、NumPy 和支持 VP8 的 FFmpeg。测试生成 6 秒无声色块视频，在离线临时页面中用原生 `<track>` 加载 Studio 写出的字幕。取 0.10、1.05、1.85、2.45、4.45 秒，读取活跃字幕和开关字幕后的像素差。Chromium 161.0.8219.4 默认字号下，1.05 秒两句对白和一条提示同屏，结果如下。

| 画面 | 关闭字幕时的红色像素 | 固定版式改变的像素 | 避让后改变的像素 |
|---|---:|---:|---:|
| 360×640 横转竖 | 1224 | 756 | 0 |
| 640×360 推近 | 576 | 408 | 0 |

红色基准取 R 大于 200 且 G 小于 50 的像素。开启字幕后，任一通道与基准不同就计为改变。避让版在默认字号及 20.7 px 字号下均未改变基准区域。每条提示框内检查亮字，双行页检查字形高度，同时检查框外无像素变化。两种尺寸的短边均为 360，放大字号相对本次默认 18 px 增加 15%。

这些是自动校准结果。不同字体、字幕偏好、控件、平台重排及更大字号仍可能改变边界，需在目标播放器复看。未重渲染分集，未对历史成片做人工连看、听审或观众理解测试。
