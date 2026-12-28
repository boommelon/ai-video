# 用动作分镜安排一次交锋

在仓库根目录运行。只需要 Python 3.11+ 标准库。后两条命令只读分镜、向终端输出 JSON，不读取参考素材，也不会提交生成任务。

```sh
python _lib/shotlist_gate.py --init bell.json --example --project-id bell_duel
python _lib/shotlist_gate.py --validate bell.json --strict
python _lib/shotlist_gate.py --action-brief bell.json
```

第一条会写入指定文件。也可直接用[原创示例](../reference/MultiShot_VideoAgent/shotlist_example.json)演练，核对三镜合计 324 帧。

```sh
python reference/MultiShot_VideoAgent/assemble_multishot_template.py reference/MultiShot_VideoAgent/shotlist_example.json --dry-run
python _lib/test_action_board.py
```

## 从角色意图落到画面

两位武生要先点响对方棍尾的铃。第一镜交代铃的位置，不用填动作表。第二镜红巾抢攻，蓝袖架住，收势时红巾的铃露出来。第三镜沿用这个姿势，蓝袖反点成功。观众可以从前一镜的结果看懂下一镜的机会。

| 目标 | S02 镜内帧 | 全片帧 | 先静音看 |
|---|---:|---:|---|
| 起势 | 18 | 78 | 棍尖回收到左膝，身体压低 |
| 接触 | 48 | 108 | 两根棍交在铃下，铃没有被点到 |
| 受力 | 50 | 110 | 蓝袖退步、屈肘 |
| 收势 | 104 | 164 | 棍尾翻起，露出下一镜要点的铃 |

每个动作镜可从结果的 `shots[].prompt` 取中文提示，核对角色、时间和机位。示例中的参考说明是备料计划，开拍前换成有权使用的实际参考。第一遍只检查动作能否看懂，再开拟音和全混音，分别听挡棍和铃响有没有落在对应动作上。

## 给现有分镜加动作

在需要完整表现一次攻防的镜头里加入 `action` 对象。其余镜头照旧使用 `subject_action`。未填、空值或旧的纯文本 `action` 不启用动作检查。

- `attacker` 和 `defender` 填不同的主体名称，下一镜可以互换。用 `camera` 写机位和画内必须看见的部位。
- `beats` 下的 `anticipation`、`contact`、`reaction`、`recovery` 各填镜内整数 `frame` 和可见动作 `visible`。按动作顺序填写，接触与受力可以同帧。
- 可选 `references` 以分工为键、参考说明为值，例如 `{"步法":"排练记录","服装":"角色三视图"}`。可选 `continuity` 写出下一镜需保留的站位、朝向或握法。
- 顶层给出 `fps`。沿用原分镜的 `duration_s`、`t0/t1` 或 `out_t0/out_t1`。程序按全片时钟对切点取整，保留首镜的非零起点。若另填 `duration_frames`，须等于取整后两端之差。

帧号从 0 开始，镜头范围含首帧、不含结束边界。修改剪点、帧率或执行音频对拍后请重新生成提示。镜内目标超出新镜长时，按动作重新选择位置。

## 计划与实测

`kind=plan`、`measured=false` 表示结果只来自分镜。`review_frames` 是去重后的全片复看目标，含起势和收势。请逐帧核实成片的实际接触位置和受方反应，再将确有离散瞬态的帧交给[交付检查](../docs/TECH_TOOLS.md)。把所有复看目标当作声音锚点会误报。画面遮挡、人物一致性和实际听感仍需复看。

## 从成片抽取四个姿势

在项目根目录用实际成片路径替换下例的 `movie.mp4`。准备 Pillow、NumPy 和 FFmpeg，保持成片与分镜从同一零点计时。

```sh
python _lib/visual_review.py movie.mp4 --out-dir proof/poses --shotlist reference/MultiShot_VideoAgent/shotlist_example.json
```

每个动作镜头输出一张横排四格图，对应起势、接触、受力、收势。保留画幅，帧号在图外。两项若计划同帧，会使用同一张原画。`action_review.json` 列出全片采样帧和各镜头原计划，可据此逐项核对。抽帧使用解码顺序和原始呈现时间戳，目标帧缺失或时钟不合会中止。抽到画面并不能证明动作发生。要进一步判断快一帧或慢一帧，请在原片上检查相邻帧。本模式不把同帧受力当作重复轮播。普通等距抽检仍用不带 `--shotlist` 的命令。
