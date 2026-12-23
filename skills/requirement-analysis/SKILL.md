---
name: requirement-analysis
description: Clarify business goals, edge rules and verifiable AC with code grounding for task.md or unified spec.md.
---

# 需求分析与产品规格

遵循项目约定、[执行约定](../../workflow/execution-contract.md)与[文档分工](../../workflow/documents.md#按复杂度选择文档)。小修免建档；持续事项以 `task.md` 为唯一状态与批准入口。

1. **代码取证与合并澄清**：先查代码、配置、测试与既有数据流，区分事实、推荐值与必答业务分叉；无实质分歧只给推荐方案与理由，必答项按[人工确认](../../workflow/execution-contract.md#人工确认)一次性合并入 `## 本次请确认`。
2. **产出可判定 AC**：常规事项按[任务模板](../../templates/task.md)在目标节逐条声明 `AC-xx`；高风险/复杂事项按[规格模板](../../templates/spec.md)与[规格方法](references/clarification.md)（复杂状态读[领域建模](references/domain-modeling.md)）在 `§1` 顶部写原生 3 行目标锚点并编写 `F/AC`、不变约束及正交边界不变量。
3. **格式与续改**：遵守[人读文档格式](../../workflow/documents.md#人读文档格式)与[Delta 规范](../../workflow/documents.md#delta-差量续改与归档)，原位更新不建版本目录。
