---
name: bug-fixing
description: Diagnose root causes along real call chains, enforce 2-3 strike blind-fix circuit breaker, and land minimal regression-locked fixes.
---

# 根因诊断与缺陷修复

遵循目标项目既有约定、[路径选择](../../workflow/routing.md#路径选择) 与 [执行约定](../../workflow/execution-contract.md)。

1. 契约内低风险局部小修直接定位、修复并回归（隐含边界或下游影响不明先走[影响面实证](../blast-radius/SKILL.md)）。命中[高风险变更](../../workflow/routing.md#路径选择)触发器（与文件数无关）或改变预期/跨模块契约，须按[人工确认](../../workflow/execution-contract.md#人工确认)走 `Spec Gate` 与独立验收。
2. 用复现条件与真实调用链检验根因假设。复杂或间歇性问题见[系统化诊断](references/systematic-debugging.md)。失败后收集能区分根因的新证据；同一故障连续 2～3 次盲修仍无进展时停止，重核调用链与契约。
3. 按[分层验证](../../workflow/execution-contract.md#契约先行与分层验证)用失败测试锁定可复现缺陷，遵循先快后全：定向回归锁定 RED→GREEN 并复核边界后冻结干净工作区交独立验收终轮全仓。未知外部写先查原调用。可见缺陷沿[项目验证入口](../../workflow/execution-contract.md#项目验证入口)做建图写前检查，沿原路径复验并更新条目或例外。
4. 遵守[单写与恢复](../../workflow/handoff.md#单写归属与中断恢复)及[完成门槛](../../workflow/execution-contract.md#实施与完成门槛)。只有复杂根因需单独归档时，按[人读格式](../../workflow/documents.md#人读文档格式)使用[缺陷模板](assets/templates/bug-report.md)。
