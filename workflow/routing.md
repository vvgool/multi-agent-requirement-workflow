# 主动路由与按需协作

主会话先读代码、配置与数据流，依**风险爆炸半径**选路（不让用户选模式；只读问答免建档）。

## 路径选择

按客观风险分流；需对齐事项过完门禁后仅发起 **1 次 `Spec Gate`**。

| 路径 | 适用条件与推进 | 文档与门禁 |
| --- | --- | --- |
| **纯文档/非执行资产** | 0 代码/SQL/配置/样式/脚本：只读结构/链接探针与源码抽核 | 局部直通；持续单写 `task.md`（配断链反例） |
| **低风险小修** | 未命中高风险触发器的局部小修：直改回归（边界不明先走[影响面实证](../skills/blast-radius/SKILL.md)） | 零建档、零派发、零门禁、零弹窗 |
| **常规单档隔离车道** | 3–15 文件、单域、无 DDL/权限/并发状态机：查代码并核对语法/边界歧义 → 10 行目标+反例 `task.md` → 隔离 worktree → 1 轮独立验收（免重型 `spec.md` 与规格审计） | 单写 `task.md`，过 `spec-gate` 与 `verified --receipt` |
| **高风险变更** | 命中下方触发器即晋级：写 `spec.md` → 独立四项审查 → `Spec Gate` → 独立验收 | 维护三档（[文档分工](documents.md#按复杂度选择文档)），过[完成门槛](execution-contract.md#实施与完成门槛) |
| **受控 `Spike`** | 确需原型定 AC/选型按[人工确认](execution-contract.md#人工确认)隔离探索 | 禁高危/非幂等写，禁标 `verified` |
| **Bug/异常** | 按[系统化诊断](../skills/bug-fixing/references/systematic-debugging.md)复现 RED → 最小修复 GREEN → 回归 | 命中高风险或改外部契约转 `Spec Gate` |

- **高风险触发器（与文件数无关）**：持久化/迁移/密文、鉴权/安全/沙箱、并发/锁/进程信号、跨入口共享状态机/多来源路由、对外契约或测试门禁（[方案拆分](../skills/feature-development/references/design-and-decomposition.md) · [四项审查](../skills/feature-development/references/architecture-review.md)）。
- **左移与拆单**：`spec.md §2` 补全读写入口与正交状态象限（含异步时序/迟到响应/取消与首屏状态）；可独立交付优先拆单。
- **方法索引**：[澄清方法](../skills/requirement-analysis/references/clarification.md) · [开发原则](../skills/feature-development/references/development-principles.md) · [完成门槛](../skills/acceptance-testing/references/completion-gate.md)。

## 专长与按需派发

意图清晰由主会话或单 `development` 贯通起草 `spec.md`（重大分叉派 `product`，禁串行三棒）；审查与验收用不同冷启动会话（[宿主适配](host-adapters.md#业务派发与降级路径) · [单写归属](handoff.md#单写归属与中断恢复)）。

## 路径切换

- 探索/`Spike` 收敛后按实际风险选路；Bug 转契约与续改走[Delta 规范](documents.md#delta-差量续改与归档)。
- 复发 ≥ 2 次或 `R2+` 返修走[重复缺陷加固](../skills/defect-hardening/SKILL.md)；多波次走[验证地图巡检](../skills/verification-maintenance/SKILL.md)。
