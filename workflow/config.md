# 项目配置与外部边界

项目根 `workflow.yaml` 定义事项目录与外部协同开关，缺省安全关闭外部写（向后兼容历史 `documents.feishu`）。

```yaml
schema_version: 1
workspace:
  features_dir: agent-features
documents:
  provider: local
approval:
  channel: coordinator
  auto_proceed:
    verification_only: false          # 可选默认关；仅非生产验证白名单且 L4 硬检 0 改 workflow.yaml
issue_tracking:
  binding: "off"                      # "off" | "optional" | "required"
  sync: "off"                         # "off" | "milestones"
```

- 配置异常先报错不静默改写；`approval.auto_proceed.verification_only` 禁用于业务或高风险变更；改 `features_dir` 仅作用于新事项，旧目录接手跑 `--check-ownership`；凭据走宿主连接禁入库。

## 可选 Issue 关联

仅显式启用且用户明确指定对象时最小授权执行：评论、同步、关单、改远端文档或发版**逐项独立获批**；关单前确认 `verified` 事项覆全诉求；远端写后回读并记入 `task.md`，超时未知先查原请求，幂等未明保持 `blocked`。
