# OpenCode 适配

由安装器生成 `.opencode/agents/*.md` 并预检 `opencode.json(c)` 冲突，保留原配置，不创建业务 `host.yaml`。[角色路径](../../../workflow/host-adapters.md#四宿主映射与规则型宿主)

- 父会话绑定项目根，用 V2 `subagent` 或 V1 `task` 发送[派发卡片](../../../workflow/handoff.md#派发短卡片正反例)；规格审查与终验须用不同 `sessionID`。
- V2 后台等待时提示自动接续，唤醒后按 `ready_to_implement` 继续；验具名调用取子会话输出，`debug agents` 验发现。[中断接续](../../../workflow/host-adapters.md#恢复判定与接续)
