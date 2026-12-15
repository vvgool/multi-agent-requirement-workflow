# 文档分工与差量规范

## 按复杂度选择文档

| 事项 | 产物与归属 |
| --- | --- |
| 局部小修 | 直接返回改动与回归结果，零建档、零派发 |
| 常规 | 主会话单写 `<features_dir>/<事项>/task.md`（状态、批准摘要、目标与 AC、任务、验证表与交付清单） |
| 复杂 | `task.md` 管状态与勾选；`spec.md` 管规格契约与单元写集；`verification.md` 由独立验收单写 |

任务与规格 `T` 编号一致且唯一（支持 `T1..T3`），实施单元并集须覆盖全部声明 AC（纯写事项目录验收产物的单元自动归为验收单元）。复选框仅用于 `task.md` 任务列表；仅 `pending_req_approval` 可暂缓拆单元。

## 人读文档格式

首屏 30 秒可读，删空节与占位符。阶段状态限 `pending_approval | ready_to_implement | verified | pending_req_approval | blocked`。

- `task.md` 待批将必答取舍合并入 `## 本次请确认`（无实质分歧只写推荐方案与理由），常规事项唯一目标节用 `## 目标、AC 与文档` 或 `## 目标与 AC` 逐条列 `AC-xx`；获批记原话/约束、日期与同行 `<!-- scope-v1=... -->`，删确认节。
- `spec.md` 首屏写问题与选定方案；`§1 目标、边界与验收标准` 列 `F/AC`，`§2 架构取舍、接口契约与单元切分` 列签名与单元写集，严禁状态头与复选框。
- 验证状态限 `通过 | 失败 | 未执行 | 阻塞 | 不适用（原因）`。`Feature Map: 通过` 时每条适用 AC 与独立 `反例` 行均须记录操作、退出码与实测值（复杂事项 `task.md` 可跨退出码区间汇总委派 `verification.md` 五列明细逐项核对，返修前旧失败记入文字节）；报告结论限 `通过 | 有条件通过 | 未完成 | 阻塞`。
- 收口时 `task.md ≤ 100` 行，呈批与交付分别跑通 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) 的 `--phase spec-gate` 与 `--phase verified --receipt`。

## Delta 差量续改与归档

同事项原位续改，禁建版本目录。接手遇业务回退先标明原结论适用范围；仅在改变已批外部约定或目标节公共约束时转 `pending_approval` 呈批差量，获批保留历史批准并在批准行**尾部追加** `Δ [<授权AC或范围/全文>]` 与新 `scope-v1`（见[执行约定](execution-contract.md)）。仅有分支、回退或跨模块边界时画 Mermaid 图，单步逻辑用短句或短代码。
