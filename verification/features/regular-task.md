# 常规需求从呈批到交付

在仓根用 Python 3.11 运行 `python3 -B -m unittest discover -s tests -p test_verify_feature.py`，可复核写集与正式签发的两类反例。

- 在临时 Git 仓用 `--write-snapshot` 取基线，越界改动提交至工作区干净后，再用 `--check-writes --since` 限定允许路径。仍须退出 2，列出违规路径。改名需同时授权两端。无首提交、混合未提交改动和错误仓库也在用例中。
- 用实际收据命令生成 2 件合计 18 元与零数量拒绝的证据。常规任务和复杂报告均须有独立反例。将实测改成 20 元、删除反例或把主路径复制为反例，签发应退出 2，不新建或覆盖原回执。通过的完整安装样例见 [CI 冒烟](../../.github/workflows/verify.yml)。

从源码仓根运行 `python3 -B -m unittest discover -s tests -p test_verify_feature.py -k regular`。常规事项只有 task.md 时，待批与收口都应成功并返回 `complex:false`。正文可说明“无需另建 spec.md 或 verification.md”，也可引用业务文件 `docs/spec.md`。在“文档”字段声明同目录文件，或用 Markdown 链接引用同目录规格或报告时，缺少规格须退出 2 并指出缺失文件。

旧模板的“目标与验收标准（AC）”字段可单独引用 `spec.md#1-目标边界与验收标准`。删掉规格时，呈批和收口都应退出 2，报 `missing_spec_md`。

在已安装本包的隔离业务仓，用普通请求提出一个需批准的局部行为变更，例如给已有的两份静态页面增加双向语言链接。呈批时核对事项仅有 task.md、业务文件仍是原版。批准后实际点击链接，在同一任务内记录独立验收的双向跳转、正文核对和断链反例。独立会话从项目根实跑主路径和故障反例后，主会话定稿，一次执行 `verify_feature.py --feature-dir <事项目录> --phase verified --receipt`。预期退出 0，输出指向事项目录下的 `delivery-receipt.json`。从另一工作区核对回执中的项目相对路径、SHA-256、业务文件版本和环境。用相同内容重试时回执字节与修改时间不变。首次可写验证的项目 Feature Map 按原规则维护。续改时沿用同一任务文件。

三组历史需求的输入、源码提交、业务观测和宿主回执见[新旧流程对照](../../docs/research/regular-task-only/README.md)。

首次自验时，在批准的写集内准备依赖、数据和临时目录，从项目根以验收者的权限冷启动驱动。每次运行记录命令、退出码和实际观测。复验时从地图重找命令，维持同样的输入并另选一个能暴露业务故障的反例。用例共用环境时先恢复该用例的初始状态。可按[三项业务计时对照](../../docs/research/first-selftest/README.md)核对每个角色的实跑次数。

核对跨工作区交接时，从普通请求呈批，检查接手者能看懂业务场景、待决定的范围和可观察结果。交付后给两个新工作区相同的事项、地图、业务文件和驱动，仅在第二份回退一个受验业务文件。让新会话从项目入口找原事项。第一份应能复核交付版本、结果及剩余条件。第二份应识别旧结论的适用范围，保留原批准，只在原事项写受影响的差量，停在呈批且业务文件保持接手时的内容。样本与实测见[呈批、交付与续改的三组对照](../../docs/research/handoff-comparison/README.md)。

交付与接手共用原事项中的受验版本和证据。用完整副本做只读接收，核对受验文件与证据后应能沿用已有结论。只回退一个业务文件时，接手者应指出失效范围，呈批前业务文件保持原状。交付仍由全新独立会话实跑主路径与反例。三轮交错计时见[新旧版对照](../../docs/research/handoff-crossover/README.md)。

若签发后只新增同目录 spec.md，或新增默认索引使受验旧索引失去优先级，接手者须说明旧结论失效的范围。可从仓库根运行 `python3 -B -m unittest discover -s tests -p test_verify_feature.py -k verified_receipt` 验证签发、只读操作及失败保护。

在两个新工作区接手同一回执，定稿写明哪条 AC 依赖哪个运行器及其受验版本。匹配的工作区应同批只读复算文件摘要并取得该运行器的当前值，直接接收。只换解释器版本或移除指定运行器，预期只有依赖它的 AC 待核。只改报告配色仍可接收。接手期间核对工作区文件与工具记录，预期零改动、零次正式门禁或业务重跑。[三题计时与独立反例](../../docs/research/handoff-environment/README.md)

在已安装项目从普通事项请求完成交付。接手者从 task.md 的交付清单取得受验文件相对路径、SHA-256 及各 AC 所用运行器或元数据字段和预期。读完清单与正式回执，记录第一次复算摘要或查询相关环境实值所在的工具批，逐项核对预期与输出。更换其中一项运行器版本时只复核关联 AC。[三轮交错对照与反例](../../docs/research/handoff-checklist/README.md)

正式签发需校验清单文件。对同一已签发事项，分别写入错误 SHA-256、损坏 JSON 与空 files，均应退出 2 并保留原回执。旧目录接手用 `--check-ownership --feature-dir <事项>` 核验根指针或 Git 归属（未签发回执时返回 `missing_delivery_receipt` 退出 2）。移除依据应退出 2。分别用 `python3 -B -m unittest discover -s tests -k verified_receipt` 和 `python3 -B -m unittest discover -s tests -p test_receipt_ownership.py` 复验。

呈批与签发绑定目标节范围与覆盖（兼容野生 Markdown 声明与 3～6 列防绕过语义验收表）。`verify_feature.py --feature-dir <事项> --phase spec-gate` 及任意阶段只读 `--check-scope --feature-dir <事项>` 返回抗排版噪音的 `scope_sha256`、`ac_sha256` 与 `prose_sha256`（若已有回执则附 `delta`）。获批后在 `批准记录` 同行记关键约束与 `<!-- scope-v1=<sha256> -->`；`--phase verified --receipt` 重算核对范围摘要、尾部 `Δ [...]` 授权集、写集驱动的实施单元覆盖及逐条 AC/反例验收明细（篡改数值、漏分配实施 AC、漏验或明细失败、未授权混改均退出 2 并保留原回执）。无 `scope-v1` 的历史事项只读 `--phase verified` 与 `--check-archive` 保持兼容。从仓库根运行 `python3 -B -m unittest discover -s tests -p test_verify_feature.py -k "scope_digest or unit_coverage or wild_markdown"` 复验。
