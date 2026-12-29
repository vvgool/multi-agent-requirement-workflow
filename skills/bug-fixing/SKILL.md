---
name: bug-fixing
description: Diagnose root causes along real call chains, enforce 2-3 strike blind-fix circuit breaker, and land minimal regression-locked fixes.
---

# 根因诊断与缺陷修复

- **分流**：按[路径选择](../../workflow/routing.md#路径选择)执行，低风险局部小修直修回归（边界不明先走[影响面实证](../blast-radius/SKILL.md)）；命中高风险或改外部契约转 `Spec Gate`。
- **调用链诊断**：复杂/间歇故障按[系统化诊断](references/systematic-debugging.md)锁定根因，遵循[开发原则](../feature-development/references/development-principles.md)（改前防破与双编辑试金石）。
- **回归与归档**：按[分层验证](../../workflow/execution-contract.md#契约先行与分层验证)与[项目验证入口](../../workflow/execution-contract.md#项目验证入口)锁定 RED→GREEN；复杂根因按[人读文档格式](../../workflow/documents.md#人读文档格式)用[缺陷模板](assets/templates/bug-report.md)归档。
