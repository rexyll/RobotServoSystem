# Checkpoint 最大未持久化窗口与原子保存故障边界方法

## 输入和固定条件

- 使用项目 synthetic thermal precision input。
- 保持 case JSON、run definition、seed、schedule、源码 fingerprint 和 Python runtime 不变。
- interval 扫描为 1、5、20、50、100。
- checkpoint durability 使用 CLI 默认 os-fsync。
- benchmark 通过生产 precision CLI、生产 _save_checkpoint_atomic() 和生产 _simulate_runs() 进行观测，不复制实现逻辑。

## 最大窗口注入

每档 interval=k，在第 k 条 progress callback 内、调用 CLI checkpoint persistence callback 之前注入 BaseException。因为此前只有一次启动 IN_PROGRESS save，且周期计数尚未达到 k，磁盘 checkpoint 应保持 0 条 attempt records；内存缓存应有 k 条。实验读取磁盘文件和内存缓存并计算差额，要求等于 k。

然后使用同一 input、interval 和 checkpoint 路径重新运行真实 CLI。记录恢复期模拟次数、新增 attempt records、最终状态、resume_count 和最终 replicate_cache 的规范化 SHA-256。与未中断完整 workload 的缓存摘要比较。恢复期模拟总数包含两类：已执行但未持久化的 k 条重放，以及注入前尚未执行的 176-k 条工作。

## Atomic save 故障阶段

生产 POSIX dir_fd 保存序列为：临时文件创建 → partial write loop → 临时文件 sync → close → parent/target identity 检查 → atomic replace → parent directory sync → final path verification。

- replace 前故障应保留旧目标 checkpoint；temp cleanup 由 finally 路径执行。
- replace 成功、parent directory sync 失败时，新目标 basename 已可见，但目录项在崩溃后是否持久仍未确认。
- 如果 cleanup 本身失败，可能残留临时文件；运维记录应同时保存主故障和 cleanup 异常上下文。

## 指标定义

- durable_attempt_records：从磁盘 JSON checkpoint 实际读取到的 attempt records 总数。
- in_memory_attempt_records：中断瞬间更新缓存中的 attempt records 总数。
- uncommitted_attempt_records：二者差值。
- recovery_simulated_replicates：恢复阶段实际调用生产 _simulate_runs 的次数。
- uncommitted_attempts_replayed：在中断前已计算、但不在 durable checkpoint 的 attempt 数；不是 recovery_simulated_replicates 总数。
- replicate_cache_sha256：对整个 replicate_cache 使用 key 排序、紧凑 JSON、allow_nan=false 编码后计算 SHA-256。覆盖 entry metadata、attempt records、RNG state 和 observed-fit payload。
- snapshot_write_bytes_total：每次完整 checkpoint save 后记录实际快照文件大小并累加；仅为应用层文件长度之和，不等于物理媒体写放大。

## 结果文件和验收

- 原始 CI artifact：workflow run 49059849031，artifact ID 16653740829。
- 归档数据：resources/datasets/servo-checkpoint-max-window-recovery-56-295.csv。
- 五档要求 uncommitted_attempt_records = interval k。
- 五档恢复状态均 COMPLETED，resume_count=1。
- 最终 replicate_cache_sha256 必须与不中断 baseline 完全相等。
- 额外限制：单样本 synthetic workload，不是 SIGKILL、kernel panic、断电、HIL 或真实伺服实测。
