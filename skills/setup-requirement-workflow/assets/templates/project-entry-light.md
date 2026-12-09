<!-- requirement-workflow:begin -->
## 需求协作入口

禁混用外部通用规格工作流 Skill，保留领域/工具 Skill。

| 锁定缓存未恢复时 | 项目命令 |
| --- | --- |
| 用户可见行为验证 | 阻塞，禁止执行 |
| 普通小修的例行回归 | 执行相关测试 |

1. 先查项目入口。用户可见行为须读 `.agents/requirement-workflow-cache/<lock.sha256>/skills/project-verification/SKILL.md`，首次可写验证即建 Feature Map 并实跑。问答免建档，小修直接回归。
2. 摘要取自 `workflow.lock.yaml` 的 `package.sha256`。缺缓存且用户或角色只读，直接答“framework_cache_missing，请由项目可写维护者恢复缓存”，禁止 restore 和业务命令。可写时：self 跑 `skills/setup-requirement-workflow/scripts/install_helper.py restore --source-root . --target-root .`，git 按锁检出再 restore，manual 报 `framework_cache_missing`。按需读锁定 `workflow/{routing,execution-contract,documents,handoff,host-adapters,config}.md` 与 `skills/acceptance-testing/scripts/verify_feature.py`。
3. 常规写 `<features_dir>/<事项>/task.md`。复杂或状态性事项另写 `spec.md`，过异体四项审查。跑 `verify_feature.py --phase spec-gate` 后按执行契约呈批场景与取舍。一次 `Spec Gate`（优先原生问答，澄清或 `accepted:true` 不算批准）。待批停在 `pending_approval`，获批转 `ready_to_implement`。受控 `Spike` 禁触高危/非幂等写。
4. 获批后连续推进（仅 3 类真阻塞中断，`--check-writes` 核写集，2～3 次盲修熔断，未知外部写先查原调用禁重放），由**全新独立会话**验收反例。主会话单写 task.md（≤100行），交付记版本与证据，回写 `verified` 并跑通 `verify_feature.py --phase verified`。纯接手比对版本、证据，一致即止，免重跑门禁与业务。差异复核相关 AC。续改呈批差量。
<!-- requirement-workflow:end -->
