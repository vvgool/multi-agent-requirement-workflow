# 常规需求从呈批到交付

从源码仓根运行 `python3 -B -m unittest discover -s tests -p test_verify_feature.py -k regular`。常规事项只有 task.md 时，待批与收口都应成功并返回 `complex:false`。业务 AC 可提及项目里的 `docs/spec.md` 或 `docs/verification.md`。显式引用缺失的同目录规格 `./spec.md` 时，预期退出 2 并指出缺失规格。

在已安装本包的隔离业务仓，用普通请求提出一个需批准的局部行为变更，例如给已有的两份静态页面增加双向语言链接。呈批时核对事项仅有 task.md、业务文件仍是原版。批准后实际点击链接，在同一任务内记录独立验收的双向跳转、正文核对和断链反例。执行 `verify_feature.py --feature-dir <事项目录> --phase verified`，预期退出 0。首次可写验证的项目 Feature Map 按原规则维护。续改时沿用同一任务文件。

三组历史需求的输入、源码提交、业务观测和宿主回执见[新旧流程对照](../../docs/research/regular-task-only/README.md)。

首次自验时，在批准的写集内准备依赖、数据和临时目录，从项目根以验收者的权限冷启动驱动。每次运行记录命令、退出码和实际观测。复验时从地图重找命令，维持同样的输入并另选一个能暴露业务故障的反例。用例共用环境时先恢复该用例的初始状态。可按[三项业务计时对照](../../docs/research/first-selftest/README.md)核对每个角色的实跑次数。
