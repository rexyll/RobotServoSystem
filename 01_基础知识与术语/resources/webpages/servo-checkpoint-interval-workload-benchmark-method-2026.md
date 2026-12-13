# Checkpoint 保存间隔端到端工作负载基准方法

## 目的

benchmark_servo_checkpoint_intervals.py 在固定 synthetic precision case 上运行实际 precision CLI，对比 checkpoint 每完成 1、5、20、50、100 条新 replicate attempt 保存一次时的端到端成本和恢复行为。

## 运行方式

~~~bash
python "01_基础知识与术语/resources/tools/benchmark_servo_checkpoint_intervals.py" \
  --intervals 1,5,20,50,100 \
  --output /tmp/servo-checkpoint-interval-benchmark.json
~~~

基准对每个 interval 执行一次全新完整 CLI workload，并额外执行一次控制中断/恢复 workload。checkpoint 保存拦截器调用生产 _save_checkpoint_atomic()；模拟次数计数器包装生产 _simulate_runs()，并与最终持久化 attempt_records 对照。

## 指标口径

- total_cli_wall_time_ms：包围一次真实 precision CLI main() 调用，包括启动、计算、checkpoint、最终结果输出。
- checkpoint_write_count：每次成功调用生产 checkpoint save 函数计一次，包含启动、周期和完成保存。
- checkpoint_save_wall_time_ms：所有完整生产 save 调用的耗时总和，不包括计算与输出时间。
- snapshot_write_bytes_total：每次 save 成功后实际 checkpoint 文件大小之和，近似应用层完整快照累计写入字节数。
- final_checkpoint_file_bytes：最终完整 checkpoint 文件大小。
- simulated_replicates：生产 _simulate_runs 调用次数，并与持久化 attempt_records 数量交叉核对。
- uncommitted_attempt_records：受控中断瞬间内存缓存 attempt 总数减去磁盘 durable checkpoint attempt 总数。
- recovery_simulations：恢复阶段生产 _simulate_runs 总次数；包括未提交 attempt 的重放和恢复后剩余全部工作。
- uncommitted_attempts_replayed：受控中断时未提交 attempt 数。本基准在完成一次间隔保存后再执行一个 attempt 并立即中断，预期每个 interval 恰好重放 1 条。

不要将 recovery_simulations 全部解释为 replay；其中一部分是此前尚未计算的剩余工作。checkpoint 保存字节数是应用层的快照重写，不等于设备/NAND 物理写放大。

## 中断模型

恢复场景在第 interval+1 条 attempt 已追加到内存缓存、且尚未调用 CLI 的 checkpoint persistence callback 时抛出 BaseException。第 interval 条 attempt 已触发一次周期保存，因此磁盘 checkpoint 保留 interval 条，内存多出 1 条。它绕过 CLI 的普通 Exception 保存分支，留下最近一次成功保存的 checkpoint，再启动 CLI 恢复。该方法验证 durable checkpoint 的恢复边界和未提交 attempt 重放；它不是操作系统 SIGKILL、内核崩溃或断电测试。文件锁会通过 Python finally 清理释放，不模拟进程被强制终止时的锁释放行为；独立的进程级 SIGKILL 测试继续提供该项覆盖。

## 限制和解释

- 每个 interval 默认只运行一次完整 workload 和一次恢复 workload，结果是单次观测而非统计性能分布。
- workload 使用仓库 synthetic thermal precision input；不是实测电机热数据。
- 运行结果受 runner、操作系统、临时文件系统和 CPU 负载影响，不构成用户设备 SLA。
- 固定 workload 的配置顺序、seed、输入和源码指纹必须保持一致。
- interval 扫描测量保存频率/端到端运行成本；固定快照尺寸 benchmark 则测量缓存规模对 save/load 成本的影响。两组结果应单独分析。

## 56.295 最大未持久化窗口补充实验

除 56.294 的“完成一个 interval 保存后再多执行一条 attempt”对照外，本轮新增严格的最大窗口注入：对每个 interval=k，在第 k 条 progress callback 已把 attempt 放入 updated cache、但尚未调用 CLI 的 _persist_progress callback 时抛出 BaseException。这样第 1..k 条 attempt 都位于内存中，而磁盘文件仍为最近一次已提交 checkpoint。该实验专门定位周期保存前的窗口，不是把中断放在第 k 次保存之后。

### 最大窗口恢复数据（Run 49059849031）

| interval k | durable attempts | memory attempts | unsaved attempts | recovery simulations | true unsaved replay | prior unexecuted work | recovery saves | recovery snapshot bytes | recovery CLI ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 1 | 1 | 176 | 1 | 175 | 178 | 17,296,897 | 1535.479811 |
| 5 | 0 | 5 | 5 | 176 | 5 | 171 | 37 | 3,581,533 | 1333.516672 |
| 20 | 0 | 20 | 20 | 176 | 20 | 156 | 10 | 914,427 | 1290.263358 |
| 50 | 0 | 50 | 50 | 176 | 50 | 126 | 5 | 494,762 | 1290.680305 |
| 100 | 0 | 100 | 100 | 176 | 100 | 76 | 3 | 273,460 | 1286.585536 |

五档中断时磁盘 checkpoint 均为 IN_PROGRESS、880 bytes，包含 0 条 attempts；每档在中断前仅成功执行一次初始化 checkpoint save。恢复后均达到 COMPLETED，保留 176 条 attempt records，resume_count=1。恢复阶段一共执行 176 次模拟并新增 176 条 records；其中只有 k 条是对中断前已计算但未持久化数据的重放，其余 176-k 条是在中断前尚未执行的工作，不能把 176 全部称为 replay。

### 完整缓存一致性判定

不中断完整 workload 的规范化 replicate-cache SHA-256 为：

536602d52e103c857b2693ba79a571131540701aff387461c97180857aec4295

五档恢复后的摘要完全相同，全部 matches_uninterrupted_attempt_records=true。当前 digest helper 对整个 replicate_cache 对象按排序 key 的紧凑 JSON 序列化后计算 SHA-256，覆盖 cache entry 元数据、attempt_records、RNG state 和 observed-fit payload；它不是仅对 attempt_records 数组做哈希。该比对支持本次固定 synthetic workload 的恢复后缓存状态与不中断基线一致，不构成任意输入/平台的数学证明。

### 原子保存失败边界补充

正式 checkpoint suite 新增 partial temporary-file write fault：向临时文件成功写入 17 bytes 后，下一次 write 注入 EIO。测试确认旧 checkpoint 原字节保持不变、临时文件被清理、旧 checkpoint 可再次读取，且 lock 范围内的恢复元数据一致。最新 Linux suite 110/110 通过。

结合既有测试，故障结果应按 replace 是否完成区分：

- temp partial write / temp file fsync / temp close / replace 失败：replace 尚未提交，旧 checkpoint 应保留；临时文件按 finally 路径清理（清理本身失败时可能残留并需人工处理）。
- replace 已成功、随后 parent directory fsync 失败：新 checkpoint basename 已可见，但目录项在崩溃后的持久性未确认。异常并不代表“未提交”，不得盲目重试或覆盖，必须先重新读取并校验目标 checkpoint。
- 本轮新增 partial-write 测试没有改变生产保存协议；interval benchmark 使用 BaseException 只模拟应用层 callback 中断，不代表内核崩溃、硬断电或存储设备掉电。

### CI 与边界

- GitHub Actions Run 49059849031：Linux validate、macOS checkpoint directory fsync portability、Windows dir_fd capability probe 三个 jobs 均 success。
- interval artifact ID：16653740829；测试 head commit：ccacdb84414d5ea86957a5db1460ac6095f3f773。
- Linux suite：110 checkpoint tests；interval helper tests：7 tests；benchmark 五档完整 workload、先前单条未提交恢复、最大窗口恢复全部成功。
- 环境为 ubuntu-latest / Linux x86_64 / CPython 3.15.2 / /tmp 临时目录 / os-fsync。磁盘设备型号未采集。
- 结果来自一组 synthetic thermal precision input，每个 interval 单样本；不是电机实测、硬件 HIL、真实 OS power loss 或用户存储设备持久性认证。
