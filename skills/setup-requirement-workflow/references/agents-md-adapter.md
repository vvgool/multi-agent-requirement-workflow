# 通用 AGENTS.md 规则宿主适配（agents-md）

Zed、Cursor、Windsurf、Antigravity 等读取项目根规则。`--hosts zed` 归一化为 `agents-md`。安装仅维护 AGENTS.md、.gitignore、workflow.yaml、workflow.lock.yaml 与缓存，不生成 .zed/agents、.cursor/agents 或修改全局配置。[宿主映射](../../../workflow/host-adapters.md#四宿主映射与规则型宿主) · [安装、恢复与升级](installation.md)

## 根规则加载与权限边界

核对工作区根和高优先级规则（.rules、.cursorrules、.windsurfrules）。若遮蔽受管块，请用户对齐。Zed Write / Ask / Minimal 等仅管工具权限。业务批准见[人工确认](../../../workflow/execution-contract.md#人工确认)。

### 非具名独立协作

使用宿主原生独立子会话（如 Zed spawn_agent）审查、验收或隔离单元。传项目根、锁定缓存路径、agents/<role>.md、skills/<skill>/SKILL.md、AC 与写集。可用 --write-snapshot 和 --check-writes --since 核对写集。回读子会话 ID、父子关系和实际输出，登记非具名协作。规格审查与验收分用全新会话。仅支持同会话时按[降级路径](../../../workflow/host-adapters.md#业务派发与降级路径)披露并标阻塞。

## Zed ACP 外部 Codex 边界

核对 ACP 会话的真实项目根与[Codex 角色能力](codex-adapter.md)。独立 CLI 实跑与 Zed 宿主联调分别取证。
