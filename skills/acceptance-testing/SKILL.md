---
name: acceptance-testing
description: Independently review specifications, test business behavior and run verify_feature.py delivery gates.
---

# 独立审查与验收

按项目约定与[路径选择](../../workflow/routing.md#路径选择)执行。审查者独立于起草者；实施后验收必须另起全新独立会话，只读业务源码与事项文档。

1. **规格审查**：复杂或状态性事项按[四项审查](../feature-development/references/architecture-review.md)核对 `spec.md` §1 与 §2，通过后运行 [verify_feature.py](scripts/verify_feature.py) `--feature-dir <目录> --phase spec-gate`，再由主会话按[人工确认](../../workflow/execution-contract.md#人工确认)取得批准。
2. **对抗实跑验收**：按[分层验证](../../workflow/execution-contract.md#契约先行与分层验证)、[完成门槛](references/completion-gate.md)与[项目验证入口](../../workflow/execution-contract.md#项目验证入口)从项目根重新发现入口，对照原始目标与批准记录独立推导预期，逐条实跑全部适用 AC 与自选高风险反例（配合 `--check-scope` 查范围预警；首次全量，返修用 `--write-snapshot`/`--check-writes` 取指纹与差量，仅同基线有有效证据时重跑受影响 AC（勿凭指纹跳文档），原位更新 `verification.md` 单表禁拼旧表或另建报告）；复杂事项须核查全部改动（已提交、暂存、未暂存与新增文件）回对 `spec.md` §2，并对照批准版 §2 基线防移动球门（未跟踪/被忽略规格的空 `git diff` 不能证明未变，缺基线须标 `未完成` 并索取原文；仅内部优化且主会话已验收前同步 §2 时放行）；漏验、错值、违背 §2 或移动球门、或明细冲突一律退回返修。
3. **报告与回执签发**：按[文档格式](../../workflow/documents.md#人读文档格式)与[单写归属](../../workflow/handoff.md#单写归属与中断恢复)，常规将实测与反例交主会话内联 `task.md`，复杂单写[验收报告](assets/templates/verification.md)；主会话回写 `verified` 后跑通 `verify_feature.py --feature-dir <目录> --phase verified --receipt`（可配 `--since`/`--since-rev`）签发 `delivery-receipt.json`。
