# 同一段对白的横竖版字幕

需要保护图解、道具和人物时，见[让字幕和标牌避开动作](CAPTION_PLACEMENT.md)。

原有 `captions` 默认照录每句时码和已有换行，播放器可以自行折行。如果讲解一整句有 42 个字，或竖屏对白还要容纳说话人和音效，可以单独导出两份有版式的 WebVTT。原始时间线、混音和画面均保持不变。

```sh
python _lib/studio.py 013-dual-machine-agent captions --layout landscape --out out/wide.vtt
python _lib/studio.py b-vibe/b006-on-the-way captions --timeline timeline_plan_v2.json --layout portrait --out out/tall.vtt
# 使用与当前声音同版的逐字时码和作者填写的声音说明
python _lib/studio.py P captions --layout portrait --stamps audio/char_stamps.json --sounds sounds.json --out out/tall.vtt
```

文件路径相对工程目录。已有输出要加 `--replace`。用 `recut` 调整过剪辑时，将 `--timeline` 指向新目录的 `timeline.json`，用独立输出名，勿套用重剪前的逐字时码。只导出字幕时无需连接语音模型。WebVTT 需要播放器加载字幕轨，现有画面里已经烧录的字仍会保留。

## 怎样读结果

- `layout.cues` 和 `layout.pages` 分别是原始条目数和实际显示的页数，均含音效。每页至多两行。长句分页共享一条连续时间轴，原句起止点按毫秒保留。说话人随第一页出现。音效优先放在上方，同一条字幕换页时保持位置。
- `layout.splits` 按源数组下标定位。比如 `dialogue[7]` 对应第八句，`cuts_ms` 给出相对于全片开头的换页毫秒数。提供 `--stamps` 后，按本句区间选取 `{"c":"字","t0":1.2,"t1":1.35}` 组成的数组片段。仅当汉字、其他字母和数字序列全部吻合，且页面时间严格递增，才用下一页首字时码，标记 `stamps`。
- 没有字表、显示词和实读词有差异，或多个页首字时码相同时，按各页文字宽度比例估算，标记 `estimated`。估时不计说话人。排版无法辨别同一稿件不同表演的语速变化，请对照声音检查换页。乱序、格式错误的字表会在写入前报错。
- `layout.fast` 标出超过每秒 9 个全角字宽的页面，含说话人、标点和声音描述。可以根据听审决定改稿或调整原时间线。程序不会自行改文案或延长一句去挤占下一句。

## 排版取舍

[Premiere 的字幕流程](https://helpx.adobe.com/premiere/desktop/add-text-images/insert-captions/create-captions.html)允许在转写后单独处理行数、句长和时间。本工具沿用已有对齐结果，将版式留到交付时处理。横版每行 16 个全角字宽，双行和读速提醒参考 [Netflix 简体中文字幕指南](https://partnerhelp.netflixstudios.com/hc/en-us/articles/215986007-Chinese-Simplified-Timed-Text-Style-Guide)。项目另设竖屏每行 12 个字宽，按 [WebVTT 定位规则](https://www.w3.org/TR/webvtt/)把横向区域设为画幅的 6% 到 84%，对白首行默认从画面高度的 65% 开始。这些参数是本项目的排版预设。

断行参考 [W3C 中文排版需求](https://www.w3.org/TR/clreq/)。在保留手写换行、常见标点禁则、英文单词、部分数量单位和 `keywords` 的前提下，先减少翻页，再平衡上下行并优先沿句读换行。特殊词组可在对应条目中写 `"keywords":["2.4公里","锦绣花园"]`。不可断开的内容超过行宽、音效描述超过一页、四条字幕同时出现或时间不足以分页时，命令会指出原条目，保留旧文件。

字宽采用 Unicode 东亚宽度估计。算法不包含完整的中文分词、字体测量和人脸检测。平台可能重排字幕或忽略位置，用户调大字号也会影响边界。成片仍需按实际播放器、画幅和声音复看。

## 复验

`python _lib/test_captions.py` 覆盖 13 份已有时间线的两种画幅、重复台词、时码错版、三条同时显示和替换失败。测试按原句复核文字、说话人、关键词、首末时码和页间连续性。未带字表时，013 的 12 句竖排为 22 页，B006 第二版 16 句竖排为 19 页，导航中的距离与时间均保留完整单位。逐字切页用校准时码验证，历史项目没有随库提供对应的逐字数据。

在本地 Chromium 用纯色背景加载两行满宽中文和同一时段的「敲门」说明，360 × 640 窗口中对白落在 x 54–269、y 420–466，声音说明位于 y 55–75。1280 × 720 窗口下对白位于 y 549–641，声音说明位于 y 66–106。上述坐标来自默认字号下的截图，不能代替平台兼容性或听审结论。
