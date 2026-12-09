# 最小派发与单写交接

独立审查、验收、正交写集、复杂领域探索或疑难诊断可派发。意图明确时单人起草规格。具名角色已内联职责与 Skill。规格审查与最终验收使用不同 sessionID。

## 派发短卡片正反例

### 合格派发卡片

- 项目根 `/abs/project`，缓存 `.agents/requirement-workflow-cache/<sha256>/`。
- T2 由 development-agent 实施，ready_to_implement，批准见 task.md。
- AC-02、AC-04 要求订单超时释放库存。仅写 `src/order/expire.py` 和 `tests/test_order_expire.py`。
- 复用 `InventoryRepo.release(order_id)`，T1 已通过 `pytest tests/test_inventory.py`。
- RED→GREEN 验并发幂等。完成后回读任务与 AC，返回实测结果。

## 单写归属与中断恢复

主会话单写 task.md，获用户批准后实施。审查和验收默认只读业务源码，verification.md 同批由主会话或获授权的 testing-agent 单写。固定接口、写集无交集才并行，派发前后用[快照](execution-contract.md#长跑抗偏航与机械门禁)核对写集与控制面。

定稿用 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) 签发回执，与原事项记录一并移交。

| 返回方 | 必报事项 | 结论 |
| --- | --- | --- |
| 实施、修复 | T/AC、改动文件、验证命令与实测、回读结论、遗留限制 | 通过、需修正、阻塞 |
| 审查 | 遗漏 AC、扩权、契约冲突、未证假设与边界，附反例证据及 P1/P2/P3 | 可推进、需修正复审、阻塞 |
| 验收 | 同上，记录实跑结果 | 通过、有条件通过、未完成、阻塞 |

结果返回即停轮询。中断按[恢复判定与接续](host-adapters.md#恢复判定与接续)处理。
