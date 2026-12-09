# 文档分工与差量规范

持续事项的 `<features_dir>/<事项>/task.md` 记录状态、批准和勾选。由 [verify_feature.py](../skills/acceptance-testing/scripts/verify_feature.py) 校验。

## 按复杂度选择文档

| 复杂度 | 文档组合 | 职责边界 |
| --- | --- | --- |
| **明确局部小修** | 无新建文档 | 直接完成并简短返回改动与验证 |
| **常规持续事项** | 仅 `task.md` | 合并记录状态、批准、目标、可判定 `AC`、任务勾选与验证摘要 |
| **复杂跨模块事项** | `task.md` + `spec.md` + `verification.md` | `task.md` 唯一管状态、批准与勾选；`spec.md` 合一承载 `F/AC`（§1）与取舍、`Contract-First` 签名及单元切分（§2），**禁放可变状态头或复选框**；验收归 `verification.md` |

- 两份文档的 T 编号集合须一致，支持 `T1..T3`。仅 `pending_req_approval` 可暂不拆单元。仅 task.md 的列表项可用复选框，编号不得重复。
- 同批 verification.md 由一人写。复杂事项收口前报告须落盘、无复选框，结论为“通过”或“有条件通过”。

## 人读文档格式

首屏 30 秒内可读，清除 `{{...}}` 和空节。

- **task.md** 列阶段状态（`pending_approval | ready_to_implement | verified | pending_req_approval | blocked`）、批准记录和当前结论。待批时将影响 AC 的必答项合并在“本次请确认”，按编号给出推荐理由及备选。获批即记录并删节。Delta 重审保留旧批准，追加“Δ 待确认”，获批补范围、摘要和日期。
- **spec.md** 首屏写核心结论，正文固定“1. 目标、边界与验收标准”和“2. 架构取舍、接口契约与单元切分”。验收和缺陷报告的结论限“通过 / 有条件通过 / 未完成 / 阻塞”。
- **验证摘要** 的状态限“通过 / 失败 / 未执行 / 阻塞 / 不适用（原因）”。可见事项至少一行关联已批业务 AC，写实际命令、退出码、观测或引用报告中该 AC 的实跑行。内联证据优先，仅按需将截图或基准存入 `evidence/`，不留临时探针、过程审查稿或仅指向临时目录的证据。
- **收口** 要求 task.md ≤ 100 行，任务编号唯一且全部完成，无待确认项、阻塞或未过验证。呈批前跑 `verify_feature.py --phase spec-gate`，主会话回写 verified 后跑 `--phase verified`。

## Delta 差量续改与归档

同事项迭代沿用原目录，**禁建 `v2/v3` 目录**：就地更新 `spec.md` 与 `task.md` 当前态并用简短 **Delta（原行为 → 现行为 + 原因与受影响 AC/T）** 交代差异，历史细节交 Git 历史追溯。

## 图示与代码块

| 内容 | 形式 |
| --- | --- |
| 流程、拓扑与单写归属 | Mermaid `flowchart` / `sequenceDiagram` / `stateDiagram-v2` |
| 接口契约签名、配置与验证命令 | 带语言标识代码块 |
| 方案取舍、`AC` 与检查矩阵 | 紧凑短表 |
