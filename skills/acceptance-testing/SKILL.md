---
name: acceptance-testing
description: Independently review specifications, test business behavior and run verify_feature.py delivery gates.
---

# 独立审查与验收

按项目约定与[路径选择](../../workflow/routing.md#路径选择)执行。审查与实施后验收须分别用全新独立会话，只读源码与事项文档。

1. **规格审查**：高风险/复杂事项按[四项审查](../feature-development/references/architecture-review.md)核对 `spec.md` §1 与 §2，通过后运行 [verify_feature.py](scripts/verify_feature.py) `--feature-dir <目录> --phase spec-gate`，再由主会话按[人工确认](../../workflow/execution-contract.md#人工确认)呈批。
2. **对抗实跑验收**：按[分层验证](../../workflow/execution-contract.md#契约先行与分层验证)、[完成门槛](references/completion-gate.md)与[项目验证入口](../../workflow/execution-contract.md#项目验证入口)从项目根重找入口、独立推导预期；先快后全按风险分级实跑适用 AC 与反例（配 `--check-scope`；返修用 `--write-snapshot`/`--check-writes` 聚焦未闭环项与 diff 次生效应，仅同基线有有效证据时重跑受影响 AC（勿凭指纹跳文档），原位更新 `verification.md` 单表禁拼旧表），定向零阻断后对代码改动在冻结 `HEAD` SHA 跑 1 次全仓常绿（纯文档以结构/链接探针与源码抽核代之）；复杂事项核查全量改动回对 `spec.md` §2 与批准基线（未跟踪空 diff 禁证未变）；漏验、假测试、错值或移动球门一律退回。
3. **报告与回执**：按[文档格式](../../workflow/documents.md#人读文档格式)与[单写归属](../../workflow/handoff.md#单写归属与中断恢复)，常规交主会话内联 `task.md`，复杂单写[验收报告](assets/templates/verification.md)；主会话回写 `verified` 后跑通 `verify_feature.py --feature-dir <目录> --phase verified --receipt`（可配 `--since`/`--since-rev`）签发 `delivery-receipt.json`。
