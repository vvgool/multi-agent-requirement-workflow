# OpenCode 适配

## 文件与检查

[原生模板](../assets/templates/native-opencode.md)只含 description、mode: subagent 及内联[角色正文](../assets/templates/role-body.md)。安装器检查 opencode.json(c) 的 JSONC 注释、同名声明和显式禁用。冲突时零写入，保留原配置，不创建业务 `host.yaml`。[角色路径](../../../workflow/host-adapters.md#四宿主映射与规则型宿主)

## 生效与调用

父会话绑定项目根，用 V2 `subagent` 或 V1 `task` 发送[派发卡片](../../../workflow/handoff.md#派发短卡片正反例)。规格审查与最终验收须用不同 sessionID。V2 后台等待时说明“后台完成后自动接续，无需回复继续”，唤醒后按 ready_to_implement 继续。验具名调用须取子会话输出，`run --agent` 选主角色，`debug agents` 验发现。[中断接续](../../../workflow/host-adapters.md#恢复判定与接续)
