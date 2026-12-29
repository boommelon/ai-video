# 封面跟着剪辑走

同一条片子，讲解版想让观众看到过线后的绿灯，悬念版只露出过线前的黄灯。给时间线上的变化取一个名字，在 `episode.json` 里选一次。片头加长后重跑 `cover`，两版会各自取回那一刻。

## 最少写什么

已有主题、平台和标题的工程，在 `cover` 里补 `"pick":{"event":"cross"}` 就能取事件帧。只有镜号时用 `"pick":{"shot":"track"}` 取镜头中间帧。运行以下命令时把 P 换成工程目录。

```sh
python _lib/studio.py P edit-map --timeline src/timeline.json
python _lib/studio.py P cover --plan
python _lib/studio.py P cover
```

第一步可查现有镜号和事件。第二步只用 Python 标准库，返回各平台实际配置、目标路径、时钟、锚点、候选区间与选中帧。不读视频或图片，不写工程。第三步在本地生成 JPG 和 Studio 回执，需要 Pillow、已安装的 Chrome 或 Chromium、能显示文案的字体。取帧还需要 FFmpeg。可用 `CHROME_PATH` 和 `FFMPEG` 指向现有程序。

横屏校准例子用这份 `src/timeline.json`。画面由工程自己的母版提供。

```json
{
  "fps": 10, "durationFrames": 28, "events": {"cross": 0.9},
  "shots": [
    {"id":"lead",  "start_frame":0,  "end_frame":4},
    {"id":"track", "start_frame":4,  "end_frame":14},
    {"id":"end",   "start_frame":14, "end_frame":28}
  ]
}
```

下面是对应的 `episode.json`。已有工程只需合入 `cover`。默认母版为 `out/track.mp4`。

```json
{
  "id": "track", "width": 320, "height": 180, "fps": 10,
  "cover": {
    "platforms": ["bilibili", "douyin"],
    "theme": "dark", "accent": "#E0ECFF", "badge": "轨道实验",
    "headline": "过线后\n亮起了绿灯",
    "pick": {"shot": "track", "event": "cross", "window": [1, 3]},
    "variants": {
      "douyin": {
        "theme": "neopop", "accent": "#D9FF72", "headline": "差一步\n会变色吗？",
        "pick": {"window": [-3, -1]}, "crop": [0.2, 0, 0.8, 1]
      }
    }
  }
}
```

## 改剪、改图和改字

- 使用 [edit-map 的显示时钟](INFRA.md)。帧号从 0 开始，镜尾不含在本镜。事件用时间线已有的秒标记或镜内动作节拍。窗口是相对事件的帧偏移，只有镜号时相对镜头起点。两端都算，只在本镜内取交集的中点，两帧并列取较早一帧。本例 F9 前取 F7，后取 F11。
- 同一事件出现多次就用 `shot` 限定。缺失、仍重名、整段越界、使用随插镜变化的自动编号都会报错。只填事件时，如果上次同平台回执里的同名事件换了镜头，须指定镜号。只有全片事件而没有分镜的时间线，以整片为界。工具不判断画面含义和动作是否清晰。
- `variants` 按启用的平台覆盖 `theme`、`accent`、`badge`、`headline`、`subline`、`assets`、`pick` 和 `crop`。只写 `window` 继承锚点，另给镜头或事件则替换整项选择。取帧时可以再配一张图。例子中的 `crop` 只放大画面中间 60% 的宽度，依次填归一化左、上、右、下边界。省略时保留整帧。
- 手绘图可以继续只用 `assets`。某个平台设 `"pick":null,"assets":["art/drawing.png"]` 就能取消继承的取帧和裁切。未选主题的 blank、adaptive 项目仍跳过。沿用 daylight、dark、noir_terminal、whiteboard 和 neopop 五种主题。强调色用三位或六位十六进制，徽标自动选对比度更高的黑字或白字。
- B 站输出 1920×1080，抖音 1080×1920。小红书按母版方向输出 1920×1080 或 1080×1440。这些是项目本地规格。竖屏文字给右侧留 15%、底部留 20%。文本按纯文字转义，可手动换行。字太多缩至短边 5% 仍放不下时会保留旧版并报错。

## 文件和版本边界

`output_mp4` 和 `cover.timeline` 可指定工程内相对路径。生成取帧封面时按显示序逐帧核对时间戳、总帧数、方形像素和声明的画幅，再用 [FFmpeg select](https://ffmpeg.org/ffmpeg-filters.html#select_002c-aselect) 按序号提取，同一帧只抽一次。回执的 `source.binding` 标明证据范围。

| 来源 | 能核实的内容 |
| --- | --- |
| `studio` | 复用 Studio 制作状态和渲染回执校验，要求当前母版及 `src/timeline.json`。封面本身不重渲染视频 |
| `recut` | 同目录有 [recut](RECUT.md) 生成的 `recut.mp4`、`timeline.json` 和 `recut.json` 时，核对两份输出摘要 |
| `external` | 记录视频和时间线各自的摘要与时钟。相同时长和帧率的另一支片也能通过时钟检查，须由提供者确认版本对应 |

各平台按最终配置、素材和取帧来源分别缓存。只改一版的标题可复用另一版。换母版或改时间线会更新所有取帧版。输出与素材不能重叠。没有回执的同名文件默认保留，`cover --force` 会替换并重做全部目标。已跟踪文件被手动修改后会重新生成，手绘原件请单独保存。所有待更新文件成功后才与回执一起提交。沿用[项目的本地文件恢复机制](INFRA.md)，不要并发覆盖同一工程。换浏览器或字体后如需刷新，请用 `--force`。

## 复测

```sh
python -S _lib/test_cover_edits.py Choices
TEST_REAL_COVER=1 python _lib/test_cover_edits.py Browser
```

- 只读[编号工程 017](../017-vox-v4/src/timeline.json) 的两次 `stamp`，单给事件拒绝猜测，指定末镜后选中 F1538。[B006 两版时间线](../b-vibe/b006-on-the-way/) 的 `headlight_peak` 从 F1668 移至 F1596，旧帧号已经落到下一镜。这是元数据对照。
- 另用原创无声校准图形生成横竖两条 28 帧测试源，轨道镜头从 F4 后移到 F14，总长不变。两种画幅的过线前后取帧都从 F7、F11 移至 F17、F21。旧帧号此时只能取到空白引子。测试还会换错帧率、帧数和画幅，三种都应拒绝。
- Linux 本地 Chromium 161、FFmpeg 9.0.2、Pillow 13.0.0 实测如下。JPG 长宽各缩至六分之一，按[测试中的颜色范围和横向位置](../_lib/test_cover_edits.py)核对圆点。两次改剪前后共 8 张图，对侧颜色均为 0 像素。竖屏母版的小红书版另用 `[0,0.3,1,0.7]` 聚焦轨道，抖音版用 `[0,0.24,1,0.76]`。

| 母版 | 目标 | 缩略图 | 圆点 | 初版像素 | 后移版像素 |
| --- | --- | --- | --- | ---: | ---: |
| 横屏 | B 站 | 320×180 | 绿 | 272 | 272 |
| 横屏 | 抖音 | 180×320 | 黄 | 569 | 569 |
| 竖屏 | 小红书 | 180×240 | 绿 | 657 | 657 |
| 竖屏 | 抖音 | 180×320 | 黄 | 653 | 653 |

同一轮撤去竖屏母版的小红书裁切后，绿点缩至 116 像素，抖音版命中缓存。再换入超长标题，生成报错，两张旧图和回执的字节均未改变。实测 Chromium 在截取 1080×1440 图片前曾以 1080×1240 的窗口布局，因此字号、留白和安全区都按最终图片尺寸计算。

平台覆盖的设计借鉴 [OpenUSD 的局部选择](https://openusd.org/25.11/tut_authoring_variants.html)，具体继承规则见上文。徽标颜色使用 [W3C 相对亮度公式](https://www.w3.org/TR/WCAG22/#dfn-relative-luminance)。不同字体、编码器或浏览器下的像素数可能略变。校准只验证取帧、构图与缩略识别，未测试真实观众和发布平台。[YouTube 的官方封面实验](https://support.google.com/youtube/answer/16391400?hl=en)按观看时间评估，且不支持 Shorts。这里没有点击率或观看时长结论。
