# 宿主适配与安装锁定契约

## 四宿主映射与规则型宿主

预编译角色内联职责、Skill 与缓存链接。优先原生问答。禁止改写模型、权限、沙箱与 Hook。

| 宿主 | 原生角色 | 项目内受管位置 |
| --- | --- | --- |
| [Codex](../skills/setup-requirement-workflow/references/codex-adapter.md) | `requirement_{product,development,testing,bug}` | `.codex/config.toml`、`.codex/agents/*.toml` |
| [Claude Code](../skills/setup-requirement-workflow/references/claude-code-adapter.md) | `requirement-{product,development,testing,bug}` | `CLAUDE.md`、`.claude/agents/*.md` |
| [OpenCode](../skills/setup-requirement-workflow/references/opencode-adapter.md) | 同 Claude Code | `.opencode/agents/*.md` |
| [agents-md](../skills/setup-requirement-workflow/references/agents-md-adapter.md) | 根规则 | `AGENTS.md`。Zed、Cursor、Windsurf、Antigravity 共用，`zed` 是安装别名 |

## 安装期校验与日常零核包

摘要仅覆盖 `framework.yaml`、`LICENSE` 与 `agents/ skills/ workflow/ templates/`。业务仓提交配置、锁、受管块与预编译角色，忽略 `.agents/requirement-workflow-cache/<sha256>/`。安装、升级、恢复时核包。[setup Skill](../skills/setup-requirement-workflow/SKILL.md)

- 自举锁 `self` 的 location 为 `.`、revision 为 `self`。缺缓存时从源码根执行 `python3 -B skills/setup-requirement-workflow/scripts/install_helper.py restore --source-root . --target-root .`。
- `git` 按锁定 URL 和 40 位提交检出到临时目录，由该目录的安装器执行 `restore --source-root <临时目录> --target-root .`。
- `manual` 的 revision 为 null。缺缓存报 `framework_cache_missing`，禁止自动恢复。

## 业务派发与降级路径

具名角色用[派发短卡片](handoff.md#派发短卡片正反例)。只能创建独立子会话时，传项目根、锁定缓存、`agents/<role>.md`、`skills/<skill>/SKILL.md`、目标 AC 及写集。父会话核对实际子任务 ID、父子关系和输出，登记非具名协作。独立审查与验收须避开起草、实现会话，并分别使用新会话。[Codex 无具名派发](../skills/setup-requirement-workflow/references/codex-adapter.md#无具名选择参数时的业务独立协作) · [规则宿主派发](../skills/setup-requirement-workflow/references/agents-md-adapter.md#非具名独立协作)

单会话在每个单元后只读回读 task.md 和 AC。必需独立上下文或输出不可得时披露限制，标阻塞。

## 恢复判定与接续

先查原任务。运行中等待，状态不明保持阻塞，已停则按 Git 差异或写集快照补缺口。未知外部操作先查原请求，幂等未明禁止重放。
