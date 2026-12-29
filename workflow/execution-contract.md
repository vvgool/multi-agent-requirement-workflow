# 执行约定与门禁

**第一性原理**：从目标与可信数据流推导方案；可直接计算不加冗余存储，约束直指失败模式。

- **验收与签发**：主会话单写 `<features_dir>/<事项>/task.md`，独立验收实跑主路径与反例（见[完成门槛](../skills/acceptance-testing/references/completion-gate.md)），定稿跑 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) `--phase verified --receipt`（推荐 `--since`/`--since-rev <开工前基线>`）。
- **纯接手**：只读复算回执摘要并核 `env`，匹配即接收，免跑 `verified` 与业务命令；旧目录加跑 `--check-ownership`；不符仅复核受影响 AC，旧无 `scope-v1` 只读兼容。

## 人工确认

小修零建档直通；持续事项沿同目录流转（`pending_approval | ready_to_implement | verified | pending_req_approval | blocked`），超大模糊需求先在 `pending_req_approval` 锁边界。

1. **取证与推荐**：查原话、代码与输入，证据足直给推荐；仅低成本观测能改选型时做只读对照（性能宣称过[性能清单](../skills/acceptance-testing/references/benchmark-checklist.md)）；必答取舍以 **≤15 行零黑话决策卡**入 `## 本次请确认`。
2. **探索边界**：禁未授权高危/非幂等写与外部重放；只读期禁写原型；确需原型定 AC 走隔离 `Spike`（可清临时目录，禁标 `verified`）。
3. **单次 `Spec Gate`**：常规写 `task.md`，高风险写 `spec.md` 并过异体四项审查；均跑 `--phase spec-gate` 后发起 1 次 `Spec Gate` 停 `pending_approval`。
4. **获批边界**：优先原生问答；澄清、AI 审查与异步 `accepted:true` 均非批。获批转 `ready_to_implement`、记日期/原话约束与 `scope-v1`；改约定尾加 `Δ [...]`；未知外部写保持 `blocked`。

## 静音连续巡航与抗偏航

`ready_to_implement` 后连续推进（R1–R2 写集内真实缺陷级 P2 自动修净），仅四类真阻塞打断：① 实测证伪须改外部约定；② 未授权高危/非幂等写；③ 缺用户专属凭据/环境；④ 触及自适应重审硬停或超范围隐患。

### 长跑抗偏航与机械门禁

每单元后只读回读 `task.md` 与已批 AC；正交派发配 `--write-snapshot` / `--check-writes` 与 `--check-scope`。同故障/门禁连续 2～3 次无新证据即停，按[诊断五步循环](../skills/bug-fixing/references/systematic-debugging.md#诊断五步循环)证伪共享前提。

### 自适应冷启动重审与自治硬线

- **触发（限 1 次）**：R2 震荡早触发（封顶 R4：仍 `NO-GO` 且有 `P0`/阻塞数 `≥R1`/R1 有 `P1` 且 R2 `P1≥R1`/同坑未闭环或返修新 `P0/P1`）；否则 R2 放行，R3 仍 `NO-GO` 兜底触发（封顶 R5）。
- **全组件生命周期建模**：T3 冷启动只读重审须覆盖**受影响组件完整生命周期（读+写+取消/弹窗+并发交错+上游入参）**，严禁仅修上轮单点。
- **前置锁**：触发轮独立验收二分类明判「边界内可结构根治（限 1 次）」或「须升级」（禁推翻 `须升级`）。
- **五条自治硬线**：仅当判可根治且五条全立——① `scope_sha256` 零偏移；② 0 未批 DDL/降权/外部契约变；③ 未超写集；④ 无规格冲突/产品取舍，新实现先跑正交反例 `RED` 再修 `GREEN`；⑤ 限 1 次、上限 `触发轮+2`，首轮 0 残留 `P0` 且单调收敛。
- **绝对硬停**：破 ①–③、判 `须升级`、未单调收敛或达封顶仍 `NO-GO`——**有常设授权也须立刻硬停升级**（降级见[单写归属](handoff.md#单写归属与中断恢复)）。
- **反「15 行补丁」陷阱**：同文件/组件连续 `≥ 2` 轮返修时，呈报**严禁把“再批 1 轮 15 行补丁”作默认唯一推荐**，须并列对比「拆单合入已绿主干」与「结构性重写为纯状态机」；需求含文法歧义优先呈报「删减歧义需求」。

## 实施与完成门槛

过 `spec-gate` 与独立审查后实施（单元 RED→GREEN 且写集无越界），全新独立会话实跑主路径与反例，主会话回写 `verified` 跑通 `--phase verified --receipt`。

## 契约先行与分层验证

代码走 `Contract-First` TDD（见[开发原则](../skills/feature-development/references/development-principles.md)）；文档/规则走 `SDD` 拓扑与预算门禁；先快后全与终轮全仓见[完成门槛](../skills/acceptance-testing/references/completion-gate.md#先快后全与终轮全仓终闸)。

## 项目验证入口

可见行为首次可写验证走[项目验证 Skill](../skills/project-verification/SKILL.md)建图取证；多波次走[验证地图巡检](../skills/verification-maintenance/SKILL.md)；复发 ≥ 2 次走[重复缺陷加固](../skills/defect-hardening/SKILL.md)。
