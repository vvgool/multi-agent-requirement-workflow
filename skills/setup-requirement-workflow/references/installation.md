# 通用安装、恢复与升级

## GitHub/Git URL 获取

默认从 https://github.com/vvgool/multi-agent-requirement-workflow 检出，锁定 40 位提交 SHA，URL 禁含凭据。用 `install_helper.py digest --source-root <包>` 验摘要，拒绝软链、空目录、.pyc 和 .DS_Store。

## 宿主选择与批量初始化

默认当前及项目已有宿主，显式选择优先。识别 .codex/、.claude/ 或 CLAUDE.md、.opencode/ 或 opencode.json(c)。[宿主映射](../../../workflow/host-adapters.md#四宿主映射与规则型宿主)

## 确定性预编译、恢复与升级保护

[安装器](../scripts/install_helper.py)在内存预检入口、忽略块、锁与角色，重写缓存链接并校验 TOML 往返。标记残缺、非升级操作发现篡改时退出。保留块外字节及 CRLF。缓存临时目录验摘要后原子改名。--upgrade 同步锁、受管块与角色，清理旧的 64 位 hex 缓存目录。[恢复规则](../../../workflow/host-adapters.md#安装期校验与日常零核包)
