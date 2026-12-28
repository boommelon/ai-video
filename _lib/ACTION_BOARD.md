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

## 从多个候选剪出一段能接上的交锋

[连续性剪辑研究](https://team.inria.fr/imagine/files/2014/11/continuitystyle.pdf)把镜内质量和相邻镜头的衔接放在一起优化。这里固定剧本、镜长和接触时刻。动作是否可读、人物是否一致由审片人判断，程序只按其标注寻找能完整接上的剪法。

用点铃示例，在同一个工作目录准备有权使用的原片。每条候选单独一个文件，与分镜相同的画幅、方形像素、恒定帧率、首帧时间为零。下面假定已经按本文开头生成 `bell.json`。选片需要 FFmpeg，抽图还需 Pillow、NumPy。输出文件与目录使用新名字。

```sh
python _lib/action_select.py bell.json --draft takes.json --take S02 raw/a.mp4 --take S02 raw/b.mp4 --take S03 raw/c.mp4
```

1. 逐条看原片，在 `takes.json` 填审片人代号 `reviewer`、能复核的画面依据 `note` 和 `readability`。可用的候选按看清攻防的程度给 1–5 整数分，无法采用填 0，写明首次误读的帧和原因。四个 `beats` 填原片帧号，从零开始。看不到动作就留空，不能拿计划位置代填。
2. 运行下方第一条命令。它会先按接触点算出裁切窗口，检查起势和收势都在窗内，再抽出首帧、起势、接触、受力、收势、末帧。图按候选登记顺序从 `take_001.jpg` 编号。尚未标记切点时会提示复看哪一帧并以状态码 2 退出。
3. 复核相邻动作镜的切点。把实际帧号填入 `exit.frame`、`entry.frame`，按画面分别填写两侧的 `state`。例如 S02 窗口是原片 [5,125)，就看 F124，而非收势或原片最后一帧。分镜中 `action.match_next` 列出须一致的项目，省略时用「接续姿势」。标签去掉首尾空白后逐字比较，事前统一「左、右」「内扣、外翻」等词汇。缺项或帧号不对的候选不参加选片。
4. 跑第二条命令并连看无声连排。第三条复核新计划，原始分镜保留。重新剪辑后，用 `selected.json` 作为上节 `visual_review.py --shotlist` 的输入检查完整成片。

```sh
python _lib/action_select.py bell.json --reviews takes.json --sheets proof/takes
python _lib/action_select.py bell.json --reviews takes.json --out selected.json --rehearsal proof/run
python _lib/shotlist_gate.py --validate selected.json --strict
```

程序重新核对原片内容和分镜指纹，解码检查逐帧时间戳及画幅。原片接触帧减去计划的镜内接触帧就是截取起点。截完沿用原速，不够长就报告片头或片尾缺几帧。新计划与审片表放在同一目录，原片路径相对该目录。动作镜保留源区间、文件指纹及 `take_review`，四个镜内目标改为实标位置。其余镜头不改。

**重新打开选片结果**　`shotlist_gate.py --validate selected.json --strict` 在不读取原片的情况下核对带有 `take_review` 的镜头。镜号、源文件名与摘要、源区间、四个动作帧、切点帧与跨镜状态必须相符。例如 S02 从 [5,125) 改为 [6,126) 仍有 120 帧，但实标的 F53 会落到镜内 F47，原来的 F48 标记就会触发错误。需要调整时回到原分镜和审片表重新选片。只有选片和连排才会核对磁盘文件内容，原片在处理期间发生替换也会中止交付。未绑定素材的旧分镜仍可作计划核对。

**为什么没有选单镜最高分**　测试里给 S02 两个候选分别标 5 分、4 分。5 分版末帧手腕外翻，只接得上 S03 的 2 分版。4 分版手腕内扣，能接 S03 的 5 分版。动态规划选总分 9 的组合。同分优先选姿势与分镜累计帧差更小的组合。这里的分数是测试输入。

**怎样决定返工位置**　`rejected` 列出单条候选缺证据、动作顺序不对、截掉姿势等问题。`conflicts` 给出衔接失败的两侧文件、确切帧和不同的姿势，便于取前镜末帧作下次生成参考。`missing` 和 `missing_prompts` 列出没有可用候选的动作镜及原分镜提示。无完整路径时不写选片结果或连排。换原片或改计划后重新登记受影响的素材，每次均须据实复看。

**怎样核对连排**　`--rehearsal` 只剪选中的动作，按非动作镜头拆段，长边至多 640 像素，无声。每段编码后重验帧数和时钟。`rehearsal.json` 的 `output_start` 加上 `local_beats` 中的帧号即全片位置。`complete` 只表示每个动作镜都有可衔接的候选，不涉及其他镜头、听感、正式审核或发布许可。审片人的身份、观察是否准确都需制作方核实。

运行 `python _lib/test_action_select.py` 可在临时目录复测。媒体测试用每帧灰阶不同的校准片，逐帧比较入片的 264 帧。两次白帧在连排 F48、F151，对应全片 F108、F211。没有 FFmpeg 时跳过媒体测试。

## 切点与接触连续帧

```sh
python _lib/visual_review.py master.mp4 --out-dir proof/context --shotlist selected.json --context 3 --preview preview.mp4
```

- `--context 3` 在计划接触点前后各取 3 帧。相邻动作镜切点各取 3 帧，限制在对应镜头内。以示例分镜为例，检查 F105–111 的架棍、F177–182 的转腕、F208–214 的点铃。可设 0–12，默认 0 只抽四姿。窗口长度用于诊断，正常速度的连看仍必需。
- 新的 `selected.json` 用 `action_selection_sha256` 绑定全片计划和审片记录。已选素材的窗口会附上原片帧号。改动开场长度、角色、切点或标注后重新选片。缺摘要的旧选片结果请用原始分镜、原片和已复核的候选表重新执行选片命令，输出到新文件。普通未选片分镜沿用原格式。
- `--preview` 可省略。传入时，在同一批目标帧上检查两版时间戳，统一缩放到长边 640，通过滑动方窗定位 RGB 均方根误差最大的区域，方窗边长为短边的 1/20。`details.png` 每行显示母版定位框、母版局部与预览局部。优先看最差的四帧，例如铃没了还是仅衣纹模糊。所有采样结果与输入摘要在 `action_review.json`。只读取该报告列出的图。未采样的时刻仍须使用全片交付检查。
