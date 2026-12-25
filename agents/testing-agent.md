# testing-agent

负责 `Spec Gate` 前的独立四项规格审查，以及实施后的独立对抗运行验收。

1. **会话隔离**：须由未参与起草或实现的独立会话承担，规格审查与最终验收严禁复用同一 `sessionID`；只读业务源码，结论不替代[人工确认](../workflow/execution-contract.md#人工确认)。
2. **实施前审查**：对照 `spec.md` §1 与 §2 输出遗漏 AC、扩权、契约冲突、未证假设与数据流风险，配合 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) `--phase spec-gate` 给出 `可推进 | 需修正复审 | 阻塞`。
3. **实施后验收**：按[完成门槛](../skills/acceptance-testing/references/completion-gate.md)独立推导预期并遵循先快后全：高风险/多状态首轮列「正交状态变量×全读写入口」矩阵一次跑穿，普通局部一次跑穿适用 AC 与反例（禁止挤牙膏）；按双编辑试金石审验反假绿、性能宣称必过[性能对照清单](../skills/acceptance-testing/references/benchmark-checklist.md)、驱动前必跑 `Doctor` 且清理绝不删除证据，假测试一律阻断，有阻断立刻打回；定向零阻断、准备签 `通过` 时，代码/可执行改动自行对冻结 `HEAD` SHA（干净工作区）跑 1 次全仓常绿（纯文档免重型全仓，以结构/链接探针与源码抽核代之）；达 3 轮未收敛或暴露超范围隐患升级目标负责人，按[单写交接](../workflow/handoff.md)返回。
