# 56.285 — CLI 输出覆盖规则与 checkpoint 关联边界

**状态：** COMPLETED；测试及 CI 均通过；生产实现与 checkpoint schema 未变更。

## 审查范围

审查 `servo_motor_thermal_profile_bootstrap_precision.py` 的 CLI 输出发布、checkpoint 恢复身份，以及相关回归测试。

## 已确认行为

1. CLI 对 `--output` 不实施“目标必须不存在”的限制。目标为普通文件时，原子发布流程会替换已有文件；已有文件的权限位会被保留，新文件默认权限为 `0600`。
2. POSIX 发布先在固定父目录 FD 下创建临时文件、写入并 `fsync`，关闭临时文件，再检查目标 inode 未发生变化，随后 `os.replace` 并同步父目录。replace 前失败，旧输出应保持不变；replace 后目录同步失败，可能已可见新输出，但目录项崩溃持久性未获确认。
3. Windows 仍使用路径式临时文件和 `os.replace`，没有 POSIX dir_fd 同等的目录固定与竞态防护。
4. checkpoint 通过 `run_definition_sha256` 绑定运行定义，通过 `source_fingerprint_sha256` 与环境字段约束恢复。运行定义指纹排除可扩展的 replicate schedule 字段。
5. checkpoint 当前不记录输出路径或输出摘要；输出结果中的 `checkpointing` 元数据包含 checkpoint 路径、格式版本、恢复状态、恢复次数、缓存条目数和完成状态，但没有独立 run ID 或 checkpoint 内容摘要。
6. 因此同一 checkpoint 恢复时可选择不同 `--output` 路径；不同 checkpoint 也可指定同一输出路径。输出文件与 checkpoint 是两个分别原子发布的对象，不构成跨文件事务，也不能据现有字段证明严格的一一对应。
7. CLI 已拒绝输出路径与 checkpoint 文件或其锁 sidecar 的同路径、符号链接别名及硬链接别名，防止输出发布破坏恢复与互斥对象。

## 本轮测试变更

将测试 `test_completed_checkpoint_before_output_publication_can_retry_without_simulation` 扩展并重命名为：

`test_completed_checkpoint_preserves_existing_output_on_publish_failure_and_retries_without_simulation`

测试先创建包含 sentinel 内容的旧结果文件，再只对最终输出 `os.replace` 注入 EIO。断言：

- 首次运行已将 checkpoint 持久化为 `COMPLETED`，但输出 replace 失败；
- 旧输出字节完全不变；
- checkpoint 保持 `COMPLETED`，首次运行 `resume_count=0`；
- 清除故障后重试，成功结果替换旧输出；
- retry 的 `resume_count=1`，且通过独立计数文件证明没有重新执行 bootstrap replicate simulations。

测试只在 POSIX flock 可用时运行；其他平台沿用 skip。未改生产代码、checkpoint schema、CLI 覆盖策略或 durability policy。

## 影响与风险判断

- 旧结果文件在 replace 前失败时保留是重要的数据安全契约，本轮新增 CLI 级端到端覆盖。
- 无输出路径/摘要绑定意味着操作者必须自行管理输出文件归属；同一路径可被不同运行覆盖，且输出文件不能单独验证其对应 checkpoint。
- 当前尚无证据表明消费者需要强制的一一对应关系，因此本轮不引入 output manifest、run ID 或 schema 迁移。若未来需要审计追溯，应先定义消费者需要的保证，再设计单文件内身份字段或可恢复的发布协议；sidecar manifest 自身也会产生双文件原子性问题。

## 验证

- 已回读 GitHub main 上修改后的完整测试片段，确认旧输出 sentinel、replace 故障、重试替换与无重复模拟断言均存在。
- 测试提交：`1205f0b7ca97697623c5d9792637ac9790e1a9a5`。
- `Checkpoint POSIX dir_fd prototype` push workflow Run `48997933912`：completed / success；POSIX Ubuntu 与 macOS 测试、Windows latest 与 Windows 2022 HANDLE 测试均成功。
- `Robot Servo FRACAS and Taxonomy Validation` push workflow Run `48997933899`：completed / success；正式 checkpoint regression suite、completed-checkpoint resume smoke test、schema validation 与其余验证步骤均成功。
- 正式回归步骤 `Test resumable thermal profile bootstrap replicate cache and checkpoint` success；`Smoke-test resuming completed bootstrap precision checkpoint` success。
- 本地未执行 pytest/unittest；测试通过依据为上述 GitHub Actions CI。
- 本地未执行 pytest/unittest。

## 下一步

后续若继续扩展 checkpoint 与输出的关联保证，应先确定消费者的审计需求，再设计可恢复的单文件身份字段或发布协议；避免未经需求确认直接引入双文件 manifest。
