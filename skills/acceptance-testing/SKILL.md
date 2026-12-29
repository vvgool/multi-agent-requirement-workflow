---
name: acceptance-testing
description: Independently review specifications, test business behavior and run verify_feature.py delivery gates.
---

# 独立审查与验收

- **规格审查**：按[路径选择](../../workflow/routing.md#路径选择)对高风险事项执行[四项审查](../feature-development/references/architecture-review.md)核对 `spec.md §1/§2`，配合 [verify_feature.py](scripts/verify_feature.py) `--phase spec-gate` 交主会话呈批。
- **对抗验收**：按[分层验证](../../workflow/execution-contract.md#契约先行与分层验证)、[完成门槛](references/completion-gate.md)与[项目验证入口](../../workflow/execution-contract.md#项目验证入口)独立推导预期、跑 `Doctor` 并一次穿透适用 AC 与反例，配 `--check-scope` 与 `--check-writes`。
- **基线与报告**：复杂事项全量回对 `spec.md §2` 与批准基线，漏验/假测试/错值一律退回；按[人读文档格式](../../workflow/documents.md#人读文档格式)常规内联 `task.md`，复杂单写[验收报告](assets/templates/verification.md)交主会话签发回执。
