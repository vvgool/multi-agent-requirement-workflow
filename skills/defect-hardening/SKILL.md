---
name: defect-hardening
description: Turn recurring defect classes (seen twice or more across reviews, bugs, or corrections) into structural guards, types, lints, or behavior tests proven against historical bad commits, including cold-start hardening for legacy repositories.
---

# 重复缺陷机械化加固（Defect Hardening）

用于同类缺陷复发 ≥ 2 次、`R2+` 返修/重审收口或老项目冷启动建守卫：让错改即红并指明正解。命中[高风险变更](../../workflow/routing.md#路径选择)或跨模块契约改造按[人工确认](../../workflow/execution-contract.md#人工确认)走 `Spec Gate`。

## 复发加固四步法

1. **聚类**：仅依原始记录聚类，真实复发 `≥ 2` 次才立项。
2. **四级杠杆选最高层**：
   - ①**架构消除**（SSOT/隐藏内部/单源生成/删死代码）＞②**类型/Lint/CI 守卫**（报错直指正解，存量用基线棘轮仅拦净新增）；
   - ③**行为测试**（过[双编辑试金石](../feature-development/references/development-principles.md#contract-first-与-sddtdd-分层验证)）＞④**文档兜底**（口头规则再被违反禁仅改文案，须升至 1～3 层）。
3. **证伪与减脂**：拿真实历史坏提交/反例实跑证必红，本地与 CI 共用同一命令；维护「错误类 → 执行器」台账并删已被封堵的重复口头规则。

## 老项目/存量仓冷启动建守卫

双阶段推进（`git` 带 `GIT_OPTIONAL_LOCKS=0`）：

### Phase 1：只读挖掘与确认（零写入/暂存）
- **扫描筛 Top 3**：盘点技术栈/测试/`AGENTS.md`（仅追踪源码），`git log` 查近 20–30 笔 `fix`/`revert`（无 git 按高频返修文件）；按四级杠杆筛 Top 3（优先复发 ≥2 次静态可拦、跨层/SSOT 绕过、极窄 0 误报反逃逸，未选高层一句说明原因）。
- **误报防火墙**：禁把排版/审美入守卫；禁粗糙正则拦高频合法写法（合法空值解包、带规则码豁免、清理期静默捕获）。
- **≤15 行清单硬停**：列拦什么/层级、证据、存量策略（`allowlist` 棘轮只降不增 vs `git diff` 净新增冻结）、耗时 `<10s`；**等确认才进 Phase 2**。

### Phase 2：最小实现、双重证伪与受管块保护
- **最小实现**：一律非零 `error`（永不降 `warn`）；优先原生类型/Linter，自定义脚本限 30–80 行单文件零重依赖，禁造通用框架。
- **自解释报错**：①违规红线 + `file:line`；②正解文件/类型/SSOT 及示例；③行旁例外（`guard-ignore(<id>): 原因 | 到期条件 | 批准人`，禁裸 ignore）。
- **双重证伪**：①**必红**（坏样本/坏提交非零退出）；②**0 误报回跑**（近 20–30 笔变更文件 0 误报，否则收窄/撤回），仅清临时样本。
- **快检与受管块保护**：挂入 `<10s` 本地/CI 快检（禁绑慢测试进 `pre-commit`）；**严禁触碰受管块**（`<!-- *:begin -->` … `<!-- *:end -->`），仅删非受管区 1:1 被替禁令并在块外留 ≤15 行台账。

## 交付汇报

列证据、杠杆层级与未选高层理由、快检命令/耗时、必红行号 + 0 误报回跑数、删减文案及非静态边界。
