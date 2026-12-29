---
name: blast-radius
description: Analyze non-obvious downstream impact of non-spec local edits, hotfixes, and refactors, and prove the core safety assumption by running real code beyond grep.
---

# 变更影响面与实跑证伪（Blast Radius）

**适用边界**：仅用于未立项 `spec.md §2` 的低/中风险局部改动、热修与重构。**命中[高风险变更](../../workflow/routing.md#路径选择)任一触发器须立刻停手升级 `spec.md` + `Spec Gate`，禁替代 `Spec Gate`**。遵循[探索边界](../../workflow/execution-contract.md#人工确认)。

## 5 级实证阶梯

文字推演无证明力；锁定 **1～2 个核心假设**推至最高低成本层级并标所达级别（未达标 `未证实`）：

| 级别 | 证据形态 | 效力 |
| --- | --- | --- |
| 1 级 | 口头断言 | 无效，禁作放行依据 |
| 2 级 | 真实 `file:line`/依赖源码 | 核锁定版本与补丁 |
| 3 级 | 坏路径不可达走查 | 写清阻断前置条件 |
| 4 级 | 最小脚本/单测跑真代码 | **默认目标**：失效必红 |
| 5 级 | 运行态应用复现 | 跨进程/UI/迁移/时序必达 |

## 执行步骤

1. **读隐含变化**：查符号增删改及默认值、错误码、空集、退出码与副作用序变化。
2. **查到 `grep` 停处**：读依赖源码、异步/取消/回滚时机、线协议、DB 触发器、共享状态与下游 2～3 跳消费者。
3. **实跑证伪**：隔离目录跑真代码留输出；命中高风险即停手升级。
4. **分级输出**：列实际改动、核心假设（级别+输出）、已确认风险（`file:line`/证据）、排除项与最小回归测试。
