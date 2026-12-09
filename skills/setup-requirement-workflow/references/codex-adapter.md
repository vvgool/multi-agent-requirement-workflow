# Codex 适配

## 文件与预编译配置合并

角色路径见[宿主映射](../../../workflow/host-adapters.md#四宿主映射与规则型宿主)。安装器剥离角色与 Skill 文件头，重写缓存链接，将[正文](../assets/templates/role-body.md)写入[原生 TOML](../assets/templates/native-codex.toml)。反斜杠、三引号和控制字符须转义并通过[解析器](../scripts/codex_registry.py)往返校验。[注册块](../assets/templates/codex-registry.toml)合入配置，保留用户角色、模型、权限与 agents.enabled。

## 生效与调用

### 无具名选择参数时的业务独立协作

优先用具名角色，只有独立子会话时按[降级路径](../../../workflow/host-adapters.md#业务派发与降级路径)派发与取证。

### 原生只读/沙箱被动兼容

只读规划将规格和审查结论留在对话，获批后在可写会话落盘实施。遵循原生沙箱与审批策略。异步 `accepted:true` 表示已受理，实施须等用户批准。[人工确认](../../../workflow/execution-contract.md#人工确认) · [中断接续](../../../workflow/host-adapters.md#恢复判定与接续)
