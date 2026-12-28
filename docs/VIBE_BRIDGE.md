# 把已审的 Vibe 预演接到逐镜制作

三镜预演通过后，要判断第二镜能否提早五帧切入，以前得重新登记素材，或改写已经审过的分镜。现在可以保留原稿，单独开一版试剪。给未改的镜头用预演底片占位，缺的镜头继续从 [Studio 的本地队列](INFRA.md) 领取。

[Storyboard Pro 的时间线](https://docs.toonboom.com/help/storyboard-pro-24/storyboard/reference/views/timeline-view.html)允许声音随分镜移动，[导出剪辑序列](https://docs.toonboom.com/help/storyboard-pro-25/storyboard/export/export-edl-aaf-xml.html)能把预演节奏交给后期。[Premiere 的源剪辑](https://helpx.adobe.com/uk/premiere/desktop/add-video-effects/apply-video-effects/about-source-clips.html)可被多处剪辑引用。这里借用原片与剪辑区间分离的做法，让动作标记跟着保留的画面移动。每版复制短预演及独立组件，换取原项目继续改稿时试剪仍可复现。多版本会多占磁盘。

## 送审与升级旧工程

在仓库根目录执行命令，`R` 代表已有预演目录，`P` 代表完整制作项目。创建和修改预演见[工作流](../b-vibe/story-workflow/idea-to-vibe/SKILL.md)。

```sh
python b-vibe/story-workflow/idea-to-vibe/workflow.py R next
```

送审时保存同一次 `next` 或 `render` 返回的文件路径、`sha256`、`manifest_sha256`。前一个摘要对应播放器文件，后一个对应选题、分镜版本、每镜源码和媒体记录。即便改稿前后编码字节相同，清单仍能区分两次送审。只有收到本人明确批准后，才用当时留存的两项填写下列命令。退回用 `review revise`，同时给出 `--shot`。

```sh
python b-vibe/story-workflow/idea-to-vibe/workflow.py R review pass --reviewer owner --sha FILE_SHA --manifest MANIFEST_SHA --note "本人实际反馈"
python _lib/studio.py P promote R
python b-vibe/story-workflow/idea-to-vibe/workflow.py R handoff P
```

旧 CLI 会在反馈到达时把当时工作目录的清单摘要写入回执。之前写的回执缺少送审依据，即使两个字段都对得上，升级后也要重审。只提供 `--sha` 或缺少送审清单的反馈不能沿用。新版 `review.json` 带 `review_schema`，重新记录时自动保存历史。已经接收过同一版本的 P 在重新核对并批准后可直接 `handoff`。若项目仍缺原始两个摘要，另用新目录执行 `promote`。

## 局部改剪与补拍

默认 `handoff` 在 `P/.production/animatic` 创建一版原长试剪。要做另一版，可写一份 `edit.json`，字段名用实际镜号。下例取自仓库三镜回归，原长分别为 60、90、90 帧。

```json
{
  "opening": {"out": 58},
  "pressure": {"in": 5, "out": 87, "events": {"hit": 8}},
  "release": {"events": {"lift": 4}}
}
```

```sh
python b-vibe/story-workflow/idea-to-vibe/workflow.py R handoff P --name short --edit edit.json
python _lib/studio.py P/.production/short production plan
python _lib/studio.py P/.production/short edit-map
python _lib/studio.py P/.production/short production picture --size 540 960 --out preview.mp4
```

- `in`、`out` 和 `events` 均按该镜原片 30 fps 整数帧填写，从零开始，含入点、不含出点。保留 `[5,87)` 的第二镜从全片 F58 开始，原片 F8 对应输出 F61，第三镜的 F4 落在 F144。全片从 240 帧缩到 230 帧。原分镜的已知事件也随剪辑移动。事件被剪掉或重名会报错。
- 若要补做中间镜，在 `pressure` 中加 `"remake": "接触点保留在画内"`，另取一个 `--name`。该镜在 `production plan` 显示 `ready`，两侧继续 `reuse`。新要求、可见结果、连续性和参考区间进入该镜请求。先改本版 `src/pressure.tsx`，再 `production claim pressure`，自行完成本地制作并按实际入点 `production accept`，最后合片。程序不会执行导入的 TSX 或提交外部生成任务。
- `workspace` 返回实际剪辑目录。时间线、TSX、底片和队列归该版本。中断时只需重新导入未生成的版本。已存在的版本不会覆盖。正式工程的配置、队列和预演目录都保持原样。
- 仅支持独立镜头、无声竖版预演。已审预演的批准不会转给试剪，画面仍需重新审核。动作标记由创作者提供，补拍后需要按实际动作复看。字幕和音轨在定剪后另行挂接。这里没有执行正式渲染、听审或发布。

## 回归

```sh
python b-vibe/story-workflow/idea-to-vibe/test_workflow.py
python _lib/test_vibe_bridge.py
```

第一条用临时文件复现编码相同的迟到反馈、旧批准记录、缺失素材和半途失败。第二条需要[扩展依赖](../CONTRIBUTING.md)，用两个真实 CLI 与 36×64 灰度校准帧核对剪辑、逐帧解码和事件位置。所有选题和审片记录均为临时测试数据。
