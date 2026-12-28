# 两人交手时把掌面锁在同一个点

[`pair_motion.py`](../_lib/pair_motion.py) 在三维预演阶段改写肘和腕的轨迹。可以让格挡被压回再推开，也可以让两只手握在同一物件的不同位置。Python 3.11+，仅用标准库。从仓库根目录运行下文代码。无需 PR1、渲染器或素材。

## 最小反例

[分集里的 bend 和 link](../experiments/wukong-02/src/fighter.js#L40-L49) 对等长骨段取中点，弯曲高度有下限，再按实际距离缩放骨段。用原创标尺代入该公式，设每段 0.35、目标距离 0.80，得到单段长度 `sqrt(0.40² + 0.0005) ≈ 0.400625`。若要求固定骨长，应当止于 0.70，留下 0.10 的够距缺口。这个算例没有测量原分集画面。

只给双方分别限长也会打空。把两个肩放在 x 轴上，相距 1.20 米。下例目标距两肩各 1 米。各自沿目标方向伸到 0.70 米时，双手相差 **360 毫米**。共同解把目标拉到两球交圆上，掌面间隙归零。沿指定方向少够了 **439.445 毫米**，导演仍需判断是否要移步。

```python
from math import dist
from _lib.pair_motion import Limb, solve_contact, solve_limb

a = Limb((0, 0, 0), (0, -1, .3), .35, .35)
b = Limb((1.2, 0, 0), (1.2, -1, -.3), .35, .35)
target = (.6, .64, .48)
ends = [solve_limb(l.root, target, l.pole, l.upper, l.lower).end for l in (a, b)]
hit = solve_contact(a, b, target)
print(dist(*ends), hit.point, hit.gap, dist(target, hit.point))
```

共同点约为 `(0.6, 0.288444, 0.216333)`。把第二个肩移到 `(1.5, 0, 0)` 则两人最多伸到 x 为 0.70 和 0.80 的两处，返回 `point=None`、`gap≈0.10`。这时应当改站位、换接触帧或保留闪避。

## 接口和坐标

- 世界坐标用米，顺序为 xyz，y 向上。点和向量用三个有限数的 tuple 或 list，骨长为正。先把局部骨架转到同一世界空间，统一比例。无效数值和维度抛出 `ValueError`。
- `joint, end = solve_limb(root, target, pole, upper, lower)`。肩到肘长 upper，肘到腕长 lower。返回可解包的 `Pose`，也可读 `.joint` 和 `.end`。pole 是肘弯向的世界参考点。伸直、折回都按真实极限求解。目标与根重合时让肘朝 pole，pole 也重合就朝正 y。瞄准轴与 pole 共线时选与轴最不平行的坐标轴作为参考。
- `Limb(root, pole, upper, lower, offset=(0, 0, 0))` 的 offset 是从腕指向共同标记的**世界向量**。拍手时填腕到掌面，交接时填各腕到同一物体原点。物体旋转时先逐帧旋转偏移。零偏移适用于末端本身就是接触点的标尺。
- `hit = solve_contact(a, b, target, previous=None)`。将 `hit.a` 和 `hit.b` 的关节与末端写回两条骨链。成功时 `hit.point` 是实际共同标记，满足两侧 `end + offset = point`。无解时仍给出间隔最小的两套姿势。`hit.gap` 量两个标记之间的距离，腕间距另算。先判断 `point is None`，成功后再量 `dist(point, target)`。物体若不可移动，后者超出创作容差也要调整动作。
- 连续段按帧号从 0 递增，把上帧结果传给关键字参数 previous。保留弯曲方向经过伸直帧，遇到共线时将旧方向投到新平面。新 pole 投影与旧方向夹角超过 90° 时延续同侧分支。故意翻肘、对调人物或切镜时重置。单帧函数无历史，单臂可把上一帧肘相对肩的偏移加到本帧肩上作 pole。完全伸直前需另存最后一个有效弯向。

## 连续压掌与反推

原创校准动作采用 24 fps，接触区间为 `[0, 15)`。F0 相抵，F7 沿 +x 压回 90 毫米，F14 推回原位。共同目标跟着受力动作移动，深度固定。要原地锁掌就固定 target，别每帧重新平均两条漂移的腕轨。若首帧需要投影且要停在投影处，可将首帧成功的 point 作为后续目标。每帧复核可达性，肩移远后仍可能失锁。

```python
from math import sin, pi
from _lib.pair_motion import Limb, solve_contact

poses = []
previous = None
for f in range(15):
    a = Limb((-.55 + .002*f, 1.45, .08), (-.5, .9, .4), .36, .34, (.04, 0, 0))
    b = Limb((.55 + .001*f, 1.45, -.08), (.5, .9, -.4), .36, .34, (-.04, 0, 0))
    target = (.09 * sin(pi*f/14)**2, 1.30, 0)
    hit = solve_contact(a, b, target, previous=previous)
    if hit.point is None:
        raise ValueError((f, hit.gap))
    poses.append((hit.a.joint, hit.a.end, hit.b.joint, hit.b.end))
    previous = hit
```

接触前后用原动作衔接。可取边界帧的修正腕位减原腕位作为位移，在窗口外按 `1 - u²(3 - 2u)` 衰减，u 从边界的 0 走到自由帧的 1。把加过位移的腕位交给 `solve_limb` 重算肘。避免直接插值两套肘坐标导致骨长变化。随机顺序取帧前先顺序算好 poses。

## 校准结果与复算

[回归的 block()](../_lib/test_pair_motion.py) 生成两条独立腕轨，沿 x 相互穿过，同时每帧沿 z 滑 3 毫米。带符号间距取 B 掌面 x 减 A 掌面 x，负值表示越过对方平面。肘屈曲角取上臂和前臂同向时为 0°。

| 帧 | 修正前间距 mm | 修正后间距 mm | A 掌深度前后 mm | 共同点 x mm | B 肘屈曲 |
|---|---:|---:|---:|---:|---:|
| 0 | 60 | 0 | 0 → 0 | 0 | 79.69° |
| 7 | 4 | 0 | 21 → 0 | 90 | 97.98° |
| 14 | −52 | 0 | 42 → 0 | 0 | 76.23° |

15 帧都保留了 80 毫米腕间距，A、B 肘最大相邻帧位移分别为 18.20、15.75 毫米。另一个共线反例固定腕在 `(.6, 0, 0)`、两段各 0.5 米，pole 的 y 从 −0.01 经 0 到 +0.01。独立解首尾肘差 800 毫米，传 previous 后为 0。这个选择适用于希望肘始终朝同一侧的动作。

在 Python 3.14.4 下，固定种子 731 的 10,500 组边界样本覆盖内外切附近、同心与分离。四段骨长最大绝对误差为 `2.78e-16` 米。回归用 `1e-12` 米作为这批米级样本的数值容差，接触判定直接比较浮点半径和距离。临界值可能因舍入落到切点任一侧。

```sh
python -B -m unittest -v _lib.test_pair_motion
python -B - <<'PY'
from math import acos, degrees, dist
from _lib.test_pair_motion import block, marker, sweep, bone_error
rows = list(block())
for f in (0, 7, 14):
    a, b, target, u, v, hit = rows[f]
    before = marker(b, v)[0] - marker(a, u)[0]
    after = marker(b, hit.b)[0] - marker(a, hit.a)[0]
    r = dist(b.root, hit.b.end)
    angle = acos((r*r-b.upper**2-b.lower**2)/(2*b.upper*b.lower))
    print(f, *(round(1000*t, 2) for t in (before, after, u.end[2], hit.a.end[2], hit.point[0])),
          round(degrees(angle), 2))
for side in ("a", "b"):
    joints = [getattr(row[-1], side).joint for row in rows]
    print(side, max(dist(x, y) for x, y in zip(joints, joints[1:])))
print(max(max(bone_error(a, r.a), bone_error(b, r.b)) for a, b, r in sweep()))
PY
```

## 为何能求到共同点

单肢腕的可达半径为 `[abs(upper - lower), upper + lower]`。加偏移后，标记的球壳中心为 `root + offset`。目标已可达就保留。只受一侧限制时，该壳的最近点只要满足另一壳便是最优解。两侧同时受限时，枚举内外边界的四种交圆，沿目标在圆面上的投影取最近点，再比较候选。轴上并列时参考上一帧。相切时交圆缩成一点。同心时直接求半径区间交集。外部分离或一侧落入另一侧折叠盲区时，沿连心线取得最短间隙。

- [ozz-animation 双骨 IK 示例](https://guillaumeblanc.github.io/ozz-animation/samples/two_bone_ik/)说明 pole 控制中间关节与伸直突跳问题。[球面相交公式 5 与 9](https://mathworld.wolfram.com/Sphere-SphereIntersection.html)用于求肘所在的圆和两人共同点所在的圆。
- [Kovar 等，SCA 2002，第 4 节](https://research.cs.wisc.edu/graphics/Papers/Gleicher/Mocap/cleanup.pdf)把连续接触位置、逐帧解析 IK 和约束边界过渡分开处理。这里保持肩位置与骨长，放弃论文允许的腿长调整。
- [Pražák 等，SCA 2011，表 1](https://doi.org/10.1145/2019406.2019444)报告向外侧滑脚的主观等值点在网格地面为 6 毫米、无纹理地面为 18 毫米。参照物会影响滑动感知。这是行走实验，不能据此给掌面制定可见阈值。

**适用边界**　解算只控制点的位置。受力方向和时序由作者给定，未模拟冲量、重心、关节角限制、手指姿态、网格碰撞或帧间穿越。奇异位置与相互分离的最优分支仍可能突跳。上表验证了数值轨迹，未接入成片、实渲或做人眼观看实验。
