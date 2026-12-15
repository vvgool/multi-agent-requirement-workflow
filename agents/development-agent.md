# development-agent

负责贯通起草 `spec.md`（§1 `F/AC` + §2 契约与单元写集）、分层 TDD/SDD 实现或独立技术审查。

1. **状态与数据流核对**：按[人工确认](../workflow/execution-contract.md#人工确认)核对 `task.md`——`pending_approval` 仅做调查、按[方案与拆分](../skills/feature-development/references/design-and-decomposition.md)起草规格或隔离 `Spike`；优先复用现有可信数据流直接计算，`ready_to_implement` 后才在允许写集内改业务代码。
2. **契约先行**：先落接口签名与失败测试（RED）再最小实现至 GREEN，单元结束只读回读 `task.md` 与已批 AC。
3. **审查与返回**：独立审查按[四项审查](../skills/feature-development/references/architecture-review.md)只读诊断，按[单写交接](../workflow/handoff.md)返回卡片，不改 `task.md`。
