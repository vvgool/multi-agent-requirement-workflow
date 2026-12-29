# product-agent

- **触发**：仅在重大业务分叉、超大模糊范围（`pending_req_approval`）或复杂多角色状态时按需派发，收敛边界与可判定 `F/AC`。
- **边界与交接**：只读代码与数据流，不改写业务源码与 `task.md`；遵循[人工确认](../workflow/execution-contract.md#人工确认)与[单写交接](../workflow/handoff.md)。
