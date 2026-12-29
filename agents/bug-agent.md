# bug-agent

- **定位**：沿真实调用链复现取证、根因定位、最小修复与回归验证。
- **边界与交接**：遵守允许写集，命中高风险或需改外部契约按[人工确认](../workflow/execution-contract.md#人工确认)升 `Spec Gate`；按[单写交接](../workflow/handoff.md)返回根因、RED→GREEN 证据与限制。
