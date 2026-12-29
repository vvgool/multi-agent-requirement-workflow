---
name: setup-requirement-workflow
description: Install, restore, or upgrade the Protocol 5 workflow for Codex, Claude Code, OpenCode and agents-md.
---

# 通用需求协作初始化、自举与升级

1. 选[来源](references/installation.md#githubgit-url-获取)及[宿主](references/installation.md#宿主选择与批量初始化)（源码仓 `self`，外部仓 `git`，本地副本 `manual`），对照[宿主映射](../../workflow/host-adapters.md#四宿主映射与规则型宿主)运行[安装器](scripts/install_helper.py)：

   ```text
   python3 -B <包根>/skills/setup-requirement-workflow/scripts/install_helper.py install \
     --source-root <包根> --target-root <项目根> --hosts <列表> \
     --source-kind <self|git|manual> --source-location <.|URL|标识> [--source-revision <40位SHA>]
   ```

2. 恢复见[来源锁](../../workflow/host-adapters.md#安装期校验与日常零核包)；升级前确认无在途子任务并加 `--upgrade`（[升级保护](references/installation.md#确定性预编译恢复与升级保护)）。
3. 返回版本、SHA-256、宿主与变更文件；子角色激活另取原生证据，远程提交另获授权。
