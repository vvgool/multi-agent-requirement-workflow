# 通用 AGENTS.md 规则宿主适配（agents-md）

Zed、Cursor、Windsurf、Antigravity 等规则型宿主读取项目根 AGENTS.md。

安装仅维护 AGENTS.md、.gitignore、workflow.yaml、workflow.lock.yaml 与缓存。禁止创建 .zed/agents、.cursor/agents 或修改全局配置。[宿主映射](../../../workflow/host-adapters.md#四宿主映射与规则型宿主)

## 根规则加载与权限边界

检查工作区根与高优先级 .rules、.cursorrules、.windsurfrules，遮蔽受管块时请用户对齐。Zed Write / Ask / Minimal 管理工具权限，业务授权见[人工确认](../../../workflow/execution-contract.md#人工确认)。

### 非具名独立协作

通过原生独立会话（如 Zed spawn_agent）走[降级路径](../../../workflow/host-adapters.md#业务派发与降级路径)。可用 --write-snapshot 和 --check-writes --since 校验写集。

## Zed ACP 外部 Codex 边界

核对 ACP 会话的项目根与[Codex 角色能力](codex-adapter.md)。CLI 与 Zed 联调分别取证。
