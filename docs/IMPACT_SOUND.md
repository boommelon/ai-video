# 让接触轨迹决定拟音

先分清棍端是掠过、撞上，还是抵住后一起滑动。把**剪后首个接触帧**给 [impact_sound.py](../_lib/impact_sound.py)，就能得到一条与画面等长的双声道拟音。它用 NumPy 生成非音乐干声，再交给 [contact_mix.py](../_lib/contact_mix.py) 做绝对帧定位、等功率声像和叠加。无需分集工程、外部音源或其他 PR。

## 从挡棍到杯子落桌

在仓库根目录运行下列 Python。假设画面里有一根木杆，F96 挥空，F108 碰到挡板，F109 起沿接触面减速滑向右侧，F123 已分离。另一个物件是 F132 落桌的金属杯。两帧坐标为杆端相对挡板的位置，单位米，表面外法线朝上。接触前相对速度为 (3, −4) m/s，总速 5，法向接近速度 4，滑速 3。画面横坐标从左向右归一化到 [0, 1]。

```python
from _lib.impact_sound import render, dry_stems
from _lib.contact_mix import mix
import numpy as np

fps = 24
v = (np.array([.125, 0.]) - np.array([0., 1/6])) * fps
n = np.array([0., 1.])
block = dict(id="rod", frame=108, kind="block", material="wood",
             speed=np.linalg.norm(v), normal_speed=-v @ n,
             pan=2 * .30 - 1, duration_frames=1)
events = [
    dict(block, frame=96, kind="miss"),
    block,
    dict(block, frame=109, speed=.6, normal_speed=0., duration_frames=7),
    dict(block, frame=116, speed=.3, normal_speed=0., pan=.2, duration_frames=7),
    dict(id="cup", frame=132, kind="land", material="metal",
         speed=1.2, pan=.6, duration_frames=1),
]
pcm, report = render(events, 156, fps)
print(pcm.shape, report["anchors"])  # (312000, 2) [108, 132]

cues, bank = dry_stems(events, 156, fps)
key = next(c["kind"] for c in cues if c["id"] == "rod" and c["source"] == "impact")
bank[key] = np.array([.25, -.1])  # calibration pulse
edited, rows = mix(np.zeros_like(pcm), cues, bank, fps=fps, sr=48000)
edited *= .8 / max(.8, float(abs(edited).max()))
```

`pcm` 可直接作独立拟音总线。第二段用校准脉冲替换挡棍的撞击，保留左右移动的摩擦和杯子落桌。替换源用同采样率的单声道浮点数组，第零个采样对齐接触。可先把对应 cue 的 `audible` 设为 `False` 单听其他层。换声后重算峰值，原先的增益只对原波形有效。

## 事件与输出

`render(events, frames, fps, rate=48000)` 返回 `(pcm, report)`。总帧数和采样率取正整数，帧率取正数且不高于采样率，分数帧率可传 `Fraction(30000, 1001)`。每个边界用绝对帧乘以每帧采样数，四舍六入五取偶。输出为 `float64`，形状为 `(round(frames * rate / fps), 2)`。建议 48 kHz，低采样率会丢高频模态。

| 字段 | 填法与作用 |
|---|---|
| `id` | 非空字符串。连续观察可沿用同一个标识。若每行有独立编号，另给相同的 `contact_id` 标明同一接触对。不同物件分配独立标识 |
| `frame`、`duration_frames` | 从 0 开始的片内整数帧，持续正整数帧。摩擦覆盖左闭右开区间，超出画面截短。碰撞余振允许延伸到脱离之后，最迟在片尾收住 |
| `kind` | `hit` 敲击，`land` 叠加下沉的低频冲击，`block` 首次撞击后较快止振，`slide` 只摩擦，`miss` 接触轨静音。破风可另铺 |
| `material` | `wood`、`metal`、`cloth` 控制压缩脉冲宽度、共振频率、衰减与摩擦频带。选主发声体 |
| `speed`、可选 `normal_speed` | 总速为正，单位 m/s。法向接近速度绝对值不超过总速。负值表示分离，零表示擦过，正值驱动撞击。切向速率由勾股关系算出。缺省时敲击和落地取全速正撞，格挡估作 0.96 倍法向和 0.28 倍切向，滑动全取切向 |
| `pan` | −1 全左，0 居中，1 全右。撞击定位在首帧，摩擦在控制帧间插值。角色的左右与屏幕方向可能相反 |

- 同一接触对、同一材料、同类的 `block` 或 `slide` 在相邻或重叠区间连续发声。每段只读起始法向速度触发一次撞击，后续控制点改变摩擦强度、纹理和声像。滑速按行程调制表面起伏，纹理移动速度封顶 16 m/s。静止抵住时可在后续格挡帧令切向分量为零。
- 同一帧同一接触对的重复行去重，冲突报错。间隔一帧或改用另一接触标识可重击。`hit` 和 `land` 每行独立起音。显式分离、挥空或切换动作、材料会提前结束旧摩擦，先前余振仍可听见。
- `report` 可直接写 JSON。`events` 按输入顺序记载分量、帧区间和处理状态。`stems` 给出实际放置的干声、起始采样、长度、绝对峰位 `peak_sample` 和因画面截短的余振量 `decay_cut_samples`。`anchors` 只列产生离散撞击的帧，去重后可给已有的交付复验使用。
- `dry_stems` 同参，返回混音事件和按事件 `kind` 查找的单声道数组。层名见 `source`。固定声像的摩擦一轨，移动摩擦拆成已加权的左右两轨。总线峰值超过 0.8 时左右全程同乘一个增益，记录 `peak_before`、`gain` 和 `sample_peak`。极响的一处会压低整条拟音，优先检查堆叠或调低个别 cue。

## 依据与取舍

[van den Doel、Kry 与 Pai 的 FoleyAutomatic，第 2 和 4 节](https://www.cs.mcgill.ca/~kry/pubs/foleyautomatic/foleyautomatic.pdf)用衰减模态响应冲量，在音频采样时钟上生成连续接触纹理，并让滑速改变纹理频谱。这里用简化的非谐振型、带限噪声与行程调制。法向速度通过 `v/(v+3)` 控制撞击强度，速度越高脉冲越窄，高频分量越强。所有预设均为创作参数，未测物体质量、接触力或材料常数。

[Hjortkjær 与 McAdams，2016，实验二表 I](https://backend.orbit.dtu.dk/ws/portalfiles/portal/125312726/hjortkjaer_mcadams2016.pdf#page=8)汇总了 20 位听者的判断。敲木样本的原声有 80/80 次被判作木材，破坏频谱后仅 12/80 次，打乱时间结构后仍有 76/80 次被判作木材，但仅 3/80 次被判作敲击。这些是该条件下的回答次数。研究用木、金属、玻璃录音，未研究布。因此这里分别测频谱、拖尾和起音密度，无法由这些指标推出听众辨识率。

## 可复核的校准结果

根目录运行 `python -B -X utf8 -m unittest _lib.test_impact_sound _lib.test_contact_mix`。仅用参数与校准脉冲。下表用 24 fps、48 kHz、F6 正撞、速度 6 m/s、声像居中，从起音起取左声道 500 ms。频谱重心按 FFT 功率加权，尾能量占比从第 80 ms 算起。

| 材料 | 波峰晚于锚点的采样数 | 频谱重心 | 尾能量占比 |
|---|---:|---:|---:|
| 布 | 22 | 343 Hz | 0.0012% |
| 木 | 6 | 613 Hz | 1.118% |
| 金属 | 3 | 2279 Hz | 20.039% |

- **力道与方向**。同一木杆从 1 到 9 m/s，窗口 RMS 增加 10.24 dB。同为 5 m/s 时，法向 5 只撞击，法向 3 同时有撞击和摩擦，法向 0 只摩擦。负法向和单独的挥空均无新声音。
- **连挡**。把 F108–122 每帧各当一个接触序号交给旧混音器，会放置 15 枚校准脉冲。按同一挡棍接触处理，只有 F108 一个撞击，摩擦持续 30,000 个采样。首帧峰值 0.281，后 14 帧最高 0.062。漏标一帧会拆成两次接触，两个不同物件误用同一标识也会导致误合并或冲突。
- **时钟**。44.1 kHz、30000/1001 fps 下，三种撞击动作乘三种材料在 F115 均从采样 169219 起音。若先把每帧长度取整会落在 169165，提前 54 个采样。116 帧片长为 170691 个采样。九例中最晚波峰落后 238 个采样，约 5.40 ms。
- **过载**。24 个独立金属物件同帧以 12 m/s 撞击，声像 0.6。原峰值 14.240，联动增益 0.05618，采样峰值 0.800。SciPy 四倍重采样估计峰值 0.812。此处只保证浮点采样峰值，未测编码后真峰值或整片响度。
- **反例**。F6 重击金属，F7 轻碰布。布的干声峰在采样 14022，晚 0.46 ms。混音中在 F7 前后 20 ms 内比较 5 ms 窗口，最强 RMS 的窗中心却早了 14.17 ms。应单听分轨，再检查余振是否掩盖下一击。程序依赖已确认的碰撞、米制速度和视角，无法从屏幕重叠判定真实接触。未做真人听辨、成片听审或设备回放。

下列代码复算表格和混音指标。仅四倍重采样需要 SciPy。

```python
from _lib.test_impact_sound import event, measure, render
import numpy as np
from scipy.signal import resample_poly

for m in ("cloth", "wood", "metal"):
    print(m, measure(material=m))
print("wood dB", 20*np.log10(measure(speed=9)["rms"]/measure(speed=1)["rms"]))
rows = [event(id="guard", frame=f, kind="block") for f in range(108, 123)]
pcm, r = render(rows, 132, 24)
p = abs(pcm[216000:246000].reshape(15, -1)).max(axis=1)
print(r["anchors"], r["stems"][1]["length"], p[0], p[1:].max())
rows = [event(id=str(i), material="metal", speed=12, pan=.6) for i in range(24)]
pcm, r = render(rows, 24, 24)
print(r["peak_before"], r["gain"], r["sample_peak"], abs(resample_poly(pcm, 4, 1, axis=0)).max())
rows = [event(speed=12, material="metal"), event(frame=7, id="soft", material="cloth", speed=.25)]
pcm, r = render(rows, 24, 24)
rms = np.sqrt(np.mean(pcm.reshape(-1, 240, 2)**2, axis=(1, 2)))
centers = (np.arange(len(rms)) + .5) * 240
i = np.argmax(np.where(abs(centers-14000) <= 960, rms, 0))
print(r["stems"][1]["peak_sample"], (centers[i]-14000)/48)
```
