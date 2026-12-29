# 最小派发与单写交接

独立审查、最终验收、正交写集或疑难排障可派发子会话；意图明确单人贯通起草规格。审查与终验严禁复用同一 `sessionID`。

## 派发短卡片正反例

- 根 `/abs/project`，缓存 `.agents/requirement-workflow-cache/<sha256>/`。
- `T2`（`ready_to_implement`，约束见 `task.md`）：实现 `AC-02/04` 超时释放库存，仅写 `src/order/expire.py`、`tests/test_order_expire.py`；复用 `InventoryRepo.release`，RED→GREEN 验幂等并回读 AC 返回实测。

## 单写归属与中断恢复

- **单写边界**：主会话单写 `task.md`；审查与验收只读源码、禁自审自签；独立 `testing` 单写 `verification.md`。
- **外部终审**：**仅当用户或编排层明确附带外部原文裁定与唯一编号时生效**（禁自称或同会话充数）。外部审过免重内审；外部终审据编号原样单轨归档 `verification.md`（免双写）。
- **并发与快照**：并行单元接口固定、写集互斥，配[写集快照](execution-contract.md#长跑抗偏航与机械门禁)与 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py)。
- **复审与加固**：复审聚焦未闭环项与 diff 次生效应，触发轮按[自适应重审](execution-contract.md#自适应冷启动重审与自治硬线)执行，`R2+`/复发 ≥ 2 次走[重复缺陷加固](../skills/defect-hardening/SKILL.md)。
- **冷启动隔离与四宿主降级**：
  - **支持子会话宿主**：禁原会话原地假反思；新开冷启动只读诊断会话，输入 `spec.md §1/§2`、全量验收裁定与 `git diff <base>..HEAD`，按[诊断五步循环](../skills/bug-fixing/references/systematic-debugging.md#诊断五步循环)输出 `Q1–Q4`；获绿灯后在全新实现会话先跑正交反例 `RED` 再修 `GREEN`。
  - **纯单会话 `agents-md` 宿主**：执行**磁盘回源检查点**（重读 `spec.md`、`git diff` 与失败输出，写出 `Q1–Q4` 与矩阵并先跑 `RED`）；缺独立验收按[降级路径](host-adapters.md#业务派发与降级路径)标阻塞。

| 返回方 | 必报内容 | 结论枚举 |
| --- | --- | --- |
| 实施 / 修复 | 关联 T/AC、改动文件、命令与实测、回读结论、限制 | 通过 / 需修正 / 阻塞 |
| 规格审查 | 遗漏 AC、扩权、契约冲突、未证假设与数据流风险（P1/P2/P3） | 可推进 / 需修正复审 / 阻塞 |
| 独立验收 | 独立预期、主路径与反例实跑；触发轮二分类明判，`R2+`/复发≥2 附 `建议加固` | 通过 / 有条件通过 / 未完成 / 阻塞 |

结果返回即停；中断见[恢复判定与接续](host-adapters.md#恢复判定与接续)。
