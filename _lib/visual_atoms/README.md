# Visual Atoms · 历史材质与参考示例库（非默认菜单）

> **V6 隔离提示**：本目录下的皮肤、预制舞台和 `directions.json` **仅作历史参考或按需局部借鉴**，严禁在新选题 Gate 1 净室发散阶段预读或整套套壳。唯一入口规程见 [`../../AGENTS.md`](../../AGENTS.md)，创作流程见 [`../../docs/CREATIVE_PROTOCOLS.md`](../../docs/CREATIVE_PROTOCOLS.md)。

[示例工程源码](../showcase/directions/)

Gate 1 先写出观众凭什么看懂，再选三个不同的构图和动作。旧的 `StyleAtlas8` 与 `StyleMetaphorReel` 保留为同版式的材质回归样本，不能代表八套导演方案。旧固定标题、右章、脚注和进度点都没有默认启用的理由。重复的构图如果承担对照或接动作的任务，可以有意保留。

```bash
python _lib/visual_atoms/check_recipe.py --explain "并发请求为什么堵在出口"
python _lib/visual_atoms/check_recipe.py --check-choices _lib/showcase/directions/choices.json
```

`--check-choices` 只比较备选之间声明的讲法、实际构图和固定说明位置，例如 `"overlays":["headline@top-left"]`。相同排版或相同固定说明会返回 2 并列出撞车项。它不分析画面像素，也不用于要求同一作品的连续镜头每镜换版。开工先看 [directions.json](directions.json) 的读图路径、复用条件和风险。没有适合的就新写。

## 旧接口与材质库 V2.0

> 关注三个问题，包括**审美趋同（旧后台仪表盘/黑底抽象屏保）× 有排版无寓意（只会写口号）× 动效僵硬（线性滑框无生命力）**。
> 采用 **单一真相令牌 `skins.json`** 驱动 **Remotion (TSX/SVG)** 与 **Python (PIL/Skia/CUDA)** 双端，完全兼容 `16:9`（A 线）与 `9:16`（B 线 / Reels / 抖音）。

## 1. 八套材质皮肤（`skins.json` · `skins_py.py` · `_lib/src/StyleSkins.tsx`）

| 皮肤 ID | 风格 | 质感特征 | 适用场景 |
|---|---|---|---|
| `risograph_editorial` | 二色丝网孔版印刷 | 暖棉纸、荧光红 × 群青叠印、套色错位、半调网点 | 观点拆解、小红书质感、轻科普、反转寓言 |
| `bauhaus_constructivist` | 瑞士粗野构成主义海报 | 新闻纸、朱砂红斜切楔块、炭黑粗基座、原色圆盘 | 强钩子开场、反直觉辟谣、机制对比、金句收尾 |
| `braun_hardware_panel` | 博朗 / TE 工业物理面板 | 阳极氧化铝拉丝机壳、打孔扬声网、REC 橙灯、内嵌 OLED | AI 工具实操、硬件/工作流、参数可视化 |
| `sumie_ink_scroll` | 东方宣纸水墨版画 | 宣纸纤维、松烟远山墨晕、朱砂淡月印、卷轴细边 | 哲理寓意、成长心法、长线故事、情绪留白 |
| `cutpaper_shadowbox` | 多层立体剪纸影盒 | 展厅暖聚光、鼠尾草×赤陶层叠投影、卡纸相框隧道 | 叙事寓言、冰山隐喻、空间层次、治愈 B 线 |
| `analog_film_35mm` | Kodak 35mm 暖胶片暗房 | 胶片齿孔边框、暖琥珀漏光晕影、片门微颤与边码 | 真实故事、案例复盘、情绪反转、纪实取证 |
| `klein_blueprint_cad` | 克莱因蓝建筑工程蓝图 | 氰版钴蓝、主次纯白 CAD 网格、安全橙工程靶点 | 系统架构、底层原理、工程拆解、精密隐喻 |
| `pop_manga_zine` | 波普丝网漫画杂志 | Ben-Day 网点、粗墨硬阴影、速度线、拟人表情签 | 爽感爆点、幽默吐槽、强反差叙事、抖音节奏片 |

> **防撞车查询**：
> ```bash
> ~/.venvs/tools/bin/python _lib/visual_atoms/check_recipe.py --fresh
> ~/.venvs/tools/bin/python _lib/visual_atoms/check_recipe.py --skin risograph_editorial wall_and_gap
> ```

## 2. 七大静音可读「寓意舞台」（`_lib/src/MetaphorStages.tsx`）

关掉声音、遮住字幕也能 2 秒看懂核心寓意（全部自适应 8 大风格皮肤 + `16:9` / `9:16`）：
1. **`WallAndGapMetaphor`** — 死磕撞墙累积裂纹 vs 拉远看见缝隙绕后坍塌（破局 / 换维度）
2. **`LeverageScaleMetaphor`** — 滑动支点 + 刚体倾角，1 颗巧力小球撬翻 5 块蛮力重砖（杠杆思维）
3. **`DominoCascadeMetaphor`** — 几何倍增连锁多米诺，极小一推砸倒巨塔（复利 / 微习惯）
4. **`SignalPrismMetaphor`** — 混沌噪音经光学棱镜折射成三条清晰平行主线（去芜存菁 / 架构拆解）
5. **`OrbitEscapeMetaphor`** — 死循环车辙越陷越深，切线轻推弹入上升轨道（破内耗 / 跃迁）
6. **`IcebergCrossSectionMetaphor`** — 动态水面揭示冰山 10% 表象与 90% 隐形底层体量（代价 / 积累）
7. **`XRayLensReveal`** — 光学透视镜在同一帧上划开“表面平静”与“底层机制”（真相揭露）

## 3. 迪士尼 12 原则动画物理引擎（`_lib/src/AnimationCraft.tsx`）

100% 无状态纯函数（严禁 `Math.random()` 与 CSS `transition`）：
- `squashStretch` / `impactSquash`：严格面积守恒（`sx * sy === 1`）的运动与落地挤压拉伸
- `anticipationPunch`：四相动作曲线（蓄力回拉 → 爆发弹射 → 过冲 → 阻尼回稳）
- `hitStopFrame`：纯函数碰撞顿帧（仅冻结角色物理 2–4 帧强化打击感，不拖慢实拍视频）
- `InkBoilWrap`：10fps "On Twos" 手绘墨线沸腾颤动（消除矢量“死板 CAD 感”）
- `SmearTrail` / `GroundShadow` / `ImpactShockRing`：速度残影拖尾、高度联动接触阴影、冲击波扩散环
- `ExpressiveActor`：通用 7 态表情角色（`focused` / `struggling` / `shocked` / `eureka` / `smug` / `exhausted` / `serene`），带视线追踪、自然眨眼与呼吸
- `ParallaxDiorama` / `DynamicCameraRig`：三层景深视差与呼吸/荷兰角受击震屏摄影机

## 4. V2.0 重大修复（2026-12-19）

- **修复 `catalog.json` 尾逗号 JSON 崩溃 bug**（旧 `check_recipe.py` 直接 `JSONDecodeError`）
- **修复 `comic_pop_kit.tsx` 缺失 `./theme` 导入崩溃 bug**，去硬编码 `1080×1920` 与 `8.3`（升级为通用 `SlicedValue`，保留 `SlicedScore83` 兼容别名），修复 SVG filter ID 冲突
- **升级 `__init__.py`**：无 PyTorch 环境下也能直接 `from visual_atoms import skins_py`，有 PyTorch 时保留全部旧 CUDA 原语
- **桥接 `style_packs.py`**：新增 `list_visual_skins` / `get_visual_skin` / `recommend_visual_skins`，保留全部旧 `STYLE_PACKS` 100% 向后兼容
- **实时展示样片与图鉴工程**：`_lib/showcase/`（含 8 皮肤静态图鉴 `StyleAtlas8` 与 21s 120BPM 动态演示片 `StyleMetaphorReel`）
