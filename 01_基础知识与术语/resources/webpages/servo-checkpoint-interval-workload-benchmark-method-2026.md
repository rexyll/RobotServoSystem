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
