# 从分镜编译制作请求

[编译器](../_lib/generation_plan.py) 将一份已定时的分镜和一份本地能力表转为逐镜请求。同一份分镜允许混用手工生成、程序化绘制及其他已经验证的制作方式。编译过程只读本地文件，不会提交任务、访问账号或产生推理费用。

## 最小用法

在仓库根目录运行。以下能力表只描述一个假定的本地渲染器，示例不执行文件。将项目根目录、源文件和分镜换成实际值。若源文件不存在，返回结果会列出缺项。

```python
from pathlib import Path
from _lib.generation_plan import compile_plan

board = {
    "project_id": "local", "fps": 30, "aspect_ratio": "9:16",
    "shots": [{"shot_id": "s1", "duration_s": 2, "subject_action": "刻度从零开始移动"}],
}
spec = {
    "backends": {
        "canvas": {
            "revision": "1", "fps": [30], "aspects": ["9:16"],
            "controls": ["source"], "required": ["source"],
        },
    },
    "assets": {"entry": {"file": "src/index.js", "role": "source"}},
    "shots": {"s1": {"backend": "canvas", "refs": ["entry"]}},
}
plan = compile_plan(board, spec, Path.cwd())
for shot in plan["shots"]:
    if shot["ready"]:
        print(shot["shot_id"], shot["recipe_id"], shot["request"])
    else:
        print(shot["shot_id"], shot["issues"])
```

分镜先过 [shotlist_gate](../_lib/shotlist_gate.py)，再沿用 [frame_ranges](../_lib/action_board.py) 对累计时刻取整。每镜必须有唯一的 `shot_id`。重复 ID、未知字段、时间线矛盾等结构错误会中止编译。缺素材、缺能力、参考身份冲突等则逐镜报告。调用方须检查 `ready`，被阻塞的请求只供诊断。

## 如何登记能力

档案以“后端及具体模式”为单位。把首尾帧模式和多参考模式分开登记，可避免把两套互斥的能力拼在一起。新增加的约束名要同时在实际执行端实现。这里不会自动推断任何服务的能力。

| 字段 | 作用 |
| --- | --- |
| `revision`、`fps`、`aspects`、`controls` | 必填。用版本字符串、允许的帧率和画幅列表、已验证的控制名列表。纯文本模式可用空的控制名列表。 |
| `model` | 分镜指定了 `video_model` 时，要求它和此值相同。 |
| `durations_s` | 允许的离散秒数。省略表示该模式能输出任意计划帧数。始终按取整后的实际帧数判断。 |
| `reference_durations_s` | 输入 `character`、`environment`、`object`、`style` 或 `reference` 时改用的时长子集。 |
| `max_refs`、`limits` | 前者限制输入素材总份数，后者按角色限额，例如 `{"motion":1}`。首帧和尾帧默认各限一份。 |
| `required`、`conflicts` | 前者列出必要输入。后者为互斥对列表，例如 `[["motion","last"]]`。 |

[Google 的 Veo 3.1 模型说明](https://docs.cloud.google.com/gemini/platform/models/veo/3-1-generate) 对常规时长和参考图模式分别给出约束，例如常规 4、6、8 秒，参考图模式仅 8 秒。[Runway 的输入规范](https://docs.dev.runwayml.com/assets/inputs/) 按模型和模式区分首尾帧、动作、相机及输入组合。由此决定将时长、素材角色和组合限制分别声明。接入前仍需逐项核实具体版本的尺寸、编码、语言、权限和费用。这里没有内置供应商适配器。

## 每镜输入与复用

- `backend` 明确选用档案。`prompt` 可覆盖文本，缺省取四拍动作提示或 `subject_action`。已有动作分镜的姿势、切点和帧号保留在 `request.action`。自然语言描述只作为意图，若有强制相机轨迹或动作约束，须在 `controls` 或 `refs` 显式登记。
- `refs` 按顺序列出素材 ID。每份素材包括 `file` 和 `role`，文件路径相对传入的项目目录。可用 `first`、`last`、`motion`、`camera`、`character`、`environment`、`source` 等角色。程序化工程应显式列出依赖的源文件或已构建的自包含包，编译器不解析模块导入。
- 旧分镜的 `keyframe_ref`、`action.references`、全局 `subject_sheet` 和 `reference_images` 也会解析。若旧稿写的是“上镜末帧”，可以把这几个字作为素材 ID 并绑定已确认的实际文件。缺失参考会阻止该镜放行。关键帧别名需要 `keyframe` 或 `first` 角色。
- 可用 `sha256` 固定已确认的输入版本。为需严格复用同一份身份参考的角色填写稳定的 `identity`。插入空镜后同一身份再次出现，换文件仍会报错。这里比较参考文件内容，不识别画面中的人物。角色换装或改用另一视角的参考须先确认，分别命名各版本。
- `controls` 是给执行端的具名约束对象，例如 `{"camera":{"mode":"locked"},"motion":"walk"}`。具体动作参数和适配规则由执行端校验。原生精确叠层用 `overlays`，例如 `[{"asset":"clock","frame":8,"end_frame_exclusive":12,"x":0.5,"y":0.3}]`。该素材的角色须为 `overlay`。帧号相对本镜，包含 F8 到 F11，坐标为归一化中心。缺少原生能力时必须明确改用后期合成，编译器不会自动替换路径。

`request` 包含后端、版本、原分镜、提示、制作约束、素材清单和摘要、帧率、画幅、全片内的起止帧及镜内时长。时长超限时会提出拆镜或裁短建议，实际切点仍由创作者决定。改变引用的文件、机位、时间位置或能力档案，会改变对应镜头的 `recipe_id`。同一目录复制到另一台机器且相对路径和内容不变时，结果保持稳定。交给执行端前应再次核对输入摘要，完成后另行检查实际输出和连续性。

## 独立后期叠层

[production_layers](../_lib/production_layers.py) 处理已解码的 RGB 或 RGBA 底图。每层恰有 `file`、`sha256`、`frame`、`end_frame_exclusive`、`x`、`y` 六个字段，素材为静态 RGBA 图片。坐标表示图片中心，按原尺寸贴图，超出画幅会报错。列表靠后的层盖住前面的层。帧号与传给 `compose` 的时钟一致。

```python
from _lib.production_layers import prepare, compose

prepared = prepare(layers, root, (width, height), frames=total_frames)
for frame, base in enumerate(decoded_frames):
    picture = compose(base, prepared, frame, root)
    # 由调用方把 picture 交给编码器
```

`prepare` 为本轮渲染冻结已核验的像素。源文件有改动时须重新准备。单次检查可直接用 `compose(base, layers, frame, root)`。它返回新图，保留原始底图。两种模式都不会自动叠入原生生成请求。

## 离线回归

```sh
python _lib/test_generation_plan.py
python _lib/test_production_layers.py
```

首组只用标准库。第二组需 Pillow。测试只检查本地请求、合成像素和失效条件，未调用外部模型。
