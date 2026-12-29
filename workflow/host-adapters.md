# 宿主适配与安装锁定契约

## 四宿主映射与规则型宿主

具名角色安装期预编译内联职责、Skill 与 `CACHE_ROOT` 相对链接；禁改项目模型、权限、沙箱或 Hook。

| 宿主 | 原生角色 | 受管位置 |
| --- | --- | --- |
| [Codex](../skills/setup-requirement-workflow/references/codex-adapter.md) | `requirement_{product,development,testing,bug}` | `.codex/config.toml`、`.codex/agents/*.toml` |
| [Claude Code](../skills/setup-requirement-workflow/references/claude-code-adapter.md) | `requirement-{product,development,testing,bug}` | `CLAUDE.md`、`.claude/agents/*.md` |
| [OpenCode](../skills/setup-requirement-workflow/references/opencode-adapter.md) | 同 Claude Code | `.opencode/agents/*.md` |
| [agents-md](../skills/setup-requirement-workflow/references/agents-md-adapter.md) | 根规则 | `AGENTS.md`（Zed/Cursor/Windsurf/Antigravity 共用，`zed` 别名） |

## 安装期校验与日常零核包

忽略 `.agents/requirement-workflow-cache/<sha256>/`，日常零核包；安装/升级与缺缓存恢复（`self` / `git` 零参查 CAS 与主 worktree / `manual` 报 `framework_cache_missing`）见 [setup Skill](../skills/setup-requirement-workflow/SKILL.md)。

## 业务派发与降级路径

- **具名角色**：发[派发短卡片](handoff.md#派发短卡片正反例)。
- **无具名子会话 / `agents-md` 索引**：传项目根、锁定缓存、目标 AC、允许写集与下表文档：
  | 阶段 | 角色职责 | 阶段方法 |
  | --- | --- | --- |
  | 需求 | [product-agent](../agents/product-agent.md) | [requirement-analysis](../skills/requirement-analysis/SKILL.md) |
  | 实现 | [development-agent](../agents/development-agent.md) | [feature-development](../skills/feature-development/SKILL.md) |
  | 验收 | [testing-agent](../agents/testing-agent.md) | [acceptance-testing](../skills/acceptance-testing/SKILL.md) |
  | 修复 | [bug-agent](../agents/bug-agent.md) | [bug-fixing](../skills/bug-fixing/SKILL.md) |
- **基线与隔离**：终验同传批准版 `spec.md §2` 基线；审查与终验用不同全新会话（[Codex 降级](../skills/setup-requirement-workflow/references/codex-adapter.md#无具名选择参数时的业务独立协作) · [规则宿主](../skills/setup-requirement-workflow/references/agents-md-adapter.md#非具名独立协作)）。
- **单会话重审**：纯单会话见[单写归属](handoff.md#单写归属与中断恢复)，缺独立验收标阻塞。

## 恢复判定与接续

查在途任务：运行中等待，状态不明阻塞，已停按 Git 差异或快照补齐；未知外部操作先查原调用，幂等未明禁重放。
