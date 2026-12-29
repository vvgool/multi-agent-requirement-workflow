# 需求协作 Agent 框架（源码仓自举说明）

本仓库是 `multi-agent-requirement-workflow`（**4.0.0 / 协议 5 纯净运行包**）源码仓。运行包仅由根 `framework.yaml`、`LICENSE` 及 `agents/`、`skills/`、`workflow/`、`templates/` 组成；根 `AGENTS.md`、`README.md`、`workflow.yaml` 与 `scripts/`、`tests/`、`docs/`、`agent-features/` 不进入分发包摘要。

- 安装、自举、升级与恢复见 [setup Skill](skills/setup-requirement-workflow/SKILL.md)（`skills/setup-requirement-workflow/scripts/install_helper.py`）；`docs/verification/` 历史档案保持只读。
- **单轮自举与单笔原子提交**：修改包文件后，执行一次 `python3 -B skills/setup-requirement-workflow/scripts/install_helper.py install --source-root . --target-root . --hosts codex,opencode --source-kind self --source-location . --upgrade` 即可同步受管块、预编译子角色、`workflow.lock.yaml` 与新缓存（自动清理旧缓存），单笔提交即可收敛。

<!-- requirement-workflow:begin -->
## 需求协作入口

禁混用外部通用规格工作流 Skill，保留领域/工具 Skill。

| 锁定缓存未恢复时 | 项目命令 |
| --- | --- |
| 用户可见行为验证 | 阻塞，禁止执行 |
| 普通小修的例行回归 | 执行相关测试 |

1. 先查项目入口与数据流。用户可见行为须读 `.agents/requirement-workflow-cache/<lock.sha256>/skills/project-verification/SKILL.md`，首次可写验证建 Feature Map 并实跑。问答免建档，纯文档走轻轨；未命中高风险触发器的小修直改回归（隐含边界不明先走 `.agents/requirement-workflow-cache/<lock.sha256>/skills/blast-radius/SKILL.md`，命中高风险直升 `spec.md`，禁替代 `Spec Gate`）。
2. 摘要取自 `workflow.lock.yaml` 的 `package.sha256`。缺缓存且只读时直接答“framework_cache_missing，请由项目可写维护者恢复缓存”，禁 restore 与业务命令。可写时：self 跑 `skills/setup-requirement-workflow/scripts/install_helper.py restore --source-root . --target-root .`，git 优先零参 restore 查 CAS/主树再按锁源，manual 报 `framework_cache_missing`。按需读锁定 `workflow/{routing,execution-contract,documents,handoff,host-adapters,config}.md`、`skills/{defect-hardening,verification-maintenance}/SKILL.md`（重复缺陷 ≥2/R2+ 加固、多波次地图防漂移巡检）与 `skills/acceptance-testing/scripts/verify_feature.py`。
3. 常规写 `<features_dir>/<事项>/task.md`；持久化/鉴权/并发/共享状态机/对外契约等高风险/复杂另写 `spec.md` 并过异体四项审查。跑 `verify_feature.py --phase spec-gate` 取摘要。一次 `Spec Gate`（优先原生问答，澄清/`accepted:true` 非批）。待批停 `pending_approval`，获批记约束与同行 `scope-v1` 转 `ready_to_implement`。`Spike` 禁高危/非幂等写。
4. 获批连续推进，阻塞见契约。全新独立会话对照原目标实跑适用 AC 与反例。主会话单写 task.md（≤100行）与交付清单，跑 `verify_feature.py --phase verified --receipt` 签发 delivery-receipt.json。纯接手只读复算摘要、查 env 与旧目录归属，匹配即接收，免跑 verified 与业务命令；差异复核相关 AC，改约定尾加 `Δ [...]` 呈批。
<!-- requirement-workflow:end -->
