# 2026-12-13 56.283 COMPLETED checkpoint 重试避免重复模拟回归

## 目标
对已有 CLI 故障恢复场景增加可观测性：输出文件原子 replace 已发生、输出父目录同步失败、CLI 返回错误后，使用同一个 COMPLETED checkpoint 重试时，不应再次执行 bootstrap replicate simulation。

## 既有行为审查
- `_load_or_create_checkpoint` 会验证完整性、run/source/environment fingerprints、status、schedule、seed 和 cache；对合法的 `COMPLETED` checkpoint，加载后将状态切回 `IN_PROGRESS` 并递增 `resume_count`，保留完整 replicate cache。
- CLI 将完整 cache 交给 `assess_bootstrap_profile_precision`，再持久化 `COMPLETED` 和 `completed_overall_status`，最后发布输出文件。
- 已有 `test_cli_output_directory_fsync_failure_releases_lock_and_completed_checkpoint_can_retry` 覆盖输出 replace 已完成、父目录 fsync 注入失败、锁释放、同一 checkpoint 再启动成功的路径。
- 既有测试断言 retry 后状态仍为 `COMPLETED`、resume_count 增加且没有遗留临时文件；此前没有直接断言 retry 是否调用底层 bootstrap simulation。

## 本轮变更
仅修改 `01_基础知识与术语/resources/tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py` 中既有 CLI 故障恢复测试：
1. 在子进程 launcher 中包装真实 `bootstrap._simulate_runs`，按进程将实际调用写入独立计数文件。
2. 首次运行要求计数文件非空，证明初次执行确实进行了 bootstrap simulations。
3. 首次运行在输出 replace 后注入父目录 fsync `EIO`，沿用原有断言确认输出已可见、checkpoint 为 `COMPLETED` 且锁释放。
4. 第二次运行复用同一 checkpoint，但使用独立计数文件；断言该文件不存在，即 retry 未再次执行 replicate simulations。
5. 保留 retry 成功、resume_count=1、checkpoint 最终 COMPLETED、临时文件清理等原有断言。

## 影响边界
- 仅测试变更；未修改生产算法、CLI、checkpoint schema、恢复状态机、原子写入或 durability policy。
- 该断言只证明完整 cache 下的 replicate simulation 不重复执行，不意味着 CLI 完全不做结果汇总/序列化，也不意味着输出发布与 checkpoint 状态构成跨文件事务。
- 输出文件和 checkpoint 是两个独立原子发布对象；两者之间没有一个共同的原子提交点。若未来要求跨文件一致性，需要单独定义 manifest/commit marker 协议。

## 提交与验证
- 测试提交：`eb2fc61f15cc7caf3feab90e15414228e8ba1378` — `test: assert completed checkpoint retry skips simulations`。
- 已通过 GitHub Contents API 回读确认 launcher 包装、首次调用计数、retry 零调用断言存在。
- GitHub Actions push workflow 已完成：`Checkpoint POSIX dir_fd prototype` Run `48996202923`（Ubuntu、macOS、Windows latest、Windows 2022）全部 success；`Robot Servo FRACAS and Taxonomy Validation` Run `48996202967` 的 validate、Windows capability probe、macOS directory-fsync portability 全部 success。
- validate job 中正式步骤 `Test resumable thermal profile bootstrap replicate cache and checkpoint`（step 42）为 success，新增的 retry 零模拟调用断言随该测试模块执行通过。
- 本轮未在本地执行 pytest/unittest；验证结论来自上述 GitHub Actions。

## 后续
- 检查新测试的实际 CI job 结果；如失败，先确认 wrapper 是否捕获生产模块实际调用，再决定测试修正。
- 后续审查 checkpoint/output 两文件的提交顺序与可恢复契约，不把两个独立 rename 宣称为跨文件原子事务。
- 保持 V1.0 冻结基线 23 个一级章节 / 269 个二级任务；01.01 进行中，01.02 未启动；只在 `main` 工作。
