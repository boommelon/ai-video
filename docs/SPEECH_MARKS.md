# 跟着第二次「开」点亮画面

一句试探，一句确认。要让物件只在确认时亮起，可以给这句字幕取名，把切换、重音和点击都挂到它的实读起点。改句间停顿、换录音、改显示文案后，重新跑 `audio` 即可。横竖版共用这一套时间，画面仍由分集组件表现。

## 配置一处表演

下例是 `episode.json` 中的两段配置，使用已有的本地分段录音。两份 WAV 分别放在 `audio/chunks/first.wav` 和 `audio/chunks/reply.wav`。音频路径均相对工程目录。

```json
{
  "tts": {
    "enabled": false,
    "chunks": [
      {"id": "first", "text": "开", "gap_after": 0.2},
      {"id": "reply", "text": "开", "gap_after": 0}
    ]
  },
  "audio": {
    "bgm_style": "none",
    "lead_in_sec": 0,
    "pause_policy": {"mode": "preserve_natural"},
    "speech_marks": "audio/takes.json",
    "cues": [
      {"id": "ask", "match": {"chunk": "first"}, "display": "开？"},
      {"id": "answer", "match": {"chunk": "reply"}, "display": "开！"}
    ],
    "segments": [
      {"id": "dark", "t": 0},
      {"id": "light", "anchor": {"cue": "answer"}}
    ],
    "beats": [{"anchor": {"cue": "answer"}, "kind": "accent"}],
    "sfx": [{"segment": "light", "kind": "ui_click"}]
  }
}
```

| 想用的时刻 | 写在 `segments`、`beats` 或 `sfx` 的条目中 |
| --- | --- |
| 这次表演的起音 | `"anchor": {"chunk": "reply"}` |
| 全文第二次「开」 | `"anchor": {"match": "开", "occurrence": 2}` |
| 同一段内第二个「开」收音后 10 毫秒 | `"anchor": {"chunk": "reply", "match": "开", "occurrence": 2, "edge": "end"}, "offset": 0.01` |
| 命名字幕实读结束前 50 毫秒 | `"anchor": {"cue": "answer", "edge": "end"}, "offset": -0.05` |

- `chunk` 对应分段 ID，`cue` 对应本次混音生成的字幕 ID。省略字幕 ID 时沿用 `c1`、`c2` 等。字幕的 `match` 也可写成 `{"chunk":"reply","match":"开","occurrence":2}`，给一句中的某次发音单独配字。字幕须按实读顺序排列。
- 结构化匹配从 1 计数，按匹配起点计入重叠，单次匹配不能横跨两段。多次命中必须给 `occurrence`。字、段、序号或边界不符会报错。只写 `chunk` 取整段首字至末字。旧字符串锚点仍取全文首次命中，保留 `fallback_t`。旧字符串字幕仍按顺序向前找。
- 对象锚点默认取 `start`，不预跳。用同级 `offset` 加减秒数，或用 `lead_s` 提前，二选一。旧字符串场景仍默认提前 0.1 秒。切勿同时指定绝对时间或回退时间。需要收音后反应时，给末句留够 `gap_after`。混音结束处已经没有可放点击的采样。
- 现有自动对齐环境可省略 `speech_marks`，沿用原清理和对齐流程。对象定位要求字戳和清理后的分段文字、先后顺序、区间一致。字戳越过录音边界或相互覆盖时，先核对对齐结果。已有[外部剪辑](INFRA.md)仍受原保护，镜号、边界、重音或字幕有冲突时保留旧版本。

## 离线标注和导出

`audio/takes.json` 用分段 ID 作键。示例假定每段 0.5 秒，起音在本段 0.1 秒。把示例中的摘要换为各段 WAV 文件的实际 SHA-256 小写十六进制值。重录后重新核实该段的字戳和摘要。只改片头、顺序或段后气口无需重标。

```json
{
  "first": {"wav_sha256": "<第一段摘要>", "stamps": [{"c":"开","t0":0.1,"t1":0.5}]},
  "reply": {"wav_sha256": "<第二段摘要>", "stamps": [{"c":"开","t0":0.1,"t1":0.5}]}
}
```

每字一项，使用本段 WAV 起点起算的秒数，按原文保留汉字、字母和数字。离线模式保留自然停顿，不支持同时压缩段内气口。它跳过自动转写和语音指标计算。标注与音源均参与缓存和写入前复核。勿把输出的全片字表作为输入。

```sh
python -c "import hashlib, pathlib
for name in ('first','reply'):
    with pathlib.Path('P/audio/chunks', name+'.wav').open('rb') as f:
        print(name, hashlib.file_digest(f, 'sha256').hexdigest())"
python _lib/studio.py P audio
python _lib/studio.py P captions --layout portrait --stamps audio/char_stamps.json --out out/portrait.vtt
python _lib/studio.py P recut --cues answer ask
```

`src/timeline.json` 中命名或结构化字幕的 `speechT0`、`speechT1` 记录实读区间。`t0`、`t1` 供[字幕导出](CAPTIONS.md)和[试剪](RECUT.md)使用。字幕提前和延留只占用空隙。相邻字幕连续显示时，优先在两句间的整帧边界交接，末字所在字幕保留到录音结束。气口内没有可用帧边界且两句共用一帧时，仍需成组选取。试剪后使用新版字幕时间线，勿复用旧全片字表。

`build_voice_and_align` 仍返回四项。第四项可按原接口调用，`find_t.spans` 记录清理后各段在 24 kHz 旁白中的起止采样，右端不含。Studio 把语音混音补到覆盖全部样点的整帧，保留原始字戳。点击按 48 kHz 最近采样放置，画面在符合条件的帧响应。这里的点击时间指起音，波形峰值可能稍晚。

## 复验

在仓库根目录执行。使用 Python 3.11 以上、NumPy、SciPy 和已有 FFmpeg。测试自行创建临时工程、无音乐校准噪声、脉冲和标注。

```sh
python _lib/test_speech_marks.py -v
python _lib/test_dialogue_duck.py
```

- 30 fps 横屏两段各 0.5 秒。旧字符串使第二次揭示落在 0.10 秒，旧末字幕在 1.12 秒结束，漏掉 1.18 秒的脉冲。气口从 200 改为 500 毫秒后，首个重音仍为 0.10 秒，第二次切换和重音从 F24 移至 F33。点击分轨起音从样点 38400 移至 52800。母带左右声道差与点击分轨互相关峰值在零延迟。母带滤波有前振铃，不能用第一个非零样点判断整体偏移。
- 同一工程单选第二句，出点分别为 1.20、1.50 秒。互换两句，调用原试剪的 PCM 裁切路径，全部双声道样点与按预期重排的母带相等，尾脉冲保留。
- 24 fps 竖屏在一段内重复两次，换录音后第二次收音加 10 毫秒，点击从样点 54482 移至 56954。录音共 60106 个混音样点，旧百分秒舍入只留 60000 个。样点 60056 的脉冲在母带和单句试剪中都保留，末帧余量为静音。
- 以上仅验证时间线、WebVTT、WAV 和试剪 PCM。未用真人录音、真实对齐模型或生成服务，未渲染、封装视频或人工听审。两段横屏短校准声的混音实测均为 −16.16 LUFS，低于成片目标。这组测试衡量时序，未作交付验收。

### 到了换句点，哪一句应该亮

[AcousticTimeline.ts](../_lib/src/AcousticTimeline.ts) 的 `activeCue` 现在按左闭右开取字幕。旧版在 `ask.t1 = answer.t0 = 23/30` 的交界处仍显示前句，新版在 F23 就切入 `answer` 的第 0 帧。安装 [_lib 依赖](../README.md#扩展回归)后执行 `node _lib/test_acoustic_timeline.cjs`，通过 esbuild 直接编译并运行 `resolveDirectorFrame` 和 `resolveStageFrame`，分别覆盖 24、25、30、60 fps 的前一帧、切点和终点。

首个场景从 F0 起可见。若要等到某句话才揭开答案，先提供一个起始场景，再把下一场绑到对应词。最后一个显示帧之后的结构化视觉重音需要留尾。声音和视觉分别保留原始采样时间与首个可显示帧。重复镜号、场景区间颠倒或无法显示时会中止，不覆盖已完成的混音。

## 参考

命名时点参考 [Google 的音频相对时间标记](https://docs.cloud.google.com/text-to-speech/docs/reference/rest/v1beta1/text/synthesize#Timepoint)。[Manim Voiceover 的书签实现](https://voiceover.manim.community/en/stable/_modules/manim_voiceover/tracker.html)示范了词边界与场景时钟的关联。这里直接使用匹配首末字的实读边界，缺字时不做时长插值。
