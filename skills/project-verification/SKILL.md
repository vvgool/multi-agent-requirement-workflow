---
name: project-verification
description: Verify user-visible behavior through the project's feature map and existing commands.
---

# 项目行为验证

从项目根执行锁定包的 [gate](../acceptance-testing/scripts/verify_feature.py)。

1. **定位与写前检查**：先查 `AGENTS.md` 受管块外指针，回退 `verification/features/README.md`、`.agents/skills/verify-*/features/README.md`。首次可写建条目先跑 `--check-feature-map --repo-root . --index I --entry E --prewrite`（受限加 `--allow`）；只读与独立验收零写入，缺项报“地图待补”。
2. **`Doctor` 与真实入口**：按[验证模板](../../templates/verification-skill.md)驱动前与失败后必先跑只读 `Doctor`；从根跑原驱动/原入口，隔离临时数据，清理仅按 PID/进程树回收且**绝不删已采集证据**，禁复制替跑。
3. **落盘与防漂移**：采工作目录、操作、退出码与实测值，先写条目再链索引；普通/小修去 `--prewrite` 校验，正式由 `verified` 校验；周期性防漂移走[验证地图巡检](../verification-maintenance/SKILL.md)。

## 按仓型最小可复跑行为预言机

| 仓型 | 最小可复跑行为预言机（真实入口，禁绕路径假绿） |
| --- | --- |
| **CLI / 脚本** | 隔离目录实跑命令，核退出码、stdout/stderr 与落盘字节/哈希 |
| **后端 API** | 隔离端口与临时库启进程，`Doctor` 后发真实请求，核状态码、响应体与持久化 |
| **Web / 全栈** | 启真实构建与无头浏览器，核首屏状态、交互 DOM、请求体与 0 控制台错误 |
| **游戏 / 客户端** | 核心逻辑单测 + 构建/资源完整性守卫 + 可驱动场景/渲染冒烟与首屏画面 |
