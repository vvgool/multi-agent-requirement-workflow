---
name: setup-requirement-workflow
description: Install, restore, or upgrade the Protocol 5 workflow for Codex, Claude Code, OpenCode and agents-md.
---

# 通用需求协作初始化、自举与升级

1. 选[来源](references/installation.md#githubgit-url-获取)及[宿主](references/installation.md#宿主选择与批量初始化)。源码仓用 self，外部 Git 仓用 git，本地副本用 manual。
2. 用[安装器](scripts/install_helper.py)预检语法与同名角色，按下列参数安装。宿主列表及配置位置见[宿主映射](../../workflow/host-adapters.md#四宿主映射与规则型宿主)。

   ```text
   python3 -B <包根>/skills/setup-requirement-workflow/scripts/install_helper.py install \
     --source-root <包根> --target-root <项目根> --hosts <列表> \
     --source-kind <self|git|manual> --source-location <.|URL|标识> [--source-revision <40位SHA>]
   ```

3. 恢复前验证受管块与预编译角色，再按[来源锁](../../workflow/host-adapters.md#安装期校验与日常零核包)依次查本机全局 CAS、同仓主 worktree 与锁源补缓存。升级须先确认无在途子任务，安装命令追加 --upgrade。[升级保护](references/installation.md#确定性预编译恢复与升级保护)
4. 返回版本、SHA-256、宿主和变更文件。子角色激活另取原生调用证据，远程提交须另获授权。
