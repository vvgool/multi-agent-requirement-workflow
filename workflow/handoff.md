# 最小派发与单写交接

独立审查、最终验收、正交写集或疑难排障可派发子会话；意图明确时单人贯通起草规格。实施前规格审查与实施后最终验收严禁复用同一 `sessionID`。

## 派发短卡片正反例

- 项目根 `/abs/project`，锁定缓存 `.agents/requirement-workflow-cache/<sha256>/`。
- `T2`（`ready_to_implement`，批准约束见 `task.md`）：实现 `AC-02、AC-04` 超时释放库存，仅允许写 `src/order/expire.py` 与 `tests/test_order_expire.py`。
- 复用既有 `InventoryRepo.release(order_id)`，以 RED→GREEN 验证幂等并只读回读 `task.md` 与 AC 后返回实测。

## 单写归属与中断恢复

主会话单写 `task.md`；审查与验收只读源码、禁自审自签。单独运行由冷启动 `testing` 单写 `verification.md`。外部只读审查/终审**仅当请求由用户或编排层明确附带外部原文裁定与唯一消息/记录编号时生效**（禁自称、推演或用同会话/普通澄清充数；否则一律派冷启动 `testing`）：外部审过免重内审，外部终审据编号原样归档 `verification.md`（禁改结论）。并行单元接口固定、写集互斥，派发前后用[写集快照](execution-contract.md#长跑抗偏航与机械门禁)核验，定稿由 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) 签发回执。复审聚焦前次未闭环缺陷与返修 diff 次生效应（绝不冻结真生产缺陷阻断权）；同门禁连续 2 轮返修仍未收敛时先执行[前提证伪](../skills/bug-fixing/references/systematic-debugging.md#诊断五步循环)再动代码；达 3 轮未收敛或暴露超范围隐患时，升级目标负责人一次拍板（扩写集修净 / 拆单加护栏 / 终止），禁静默死循环，并在收口后按需触发[重复缺陷加固](../skills/defect-hardening/SKILL.md)。

| 返回方 | 必报内容 | 结论枚举 |
| --- | --- | --- |
| 实施 / 修复 | 关联 T/AC、改动文件、验证命令与实测、回读结论、遗留限制 | 通过 / 需修正 / 阻塞 |
| 规格审查 | 遗漏 AC、扩权、契约冲突、未证假设与数据流风险（标 P1/P2/P3） | 可推进 / 需修正复审 / 阻塞 |
| 独立验收 | 原始目标推导预期、主路径与自选反例实跑输出及证据 | 通过 / 有条件通过 / 未完成 / 阻塞 |

结果返回即停；中断按[恢复判定与接续](host-adapters.md#恢复判定与接续)处理。
