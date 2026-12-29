# Claude Code 适配

由安装器维护 `AGENTS.md`、`CLAUDE.md` 桥接区块与 `.claude/agents/*.md`，保留用户 `model`/`tools`/`permissionMode`/Hook 与 `.claude/settings*.json`。[角色路径](../../../workflow/host-adapters.md#四宿主映射与规则型宿主)

主会话负责路由、呈批、推进与收口；独立审查、验收或单元隔离直接派子角色。[派发卡片](../../../workflow/handoff.md#派发短卡片正反例) · [中断接续](../../../workflow/host-adapters.md#恢复判定与接续)
