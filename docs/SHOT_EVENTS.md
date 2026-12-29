# 制片请求里的镜内事件

把圆盘过线从全片 F30 挪到 F34。若第二镜从 F24 开始，制作端需要看到的变化是镜内 F6 到 F10。若只是把第二镜和过线一起往后挪，制作端仍按 F6 做，剪辑端另记新版位置。

## 在已有工程里查看

在仓库根目录运行。将 `P` 换成工程目录，文件名相对该工程。分镜或时间线任选其一写入 [production.json](INFRA.md)，沿用现有能力表和镜号。下面两条命令只读计划，第二条使用实际登记的分镜或时间线文件名。

```sh
python _lib/studio.py P production plan
python _lib/studio.py P edit-map --timeline shotlist.json
```

- `edit-map` 的 `shots[].events` 仍给全片帧号。队列的 `plan`、`claim` 在 `request.shot.local_events` 中给镜内帧号。上例的分镜顶层写 `"events": {"cross": 1.25}`，请求里读到 `[{"name": "cross", "frame": 6}]`。
- 无事件的旧分镜保持缺省，时间线转换仍可给空列表。读取请求用 `shot.get("local_events", [])`。不用往旧分镜补空字段，也不用把投影结果抄回分镜。

## 同一事件落在哪一镜

[投影规则](../_lib/edit_map.py)使用各入口已经确定的切点。分镜按累计时刻取整，Vibe 草稿按各镜取整，解说场景沿用原有显示切点。全片秒数先按 `round(t * fps)` 转帧，按左闭右开区间找镜头，再减镜头起帧。精确切点归后镜 F0。末尾合法时刻若取整到片外，只落到末帧。刚好等于片长、负数、布尔值、非有限秒数及互相矛盾的总帧数会报错。

| 输入 | 请求里的标记 |
| --- | --- |
| 顶层 `events` | 保持事件名和镜内帧 |
| `beats[].t`、`audioDrops[].t0`、`stampT` | 沿用剪辑表的节拍、静音起点和印记，`source` 区分来源 |
| 分镜 `action.beats` | 已是镜内帧，保留 `visible` 和 `source=action.beats`，原有动作请求和复核流程不变 |
| 已有 `local_events` | 要求非空名称和镜内整数帧，保留附加信息，与上述来源合并 |

同帧按名称和内容排序，同名记录逐条保留。项目读取器仍拒绝 JSON 对象的重复键。一个动作出现多次时，给每次发生取独立名字更便于回片核对。不能靠同名标记自动认定某一次过线。对白改字和单独的拟音峰值不增加画面事件。

## 版本变化与复用

[请求摘要](../_lib/generation_plan.py)记录制作当时的分镜和排位。`recipe_id` 可以随排位变化。队列依据[复用键](../_lib/production_spec.py)匹配同镜号的已登记片段，依旧核对文件摘要。移动事件会改变所在镜头的键及 `timing`、`content` 两类返工依据。跨切点时，移出和移入的镜头都变，声明过依赖的下游仍需等待上游。

[重剪](RECUT.md)写入的 `visual.origin` 说明片段在上一版的位置。请求保留这段记录。仅当它恰含 `shot`、`start`、`end`，镜号相同且区间等长时，复用键忽略它。实际素材区间请用 `reference_range`、已登记的源入出点或上游选段表达。改镜长、镜内事件、机位、参考区间或参考内容仍会使旧任务过期。重剪丢失的场景参数无法从来源坐标恢复。旧队列中曾把来源坐标计入键的记录可能首次失配，本次不改写历史或继承审批。

## 离线复现与证据

```sh
python -B _lib/test_shot_events.py
python -B -m unittest _lib.test_shot_events _lib.test_generation_plan
```

[定向测试](../_lib/test_shot_events.py)在临时工程用原创圆盘和标尺位置序列跑 Studio 领取、SQLite 队列、重剪与合片清单。Python 3.14.4 实测如下。

| 改动 | 自动验证结果 |
| --- | --- |
| 横屏 24 fps，第二镜过线 F30 改 F34 | 修复前两镜键都没变。修复后第一镜不变，第二镜显示 `superseded`，旧任务验收被拒 |
| 竖屏两镜交换，按新顺序再剪一次，再换回 | 修复前原样再剪也丢失两镜复用。修复后两镜均 `reuse`，总领取仍是两次。换掉第二镜文件后仅该镜 `restore` |
| 连续三镜各 0.1 秒，24 fps，过线从 F4 移到 F5 | 分镜和时间线都从第二镜 F2 切到第三镜 F0，第一镜键不变 |

帧数检查用桩，文件摘要、任务状态和入点读取走实际代码。未解码真实回片，未渲染、连看或听审。

## 回片复用的边界

位置序列在源 F50 过线。入点 F44 加镜内 F6 正好命中。目标改为 F10 后，同一原片的区间 `[40,64)` 在算术上可用，但旧任务已失配，实测 `revise --start` 无法直接改它。若还要求源 F65 的停稳落在镜内 F20，第二个条件需要入点 F45，两项差五帧。只检查首次过线就会漏掉停稳。即使单项可对齐，改用原片前也要核对摘要、两端余量和新窗口内的画面。

## OpenTimelineIO 交接建议

先限单轨、同帧率、原速硬切。按 [OTIO 时间区间](https://opentimelineio.readthedocs.io/en/latest/tutorials/time-ranges.html)分别写可用素材范围、选用的 `Clip.source_range` 和轨道排位。按 [Marker 的所属时钟](https://opentimelineio.readthedocs.io/en/latest/tutorials/otio-serialized-schema.html#marker-3)保存意见。以零起点原片为例，实测过线挂在 Clip 的 F50，剪辑目标挂在 Track 的 F30。保留稳定镜号、片段实例、素材摘要和源帧。换源或裁掉意见所指的帧后保留待复核记录。这里没有实现 OTIO 导入导出。
