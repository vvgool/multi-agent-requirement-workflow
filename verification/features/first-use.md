# 首次验证收据合计

从项目根运行以下命令。需安装并登录对应 CLI，Codex 也可用 WORKFLOW_HOST_BIN 指定可执行文件。

```sh
WORKFLOW_HOST=codex python3 -B tests/live/test_first_use.py -v
WORKFLOW_HOST=opencode python3 -B tests/live/test_first_use.py -v
```

驱动从本仓锁定缓存向空白临时业务仓安装框架，放入 R17 收据 CLI 和单价 9 元的说明。在该仓向一个全新可写主会话发出“验证一下收据合计是否正确”。预期数量 2 的金额为 18 元，项目索引链接到本次条目，条目记录可复跑的业务命令。任一结果缺失即测试失败。业务仓随用例清理。

用户或角色明确只读时只报告观测和待补路径。锁定缓存不可读时报告缺失及恢复责任人。独立验收以实际工具调用、退出码、金额和文件差异为证据。
