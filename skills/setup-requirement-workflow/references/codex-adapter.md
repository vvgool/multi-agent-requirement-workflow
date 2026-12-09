# Codex 适配

安装步骤见[安装说明](installation.md)，派发见[宿主契约](../../../workflow/host-adapters.md)。

## 文件与预编译配置合并

四个角色写入 `.codex/agents/requirement_{product,development,testing,bug}.toml`。安装器剥离角色与 Skill 文件头，重写缓存链接，合并[角色正文](../assets/templates/role-body.md)，转义反斜杠、三引号与控制字符后写入[原生模板](../assets/templates/native-codex.toml)。[解析器](../scripts/codex_registry.py)校验往返等价。[注册块](../assets/templates/codex-registry.toml)合入 .codex/config.toml，保留用户角色、模型、权限与 agents.enabled。

## 生效与调用

### 无具名选择参数时的业务独立协作

独立审查、验收或隔离单元优先派给预编译具名角色。只能建独立子会话时，传项目根、锁定缓存、对应 agents/<role>.md 与 skills/<skill>/SKILL.md、目标及写集。子会话须未参与起草或实现，按缓存规则审查或实跑反例。父会话回读真实子任务标识与执行证据，按非具名协作登记。缺独立上下文或输出时标阻塞。

### 原生只读/沙箱被动兼容

沿用宿主沙箱与审批策略。只读规划会话将规格和审查结论暂留对话，获用户批准后在可写会话落盘实施。异步提问的 `accepted:true` 仅表示受理，须等用户答复，见[人工确认](../../../workflow/execution-contract.md#人工确认)。中断见[接续](../../../workflow/host-adapters.md#恢复判定与接续)。
