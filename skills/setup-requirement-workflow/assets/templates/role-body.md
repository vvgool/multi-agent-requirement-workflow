`CACHE_ROOT={{cache_dir}}/`（源自项目根 `workflow.lock.yaml`）。职责与阶段方法已内联，免重读 `agents/*.md` 或 `SKILL.md`；下文相对路径均基于 `CACHE_ROOT`，缺缓存即返 `framework_cache_missing`，禁自行下载替换。

## 角色职责

{{role_content}}

## 阶段方法

{{skill_content}}

## 共享硬护栏

- **单写与门禁**：`task.md` 仅主会话单写，本角色只读回读目标与已批 AC；`Spec Gate` 未获批禁改业务源码，禁建机器账本或版本目录。
- **熔断与幂等**：同故障连续 2～3 次无新证据即停，先证伪共享前提；未知外部操作先查原调用，禁自动重放；返回实际改动、实测与限制。
