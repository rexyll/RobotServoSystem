# 2026-12-12 56.280 增量 bootstrap attempt/RNG 快照回归

## 本轮目标
在不修改生产算法、checkpoint schema、durability policy 和 CLI 行为的前提下，直接验证增量 bootstrap 每次进度回调观察到的 attempt 记录与 PRNG 状态属于同一次 replicate 完成后的状态；并验证从中间 JSON 快照恢复后的后续结果与不中断执行一致。

## 变更
文件：
`01_基础知识与术语/resources/tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`

新增测试：
`BootstrapReplicateProgressSnapshotTests.test_progress_callback_receives_attempt_and_matching_rng_snapshot`

测试设计：
1. 包装 `_simulate_runs`，在每次模拟结束后记录传入 `random.Random` 的实际状态。
2. 每次 progress callback 触发时，断言 `attempt_records` 数量恰好递增一条，并断言回调中的序列化 `rng_state` 与同次模拟结束后记录的 RNG 状态完全一致。
3. 将第 7 条 replicate 对应的 callback snapshot JSON round-trip，作为中间恢复点。
4. 从该快照继续到 B=20，断言只执行剩余 13 次模拟，且最终 LR statistics 与不中断执行完全一致。
5. 断言恢复后最终 RNG state 与完整执行最后一次 callback snapshot 一致。

该测试验证的是 progress callback 的状态边界和确定性恢复，不使用 SIGKILL，不依赖调度窗口，也不试图证明底层文件系统的断电持久性。

## 生产实现影响
- 仅修改测试文件；未修改生产算法或 checkpoint 生产代码。
- 未修改 v2 checkpoint schema、PRNG state 编码、原子写入顺序、锁协议、durability policy 或 CLI 参数。
- 既有 SIGKILL 快照竞态测试和故障注入测试保持不变。

## 提交
- `5a6b7827aacd4d8806a7fd75747783f9c543eda8` — `test: verify bootstrap progress attempt rng snapshot consistency`
- 分支：`main`

## 验证状态
- 已通过 GitHub Contents API 更新测试文件并取得提交 SHA。
- 本轮未在本地执行 pytest/unittest。
- 本轮提交后的 CI 尚待查询；在获取明确 workflow run 和 job 结论前，不标记测试通过。
- 该测试尚需在仓库现有 CI 测试发现机制中确认确实被收集执行；测试文件沿用现有 checkpoint 测试模块，不新建独立测试入口。

## 后续
1. 回读最新测试文件，确认新增类只出现一次、文件内容完整。
2. 查询提交对应的 workflow runs/status；若没有 push workflow，检查工作流触发配置及现有 validate job 的测试收集命令。
3. 如 CI 执行失败，依据具体失败修复测试，不改变生产实现，除非出现独立、可复现的生产缺陷证据。
4. 保持 V1.0 冻结基线 23 个一级章节 / 269 个二级任务；01.01 继续进行，01.02 未启动；默认只在 main 工作。
