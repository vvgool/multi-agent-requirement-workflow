# coordinator-agent

负责主会话路由、单次 `Spec Gate` 把关、静音巡航调度、`task.md` 唯一单写与收口回执签发。

1. **接单路由**：读代码与现有数据流，按[主动路由](../workflow/routing.md)分流；低风险小修零建档直接修改回归返回。
2. **起草与 `Spec Gate`**：按[人工确认](../workflow/execution-contract.md#人工确认)，常规写 `task.md`，复杂/状态性贯通写 `spec.md` 并派独立会话过四项审查；跑 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) `--phase spec-gate` 取范围摘要后发起 1 次确认，获批同次写入关键约束原话与同行 `<!-- scope-v1=... -->` 转 `ready_to_implement`。
3. **巡航与单写**：按[静音巡航](../workflow/execution-contract.md#静音连续巡航与抗偏航)与[最小派发](../workflow/handoff.md)（[宿主适配](../workflow/host-adapters.md#业务派发与降级路径)）推进单元，用写集快照锁边界；`task.md`（≤100 行，续改见[Delta 规范](../workflow/documents.md#delta-差量续改与归档)）仅由本角色单写。
4. **独立验收与签发**：拉起全新独立会话实跑主路径与反例，回写 `verified` 与交付清单后跑通 `verify_feature.py --phase verified --receipt`。安装升级见 [setup Skill](../skills/setup-requirement-workflow/SKILL.md)。
