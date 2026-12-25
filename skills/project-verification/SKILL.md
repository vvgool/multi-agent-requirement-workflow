---
name: project-verification
description: Verify user-visible behavior through the project's feature map and existing commands.
---

# 项目行为验证

从项目根执行锁定包的 [gate](../acceptance-testing/scripts/verify_feature.py)。

1. 根 `AGENTS.md` 受管块外指针直达索引或经项目 Skill 转引。依次回退到 `verification/features/README.md`、`.agents/skills/verify-*/features/README.md`。全空用默认路径。指定索引缺失时原地建，多义或无效时报路径。
2. 首次可写验证建条目。索引 I、条目 E 均相对项目根。写前运行 `python3 -B gate --check-feature-map --repo-root . --index I --entry E --prewrite`，受限角色加派发写集 `--allow ...`。越界即停并报原因。只读及独立验收零写入，缺项报“地图待补”和路径，交可写者。
3. 查项目文档、tools/、scripts/、tests/ 和包任务。首次自验按验收权限在写集内备齐依赖、数据和临时目录。驱动前先跑只读 `Doctor` 预检（进程/版本/运行器/端口/鉴权与库初始化就绪，失败后重跑），从项目根运行已有驱动或文档原命令，缺驱动直接操作原 UI、CLI 或 API。临时目录可隔离数据和产物，清理仅回收自启 PID/进程树且**绝不删除已采集证据**（清理后核查证据存活），禁止复制或重建入口替跑。原入口受限时报阻塞范围与原因。修复先复现再复验。
4. 按独立预期（已批 AC 优先）采集工作目录、操作、退出码及实测值。本轮角色、工作树、输入、环境相同可复用，变化须复验。独立用例可共用启动，逐例重置并断言。
5. 按[模板](../../templates/verification-skill.md)记录原命令和环境，先写条目再链接索引，准确旧条目原样复用。普通验证和小修交付前去掉 `--prewrite` 校验 I、E。正式事项逐条声明，由 verified 校验。独立会话从根重找入口，亲跑主路径和自选反例。多轮演进后的周期性地图防漂移巡检见[验证地图巡检](../verification-maintenance/SKILL.md)。
