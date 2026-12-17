# 源码仓规则校验

在源码仓根运行 `python3 -B scripts/verify-rule-loading.py --source-root .`。预期退出 0，JSON 显示入口行数和字节数、角色源文件最大行数、预编译角色最大字节数、包内文件数和分类字节数。将 `.` 换成锁定缓存根后，包内统计应一致。

运行 `python3 -B -m unittest discover -s tests -p test_rule_loading.py`。用例在临时目录扩大入口、角色、规则文档和脚本，预期合法增长通过，断链和受管入口漂移仍被拒绝。相同的 CRLF 文件与自身比较时差值为零。只有显式要求 `--require-smaller` 时，未缩减才会导致比较失败。
