# 需求协作 Agent 框架（源码仓自举说明）

本仓库是 `multi-agent-requirement-workflow`（**3.2.0 / 协议 5 纯净运行包**）源码仓。运行包仅由根 `framework.yaml`、`LICENSE` 及 `agents/`、`skills/`、`workflow/`、`templates/` 组成；根 `AGENTS.md`、`README.md`、`workflow.yaml` 与 `scripts/`、`tests/`、`docs/`、`agent-features/` 不进入分发包摘要。

- 安装、自举、升级与恢复见 [setup Skill](skills/setup-requirement-workflow/SKILL.md)（`skills/setup-requirement-workflow/scripts/install_helper.py`）；`docs/verification/` 历史档案保持只读。
- **单轮自举与单笔原子提交**：修改包文件后，执行一次 `python3 -B skills/setup-requirement-workflow/scripts/install_helper.py install --source-root . --target-root . --hosts codex,opencode --source-kind self --source-location . --upgrade` 即可同步受管块、预编译子角色、`workflow.lock.yaml` 与新缓存（自动清理旧缓存），单笔提交即可收敛。

<!-- requirement-workflow:begin -->
## 需求协作入口

禁混用外部通用规格工作流 Skill，保留领域/工具 Skill。

| 锁定缓存未恢复时 | 项目命令 |
| --- | --- |
| 用户可见行为验证 | 阻塞，禁止执行 |
| 普通小修的例行回归 | 执行相关测试 |

1. 普通验证、开发或修复均先查本仓入口。用户可见行为须读 `.agents/requirement-workflow-cache/<lock.sha256>/skills/project-verification/SKILL.md`，首次可写验证即建 Feature Map 并实跑。纯问答免建档，内部小修直接回归。
2. 摘要取 `workflow.lock.yaml` 的 `package.sha256`。缺缓存且用户或角色只读，直接答“framework_cache_missing，请由项目可写维护者恢复缓存”，禁止 restore 和业务命令。可写时：self 跑 `skills/setup-requirement-workflow/scripts/install_helper.py restore --source-root . --target-root .`，git 按锁检出再 restore，manual 报 `framework_cache_missing`。按需读锁定 `workflow/{routing,execution-contract,documents,handoff,host-adapters,config}.md` 与 `skills/acceptance-testing/scripts/verify_feature.py`。
3. 持续事项以 `<features_dir>/<事项>/task.md` 为唯一控制面（优先宿主原生问答，选项须具明确授权语义；业务澄清或 `accepted:true` 不算批准；受控 `Spike` 禁触高危/非幂等写）。复杂事项后台贯通起草零状态头 `spec.md`、过异体四项审查与 `verify_feature.py --phase spec-gate`，再发起 **1 次 `Spec Gate`（`pending_approval → ready_to_implement`）** 结束本轮，未获批禁改正式源码。
4. `ready_to_implement` 后连续推进（仅 3 类真阻塞可打断；可用 `--check-writes` 锁写集，2～3 次盲修熔断，未知外部写先查原调用禁重放）及**全新独立会话**反例验收；主会话单写 `task.md`（≤ 100 行）回写 `verified` 后**必跑通 `verify_feature.py --phase verified`** 方可交付。
<!-- requirement-workflow:end -->
