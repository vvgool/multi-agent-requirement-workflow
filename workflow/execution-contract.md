# 执行约定与门禁

**第一性原理**　从用户目标与既有可信数据流推导方案：能直接计算就不加冗余持久状态，每条约束直指具体失败模式。

主会话单写维护 `<features_dir>/<事项>/task.md` 首屏，30 秒内按阶段直接回答：

| 首屏阶段 | 读者能直接回答 |
| --- | --- |
| 等待批准 | 解决谁的什么问题？推荐怎么做、为何选它、哪些行为不变、怎样算完成？ |
| 实施中 | 已批范围与关键约束是什么？完成了哪些单元、有无阻塞？ |
| 交付或接手 | 实际验过哪个版本与入口、证据在哪、还剩什么限制？功能通过与发布状态分开写明。 |
| 续改 | 上轮结论仍适用于哪些范围？本次改哪几项、哪几条需重确认？ |

独立验收者从项目根对照原始目标与批准记录独立推导预期，实跑主路径与自选高风险反例（若原始目标与规格冲突，先核对已批依据，禁自行降低标准）。定稿填写 `交付清单`（`files` 列受验路径与 SHA-256，回执已含文件免重复；`env` 列关联 AC、只读取值来源与预期），执行 `verify_feature.py --feature-dir <目录> --phase verified --receipt` 原子签发 `delivery-receipt.json`。

纯接手核对事项路径、伴随文档有无与选中地图，首批同轮复算清单与回执摘要并查 `env` 实值：匹配即接收，免跑 `verified` 与业务命令；旧目录同批跑 `--check-ownership --feature-dir <目录>`（缺回执返 `missing_delivery_receipt`）。不符仅复核受影响 AC；归属失效停用。无 `scope-v1` 旧事项只读兼容；旧已批重签先核实等价，再用只读 `--phase verified` 或 `--check-scope` 取摘要写入批准行后签发，禁退回待批或降级。

## 人工确认

契约内低风险小修零建档直通回归；持续事项沿同一事项目录流转（`pending_approval | ready_to_implement | verified | pending_req_approval | blocked`）。超大模糊需求可先在 `pending_req_approval` 锁边界（未拆单元时不生成签发摘要）。

1. 先查代码、配置与现有数据流；无实质分歧只给推荐方案与理由，影响范围或验收的分叉合并入 `## 本次请确认`。
2. 常规只写 `task.md`，复杂或状态性事项贯通写 `spec.md` 并过异体四项审查；两路均跑 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) `--feature-dir <目录> --phase spec-gate`（输出 `scope_sha256`、`ac_sha256` 及相对旧回执的 `delta`），发起单次 `Spec Gate` 并停在 `pending_approval`。
3. 需原型定 AC 时可走隔离 `Spike`（禁支付、权限、删数据及非幂等写，禁标 `verified`），收敛后回到同一 `Spec Gate`。
4. 优先用宿主原生问答取得明确授权；参数澄清、AI 审查及异步受理 `accepted:true` 均不算批准。获批同次转 `ready_to_implement`、删 `## 本次请确认`，并在 `批准记录` 记下日期、可区分对错的原话/约束及同行 `<!-- scope-v1=<64hex> -->`（用户仅答“同意”时补写已批约束简述并区分原话；改选备选方案则先改正文重跑 `spec-gate` 取新摘要）。改变已批约定须在批准行尾部追加 `Δ [<授权AC或范围/全文>]` 并更新唯一现行 `scope-v1`。高危或大范围共享变更须先确认范围；未知外部写先查原调用，幂等未明保持 `blocked`。

## 静音连续巡航与抗偏航

`ready_to_implement` 后连续推进实施、自验、独立验收与返修，仅三类真阻塞可打断：① 实测证伪已批规格须改外部约定；② 触及未授权支付、权限、删数据、发布或非幂等外部写；③ 缺仅用户可提供的凭据或环境（先完成其余独立单元）。

### 长跑抗偏航与机械门禁

每单元结束只读回读 `task.md` 与已批 AC 核对写集。实施与验收期可用 `--check-scope --feature-dir <目录>` 只读核对范围与 `scope-v1`。正交写集派发前后可用 `--write-snapshot <snap.json> --repo-root .` 与 `--check-writes --repo-root . --since <snap.json> --allow <写集...>` 核对同一仓库两端提交树、工作区及指定事项目录的净变化。改名须覆盖新旧路径，期间已完全撤回的写入无法追溯。同一故障 2～3 次修复无新根因证据即停，重核调用链与契约。

## 实施与完成门槛

| 检查点 | 通过条件 |
| --- | --- |
| Spec Gate | 目标节、AC 与实施单元覆盖过 `spec-gate`，复杂/状态性事项过四项审查，用户明确批准并绑定 `scope-v1` |
| 单元 | RED→GREEN 或结构校验通过，写集与已批 AC 无缩水越界 |
| 整体 | 全新独立会话实跑主路径与自选反例；主会话回写 `verified` 后跑通 `verify_feature.py --feature-dir <目录> --phase verified --receipt` |

## 契约先行与分层验证

- **业务与脚本代码（`Contract-First` + TDD）**：先定接口签名、异常契约与失败测试（核实真实 `RED`），再最小实现至 `GREEN`。
- **文档、规则与配置（`SDD` + 结构拓扑门禁）**　校验 Schema、真实文件、`#标题锚点` 与格式红线。规则体积仅作统计，禁跨文件自然语言快照。

## 项目验证入口

用户可见行为首次可写验证按[项目验证 Skill](../skills/project-verification/SKILL.md)写前检查并维护 Feature Map，从项目根实跑真实入口取证；环境缺项如实记 `未执行` 或 `阻塞`。
