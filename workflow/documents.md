# 文档分工与差量规范

## 按复杂度选择文档

| 事项 | 产物与归属 |
| --- | --- |
| 局部小修 | 直接返回改动与回归结果，零建档、零派发 |
| 常规 | 主会话单写 `<features_dir>/<事项>/task.md`（状态、批准摘要、目标与 AC、任务、验证表与交付清单） |
| 复杂 | `task.md` 管状态与勾选；`spec.md` 管规格契约与单元写集；`verification.md` 归属见[最小派发](handoff.md#单写归属与中断恢复) |

任务与规格 `T` 编号一致且唯一（支持 `T1..T3`），实施单元并集须覆盖全部声明 AC（纯写事项目录验收产物的单元自动归为验收单元）。复选框仅用于 `task.md` 任务列表；仅 `pending_req_approval` 可暂缓拆单元。

## 人读文档格式

首屏 30 秒可读，删空节与占位符。阶段状态限 `pending_approval | ready_to_implement | verified | pending_req_approval | blocked`。

- `task.md` 待批将必答取舍合并入 `## 本次请确认`（无实质分歧写推荐与理由），常规目标节用 `## 目标、AC 与文档` 或 `## 目标与 AC` 列 `AC-xx`；获批记原话/约束、日期与同行 `<!-- scope-v1=... -->`，删确认节。过验勾 `[x]`（必需真机未过留 `[ ]`；返修撤勾）。
- `spec.md` `§1` 顶部写原生 3 行目标锚点（原始痛点 / 本次必达 / 禁切红线，唯一真源自动受 `scope-v1` 锁定，禁移出 `§1` 或复制到 `task.md`/`verification.md`）；`§2` 列数据流/禁止项、签名与单元写集（内部优化验收前同步并附批准版基线），禁状态头与复选框。
- 验证状态限 `通过 | 失败 | 未执行 | 阻塞 | 不适用（原因）`。明细表分列主路径 AC 与自选 `反例`（`Feature Map: 通过` 写操作、退出码与实测值）。复杂事项 `task.md` 指向 `verification.md`，原位更新单表禁拼旧表；结论限 `通过 | 有条件通过 | 未完成 | 阻塞`（口径见[验收门槛](../skills/acceptance-testing/references/completion-gate.md)）。
- 收口 `task.md ≤ 100` 行，跑通 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) `--phase spec-gate` 与 `--phase verified --receipt`（配 `--since`/`--since-rev` 时 `files` 可留空 `{}`）。

## Delta 差量续改与归档

同事项原位续改，禁建版本目录。回退先标原结论适用范围；仅改已批外部约定或公共约束时转 `pending_approval` 呈批，获批保留历史并在批准行**尾部追加** `Δ [<授权AC或范围/全文>]` 与新 `scope-v1`（见[执行约定](execution-contract.md)）。仅跨模块或状态转换画 Mermaid 图。
