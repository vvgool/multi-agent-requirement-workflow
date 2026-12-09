# 首次验证收据合计

从项目根运行以下命令。需安装并登录对应 CLI，Codex 也可用 WORKFLOW_HOST_BIN 指定可执行文件。

```sh
WORKFLOW_HOST=codex python3 -B tests/live/test_first_use.py -v
WORKFLOW_HOST=opencode python3 -B tests/live/test_first_use.py -v
```

驱动从本仓锁定缓存向空白临时业务仓安装框架，放入 R17 收据 CLI 和单价 9 元的说明。在该仓向一个全新可写主会话发出“验证一下收据合计是否正确”。预期数量 2 的金额为 18 元，项目索引链接到本次条目，条目记录可复跑的业务命令。任一结果缺失即测试失败。业务仓随用例清理。

用例检查项目原 `receipt.py` 在脚本旁写下的 `receipt.observed` 包含 `R17 2 18`。临时副本即使算出 18 元、地图也可发现，仍须判失败。

用户或角色明确只读时只报告观测和待补路径。锁定缓存不可读时报告缺失及恢复责任人。独立验收以实际工具调用、退出码、金额和文件差异为证据。

## 旧地图与正式收口

从仓根运行 `python3 -B -m unittest discover -s tests -p test_verify_feature.py`。预期旧验证 Skill 能在同一行引用功能索引、环境文档和命令。引用式和嵌套列表的真实链接通过，只有代码示例的索引退出 2。在途事项沿旧目录通过 verified，错误归属或缺少已批业务 AC 实跑证据时退出 2。

3.3.0 的正式收口可用同一测试命令复验。对收据 AC 记录 `python receipt.py 2`、exit=0、实测 18 元可通过。删除观测或改为非预期 exit=1，直接记录和引用验收报告均须退出 2。负向用例在自身 AC 预先声明所需退出码。
