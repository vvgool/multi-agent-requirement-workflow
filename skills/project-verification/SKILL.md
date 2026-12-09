---
name: project-verification
description: Verify user-visible behavior through the project's feature map and existing commands.
---

# 项目行为验证

从项目根执行，`gate` 指锁定包内的 [verify_feature.py](../acceptance-testing/scripts/verify_feature.py)。

1. 从根 `AGENTS.md` 受管块外的项目验证指针查索引，可直接指向索引或经项目验证 Skill 转引。依次回退到 `verification/features/README.md`、 `.agents/skills/verify-*/features/README.md`。全空用默认路径。指定索引尚缺时原地建，多义或无效时报出具体路径。
2. 首次可写验证为本次行为建可发现条目。索引 I、条目 E 用项目相对路径。写前运行 `python3 -B gate --check-feature-map --repo-root . --index I --entry E --prewrite`，受限角色追加原派发写集 `--allow ...`。越界即停并报原因。只读及独立验收零写入，缺项报“地图待补”和目标路径，交可写者处理。
3. 从项目文档、tools/、scripts/、tests/ 和包任务找匹配驱动，确无驱动才直接用 UI、CLI 或 API。首次自验在授权写集内备齐依赖、测试数据和临时目录，按验收权限从项目根冷启动驱动，实跑主路径。失败先区分环境与业务，缺环境报阻塞范围和原因。修复先复现，再复验。
4. 对照独立预期（已批 AC 优先），一次采集工作目录、操作、退出码和实测值。本轮同一角色、工作树、输入和环境复用实测；变化须复验。互不干扰的用例可共用启动，逐例重置状态并断言。
5. 按[条目模板](../../templates/verification-skill.md)记录可复跑命令与环境要求，先写条目再链接索引，准确旧条目原样复用。普通验证和小修交付前校验 I、E（去掉 `--prewrite`）；正式事项逐条声明，由 verified 一并校验。独立会话从根找回入口，亲跑主路径和自选反例。
