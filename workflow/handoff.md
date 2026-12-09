# 最小派发与单写交接

独立审查/验收、正交写集、复杂领域探索或疑难诊断可派发。意图明确时单人起草规格。具名角色已内联职责与 Skill，只传必要上下文。规格审查与最终验收使用不同 sessionID。

## 派发短卡片正反例

### 合格派发卡片
```markdown
- **项目根与缓存**：`/abs/project` ｜ `.agents/requirement-workflow-cache/<sha256>`
- **任务与状态**：单元 `T2`（`development-agent`）｜`ready_to_implement`（批准见 `task.md`）
- **目标与 AC**：实现订单超时释放库存，满足 `AC-02`、`AC-04`
- **允许写集**：`src/order/expire.py`、`tests/test_order_expire.py`（`task.md` / `spec.md` 只读）
- **契约与证据**：复用 `InventoryRepo.release(order_id)`；`T1` 已过 `pytest tests/test_inventory.py`
- **完成条件**：RED→GREEN 验证并发幂等，只读回读 `task.md` 与 `AC-02/04` 后返回结果卡片
```

交接引用原事项的交付记录。审查通过后仍须用户批准实施。

## 单写归属与中断恢复

1. **严格单写与差量核验**：
   - 主会话单写 `task.md`，子角色只读。回写 verified 后跑 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) `--phase verified --receipt`，随定稿移交同目录的 delivery-receipt.json。
   - 并行须接口固定且写集无交集。派发前后按[执行契约](execution-contract.md#长跑抗偏航与机械门禁)用快照核对写集和控制面。
   - 审查/验收默认只读业务源码；`verification.md` 同批仅一人写入（主会话或显式授权的 `testing-agent`）。
2. **结构化终态返回**：
   - **实施/修复**：完成项与 `T/AC`、改动文件、验证命令与真实输出、回读结论、遗留限制，标 `通过 | 需修正 | 阻塞`。
   - **审查/验收**：四项对齐诊断（`遗漏AC | 擅自扩权 | 契约冲突 | 未证假设与边界风险`）+ 反例运行证据与级别（`P1/P2/P3`），审查标 `可推进 | 需修正复审 | 阻塞`，验收标 `通过 | 有条件通过 | 未完成 | 阻塞`。
3. **中断恢复**：终态返回后不轮询；异常中断按 [恢复判定与接续](host-adapters.md#恢复判定与接续) 查原任务与差异后补缺口，未知非幂等外部操作保 `blocked` 禁重放。
