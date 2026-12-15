---
name: feature-development
description: Draft cohesive Contract-First specs, run controlled Spikes when needed, and execute stratified TDD/SDD implementation with write-boundary checks.
---

# 契约设计与开发实施

遵循项目约定、[路径选择](../../workflow/routing.md#路径选择)与[执行约定](../../workflow/execution-contract.md)。

1. **分流、`Spike` 与 `Spec Gate`**：低风险小修零建档直接修改回归；需原型定 AC 时走隔离 `Spike`（禁高危/非幂等写，禁标 `verified`）；复杂或状态性事项按[方案与拆分](references/design-and-decomposition.md)贯通起草 `spec.md`，过异体[四项审查](references/architecture-review.md)与 [verify_feature.py](../acceptance-testing/scripts/verify_feature.py) `--phase spec-gate` 后按[人工确认](../../workflow/execution-contract.md#人工确认)发起单次 `Spec Gate`。
2. **`Contract-First` 实现与巡航**：按[开发原则](references/development-principles.md)与[分层验证](../../workflow/execution-contract.md#契约先行与分层验证)执行代码 `Contract-First` TDD 或规则 `SDD` 拓扑校验；获批后按[静音巡航](../../workflow/execution-contract.md#静音连续巡航与抗偏航)推进，可见行为按[项目验证入口](../../workflow/execution-contract.md#项目验证入口)维护地图并在真实入口取证。
3. **模板与边界**：按[人读文档格式](../../workflow/documents.md#人读文档格式)与[Delta 规范](../../workflow/documents.md#delta-差量续改与归档)使用[任务模板](../../templates/task.md)、[规格模板](../../templates/spec.md)或[验收模板](../acceptance-testing/assets/templates/verification.md)，配合 `--check-writes` 守住单写边界。
