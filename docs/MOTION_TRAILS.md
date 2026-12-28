# 可选动势层

在表演画面完成后按需合成，默认关闭。运行时复用公共投影 `stage_camera.project`，外部依赖仅 Pillow。输入帧号从 0 开始，返回一张与画幅等大的新 RGBA 图。可乱序取帧。

```python
from PIL import Image
from motion_trails import overlay

def present(picture, bundle, frame, enabled=False):
    if not enabled:
        return picture
    return Image.alpha_composite(picture.convert("RGBA"), overlay(bundle, frame))
```

只读 `width`、`height`、`fps`、`actors`、`frames`、`shots`、`events` 和 `exposure`。原图、接触修正前轨迹、OpenPose 和报告均保持原样。不要把合成图送回控制层。

## 笔触和落点

借鉴我是大葱讲解的轨迹方向、懒贝 AIGC 拆解的接触与后续反应。这里用角色本色标出运动，用短促的金白弧线标出接触。仅用原创训练人偶校准。

- 按输出帧选取左闭右开的镜头，再用 `exposure[frame]` 找当前原画。用该镜头重投影最近约 0.16 秒的手腕、脚踝三维轨迹。停格保持同一笔，切镜首帧全透明，历史和回响都在切点截断。纯机位变化没有人物速度。
- 笔梢留在过去的位置，笔腹靠近当前动作。用按体型归一的速度控制长度、粗细和分叉。停下、急转或投影位移过小时断笔。手套轮廓挡住尾迹，头部和鼻尖遮罩盖住全部效果。遮罩按投影圆近似，复杂发型和道具遮挡仍需复看。
- 仅在 `hit`、`block` 起帧检查两腕。上一帧要有超过 1 毫米的接近量，两手套表面距离误差不超过 2 毫米。按半径 `0.08 × size` 求解实际接触位置，回响停留在那里，约 0.15 秒原画时间内消退。`miss`、`slide`、`handoff` 只保留运动笔触。为保留碰撞时刻，排原画时宜固定接触起帧。

## 复测

在仓库根目录运行。校准用例从 `stage_pose` 所在仓库读取 `docs/staging/parry.json`，调用 `pose` 和 `stage_camera.plan`。

```sh
PYTHONPATH=./_lib python -B -m unittest -v test_motion_trails
```

八项回归涵盖方向、速度、切镜、静止、停格、折返、遮脸、相机眼平面、接触与误触、原图和输入保护。校准用例在 480×270 与 270×480 下对照保留和清空事件的像素。第 32–34 帧两版相同，第 16、17、49、50 帧两版有差异。

另用 960×540 和 540×960 的简化人偶底图做同帧合成前后对照，检查动作区域。第 0 帧像素无变化，第 14、47 帧尾迹止于手套轮廓，第 16、49 帧亮弧落在两拳之间，第 17 帧回响变淡，第 32 帧斜向掠过，脸部留空。静帧检查不包含成片连看、听审或人工批准。
