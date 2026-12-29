# Codex 适配

角色路径见[宿主映射](../../../workflow/host-adapters.md#四宿主映射与规则型宿主)；预编译与注册表合并由安装器及[解析器](../scripts/codex_registry.py)完成，保留用户角色、模型、权限与 `agents.enabled`。

## 无具名选择参数时的业务独立协作

优先用具名角色；仅具独立子会话时按[降级路径](../../../workflow/host-adapters.md#业务派发与降级路径)派发与取证。

## 原生只读/沙箱被动兼容

只读规划将规格和审查结论留在对话，获批后在可写会话落盘实施。遵循原生沙箱与审批策略；异步 `accepted:true` 仅表受理，实施须等用户批准。[人工确认](../../../workflow/execution-contract.md#人工确认) · [中断接续](../../../workflow/host-adapters.md#恢复判定与接续)
