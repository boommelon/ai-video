# 两条提示路径的试次复盘

`take_study` 只用标准库，离线整理人工记录。先固定想验证的动作条件、看得见的判据和两路试次数，再收齐所有结果。拒收、遮挡和未看片都要留记录。热度不参与判断。以下全是合成数据，无真人、真实回片或消费。

## 从空模板添加记录

在可导入 `_lib` 的环境中运行。调用方已有 `direct(brief)` 的结果时，从 `template` 那行接入即可。模块本身只需要含 `open` 和 `guided` 两段字符串的字典。

```python
from copy import deepcopy
from action_direction import direct
from take_study import make_trial, summarize

direction = direct({
    "intent": "传递光球", "direction": "圆偶在左，方偶在右",
    "cast": {"圆偶": {"role": "传球者", "weakness": "松手慢"},
             "方偶": {"role": "接球者", "weakness": "伸手晚"}},
    "shots": [{"name": "交接", "lead": "圆偶", "action": "摊开掌心",
               "response": "伸手接球", "result": "光球留在方偶手中",
               "watch": "圆偶空手撤开"}],
    "evidence": "方偶独自持球"
})
template = make_trial(direction, creator="cA", scene="sA", source="rA",
                      condition="双手可见的交接", criterion="结束时接方独自持球",
                      model="dummy", version="v1", seconds=3, settings="fixed")
study = {"synthetic": True, "trials": []}
trial = deepcopy(template)
trial["id"] = "A"
study["trials"].append(trial)
trial["open"]["takes"].append({"id": "A-o1", "state": "failure",
                               "evidence": "末帧球已落地"})
trial["guided"]["takes"].append({"id": "A-g1"})
report = summarize(study)
assert report["excluded"] == ["A"]
```

- 同一批追加生成就继续向相应的 `takes` 追加。每个试次的 `id` 在整份研究内唯一。看片后原位更新同一条。两路分别核对完整生成清单后才把各自的 `complete` 改成 `True`，它只表示已收齐。
- 新批次从空的 `deepcopy(template)` 开始，换批次编号再追加到 `trials`。沿用实际相同的匿名创作者、场景、原料标识。裁剪、改名和重复使用同一原料要能追溯到同一来源。改变文本就用实际提交的两段文本重建模板，指纹按原文 UTF-8 计算 SHA-256，保留换行和空格。
- 两路按实填写原料、模型、版本、秒数和其他设置。把分辨率、种子策略等写成稳定一致的 `settings` 字符串。缺失、两路不符、指纹相同或无效、空批及未收齐均列入 `excluded`，在 `trials[].issues` 查原因。工具无法核实漏报、来源或实际提交文本。
- `state` 缺省为 `unreviewed`（未评）。`unclear` 表示看不清，`failure` 表示可见且未达标，`success` 表示可见且达标。后三者必填 `evidence`，建议写明时刻与可见动作。重复编号、非法状态或缺证据会抛出 `ValueError`。
- 成本未知就省略 `cost`，计入 `unknown_cost`。有凭据才填金额 `amount`、单位 `unit` 和匿名凭据索引 `receipt`。每路 `recorded_cost` 分单位加总，不估价、不换算。不要上传账单或账号。实测与合成分文件，实测使用 `synthetic=False`。直接传批次列表也可，默认不标合成。

## 合成反转与复用边界

下表对应回归用例 `test_reversal`，格内为成功数除以全部试次。三批来源互不相同，条件、判据、模型、版本、时长和设置一致。

| 批次 | open | guided | 批内成功率较高 |
| --- | --- | --- | --- |
| A | 1/4 | 2/3 | guided |
| B | 1/4 | 2/3 | guided |
| C | 4/4 | 0/3 | open |

每批只挑最好一条，open 三批都有成功，guided 只有两批。混在一起算也是 open 更高（6/12 对 4/9）。逐批配对则 guided 在三组里赢两组。复用笔记应写成“在本次双手可见的交接条件下，优先复试 guided。先回看 C 的三次失败，再换独立原料验证”。

`notes` 按上述六项范围字段分开。每批按全部试次的成功比例比较，平手记 `tie`。范围内共享创作者、场景或原料的批次传递合并为一组，只算一票。组内结果不一致记 `mixed`。任一路有未评或看不清，整组记 `pending`，该范围暂不给候选。

只有至少两组支持同一路且超过全部组数一半才给 `candidate`。这是人工复试门槛，样本量看 `groups`，不能据此推断统计显著性。查 `opposing_trials` 和 `failures`，按编号回到 `trials` 核对证据，再按 `next_step` 复查。报告始终要求人工复核，不能作为批准记录。

独立回归在仓库根目录运行 `PYTHONPATH=./_lib python -m unittest -v test_take_study`。

先按已知的创作者、场景与两路原料建立关联，再排除不合格批次并分组比较。即使某批两路设置不一致或不在当前比较范围，其来源仍可能连接其他批次。缺失标识不参与关联。只有当前范围内的合格批次参与投票。
