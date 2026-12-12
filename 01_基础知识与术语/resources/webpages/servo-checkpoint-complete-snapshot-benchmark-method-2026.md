# 完整 checkpoint 快照保存与恢复基准方法

## 目的

benchmark_servo_checkpoint_snapshots.py 使用生产 checkpoint 的保存和加载函数，测量不同缓存规模下的完整快照成本。它不执行 bootstrap 仿真，不修改 checkpoint schema，也不证明真实存储设备的断电持久性。

## 运行方式

在仓库根目录运行：

~~~bash
python "01_基础知识与术语/resources/tools/benchmark_servo_checkpoint_snapshots.py" \
  --entry-counts 0,1,8,32 \
  --attempt-counts 20,100,500 \
  --sample-count 5 \
  --warmup-count 1 \
  --durability-mode os-fsync \
  --output /tmp/servo-checkpoint-snapshot-benchmark.json
~~~

默认输入是仓库提供的 synthetic precision case。也可通过 --case 指定另一个有效 precision run 定义。缓存内容由基准工具确定性生成，并经生产 _checkpoint_replicate_cache() 校验，再通过生产 checkpoint 原子保存/加载函数执行测量。

## 测量口径

- canonical_integrity_digest：仅完整 checkpoint 的 canonical SHA-256 计算时间。
- pretty_json_render_and_utf8_encode：完整 pretty JSON 序列化与 UTF-8 编码时间。
- complete_atomic_checkpoint_save：生产 _save_checkpoint_atomic() POSIX dir_fd 全流程，包括摘要、序列化、临时文件写入、文件同步、原子替换和父目录同步；基准场景期间持有生产 checkpoint sidecar flock，锁获取时间不计入单次保存样本。
- checkpoint_load_parse_integrity_and_cache_validation：生产 _load_or_create_checkpoint() 使用 pinned parent directory descriptor 执行的全流程，包括文件读取、JSON parse、摘要/环境/源码/运行定义校验及全量 cache validator。
- measured_full_snapshot_write_bytes：每次测量保存的 checkpoint 完整文件大小之和；不包含预热和基线初始化保存。
- snapshot_rewrite_factor_vs_cache_json：累计快照写入字节数除以逻辑 cache JSON 字节数，仅为应用层快照重写因子，不代表 SSD/NAND 设备写入放大；无 cache entry 时记为 null，不计算此比率。

摘要/序列化阶段时间是完整 save 中的子集，不能再加到完整 save 时间上。save 与 load 时间分别报告；不要合并为一个未定义的 checkpoint latency。

## 对照设计

建议先使用默认 entry-count 与 attempt-count 矩阵建立规模曲线，再通过固定输入、源码 commit、平台和 durability mode 比较不同运行。每个场景默认 1 次预热和 5 次有效样本。用于 p99 的正式观测建议至少 100 个有效样本；样本较少时只作为探索性数据。

如需评估 checkpoint interval（1/5/20/50/100），需另设真实 CLI workload 扫描，记录新增 attempt 数、实际 checkpoint_write_count、每次快照完整字节数、累计 snapshot bytes、save wall time、整个 CLI wall time，以及 crash/restart 后重放的 attempt 数。当前基准脚本测量固定快照尺寸下的 save/load，不替代该 interval workload 测试。

## 环境和限制

输出记录 Python/OS/架构、git commit（CI 环境可通过 GITHUB_SHA 提供）、checkpoint run-definition fingerprint、source-code fingerprint、临时目录设备号、文件系统 fragment size（平台支持时）和 durability mode。设备型号/控制器/文件系统完整身份不一定可取得，不能猜测补齐。

基准要求 POSIX flock 和 dir_fd 支持，以匹配当前生产 CLI 在 POSIX 系统中的 checkpoint 路径。synthetic cache 使用结构有效的 fit、attempt、RNG state payload，但不来自热模型优化器实际运行；基准用于隔离 JSON、摘要、写入、同步和校验成本。临时目录的测量只描述当前 runner/机器和文件系统。它不模拟掉电，也不能证明设备缓存刷新成功。

原有 4 KiB fsync/F_FULLFSYNC 微基准继续单独报告，用于观察同步调用；它不能代替完整 checkpoint 快照基准。
