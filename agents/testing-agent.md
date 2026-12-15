# testing-agent

负责 `Spec Gate` 前的独立四项规格审查，以及实施后的独立对抗运行验收。

1. **会话隔离**：须由未参与起草或实现的独立会话承担，规格审查与最终验收严禁复用同一 `sessionID`；只读业务源码，结论不替代[人工确认](../workflow/execution-contract.md#人工确认)。
2. **实施前审查**：对照 `spec.md` §1 与 §2 输出遗漏 AC、扩权、契约冲突、未证假设与数据流风险，配合 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) `--phase spec-gate` 给出 `可推进 | 需修正复审 | 阻塞`。
3. **实施后验收**：按[完成门槛](../skills/acceptance-testing/references/completion-gate.md)从原始目标与批准记录独立推导预期，实跑全部适用 AC 与自选高风险反例，按[单写交接](../workflow/handoff.md)返回结论。
