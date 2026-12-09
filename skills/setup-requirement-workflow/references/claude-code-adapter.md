# Claude Code 适配

## 文件与检查

AGENTS.md 写入[共同入口](../assets/templates/project-entry-light.md)，CLAUDE.md 保留原文并合并[桥接区块](../assets/templates/claude-entry.md)。安装前检查同名角色冲突。[原生模板](../assets/templates/native-claude-code.md)只写 name、description 与[角色正文](../assets/templates/role-body.md)，保留 model、tools、permissionMode、Hook 和 .claude/settings*.json。[角色路径](../../../workflow/host-adapters.md#四宿主映射与规则型宿主)

## 生效与调用

主会话路由、呈批、推进和收口。独立审查、验收或单元隔离直接派子角色。[派发卡片](../../../workflow/handoff.md#派发短卡片正反例) · [中断接续](../../../workflow/host-adapters.md#恢复判定与接续)
