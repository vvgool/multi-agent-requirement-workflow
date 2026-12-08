---
name: project-verification
description: Verify user-visible behavior through the project's feature map and existing commands.
---

# 项目行为验证

1. 从业务仓根目录定位用户描述的入口。优先沿项目在 `AGENTS.md` 受管块外指定的验证指针读取项目说明和功能索引；通常读取 `verification/features/README.md`。缺少匹配条目时查已有 `.agents/skills/verify-*/features/README.md`。多个条目仍无法区分时列明候选和缺少的前置条件。
2. 打开匹配的条目，核对前置条件、预期及例外，按项目约定的工作目录和命令实际驱动用户入口。缺条目时复用项目已有验证命令。缺少必需环境或可执行路径时标明未验证的行为及原因。
3. 记录实际命令、退出码、预期与观测结果，包括可用的状态、截图或 trace。报告不符之处；与已批 AC 冲突时按 AC 判定并说明差异。按项目说明清理测试数据。

项目条目与命令归业务仓维护，按[验证模板](../../templates/verification-skill.md)补充。
