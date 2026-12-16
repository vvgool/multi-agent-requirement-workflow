# Multi-Agent Requirement Workflow（v3.4.1 / 协议 5）

面向 Codex、Claude Code、OpenCode 与 `agents-md` 规则宿主（Zed、Cursor、Windsurf、Antigravity 等，兼容 `--hosts zed`）的纯净运行包、单次 `Spec Gate` 与确定性门禁协作框架（`3.4.1` / `protocol_version: 5`，100% Python 标准库）。

## 一次完整请求示例（首屏速览）

1. **提需求**：直接对宿主说：“把订单收据的单价固定为 9 元，结算逻辑不变，2 件应显示 18 元。”
2. **单次确认（`Spec Gate`）**：框架查代码后生成 `agent-features/订单收据/task.md`（跨模块事项另产 `spec.md` 并后台完成独立四项审查），运行 `verify_feature.py --phase spec-gate` 输出范围摘要后向你确认一次。
3. **批准与实施**：你回复“按方案执行”，主会话在批准行记下“单价 9 元，结算不变”与同行 `<!-- scope-v1=... -->` 并转 `ready_to_implement`，连续完成实现与自验。
4. **独立验收与签发**：全新独立会话从项目根找到验证地图，实跑主路径与反例核对确为 `18 元`（若退出 0 却输出 `20 元` 或篡改已批范围均会被拒签）；主会话回写 `verified` 并执行 `verify_feature.py --phase verified --receipt` 签发 `delivery-receipt.json`。小修（如改错字）则零建档直接回归返回。

## 核心机制

- **纯净运行包与单轮自举**：仅 `framework.yaml`、`LICENSE` 及 `agents/ skills/ workflow/ templates/` 入包，支持 `self` 单轮自举与 `self | git` 缺缓存 `restore`。
- **子角色预编译内联**：安装期将缓存路径、`Role` 与 `SKILL` 内联进具名子角色（零冷启动跳读），根 `AGENTS.md` 受管块保持 `≤ 16` 行 / `≤ 2,000 B`。
- **范围一致性与覆盖门禁（`verify_feature.py`）**：绑定呈批摘要与逐项 `AC` 差量，按单元写集自动核验实施全覆盖与验收明细，支持 `--write-snapshot / --check-writes --since` 锁写集及历史回执零重跑只读接手。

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

遵循 [MIT License](LICENSE)。
