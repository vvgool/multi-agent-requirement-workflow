# 通用 AGENTS.md 规则宿主适配（agents-md）

Zed、Cursor、Windsurf、Antigravity 等规则型宿主共用项目根 `AGENTS.md`；禁创建 `.zed/agents`、`.cursor/agents` 或改全局配置。[宿主映射](../../../workflow/host-adapters.md#四宿主映射与规则型宿主)

## 根规则优先级与权限边界

若高优先级 `.rules`/`.cursorrules`/`.windsurfrules` 遮蔽受管块，请用户对齐；宿主工具权限不替代业务[人工确认](../../../workflow/execution-contract.md#人工确认)。

### 非具名独立协作

通过原生独立会话（如 Zed `spawn_agent`）走[降级路径](../../../workflow/host-adapters.md#业务派发与降级路径)，配 `--write-snapshot` / `--check-writes` 锁写集。外部 Codex ACP 须核对项目根与[Codex 角色能力](codex-adapter.md)并分别取证。
