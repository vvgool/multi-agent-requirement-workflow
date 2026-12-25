# Multi-Agent Requirement Workflow（v3.5.0 / 协议 5）

面向 Codex、Claude Code、OpenCode 与 `agents-md` 规则宿主（Zed、Cursor、Windsurf、Antigravity 等，兼容 `--hosts zed`）的纯净运行包、单次 `Spec Gate` 与确定性门禁协作框架（`3.5.0` / `protocol_version: 5`，100% Python 标准库）。

## 一次完整请求示例（首屏速览）

1. **提需求**：直接对宿主说：“把订单收据的单价固定为 9 元，结算逻辑不变，2 件应显示 18 元。”
2. **单次确认（`Spec Gate`）**：框架查代码后生成 `agent-features/订单收据/task.md`（跨模块事项另产 `spec.md` 并后台完成独立四项审查），运行 `verify_feature.py --phase spec-gate` 输出范围摘要后向你确认一次。
3. **批准与实施**：你回复“按方案执行”，主会话在批准行记下“单价 9 元，结算不变”与同行 `<!-- scope-v1=... -->` 并转 `ready_to_implement`，连续完成实现与自验。
4. **独立验收与签发**　全新独立会话从项目根找到验证地图，实跑主路径和自选反例。主会话回写 `verified` 并执行 `verify_feature.py --phase verified --receipt`。本例 AC 写明“应显示 18 元”，即使退出 0，记录实测 `20 元` 或缺独立反例都会拒签。脚本只比对[可识别的明确结果](skills/acceptance-testing/references/completion-gate.md)，业务语义仍需独立实测。小修直接回归，免建档。

## 核心机制

- **纯净运行包与单轮自举**：仅 `framework.yaml`、`LICENSE` 及 `agents/ skills/ workflow/ templates/` 入包，支持 `self` 单轮自举与 `self | git` 缺缓存 `restore`。
- **子角色预编译内联**　安装时将缓存路径、角色职责与 Skill 内联进具名子角色，启动时无需重读原文件。
- **生命周期按需技能与分层上下文预算**：小中改变更影响面实证（[`blast-radius`](skills/blast-radius/SKILL.md)）、重复缺陷机械化加固（[`defect-hardening`](skills/defect-hardening/SKILL.md)）、验证地图防漂移巡检（[`verification-maintenance`](skills/verification-maintenance/SKILL.md)）与性能压测清单（[`benchmark-checklist`](skills/acceptance-testing/references/benchmark-checklist.md)）均按需加载（常驻冷启动零膨胀）。
- **范围一致性与覆盖门禁（`verify_feature.py`）**　绑定呈批摘要与逐项 `AC` 差量，按单元写集核验实施覆盖与验收明细。`--write-snapshot` 和 `--check-writes --since` 核对跨提交及工作区的净变化。历史回执可只读接手。

## 安装、自举与恢复

详见 [`skills/setup-requirement-workflow/SKILL.md`](skills/setup-requirement-workflow/SKILL.md)：

```bash
# 外部业务项目（git 源 40 位提交 SHA 锁定安装）
python3 -B <pkg>/skills/setup-requirement-workflow/scripts/install_helper.py install \
  --source-root <pkg> --target-root <project> --hosts codex,claude-code,opencode,agents-md \
  --source-kind git --source-location https://github.com/vvgool/multi-agent-requirement-workflow.git \
  --source-revision <40位commit_sha>

# 源码仓单轮自举（self 源）与缺缓存恢复
python3 -B skills/setup-requirement-workflow/scripts/install_helper.py install \
  --source-root . --target-root . --hosts codex,opencode --source-kind self --source-location . --upgrade
python3 -B <pkg>/skills/setup-requirement-workflow/scripts/install_helper.py restore --source-root <pkg> --target-root <project>
```

## 导航与工程回归

- [路由](workflow/routing.md) ｜ [执行约定](workflow/execution-contract.md) ｜ [文档与 Delta](workflow/documents.md) ｜ [最小派发](workflow/handoff.md) ｜ [宿主适配](workflow/host-adapters.md) ｜ [配置](workflow/config.md) ｜ [项目验证模板](templates/verification-skill.md) ｜ [协调](agents/coordinator-agent.md) ｜ [产品](agents/product-agent.md) ｜ [开发](agents/development-agent.md) ｜ [缺陷](agents/bug-agent.md) ｜ [验收](agents/testing-agent.md)

```bash
python3 -B -m unittest discover -s tests
python3 -B scripts/verify-rule-loading.py --source-root .
python3 -B scripts/verify-host-adapters.py --source-root . --scratch /path/to/empty_dir
```

`verify-rule-loading.py` 校验规则结构、链接、包目录、按需 Skill Frontmatter 与可达性，以及按上下文加载路径分层的预算红线（严格约束 Always-On 入口与预编译子角色字节，不对包文件总数、按需文档与可执行脚本设僵化上限）。传入 `--baseline-root` 可查看选定规则的字节变化，只有显式追加 `--require-smaller` 才要求相对基线缩减。

遵循 [MIT License](LICENSE)。
