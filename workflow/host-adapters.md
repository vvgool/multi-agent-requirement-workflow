# 宿主适配与安装锁定契约

## 四宿主映射与规则型宿主

具名角色安装期已预编译内联职责、Skill 与锁定缓存路径。优先使用宿主原生问答；禁止改写项目模型、权限、沙箱或 Hook。

| 宿主 | 原生角色 | 受管位置 |
| --- | --- | --- |
| [Codex](../skills/setup-requirement-workflow/references/codex-adapter.md) | `requirement_{product,development,testing,bug}` | `.codex/config.toml`、`.codex/agents/*.toml` |
| [Claude Code](../skills/setup-requirement-workflow/references/claude-code-adapter.md) | `requirement-{product,development,testing,bug}` | `CLAUDE.md`、`.claude/agents/*.md` |
| [OpenCode](../skills/setup-requirement-workflow/references/opencode-adapter.md) | 同 Claude Code | `.opencode/agents/*.md` |
| [agents-md](../skills/setup-requirement-workflow/references/agents-md-adapter.md) | 根规则 | `AGENTS.md`（Zed、Cursor、Windsurf、Antigravity 共用，`zed` 为别名） |

## 安装期校验与日常零核包

包摘要仅统计 `framework.yaml`、`LICENSE` 及 `agents/ skills/ workflow/ templates/`。业务仓提交配置、锁、受管块与预编译角色，忽略 `.agents/requirement-workflow-cache/<sha256>/`，日常零核包开销。[setup Skill](../skills/setup-requirement-workflow/SKILL.md)

- `self`（`location: .`，`revision: self`）：缺缓存从根运行 `python3 -B skills/setup-requirement-workflow/scripts/install_helper.py restore --source-root . --target-root .`。
- `git`：优先零参数自动从本机全局 CAS（`~/.cache/multi-agent-requirement-workflow/<sha256>`）与同仓主 worktree 恢复（`restore --target-root .`），均未命中再按锁 URL 与 40 位提交检出恢复。
- `manual`（`revision: null`）：缺缓存报 `framework_cache_missing`，禁自动恢复。

## 业务派发与降级路径

具名角色发[派发短卡片](handoff.md#派发短卡片正反例)；无具名子会话传项目根、锁定缓存、`agents/<role>.md`、`skills/<skill>/SKILL.md`、目标 AC 与允许写集，父会话核对子会话身份与输出。复杂事项派发最终验收须同传可取回的批准版 `spec.md` §2 基线（批准提交，或首次未入库/忽略时附批准会话的 §2 原文/完整契约与禁止项）。审查与最终验收须分别使用未参与起草/实现的全新会话（[Codex 降级](../skills/setup-requirement-workflow/references/codex-adapter.md#无具名选择参数时的业务独立协作) · [规则宿主协作](../skills/setup-requirement-workflow/references/agents-md-adapter.md#非具名独立协作)）；纯单会话无子代理的 `agents-md` 宿主触发冷启动前提证伪重审时执行磁盘回源重置检查点（详见[单写归属与中断恢复](handoff.md#单写归属与中断恢复)），无法获得独立验收上下文时如实披露并标阻塞，严禁放水自签。

## 恢复判定与接续

先查在途任务：运行中则等待，状态不明保持阻塞，已停止则按 Git 差异或写集快照补齐缺口。未知外部操作先查原调用，幂等未明禁重放。
