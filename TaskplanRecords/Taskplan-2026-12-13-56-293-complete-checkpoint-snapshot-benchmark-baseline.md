# 56.293 — 完整 checkpoint 快照保存与恢复基准建立

**状态：** COMPLETED（基准工具、单元测试、CI 运行、完整快照测量与数据归档完成）。

## 基线与实现

基于 main 上的 checkpoint v2 实现建立独立 benchmark，不修改生产 checkpoint 格式和恢复协议。

新增文件：
- `01_基础知识与术语/resources/tools/benchmark_servo_checkpoint_snapshots.py`
- `01_基础知识与术语/resources/tools/test_servo_checkpoint_snapshot_benchmark.py`
- `01_基础知识与术语/resources/webpages/servo-checkpoint-complete-snapshot-benchmark-method-2026.md`
- `01_基础知识与术语/resources/templates/servo-checkpoint-snapshot-benchmark-template.csv`
- `01_基础知识与术语/resources/datasets/servo-checkpoint-snapshot-benchmark-ci-2026-12-13.csv`

基准工具使用确定性 synthetic cache，生成包含 observed fit、attempt records 和可恢复 RNG state 的 checkpoint 条目，并通过生产 `_checkpoint_replicate_cache()` validator。保存和加载均调用生产函数。POSIX 场景使用生产 `_checkpoint_lock()`，在每个测量场景内持有 sidecar flock，并通过固定 parent-directory FD 调用 `_save_checkpoint_atomic()` 与 `_load_or_create_checkpoint()`，与 CLI 实际持久化分支对齐。

独立测量：
- canonical integrity digest；
- pretty JSON render + UTF-8 encode；
- 完整原子 checkpoint save（完整文件写入、文件同步、replace、目录同步）；
- checkpoint load、JSON parse、integrity/environment/source/run-definition 检查和全量 cache validation。

另外记录 cache payload 大小、最终 checkpoint 大小、测量保存次数、累计快照写入字节数和应用层 snapshot rewrite factor。空 cache 不计算该比率。工具输出 run-definition 与 source-code fingerprints，并记录 runner、OS、Python、durability mode、临时目录设备号和 fragment size。

CI 以小规模矩阵执行 benchmark 并上传 JSON artifact；正式规模扫描的默认命令及口径写在 benchmark method 文档中。完整保存/加载基准与既有 4 KiB fsync syscall microbenchmark 分开，不将二者混称。

## CI 验证

最终代码基线：
- commit：`6455241b2da4df5f7363aca04b1f68af08c238b6`
- workflow run：`49008456228`
- [GitHub Actions run](https://github.com/rexyll/RobotServoSystem/actions/runs/49008456228)
- artifact：`servo-checkpoint-snapshot-benchmark`，artifact ID `16631321407`

结果：
- Linux `validate` job：success；
- checkpoint 回归 suite：success；
- 新增 snapshot benchmark helper tests：success；
- 完整 checkpoint snapshot benchmark：success，结果 JSON 上传成功；
- CLI persistent-checkpoint smoke、Schema validation、cache metrics assertion、completed-checkpoint resume smoke：success；
- macOS checkpoint directory fsync portability job：success；
- Windows dir_fd capability probe job：success。

本轮最终 workflow run 所有 jobs 均 completed/success。未使用本地 clone 执行测试；测试与 benchmark 的结果来自上述 GitHub Actions 实际执行。

## 首轮 CI benchmark 数据

生成时间：`2026-12-12T18:13:38.106490Z`（UTC）。

环境：
- runner：`ubuntu-latest`；
- OS：Linux x86_64，Azure hosted runner；
- Python：CPython 3.15.2；
- durability：`os-fsync`；
- filesystem fragment size：4096 bytes；
- 每场景预热 1 次、有效样本 3 次；
- 未采集实际存储设备型号/控制器身份。

| Cache entries | Attempts/entry | Cache JSON | Checkpoint JSON | Save p50 | Load/validate p50 | 3 次全快照写入 |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 2 B | 880 B | 0.627 ms | 0.635 ms | 2,640 B |
| 1 | 20 | 10,864 B | 21,161 B | 0.797 ms | 0.981 ms | 63,483 B |
| 1 | 100 | 25,145 B | 43,602 B | 0.971 ms | 1.334 ms | 130,806 B |
| 4 | 20 | 43,511 B | 82,056 B | 1.223 ms | 1.905 ms | 246,168 B |
| 4 | 100 | 100,635 B | 171,820 B | 2.162 ms | 3.428 ms | 515,460 B |

其他阶段数据与每个场景的 p95/p99、min/max 见 CSV 和 CI JSON artifact。CSV 保存了 5 个场景的原始摘要字段；artifact 是完整结构化测量数据。

## 结果解释与限制

1. 在本次 Linux runner 上，随着缓存条目和 attempt records 增加，完整 checkpoint 文件大小、保存 p50 与加载/全量校验 p50 整体增加；这与全量快照的处理机制一致。
2. 4 entries × 100 attempts 的 checkpoint 为 171,820 bytes；每次完整保存都重写整个文件。3 次测量保存累计写入 515,460 bytes，约为 compact cache JSON payload 的 5.12 倍。该比率仅为应用层快照重写指标，不代表设备/NAND 层 write amplification。
3. 空 cache 的 rewrite factor 记为 null，因为 2-byte 空对象不是有意义的缓存体积基线。
4. 每个场景只有 3 个有效样本；本轮结果用于建立 CI smoke baseline，不适合做稳定 p95/p99、跨 runner 比较或性能 SLA。
5. 临时目录没有采集实际设备身份，benchmark 不模拟断电；不能将测量推广到用户机器或据此证明物理介质持久性。
6. 该 CI 矩阵固定了快照大小，不是 checkpoint interval 1/5/20/50/100 的端到端 workload 测试；尚未测量 interval 对总 CLI wall time 和 crash replay count 的影响。

## 结论与下一步

已建立可重复的完整 checkpoint save/load 规模基准，覆盖生产 POSIX dir_fd 保存/读取路径，并形成第一组可追溯的 CI 数据。当前小规模结果显示成本随快照规模上升，但样本量与场景范围不足以判定已有实际性能瓶颈。

下一步应增加正式测量样本数（建议每场景至少 100 次），扩充到更大 cache entry / attempt 规模，并单独设计不同 checkpoint interval 的 CLI workload 扫描。没有这些数据前，不引入增量日志、分片或持久化格式迁移。

## 变更边界

- 新增基准工具、helper 单元测试、测量方法文档、CSV 模板和 CI benchmark artifact 上传步骤。
- 不修改生产计算算法、checkpoint schema/version、缓存 key、恢复逻辑或原子保存实现。
- 本轮 CI 测试及基准成功；没有执行物理硬件、HIL 或断电持久性测试。
