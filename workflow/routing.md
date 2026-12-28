# 主动路由与按需协作

主会话先读代码、配置与数据流，依**风险爆炸半径**选路（不按文件数或感觉切分，不让用户选模式；只读问答免建档）。

## 路径选择

按客观风险三级分流；需对齐事项后台过完门禁后仅发起 **1 次 `Spec Gate`**。

| 风险层级 / 路径 | 适用条件与推进方式 | 文档与门禁 |
| --- | --- | --- |
| **纯文档/非执行资产** | 0 代码/SQL/配置/样式/测试脚本：免编译克隆与重型全仓，走只读结构/链接探针 + 源码抽核 | 局部直通；持续事项单写 `task.md`（过 `spec-gate` 与 `verified --receipt`，Feature Map 标不适用并单列 1 条断链/缺锚点反例，新增文档须先暂存或提交） |
| **低风险局部改动** | 未命中高风险触发器：明确小修直改回归（隐含边界或远端影响不明先走[影响面实证](../skills/blast-radius/SKILL.md)）；常规局部变更查代码（合并轻澄清）→ `Spec Gate` → 实施 → 独立实测 | 小修零建档派发；常规单写 `task.md`（过 `spec-gate` 与 `verified --receipt`） |
| **高风险变更** | 命中任一即晋级（与文件数无关）：**持久化/迁移/密文、鉴权/安全/沙箱、并发/锁/进程信号、跨入口共享状态机/多来源路由、对外契约或测试门禁**。按[方案与拆分](../skills/feature-development/references/design-and-decomposition.md)贯通起草 `spec.md`（§1+§2）→ 异体[四项审查](../skills/feature-development/references/architecture-review.md) + `spec-gate` → `Spec Gate` → 巡航 → 独立冷启动对抗验收 | 按[文档分工](documents.md#按复杂度选择文档)维护三档，过[完成门槛](execution-contract.md#实施与完成门槛) |
| **受控 `Spike`** | 只读对照属调查；确需原型定 AC/选型按[人工确认](execution-contract.md#人工确认)隔离探索 | 禁高危/非幂等写，禁标 `verified` |
| **Bug/异常** | 调用链复现 RED → 根因最小修复 GREEN → 回归 | 命中高风险或改外部契约转 `Spec Gate` |

高风险 `spec.md` 须补两项左移核验：① 核心字段/不变量的**全读写入口盘点**；② **正交状态切片核对**（声称「保持原行为不变」象限须核实旧实现不违背本次不变量）。可独立交付部分优先拆单，仅合不可拆耦合范围。

## 专长与按需派发

意图清晰由主会话或单 `development` 贯通起草 `spec.md`（重大分叉按需派 `product`，禁串行 `product → development → testing`）。独立规格审查 1 次即止，审查与验收必用不同冷启动会话，归属见[宿主适配](host-adapters.md#业务派发与降级路径)与[最小派发](handoff.md#单写归属与中断恢复)。

## 路径切换

- **探索后分流**　调查或 `Spike` 收敛后按实际风险选路，不因探索升级；命中高风险触发器才补 `spec.md` 与四项审查，沿用同次 `Spec Gate` 不重问已决项。
- **Bug 转契约变更**与**同事项续改**：按[Delta 差量规范](documents.md#delta-差量续改与归档)就地只呈批受影响差量。
- **交付后演进与防漂移（按需）**：同类缺陷重复出现 ≥ 2 次或触发 `R2+` 返修/自适应重审收口后，按[重复缺陷加固](../skills/defect-hardening/SKILL.md)将规则下沉为架构/类型/Lint/CI 守卫并证伪必红；多波次演进后按[验证地图巡检](../skills/verification-maintenance/SKILL.md)治理 Feature Map 漂移。
