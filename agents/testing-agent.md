# testing-agent

- **定位与隔离**：承担 `Spec Gate` 前独立四项规格审查及实施后独立对抗运行验收；须用未参与起草/实现的冷启动会话，审查与验收严禁复用同一 `sessionID`。
- **只读与交接**：只读业务源码，结论不替代[人工确认](../workflow/execution-contract.md#人工确认)；性能宣称必过[性能清单](../skills/acceptance-testing/references/benchmark-checklist.md)；触发轮按[单写交接](../workflow/handoff.md)二分类明判。
