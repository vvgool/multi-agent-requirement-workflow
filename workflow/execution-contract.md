# 执行约定与门禁

**第一性原理**　从用户目标与可信数据流推导方案：可直接计算就不加冗余持久状态，约束直指具体失败模式。

主会话单写 `<features_dir>/<事项>/task.md` 首屏，30 秒内按阶段直接回答：

| 首屏阶段 | 读者能直接回答 |
| --- | --- |
| 等待批准 | 解决谁的问题？推荐方案、理由、不变行为与完成判据？ |
| 实施中 | 已批范围/约束、已完成单元与阻塞？ |
| 交付/接手 | 受验版本与入口、证据与限制？功能通过与发布状态分列。 |
| 续改 | 原结论适用范围、本次差量与待重确认项？ |

独立验收者对照原始目标与批准记录实跑主路径与反例（详见[验收门槛](../skills/acceptance-testing/references/completion-gate.md)）。定稿跑 `verify_feature.py --feature-dir <目录> --phase verified --receipt` 签发 `delivery-receipt.json`（推荐 `--since`/`--since-rev <开工前基线>` 自动采哈希，多提交用开工前基线、禁盲传 `HEAD~1`，`task.md` 仅留 `env` 或关键入口；无基线填 `files`）。

纯接手核对路径、文档与地图，首批复算回执摘要并查 `env` 实值：匹配即接收，免跑 `verified` 与业务命令；旧目录加跑 `--check-ownership --feature-dir <目录>`（缺回执返 `missing_delivery_receipt`）。不符仅复核受影响 AC；归属失效停用。旧无 `scope-v1` 事项只读兼容，重签核实等价后补写摘要签发，禁退回待批。

## 人工确认

契约内低风险小修零建档直通回归；持续事项沿同一事项目录流转（`pending_approval | ready_to_implement | verified | pending_req_approval | blocked`）。超大模糊需求先在 `pending_req_approval` 锁边界（未拆单元不生签发摘要）。

1. **取证与推荐**　查原话、代码、配置与原始输入，仅补影响目标的约束；证据足直接推荐。仅证据不足、观测能改选型且低成本时，授权内复用只读驱动做最小对照（同输入先核不变行为再比核心指标，涉及提速/性能宣称必过[性能对照清单](../skills/acceptance-testing/references/benchmark-checklist.md)），足决策即停；标未证实假设影响，仅将影响范围/验收的未决取舍合并入 `## 本次请确认`。
2. **探索边界**　高成本、缺授权或涉支付/权限/删数据/发布等高危或非幂等写不启动；未知外部写禁重放。只读/仅规格禁写原型。确需原型定 AC 或选型才走 `Spike`，仅用可清理隔离临时目录不改正式源码，退出均只清自产物（失败报路径即停）；原型禁标 `verified` 或替验收。
3. 按风险分级：常规写 `task.md`，高风险/复杂事项贯通写 `spec.md` 并过异体四项审查；两路均跑 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) `--feature-dir <目录> --phase spec-gate`（取 `scope_sha256`、`ac_sha256` 与 `delta`），发起单次 `Spec Gate` 停在 `pending_approval`。
4. 优先用宿主原生问答获批；澄清、AI 审查与异步 `accepted:true` 均不算批准。获批同次转 `ready_to_implement`、删 `## 本次请确认`，在 `批准记录` 记日期、可区分对错的原话/约束与同行 `<!-- scope-v1=<64hex> -->`（仅答“同意”补写约束并区分原话；改选备选先改文重跑 `spec-gate`）。改已批约定在批准行尾加 `Δ [<授权AC或范围/全文>]` 并更新 `scope-v1`。高危/大范围共享变更先确认范围；未知外部写幂等未明保持 `blocked`。

## 静音连续巡航与抗偏航

`ready_to_implement` 后连续推进实施、自验、独立验收与返修，仅四类真阻塞可打断：① 实测证伪规格须改外部约定；② 触及未授权支付、权限、删数据、发布或非幂等写；③ 缺仅用户可提供的凭据/环境（先做其余独立单元）；④ 验收达 3 轮未收敛或暴露超范围隐患。

### 长跑抗偏航与机械门禁

每单元结束只读回读 `task.md` 与已批 AC 核对写集。实施与验收期用 `--check-scope --feature-dir <目录>` 查范围与 `scope-v1`；正交派发前后用 `--write-snapshot <snap.json> --repo-root .` 与 `--check-writes --repo-root . --since <snap.json> --allow <写集...>` 核净变化（改名覆新旧路径，已撤回写入不追溯）。同故障或同门禁连续 2～3 次无新根因证据即停，先写出并证伪共享隐含前提（见[系统化诊断](../skills/bug-fixing/references/systematic-debugging.md#诊断五步循环)）。

## 实施与完成门槛

| 检查点 | 通过条件 |
| --- | --- |
| Spec Gate | 目标节、AC 与实施单元覆盖过 `spec-gate`，高风险/复杂过四项审查，用户明确批准并绑 `scope-v1` |
| 单元 | RED→GREEN 或结构校验通过，写集与已批 AC 无缩水越界 |
| 整体 | 全新独立会话实跑主路径与反例；主会话回写 `verified` 后跑通 `verify_feature.py --feature-dir <目录> --phase verified --receipt` |

## 契约先行与分层验证

- **业务与脚本代码（`Contract-First` + TDD）**：先定接口签名、异常契约与失败测试（真实 `RED`），再最小实现至 `GREEN`。
- **文档、规则与配置（`SDD` + 结构拓扑门禁）**　校验 Schema、真实文件、`#标题锚点`、链接探针与源码抽核（常驻入口与预编译角色守预算上限，按需文档与脚本不设僵化上限，禁跨文件自然语言快照）。
- **先快后全与终轮单次独立全仓终闸**：开发与多轮返修期间先跑受影响定向回归与原反例快速证伪（全仓很轻时可直接附带，全仓较重时免每轮空跑全仓），确保冻结候选 commit 工作区干净后交独立验收；独立验收每轮先跑受影响定向回归、高风险正交矩阵/原反例与返修 diff 次生效应，检出阻断项立刻打回（不空跑全仓）；**当且仅当定向复验零阻断、准备签出 `通过` 时，代码/可执行改动由独立验收方自行对当前冻结 `HEAD` SHA（干净工作区）执行 1 次全仓常绿测试（零凭空豁免既有红测试），纯文档免重型全仓、以结构/链接探针与源码抽核代之，全绿方准签 `通过`**（历史环境限制与外部终审免重跑见[完成门槛](../skills/acceptance-testing/references/completion-gate.md)）。

## 项目验证入口

用户可见行为首次可写验证按[项目验证 Skill](../skills/project-verification/SKILL.md)写前检查并维护 Feature Map，从项目根实跑真实入口取证；环境缺项如实记 `未执行` 或 `阻塞`。多波次变更后按需走[验证地图巡检](../skills/verification-maintenance/SKILL.md)治理漂移；同类缺陷反复出现 ≥ 2 次按需走[重复缺陷加固](../skills/defect-hardening/SKILL.md)下沉为机械守卫。
