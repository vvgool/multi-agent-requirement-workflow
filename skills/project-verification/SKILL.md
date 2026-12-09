---
name: project-verification
description: Verify user-visible behavior through the project's feature map and existing commands.
---

# 项目行为验证

从项目根执行。先读锁定包中的本 Skill，以下 `gate` 代指同包 [verify_feature.py](../acceptance-testing/scripts/verify_feature.py)。

1. 从根 `AGENTS.md` 受管块外的项目验证指针查索引，可直接指向索引或经项目验证 Skill 转引。其次查 `verification/features/README.md`，再查已有 `.agents/skills/verify-*/features/README.md`。全空用默认路径。指定索引尚缺时原地建，多义或无效时报出具体路径。
2. 首次可写验证必须为本次行为建立可发现的条目。选定索引 I、条目 E（项目相对路径）。在建目录或编辑任一文件前实际执行 `python3 -B gate --check-feature-map --repo-root . --index I --entry E --prewrite`，受限角色追加原派发写集 `--allow ...`。任一目标超出权限即停，报告原因。只读验证和独立验收保持零写入，缺项报“地图待补”和目标路径，交可写者处理。
3. 先查项目文档及测试入口，用文件列表检索 tools/、scripts/、tests/ 和包任务中的既有验证驱动。找到匹配驱动就实际运行并写入条目；修复先观察原失败再用它复验。按[条目模板](../../templates/verification-skill.md)先写条目再合并索引链接，准确的旧条目原样复用。确认无匹配驱动才直接用 UI、CLI 或 API。实际运行后比对独立预期（已批 AC 优先），本次证据记录工作目录、命令、退出码与实测值。缺必需环境时记录未验证范围及原因。
4. 小修和普通验证交付前对 I、E 再跑同一命令，去掉 `--prewrite`。正式事项逐条登记在 task.md 的 Feature Map 行，由 verified 复核。独立验收从根重新发现，逐个对照已批入口并实跑反例。
