# 源码仓规则校验

在源码仓根运行 `python3 -B scripts/verify-rule-loading.py --source-root .`。预期退出 0，JSON 显示 `context_budget` 分层上下文预算（Always-On 入口行数/字节、Claude 桥接字节、预编译角色最大字节、按需文档字节、按需 Skill 列表、冷启动 `bfs_hops` 跳数与可执行脚本字节）以及包内文件总数与链接数。将 `.` 换成锁定缓存根后，包内统计应一致。

运行 `python3 -B -m unittest discover -s tests -p test_rule_loading.py`。用例验证：新增按需文档、可达按需 Skill、合法 YAML 块标量或脚本不受文件数上限约束；孤儿互链闭环、死文档转链、HTML 注释夹带、反引号断链/断锚点、缺失/失配 Frontmatter、超出 Always-On 入口或预编译角色预算、断链和受管入口漂移均被拒绝。相同的 CRLF 文件与自身比较时差值为零。`--require-smaller` 仅比较 L1+L2 注意力税层并单独报告 L3 按需文档增量。
