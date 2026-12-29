# 通用安装、恢复与升级

## GitHub/Git URL 获取

默认从 `https://github.com/vvgool/multi-agent-requirement-workflow` 检出并锁定 40 位提交 SHA（URL 禁含凭据），以 `install_helper.py digest --source-root <包>` 核对摘要。

## 宿主选择与批量初始化

默认覆盖当前与项目已有宿主（识别 `.codex/`、`.claude/`/`CLAUDE.md`、`.opencode/`/`opencode.json(c)`），显式 `--hosts` 优先。[宿主映射](../../../workflow/host-adapters.md#四宿主映射与规则型宿主)

## 确定性预编译、恢复与升级保护

所有受管块合并、预编译角色生成、篡改阻断与旧缓存裁剪均由[安装器](../scripts/install_helper.py)确定性执行；升级追加 `--upgrade`，恢复见[恢复规则](../../../workflow/host-adapters.md#安装期校验与日常零核包)。
