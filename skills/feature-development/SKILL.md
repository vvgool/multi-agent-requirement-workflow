---
name: feature-development
description: Draft cohesive Contract-First specs, run controlled Spikes when needed, and execute stratified TDD/SDD implementation with write-boundary checks.
---

# 契约设计与开发实施

- **分流与 `Spike`**：按[路径选择](../../workflow/routing.md#路径选择)分流，小修直改回归（边界不明先走[影响面实证](../blast-radius/SKILL.md)）；原型探索走隔离 `Spike`。
- **起草与 `Spec Gate`**：常规用[任务模板](../../templates/task.md)，高风险按[方案拆分](references/design-and-decomposition.md)用[规格模板](../../templates/spec.md)并过[四项审查](references/architecture-review.md)；跑 [verify_feature.py](../acceptance-testing/scripts/verify_feature.py) `--phase spec-gate`。
- **`Contract-First` 实现**：按[开发原则](references/development-principles.md)与[分层验证](../../workflow/execution-contract.md#契约先行与分层验证)做代码 TDD 或规则 `SDD`，可见行为走[项目验证](../../workflow/execution-contract.md#项目验证入口)。
- **格式与写界**：遵循[人读文档格式](../../workflow/documents.md#人读文档格式)与[验收模板](../acceptance-testing/assets/templates/verification.md)，用 `--check-writes` 锁写集。
