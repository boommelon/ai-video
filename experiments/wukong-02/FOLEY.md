# 天门 02 · 先听清谁在发力

这一版单独合成动作声和环境声。无需运行 `score.py`，无配乐、外部采样、联网或账号依赖。按 [beats.json](src/beats.json) 的 24 fps 时钟工作，首帧为 0。

## 运行与复验

在临时工作目录执行。把 `src`、`lib` 改成这份仓库下的绝对路径。制作声音需要 Python 3.11+、NumPy 和 SciPy。实渲另需 Pillow、Playwright 和本地 Chromium，编码需 FFmpeg 或 imageio-ffmpeg。

```sh
src=/path/to/ai-video/experiments/wukong-02/src
lib=/path/to/ai-video/_lib
python "$src/render.py" 1080 hd --png
python "$src/foley.py" hd.json --video hd.mp4 --out take1
python "$lib/canvas_delivery.py" check take1/master.mp4 take1/preview.mp4 --frames 192 --fps 24 --events take1/events.json --reference take1/foley.wav --tolerance-ms 15
```

- 只做声音可用 `python "$src/foley.py" hd.json --out listen1`。需同版完整 192 帧轨迹，静帧试图的部分轨迹无法代替。若尚未渲染，可用 Node 22+ 执行 `node "$src/motion.js" --blocking > motion.json`，再把 `hd.json` 换成 `motion.json`。
- 声画合成要有同次渲染的 `hd.mp4`、`hd.json`、`hd.pair.json`。检查画面与轨迹摘要及动作帧表，拒绝混用旧版。摘要用于识别文件错配，不能证明镜内表演正确。
- 目标目录必须是新名字。单独拟音写出 48 kHz 双声道 `foley.wav` 和 `events.json`。双版另有 `master.mp4`、`preview.mp4`、`levels.json` 与听审用 `final.mp3`。检查通过才移出临时目录。
- `events.json` 记载六个离散瞬态的帧号、采样位置、声像及原始混音测量结果。`levels.json` 给出两版分别解码后的响度、真峰值、各锚点峰值偏移、与 WAV 对应窗口的波形相似度，以及预览与母版逐帧对比。15 ms 是本次 5 ms 能量窗口的工程容差。测量最大能量与起音听感有区别。

## 分层听审

[《雄狮少年 2》声音团队](https://powpost.co.nz/articles/2024/12/15/lymw4z8qjnyjw5rasb9eo5ryvh8unv)区分小幅空气摩擦和大体积空气位移，逐段核对拳脚动作。这里用尖、短的金属响声与低沉的掌压区分双方，用局部距离变化驱动脱离后的风声。[Sekuler 等的实验](https://people.brandeis.edu/~sekuler/papers/SekulerNature1997.pdf)观察了简单图形相遇时，短声对碰撞判断的影响。实验没有给出动画的最佳帧数。现场要分别静音和带声复看，防止靠声音掩盖没有碰到的画面。

| 位置 | 制作依据 | 复看问题 |
|---|---|---|
| F36 起跳 | 石面崩裂，风底随后放开 | 能否分清发力与掠过 |
| F108 撞掌 | 前段破风跟随棍尖速度和水平投影，接触处切断，换短促金属声 | 静音也能否认出第一次碰撞 |
| F111 压缩、F119 反推 | 掌棍共同位移带动摩擦，反向加速带起低风，持续声不设峰值锚点 | 能否听出先咬住、再推回，避免误听成连续击打 |
| F123 脱离 | 掌压取代金属响声，脱开后跟踪棍尖相对掌面的位移 | 单听声音时能否区分这一拍与首次撞掌 |
| F144、153、162 三道门 | 每道门有独立的短裂声和错开的碎屑尾音 | 手机单声道能否数出三道门，最后一道是否盖住回落 |

先用相同画面静音复述，再播放纯拟音版，记录首次误读的帧号和原因。自动检查无法判断角色辨识度、重量感、音色喜好或正式配乐中的遮蔽。

## 历史入口与失败复现

旧 `export.py` 把 191 帧画面与 8 秒声音合成后仍可返回成功。新版 `export.py hd` 沿用 `hd.mp4`、`score.wav` 和原交付文件名，使用共享双版导出。输入须为真实 1080p，避免将草稿放大成母版。其余名称如 `export.py raw` 从 `raw.mp4` 出 360 宽草稿，也会解码核对 192 帧、时间戳及声音指标。可用 `--mix` 指定自备的 48 kHz 双声道 WAV。历史混音没有本版拟音锚点，不声明接触时序验收。已有文件默认受保护，明确覆盖时另加 `--replace`。每版的 `*-level.json` 保留 `input_i`、`input_tp`，其余字段改用共享检查报告。

```sh
python "$src/test_foley.py"
TEST_FULL_CUT=1 python "$src/test_foley.py"
```

完整回归用六个单帧白闪的 1080p 校准片、场景实际运动轨迹及本地合成音效，复验双版并要求 191 帧草稿失败。它不代替原片连看和人工听审。
