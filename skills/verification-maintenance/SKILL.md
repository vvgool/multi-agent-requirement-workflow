---
name: verification-maintenance
description: Periodically audit and repair project Feature Maps and verification harnesses against live source and real runs without masking product regressions.
---

# 项目验证地图防漂移巡检（Verification Maintenance）

用于多波次演进或重构后的周期性 Feature Map 治理。与[项目验证 Skill](../project-verification/SKILL.md)分工：前者在单次需求中建图取证，本 Skill 负责跨功能防漂移巡检。

## 编辑边界与结果枚举

- **仅限验证资产**：只允许修改 Feature Map 索引、条目及其验证脚本/夹具，**严禁修改业务源码**；应用不再满足文档描述时，必须区分「文档漂移（修地图）」与「产品回归（单列上报，**严禁改文档掩盖回归**）」。
- **结果枚举**：`clean`（源码与实跑全覆盖无漂移，零改零提交）｜ `changed`（仅含经实跑证实的地图/驱动修正，回读后收口）｜ `blocked`（覆盖未完或修正无法安全落地，写清阻断点）。

## 四步巡检循环

1. **机械审计与缺口扫描**：先对项目根运行锁定 [verify_feature.py](../acceptance-testing/scripts/verify_feature.py) `--audit-feature-map --repo-root .`（阻断本地断链、断 `#anchor`、挥发 `.cache/`/`/tmp` 链接与目录孤儿地图，并查看缺失 `Doctor` 与失效顶层路径 `warnings`）；结合近期高频变更扫描未建图的用户可见入口（须附源码路径）。
2. **只读源码核对**：逐条地图对照真实源码（多条目可并行只读子会话）核查入口、参数、字段与例外，标出疑似漂移（附 `file:line`）并提炼单条实跑步骤；本步只读不改文件、不驱动应用。
3. **实跑验证**：即使源码看起来干净也必须实跑，全程严守[验证模板](../../templates/verification-skill.md#doctor只读健康预检)与[证据保全清理](../../templates/verification-skill.md#控制命令与证据保全清理)的三不变量（驱动前与失败后必先 `Doctor`、证据先于清理并复核存活、仅按本轮 PID/进程树精准回收）；因文档过时导致的 `Doctor` 失败在编辑边界内修正后重跑一次再判是否 `blocked`。
4. **分流定案**：过时描述/参数 → **文档漂移**（修地图重跑）；功能正常但驱动跑不通 → **夹具缺口**（修脚本补调用说明并重跑）；业务行为损坏 → **产品回归**（上报禁入文档修复）；缺真实前置权限/环境 → **未达（缺前置）**（记录路径并在地图补写前置）。过程草稿留隔离目录不入库。
