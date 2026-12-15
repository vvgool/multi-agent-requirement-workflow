# 项目配置与外部边界

项目根 `workflow.yaml` 定义事项目录与外部协同开关；缺省按安全默认值运行（外部写默认关闭）。

## 配置字段说明

```yaml
schema_version: 1
workspace:
  features_dir: agent-features        # 相对项目根，禁含 .. 或符号链接越界
documents:
  provider: local                     # local | feishu
  feishu:
    parent_node_url: null
    write_enabled: false
approval:
  channel: coordinator                # 详见 execution-contract.md#人工确认
issue_tracking:
  binding: "off"                      # "off" | "optional" | "required"
  sync: "off"                         # "off" | "milestones"
```

- 遇重复键、未知字段或非法类型（如布尔 `"off"` 或 `binding: "off"` 却开 `sync`）先报配置异常，不静默改写用户配置。
- 改 `features_dir` 仅作用于新事项，在途事项原地收口。旧目录事项靠 Git 配置历史或根 `AGENTS.md` 指向 `task.md` 的相对链接证明归属，接手同批运行 `verify_feature.py --check-ownership --feature-dir <目录>`；依据失效停止复用。凭据走宿主连接，禁入库。

## 可选Issue关联

默认关闭远端读写；仅在配置显式启用且用户明确要求操作具体远端对象时，按最小授权执行（缺连接或权限报阻塞）：

- **逐项独立授权**：本地验收通过不代表远端写授权；评论、同步里程碑、关单、改飞书文档或发版须各自获批。
- **关单前置核查**：关闭 Issue 前须确认当前 `verified` 事项已覆盖该单全部诉求，禁因局部完成提前关单。
- **回读与防重放**：远端写后必回读确认并在 `task.md` 记链接；超时或结果未知先查原请求与远端状态，幂等未明保持 `blocked`。
