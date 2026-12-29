---
name: verification-maintenance
description: Periodically audit and repair project Feature Maps and verification harnesses against live source and real runs without masking product regressions.
---

# 项目验证地图防漂移巡检（Verification Maintenance）

用于多波次演进或重构后的周期性 Feature Map 治理；单次建图见[项目验证 Skill](../project-verification/SKILL.md)。

- **边界与枚举**：仅改验证资产（地图索引、条目与验证脚本），**禁改业务源码**；严禁改文档掩盖产品回归。结果限 `clean`（零改）｜`changed`（经实跑证实修正）｜`blocked`（覆盖未完或无法安全落地）。
- **四步循环**：
  1. **机械审计**：跑锁定 [verify_feature.py](../acceptance-testing/scripts/verify_feature.py) `--audit-feature-map --repo-root .`，扫未建图高频入口。
  2. **只读核对**：对照源码查入口/参数/字段/例外，标疑似漂移（`file:line`）与实跑步骤。
  3. **实跑验证**：严守[Doctor](../../templates/verification-skill.md#doctor只读健康预检)与[证据保全清理](../../templates/verification-skill.md#控制命令与证据保全清理)三不变量；过时文档致 `Doctor` 失败可修正重跑一次。
  4. **分流定案**：过时描述→修地图重跑；夹具缺口→修脚本重跑；行为损坏→上报产品回归；缺前置→地图补前置。草稿不入库。
