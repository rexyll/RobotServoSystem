# 56.292 — checkpoint 全量快照写入放大与性能测量方案审查

**状态：** COMPLETED（保存触发频率、全量快照工作量、已有性能证据与后续测量设计审查）；本轮仅新增审查记录，未修改生产代码、测试、Schema、基准脚本或 CI。

## 审查基线与范围

审查基线：`main`，提交 `997191991be85b83152923aa4035d63329388781`。

检查内容：
- precision CLI 的 checkpoint 初始化、progress callback、异常保存、完成保存；
- `_save_checkpoint_atomic()` 的完整性摘要、JSON 序列化、临时文件写入、文件同步、原子替换和目录同步；
- checkpoint 回归测试覆盖；
- 已有 fsync 基准脚本、历史观测数据和 CSV 模板。

本轮区分三类成本：缓存计算成本、checkpoint 全量快照生成/写入成本、底层文件/目录同步调用成本。它们不能用单一的 `elapsed_seconds` 或一次 fsync 延迟互相替代。

## 代码事实

### 1. 保存间隔按新完成的 replicate attempt 计数

CLI 参数 `--checkpoint-every-replicates` 允许 1 至 100，默认值为 5。启用 checkpoint 后：
- 加载或创建 checkpoint 后，assessment 开始前先保存一次 `IN_PROGRESS` 状态；
- incremental calibrator 每追加一条新 attempt record、更新 RNG state 后调用 progress callback；
- CLI 的 callback counter 对每次回调加一，达到 interval 后保存 checkpoint 并将 counter 清零；
- assessment 成功后，再将 checkpoint 标记为 `COMPLETED` 并保存一次；
- assessment 抛出异常时，异常处理路径尝试保存当前 cache 状态后重新抛出异常。

interval 统计的是本次 CLI invocation 中真正新完成并触发 callback 的 attempt 数，不是 schedule 的 B 值之和、请求的 replicate 数之和，也不是 profile point 数。已缓存而复用的 attempt 不会再次产生 attempt append callback。

在完整成功且中间保存均成功的正常路径中，设本次调用触发的新增 attempt 回调数为 N、保存间隔为 k，则：

`checkpoint_write_count = 2 + floor(N / k)`

其中 2 次分别是启动时的 `IN_PROGRESS` 保存和结束时的 `COMPLETED` 保存；`floor(N/k)` 是中间进度保存次数。N=0 时仍有两次保存，例如完整 checkpoint 的重试可能不需要重新模拟 replicate，但仍会在开始和完成时各写一次。

若进程被 SIGKILL 或机器断电，Python 异常处理不会执行；距离上一次成功持久化之后，最多可能有 k 条刚完成的 attempt 尚未进入 durable checkpoint。若周期性保存过程中失败，旧快照仍可能是最后一个完整提交，损失窗口同样需要按最近一次成功原子替换/同步来计算，而不能只看 callback counter。

### 2. 每次保存都重新处理完整 checkpoint

`_save_checkpoint_atomic()` 当前执行的工作包括：

1. 将 checkpoint 的 durability policy 更新到当前对象；
2. 浅复制顶层 checkpoint 并移除旧 `integrity_sha256`；
3. 对完整对象执行 canonical JSON 编码（排序 key、紧凑分隔符、拒绝 NaN），再计算 SHA-256；
4. 将新的摘要写回 checkpoint；
5. 对完整 checkpoint 执行 pretty JSON 序列化；
6. POSIX dir_fd 路径将完整 JSON 字符串编码为 UTF-8 bytes；
7. 将完整 payload 写入同目录临时文件，执行文件同步；
8. 关闭临时文件，检查目标身份并执行原子 replace；
9. 同步父目录，并再次验证父目录身份。

因此每次进度保存都不是只写新增 attempt 的增量日志，而是重新计算整个 checkpoint 的 integrity digest、完整渲染 JSON、写出整个文件，并执行文件/目录同步。checkpoint 越大，单次保存所需的 CPU、内存临时对象、文件写入字节数和持久化等待就越大。

在 POSIX dir_fd 实现中，canonical 摘要与 pretty JSON 是两次完整序列化处理；随后 UTF-8 encode 还会创建完整 payload bytes。此处不是三次磁盘写入，但会重复遍历数据并产生阶段性内存开销。文件写入通过循环处理可能出现的部分 write。

### 3. 全量快照会造成重复写入放大

设第 j 次 checkpoint 保存时完整 JSON 文件大小为 S_j，则本次 CLI invocation 中 checkpoint 文件 payload 的累计写入字节数近似为：

`B_total = Σ S_j`

而不是仅等于最终 checkpoint 文件大小。原子保存每次都新建完整临时文件，再以 replace 替换旧 checkpoint。

若仅作为简化模型，假设缓存随新增 attempt 近似线性增长，即 checkpoint 大小可写成 `S(n)=S0 + a·n`，每 k 条新 attempt 保存一次，则在 N 增长期间的累计文件写入量近似按 `O(N²/k)` 增长（另有初始快照、结束快照和固定元数据成本）。这个模型用于说明全量快照的重复写入机制，不是实际测得的复杂度曲线；profile point 数、每条 attempt JSON 大小、observed fit payload 和 schedule 的实际访问重叠都会影响真实增长形态。

降低 k 会增加保存次数及重复写入总量，但缩短异常/断电时未持久化进度窗口；提高 k 则减少保存次数，同时扩大可能重放的工作量。这是持久性频率与存储/同步开销之间的权衡，不应只以“checkpoint 次数最少”为优化目标。

### 4. 现有指标与测试的覆盖边界

当前结果与 checkpoint metadata 已能提供：
- `checkpoint_write_count`、`checkpoint_every_new_replicates`、`cache_entries`、`resume_count`；
- cache entries、保留的 attempt records、observed fit payload 数；
- replicate/cache hit、partial hit、full hit、optimizer work reuse 计数；
- 单个 calibration run 的 `elapsed_seconds`。

但目前没有看到生产结果分别记录 checkpoint JSON 字节数、canonical integrity hash 时间、pretty JSON/render/encode 时间、完整 save wall time、load/validation wall time、累计 snapshot bytes 或 save time 占整个 CLI 时间的比例。单个 calibration 的 elapsed_seconds 不应被当作 checkpoint I/O 延迟。

checkpoint 测试文件包含 109 个测试方法，重点覆盖 cache 复用、schedule 扩展、attempt/RNG 快照、原子替换、文件/目录同步故障、异常恢复、进程终止、锁和 schema 校验。没有发现以 checkpoint payload 大小、entry 数或保存频率为变量的性能回归基线。正确性与故障注入覆盖较丰富，但不能据此推导性能无退化。

### 5. 已有 fsync 基准不能代表完整 checkpoint 保存

项目已有 `benchmark_servo_checkpoint_durability.py`，并由 macOS checkpoint workflow 执行和上传 artifact。该基准在临时目录内对固定 4 KiB payload，分别测量：
- 文件写入之后，单次 `os.fsync` 或 `fcntl.F_FULLFSYNC` 调用；
- `os.replace` 之后，父目录上的单次同步调用。

它按轮次交错两种策略，执行预热并报告 p50/p95/p99、均值、最小值、最大值。它**不**计时 checkpoint 的 canonical SHA-256、JSON pretty serialization、完整 payload encode/write、加载/JSON parse/cache validation，也不改变 checkpoint 大小或缓存条目数。因此不能把它的测量称为“完整 checkpoint 保存耗时”。

现有观测文件 `servo-checkpoint-durability-benchmark-run-227.json` 的运行环境为 macOS 26.7.2、arm64、Python 3.15.2，采集时间为 2026-12-10。每个策略/操作各 100 个样本。该次 runner 的观察值：

| 操作 | 策略 | mean | p50 | p95 | p99 |
|---|---|---:|---:|---:|---:|
| 4 KiB 文件同步 | os-fsync | 197.342 µs | 173.833 µs | 370.106 µs | 455.805 µs |
| 父目录同步 | os-fsync | 4.115 µs | 2.875 µs | 8.509 µs | 17.065 µs |
| 4 KiB 文件同步 | macos-fullfsync | 1102.573 µs | 1011.458 µs | 1673.219 µs | 2674.523 µs |
| 父目录同步 | macos-fullfsync | 1047.751 µs | 880.938 µs | 1943.271 µs | 3630.627 µs |

这些数字只描述该次 GitHub-hosted macOS runner 的固定 4 KiB syscall 微基准。数据文件明确注明没有记录存储设备身份，也不模拟断电，不能推广到用户设备或真实 SSD 的写入性能/持久性。

项目已有 cache efficiency 和 checkpoint run CSV 模板，包含缓存复用指标、checkpoint_write_count 和 resume_count；但没有提供完整快照累计写入字节数及 save/load 分阶段时延字段。

## 后续完整 checkpoint 性能测量方案

建议将性能观测分成两层，避免把 durability syscall 的微基准误当作 checkpoint 端到端基准。

### A. 完整快照规模扫描

用确定性、schema-valid 的 synthetic replicate cache 构造多档 checkpoint，至少记录：
- cache entry 数；
- attempt records 总数、每条 entry 的 attempt 数分布；
- observed fit payload 数；
- 最终 JSON 字节数；
- integrity digest + JSON render/encode 时间；
- 单次完整 save wall time；
- 单次 load、JSON parse、integrity check 和 cache validation wall time。

规模档位应覆盖空 cache、小型典型 cache、中型 cache、大型 cache；档位和单条 attempt 长度应依据真实 synthetic precision run 的观测分布选取，不应只用任意超大 JSON 字符串替代有效 checkpoint。每个档位使用相同的逻辑内容和环境，重复采样并记录 p50/p95/p99。测试样本需包含可恢复的有效 RNG state，避免只测到 JSON 序列化而没有覆盖真实 validator。

### B. 保存频率与端到端工作负载扫描

对固定 input、seed、schedule、软件版本和 checkpoint 初始状态，比较 `checkpoint_every_replicates` = 1、5、20、50、100 的运行：
- 总新增 attempt callback 数 N；
- 实际 checkpoint_write_count；
- 每次保存时的完整 JSON 字节数；
- 累计 snapshot bytes（各次保存的完整文件大小之和）；
- 最终 checkpoint 文件大小；
- 总运行时间、bootstrap 计算时间、checkpoint save 累计时间；
- crash/restart 后重放的 attempt 数量。

同时保留无 checkpoint 的同一 workload 作为计算基线，但不要将其与持久化模式的可靠性保证混为一谈。每档至少先做预热，再进行足够重复运行；若要报告 p99，建议每档收集至少 100 个有效样本，并保留单次原始数据。不同 OS、runner、文件系统、durability mode 必须分组报告。

推荐派生指标：
- `save_time_fraction = checkpoint_save_wall_time / total_cli_wall_time`；
- `snapshot_write_bytes_total = Σ checkpoint_file_size_after_each_save`；
- `snapshot_rewrite_factor = snapshot_write_bytes_total / max(1, logical_new_cache_json_bytes)`。该指标是应用层完整快照重写因子，不是 SSD/NAND 层的设备写放大；
- `recovery_replay_attempts`：故障恢复后重新计算的 attempt 数；
- `load_validation_time`：从 checkpoint 文件打开到 cache validator 完成的时间。

save wall time 应用一个总括计时器覆盖完整 `_save_checkpoint_atomic()`；如需分解 digest、render/encode、payload write、file sync、replace、directory sync，则在独立 benchmark harness 中通过轻量计时包装测量，并确认包装没有改变系统调用顺序或持久化语义。原有 4 KiB fsync 微基准继续单独保留，用于解释同步调用成本，而不是替代完整测量。

### C. 控制变量与结果解释

- 固定 Python 版本、源码 commit、输入数据、seed、初始 checkpoint 内容、文件系统/存储身份和 durability mode。
- 记录 runner 型号、OS、文件系统、挂载选项（可取得时）、临时目录实际落盘位置、Python 版本和 commit SHA。
- 隔离 benchmark 目录；同一时段避免并行 CI job 和后台负载污染样本。
- 区分首次创建与已有 checkpoint replace；区分全新 cache、缓存部分命中、完整命中和 completed checkpoint retry。
- 不把 GitHub-hosted runner 的微秒数当作用户部署环境的 SLA；对耐久性策略的比较仍需保留对应策略的语义边界。
- 先获取基线和规模曲线，再讨论增量日志、分片、压缩、延迟保存或分级 durability；任何方案都需要重新验证崩溃恢复、原子提交和 schema/version 兼容性。

## 结论

当前 checkpoint 的保存间隔具有明确语义：按新增 attempt callback 计数，达到 k 后保存；正常成功路径另有启动和完成两次保存。每次保存都会计算整个 checkpoint 的完整性摘要、重新渲染完整 JSON，并完整替换 checkpoint 文件。因此它存在可由代码直接确认的全量快照重复处理和写入放大机制。

现有项目已有固定 4 KiB 的文件/目录同步 syscall 微基准，也有 cache efficiency 与 checkpoint run 指标；但这些证据尚未回答不同缓存规模下完整 save/load 的耗时、累计快照写入字节数以及 checkpoint save 占 CLI 总耗时的比例。109 个 checkpoint 测试方法主要证明正确性与故障恢复，不是性能基线。

目前没有端到端测量数据证明全量快照已成为实际瓶颈。因此本轮结论是**存在结构性的全量快照成本，实际性能影响待量化**，而不是宣布性能退化或立即更换 checkpoint 架构。

## 建议与未实施事项

1. 保持现有持久化与恢复协议不变，先建立完整 checkpoint save/load benchmark。
2. 将现有 4 KiB fsync syscall 数据与完整 snapshot 基准分开呈现，避免混淆同步成本和 JSON/缓存处理成本。
3. 对 checkpoint interval 做 1/5/20/50/100 的恢复工作量与写入成本对照，使用同一输入与固定初始状态。
4. 新增指标应优先放入独立 benchmark 输出或可选 telemetry；避免未经评估就增加生产 checkpoint schema 的字段。
5. 只有当实测显示 save/load 占比或累计写入字节数达到项目可接受阈值之外，再单独评估分片或增量日志设计。
6. 本轮不修改生产代码、测试、Schema、基准脚本、模板或 CI。

## 验证与影响边界

- 回读 precision CLI 的 callback 计数、启动保存、周期保存、异常保存和完成保存代码。
- 回读 checkpoint 原子保存函数，确认完整性摘要、JSON 序列化、临时文件写入、文件同步、replace 和目录同步的顺序。
- 回读 checkpoint 回归测试（109 个测试方法）、现有 fsync benchmark 脚本、run-227 原始观测 JSON 和相关 CSV 模板。
- 本轮仅新增审查记录；没有执行 benchmark、修改代码或运行测试，也没有触发 CI。
