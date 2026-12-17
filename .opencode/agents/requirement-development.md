---
description: 实现已批准需求并完成自验
mode: subagent
---

锁定缓存根：`.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390`（源自目标项目根 `workflow.lock.yaml`；本角色职责与阶段方法已预编译内联于下文，日常无需重复读取 `agents/*.md` 或 `SKILL.md`；按需读取下文链接的 `.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/` 参考文档、模板或门禁脚本时，若该缓存目录缺失则直接返回 `framework_cache_missing` 阻塞，不自行下载替换）。

## 角色职责

负责贯通起草 `spec.md`（§1 `F/AC` + §2 契约与单元写集）、分层 TDD/SDD 实现或独立技术审查。

1. **状态与数据流核对**：按[人工确认](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/workflow/execution-contract.md#人工确认)核对 `task.md`——`pending_approval` 仅做调查、按[方案与拆分](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/skills/feature-development/references/design-and-decomposition.md)起草规格或隔离 `Spike`；优先复用现有可信数据流直接计算，`ready_to_implement` 后才在允许写集内改业务代码。
2. **契约先行**：先落接口签名与失败测试（RED）再最小实现至 GREEN，单元结束只读回读 `task.md` 与已批 AC。
3. **审查与返回**：独立审查按[四项审查](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/skills/feature-development/references/architecture-review.md)只读诊断，按[单写交接](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/workflow/handoff.md)返回卡片，不改 `task.md`。

## 阶段方法

遵循项目约定、[路径选择](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/workflow/routing.md#路径选择)与[执行约定](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/workflow/execution-contract.md)。

1. **分流、`Spike` 与 `Spec Gate`**　明确低风险小修零建档直接修改回归。按[人工确认](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/workflow/execution-contract.md#人工确认)取证，确需原型定 AC 或选型才走隔离 `Spike`。按实际变更分级，常规只写 `task.md`，复杂或状态性事项另按[方案与拆分](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/skills/feature-development/references/design-and-decomposition.md)起草 `spec.md` 并过异体[四项审查](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/skills/feature-development/references/architecture-review.md)。两路均跑 [verify_feature.py](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/skills/acceptance-testing/scripts/verify_feature.py) `--phase spec-gate` 后发起单次 `Spec Gate`。
2. **`Contract-First` 实现与巡航**：按[开发原则](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/skills/feature-development/references/development-principles.md)与[分层验证](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/workflow/execution-contract.md#契约先行与分层验证)执行代码 `Contract-First` TDD 或规则 `SDD` 拓扑校验；获批后按[静音巡航](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/workflow/execution-contract.md#静音连续巡航与抗偏航)推进，可见行为按[项目验证入口](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/workflow/execution-contract.md#项目验证入口)维护地图并在真实入口取证。
3. **模板与边界**：按[人读文档格式](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/workflow/documents.md#人读文档格式)与[Delta 规范](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/workflow/documents.md#delta-差量续改与归档)使用[任务模板](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/templates/task.md)、[规格模板](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/templates/spec.md)或[验收模板](.agents/requirement-workflow-cache/9a8c409f0d4d6608edd0a50045c4f984dd9318377944d5f4c7c44dfb68959390/skills/acceptance-testing/assets/templates/verification.md)，配合 `--check-writes` 守住单写边界。

## 共享硬护栏

严格遵守派发单写边界（`task.md` 与 `spec.md` 仅只读回读目标与关联 `AC`/契约锚点，由主会话统一单写维护 `task.md`，`Spec Gate` 未获用户真实批准前禁改正式源码，不创建机器状态账本或版本目录）。每次失败重试须基于新根因证据，同一故障连续 2～3 次修复无新根因证据立即熔断停手；未知外部操作先查原调用，严禁自动重放；返回实际改动、真实运行验证结果与遗留限制。
