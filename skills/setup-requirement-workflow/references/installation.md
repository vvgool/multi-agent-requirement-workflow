# 通用安装、恢复与升级

[安装器](../scripts/install_helper.py)和[角色注册](../scripts/codex_registry.py)实现[宿主契约](../../../workflow/host-adapters.md)。

## GitHub/Git URL 获取

远程首装默认从 https://github.com/vvgool/multi-agent-requirement-workflow 检出并记录 40 位提交 SHA，URL 禁含凭据。按锁恢复：git 取 location、revision，self 用源码树。`install_helper.py digest --source-root <包>` 核验摘要并拒绝软链、空目录、.pyc、.DS_Store。

## 宿主选择与批量初始化

优先指定宿主，默认当前及项目已有宿主。Codex 识别 .codex/，Claude Code 识别 .claude/ 或 CLAUDE.md，OpenCode 识别 .opencode/ 或 opencode.json(c)。生成文件见[宿主映射](../../../workflow/host-adapters.md#四宿主映射与规则型宿主)。

## 确定性预编译、恢复与升级保护

内存预检[项目入口](../assets/templates/project-entry-light.md)、[忽略块](../assets/templates/gitignore.txt)、[锁](../assets/templates/workflow.lock.yaml)与[角色正文](../assets/templates/role-body.md)。重写缓存链接并校验 TOML 往返。标记残缺或非升级篡改时退出，保留块外字节及 CRLF。缓存临时目录验摘要后原子改名。restore 依 self 或 git 锁恢复，拒绝 manual 与错摘要；--upgrade 同步锁、受管块与角色，清理旧的 64 位 hex 缓存目录。
