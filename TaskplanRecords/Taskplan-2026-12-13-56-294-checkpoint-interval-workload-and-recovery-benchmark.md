# 56.294 — checkpoint 保存间隔与端到端工作负载及恢复对照

**状态：** COMPLETED（完整 CLI workload、interval 保存字节数、控制中断恢复、CI 验证与数据归档完成）。

## 审查范围与固定条件

在固定 synthetic precision input、run-definition、seed、schedule、源码版本和 runner 环境下比较：
- `--checkpoint-every-replicates` = 1、5、20、50、100；
- 每个 interval 一次全新的完整 precision CLI workload；
- 每个 interval 一次控制中断后从 durable checkpoint 恢复到 COMPLETED 的 workload。

本轮没有修改生产算法、checkpoint schema/version、缓存 key 或恢复协议。通过 benchmark harness 包装生产 `_save_checkpoint_atomic()` 记录每次成功完整快照的实际文件大小和 wall time，包装生产 `_simulate_runs()` 计数，并将模拟次数与最终 attempt_records 总数交叉核对。

## 新增文件

- `01_基础知识与术语/resources/tools/benchmark_servo_checkpoint_intervals.py`
- `01_基础知识与术语/resources/tools/test_servo_checkpoint_interval_benchmark.py`
- `01_基础知识与术语/resources/templates/servo-checkpoint-interval-workload-template.csv`
- `01_基础知识与术语/resources/webpages/servo-checkpoint-interval-workload-benchmark-method-2026.md`
- `01_基础知识与术语/resources/datasets/servo-checkpoint-interval-workload-ci-2026-12-13.csv`

CI 增加 interval helper tests、五种 interval 的完整/恢复扫描，以及 JSON artifact 上传。

## 最终 CI 验证

测试代码基线：`7e841d51a6130ac0379b5fae8ed65a9f75b9b98a`。

- workflow run：`49010175095`
- [GitHub Actions run](https://github.com/rexyll/RobotServoSystem/actions/runs/49010175095)
- artifact：`servo-checkpoint-interval-benchmark`
- artifact ID：`16631473528`
- artifact 大小：3,666 bytes

所有 jobs：
- Linux `validate`：success；
- macOS checkpoint directory fsync portability：success；
- Windows dir_fd capability probe：success。

Linux `validate` 中完整 checkpoint suite、snapshot benchmark helpers、snapshot scale benchmark、interval benchmark helpers、interval end-to-end workload/recovery、CLI persistence smoke、schema check、cache metrics assertion 和 completed-checkpoint resume smoke 全部成功。

interval artifact 对应的 benchmark commit：`7e841d51a6130ac0379b5fae8ed65a9f75b9b98a`。
源码 fingerprint：`48f8dc9289c027029fc22945edb93ae121eb14c6c7b2b1e5ee944ab77213c12b`。
run-definition fingerprint：`7daef22591680b16dc6c60442ab68d9472a943fc09b32a90cd2699c7ef37eb77`。

## 测量环境与工作量

- runner：`ubuntu-latest`；
- 平台：Linux x86_64，`Linux-7.0.0-1020-azure`；
- Python：CPython 3.15.2；
- durability：`os-fsync`（CLI 默认）；
- storage identity：未采集，不能推断磁盘型号/控制器；
- 每种 interval 各 1 次完整 workload 和 1 次恢复 workload，属于单样本探索性比较。

所有完整运行均完成 4/4 个配置，缓存有 8 个条目，共保留 176 个 attempt records，实际调用 `_simulate_runs` 176 次。指标中 bootstrap replicates requested=336、reused=160、computed=176。

所有完整运行的最终 checkpoint 文件大小一致：169,345 bytes；总体状态均为 `MAX_BOOTSTRAP_REPLICATES_REACHED_WITHOUT_PRECISION_TARGET`。该状态表示 workload 完整执行，但预设 precision stopping heuristic 没有达成；不是 CLI/checkpoint 运行失败，也不代表合成数据以外的物理精度判断。

## 完整 workload 结果

| Interval | CLI wall time | Save 次数 | Save 累计耗时 | Save 时间占 CLI | 累计快照写入 | 最终 checkpoint |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2,533.853 ms | 178 | 312.772 ms | 12.34% | 17,296,897 B | 169,345 B |
| 5 | 2,262.750 ms | 37 | 69.839 ms | 3.09% | 3,581,533 B | 169,345 B |
| 20 | 2,201.124 ms | 10 | 18.712 ms | 0.85% | 914,427 B | 169,345 B |
| 50 | 2,190.459 ms | 5 | 9.466 ms | 0.43% | 494,762 B | 169,345 B |
| 100 | 2,246.616 ms | 3 | 5.438 ms | 0.24% | 273,460 B | 169,345 B |

保存次数与代码规则一致：

`W = 2 + floor(176 / interval)`

这里 2 次是开始 `IN_PROGRESS` 保存和结束 `COMPLETED` 保存，其余为每 interval 条新增 progress callback 的周期保存。

Interval 从 1 提高到 100：
- checkpoint save 次数从 178 降为 3；
- 完整快照累计写入从 17,296,897 B 降为 273,460 B，下降约 98.42%；
- save 累计耗时从 312.772 ms 降为 5.438 ms，下降约 98.26%；
- 最终 checkpoint 文件大小及实际模拟次数不变。

CLI 总耗时并非严格随 interval 单调变化：本次 interval=50 为 2,190.459 ms，interval=100 为 2,246.616 ms。由于每档只有一个样本，数十毫秒差异不能视为稳定性能排序；本结果更有把握支持的是保存次数、累计快照字节和 save wall time 的下降趋势，而不是选择某个 interval 的通用最优值。

## 控制中断与恢复结果

中断注入点位于当前 attempt 已追加到内存缓存之后、CLI checkpoint persistence callback 执行之前。每个 interval 的第 interval 条 callback 已完成周期保存，第 interval+1 条 attempt 在内存里可见但尚未持久化，然后通过 BaseException 绕过普通 CLI Exception 保存分支。

| Interval | 中断时 durable attempts | 内存 attempts | 未提交 attempts | Durable checkpoint | 恢复 CLI time | 恢复期模拟次数 | 真正 replay 的未提交数 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 2 | 1 | 15,969 B | 2,480.217 ms | 175 | 1 |
| 5 | 5 | 6 | 1 | 17,103 B | 2,192.878 ms | 171 | 1 |
| 20 | 20 | 21 | 1 | 21,299 B | 1,968.042 ms | 156 | 1 |
| 50 | 50 | 51 | 1 | 59,456 B | 1,579.869 ms | 126 | 1 |
| 100 | 100 | 101 | 1 | 103,235 B | 968.536 ms | 76 | 1 |

每档 crash 前都有 2 次成功保存（初始化 + 第一次周期保存）。crash 前阶段与恢复阶段的累计写入字节数分别记录在 CSV：
- Interval=1：16,849 B + 17,296,017 B；
- Interval=5：17,983 B + 3,580,653 B；
- Interval=20：22,179 B + 913,547 B；
- Interval=50：60,336 B + 493,882 B；
- Interval=100：104,115 B + 272,580 B。

恢复阶段的模拟次数包括**一条未提交 attempt 的重放**以及恢复后全部剩余工作，不能把 175、171、156、126、76 全部解释为 replay。每档都将恢复阶段新增 attempt_records 数与实际模拟次数交叉核对，二者相同；恢复后 checkpoint 状态均为 COMPLETED，resume_count=1。

本轮中断使用 Python BaseException 控制触发，目的是精确测量 durable checkpoint 边界。它不是 OS SIGKILL、内核崩溃或断电实验；进程级 SIGKILL/锁释放仍由已有 checkpoint 回归测试覆盖。

## 结论与工程判断

1. interval 增大显著减少全量 checkpoint 快照写入次数、累计写入字节数和 save wall time；该成本权衡由真实生产 CLI checkpoint 保存函数测量，而非只根据公式推算。
2. 在同一个 synthetic workload 上，所有 interval 完成相同的 176 次模拟并生成相同大小的最终 checkpoint，没有观察到因 interval 变化导致计算内容或 cache 工作量变化。
3. 恢复场景证明未提交 attempt 被重新计算；本轮特意将中断放在周期保存完成后立即产生一条新 attempt，因此五档都测得 1 条 replay。它没有测到每个 interval 可能存在的最大损失窗口。
4. 代码规则在 interval=k 时，每 k 条 callback 成功后保存；若在第 k 条 attempt 已完成但保存尚未提交时发生中断，理论上该轮可有最多 k 条刚完成 attempt 尚未进入 durable checkpoint。本次受控中断场景在保存后只前进 1 条，不能据此声称所有 k 都只可能损失 1 条。
5. 单次 synthetic CI workload 的总 CLI wall time受 runner 抖动影响，不能用于定义生产 SLA 或全局推荐 interval。保存成本下降趋势比总 wall time 的小幅差异更可靠。

## 未实施事项与下一步

- 不更改默认 interval（5）或持久化协议。当前证据不足以把某个 interval 提升为普适默认值。
- 如需制定 interval 策略，应先定义允许的最大未提交工作损失，再按生产数据量、checkpoint 频率和存储持久性要求选择。
- 后续可做至少 100 次样本的多轮测量，并把中断点扩展到 interval 周期的不同位置，直接测量 1 到 k 条未持久化 attempt 的恢复行为。
- 本轮仅新增 benchmark、tests、method、CSV template、CI job 和数据集；生产算法、checkpoint schema/version、cache identity 与恢复逻辑均未修改。
- 本轮 CI 已通过；无物理电机、HIL 或断电持久性验证。

## 数据来源

- GitHub Actions run：`49010175095`
- Artifact：`servo-checkpoint-interval-benchmark`（ID `16631473528`）
- 数据文件：`01_基础知识与术语/resources/datasets/servo-checkpoint-interval-workload-ci-2026-12-13.csv`
- benchmark script：`01_基础知识与术语/resources/tools/benchmark_servo_checkpoint_intervals.py`
