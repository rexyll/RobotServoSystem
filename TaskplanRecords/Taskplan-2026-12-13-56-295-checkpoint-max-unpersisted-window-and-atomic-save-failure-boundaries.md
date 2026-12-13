# 56.295 — checkpoint 最大未持久化工作窗口与原子保存故障边界

**状态：COMPLETED**

## 任务目标

验证 checkpoint interval=k 时，周期保存发生前最多有多少条已完成 attempt 尚未进入 durable checkpoint；通过生产 CLI 恢复并比较恢复后完整 replicate cache 与不中断基线。同时覆盖 atomic-save 的临时文件 partial write 故障边界。

## 本轮实施

- benchmark wrapper 新增 _run_max_window_interruption_recovery()，在第 k 条 progress callback 数据进入 updated cache 后、CLI _persist_progress 持久化 callback 执行前注入自定义 BaseException。
- 对 interval 1/5/20/50/100 分别执行一次完整 workload、原有单条未提交恢复、最大窗口恢复。
- 对整个 replicate_cache 进行规范化 JSON + SHA-256 摘要，将五档恢复缓存与不中断 workload 的摘要进行相等比较。
- interval helper tests 增加 cache digest 对 map insertion order 的稳定性和内容敏感性，以及 durable/in-memory attempt 差值测试。
- checkpoint regression suite 新增 partial temp-file write fault：第一笔 write 只写 17 bytes，第二笔 write 注入 EIO，验证旧目标字节、临时文件清理及 checkpoint 可恢复性。
- 56.294 方法文档扩展最大窗口语义；增加本轮专用 CSV、template、方法说明、流程图和研究报告；README 同步。

## 最大窗口结果

| interval k | durable attempts | memory attempts | unsaved attempts | recovery simulations | true unsaved replay | prior unexecuted work | recovery saves | recovery snapshot bytes | recovery CLI ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 1 | 1 | 176 | 1 | 175 | 178 | 17,296,897 | 1535.479811 |
| 5 | 0 | 5 | 5 | 176 | 5 | 171 | 37 | 3,581,533 | 1333.516672 |
| 20 | 0 | 20 | 20 | 176 | 20 | 156 | 10 | 914,427 | 1290.263358 |
| 50 | 0 | 50 | 50 | 176 | 50 | 126 | 5 | 494,762 | 1290.680305 |
| 100 | 0 | 100 | 100 | 176 | 100 | 76 | 3 | 273,460 | 1286.585536 |

五档 durable checkpoint 均为 IN_PROGRESS / 880 bytes / 0 attempts。恢复后均为 COMPLETED，176 attempt records，resume_count=1；五档 cache digest 均为 536602d52e103c857b2693ba79a571131540701aff387461c97180857aec4295，与不中断基线完全一致。recovery simulations 的 176 次包含 k 条未提交重放和 176-k 条此前未执行工作，不能整体称为 replay。

## 原子保存故障边界

- 新增 partial temp-write EIO 测试通过：17-byte partial write 后发生错误，旧 checkpoint 保持、temp 清理、旧 checkpoint 可再次读取。
- 既有 replace 前 fsync/replace failures 测试继续验证旧目标保全。
- 既有 replace 后 directory-fsync failure 测试说明新 checkpoint 已可见但目录项崩溃持久性未确认；收到异常后须先检查文件，不可盲目重试。
- BaseException 窗口中断不是 SIGKILL / kernel crash / power loss；独立 SIGKILL test 仍保留。

## CI 验收

- Run [49059849031](https://github.com/rexyll/RobotServoSystem/actions/runs/49059849031)，head ccacdb84414d5ea86957a5db1460ac6095f3f773：Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 全部 success。
- Linux checkpoint suite：110/110。
- checkpoint interval benchmark helper tests：7/7。
- 五档完整 workload、单条未提交对照恢复和最大窗口恢复全部成功。
- artifact ID：16653740829；文件：servo-checkpoint-interval-benchmark（4,292 bytes）。
- environment：ubuntu-latest / Linux x86_64 / CPython 3.15.2 / /tmp / os-fsync；storage model 未采集。
- run-definition SHA-256：7daef22591680b16dc6c60442ab68d9472a943fc09b32a90cd2699c7ef37eb77。
- source fingerprint：48f8dc9289c027029fc22945edb93ae121eb14c6c7b2b1e5ee944ab77213c12b。

## 不变项与限制

- 生产 checkpoint save/load 协议、checkpoint v2、lock metadata v1、flock、durability policy、默认 interval=5、算法和 schema 均未修改。
- V1.0 冻结基线 23 个一级章节/269 个二级任务不变。
- 所有代码和文档均继续直接进入 main，无新分支。
- 该实验是单次 synthetic workload 与 hosted-runner 文件系统测试，不是物理电机测量、HIL、真实断电或跨文件系统持久性验证。
- 研究游标：56.295 完成；01.01 进行中，01.02 未启动。
- 下一步 56.296：将最大窗口注入推广到不同 checkpoint 保存提交阶段（temp creation/write、file sync、replace、directory sync），以单独的 fault-matrix 数据集明确“提交前旧版本保留”与“replace 后新版本可见但 durability uncertain”的分界；先保持生产 schema/version 不变。

## 数据归档

- report：01_基础知识与术语/01.01_补充研究_56.295_checkpoint最大未持久化工作窗口与原子保存故障边界.md
- dataset：01_基础知识与术语/resources/datasets/servo-checkpoint-max-window-recovery-56-295.csv
- template：01_基础知识与术语/resources/templates/servo-checkpoint-max-window-recovery-template.csv
- method：01_基础知识与术语/resources/webpages/servo-checkpoint-max-window-failure-boundary-method-2026.md
- diagram：01_基础知识与术语/resources/diagrams/servo-checkpoint-max-window-failure-boundary-flow-56-295.mmd
