# 文档分工与差量规范

## 按复杂度选择文档

| 事项 | 产物与归属 |
| --- | --- |
| 局部小修 | 直接返回改动与回归，零建档、零派发 |
| 常规 | 主会话单写 `<features_dir>/<事项>/task.md`（[任务模板](../templates/task.md)） |
| 复杂 | `task.md` 管状态进度；`spec.md`（[规格模板](../templates/spec.md)）管契约写集；`verification.md`（[验收模板](../skills/acceptance-testing/assets/templates/verification.md)）归属见[最小派发](handoff.md#单写归属与中断恢复)；复杂根因按需建[缺陷模板](../skills/bug-fixing/assets/templates/bug-report.md) |

## 人读文档格式

首屏 30 秒可读，删空节；结构与状态红线（含 `pending_approval | ready_to_implement | verified | pending_req_approval | blocked`）由 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) 强检并附可执行修复提示。

- **单一真源分工**：`task.md` 待批以 **≤15 行零黑话决策卡**入 `## 本次请确认`；`spec.md §1` 顶部 3 行目标锚点为唯一真源（禁复制到 `task.md`/`verification.md`）；复杂事项原位更新 `verification.md` 单表（口径见[完成门槛](../skills/acceptance-testing/references/completion-gate.md)）。
- **单轨外部裁定**：外部独立终审可直接原样归档带编号裁定块（`裁定编号`/`本地合入裁定`/`真实环境上线裁定`/`未闭环缺陷`/`上线前置限制` 及标准实测表），免围栏与二次翻译。

## Delta 差量续改与归档

同事项原位续改，禁建版本目录。改已批外部约定转 `pending_approval` 呈批，获批尾加 `Δ [<AC或范围/全文>]` 与新 `scope-v1`（见[执行约定](execution-contract.md)）。仅跨模块或状态流动画 Mermaid。
