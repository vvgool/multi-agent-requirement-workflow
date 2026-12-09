---
name: acceptance-testing
description: Independently review specifications, test business behavior and run verify_feature.py delivery gates.
---

# 独立审查与验收

按项目约定和[路径选择](../../workflow/routing.md#路径选择)工作。审查者独立于起草者。实施后的验收另开全新会话，只读业务源码和 task.md。

1. 复杂或状态性事项对照规格 §1 的 AC 与 §2 的契约、单元，按[四项审查](../feature-development/references/architecture-review.md)逐项报告遗漏、扩权、冲突、假设与边界风险，给出“可推进 / 需修正复审 / 阻塞”。可推进后跑 [verify_feature.py](scripts/verify_feature.py) `--feature-dir <目录> --phase spec-gate`，再按[人工确认](../../workflow/execution-contract.md#人工确认)取得真实批准。
2. 按[分层验证](../../workflow/execution-contract.md#契约先行与分层验证)与[完成门槛](references/completion-gate.md)复用环境和驱动，亲跑主路径与自选反例。可用 `--check-writes` 核对差量写集。可见行为按[项目验证入口](../../workflow/execution-contract.md#项目验证入口)从根重新发现条目，逐个对照已批 AC。漏报或预期冲突退回修正。
3. 按[文档格式](../../workflow/documents.md#人读文档格式)，常规事项将本轮实测与反例交主会话内联 task.md；复杂事项单写[验收报告](assets/templates/verification.md)。主会话回写 verified 后必跑 `verify_feature.py --feature-dir <目录> --phase verified --receipt` 一次生成 delivery-receipt.json，直接交付定稿与回执。
