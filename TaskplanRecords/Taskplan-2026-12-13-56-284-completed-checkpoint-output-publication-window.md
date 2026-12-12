# 2026-12-13 56.284 COMPLETED checkpoint 与最终输出发布窗口

## 审查结论
`servo_motor_thermal_profile_bootstrap_precision.py` 的 CLI 顺序为：
1. 加载或创建 checkpoint，并持久化 `IN_PROGRESS` 状态。
2. 运行/复用 bootstrap replicate cache。
3. 将 checkpoint 状态和 `completed_overall_status` 更新为 `COMPLETED` 并原子持久化。
4. 构造最终 JSON 文本。
5. 若指定 `--output`，调用 `_write_output_atomic` 发布输出文件。

因此 checkpoint 的完成状态先于输出文件发布。两者之间存在可观察的故障窗口：checkpoint 已为 `COMPLETED`，但输出文件仍不存在或仍是此前内容。恢复时 `_load_or_create_checkpoint` 会验证并加载完整缓存，再将状态恢复到 `IN_PROGRESS`，CLI 重新汇总并发布结果。该路径不等同于跨文件事务。

## 本轮新增回归测试
文件：`01_基础知识与术语/resources/tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`

新增 `test_completed_checkpoint_before_output_publication_can_retry_without_simulation`：
- 在独立子进程包装 `os.replace`，只对最终输出文件的 replace 注入 `EIO`；checkpoint 原子 replace 不受影响。
- 首次运行确认输出文件不存在、checkpoint 已为 `COMPLETED`、`resume_count=0`，且真实 `_simulate_runs` 被调用。
- 清除故障后以同一输入、checkpoint 和输出路径重试。
- 确认输出文件成功发布、结果标记为 resumed、`resume_count=1`、checkpoint 最终仍为 `COMPLETED`。
- 通过独立计数文件确认 retry 没有再次调用 `_simulate_runs`。

测试要求 POSIX flock；不支持 flock 的平台会 skip。它与既有输出目录 fsync 故障测试互补：前者覆盖 replace 前失败，后者覆盖 replace 已发生但目录同步失败。

## 变更边界与限制
- 只增加测试，不修改生产代码、checkpoint schema、CLI 状态机、durability policy 或输出格式。
- 该测试验证 checkpoint 已完成而输出尚未发布时的恢复能力；不证明输出文件与 checkpoint 具有跨文件原子性。
- 当目标输出路径已有旧文件时，replace 前失败会保留旧文件。当前 checkpoint 不记录最终输出路径或输出内容摘要，因此单独看到旧输出文件，不能据此断定它与当前 checkpoint 对应。
- 本轮尚未增加输出 manifest、checkpoint-output digest 或消费者侧关联协议；这些属于独立的契约设计问题，不在本次测试变更中擅自引入。

## 提交与验证
- 测试提交：`731b7a871b4e68c4dc8a08cd38f93ba8972f1359`。
- launcher 计数换行修正：`5511056d74685033dca20bfbc978dcf9e00f5471`。
- 已通过 GitHub Contents API 回读确认新测试、输出 replace 故障注入和 retry 零模拟调用断言存在。
- GitHub Actions push workflow 已完成：`Checkpoint POSIX dir_fd prototype` Run `48996921656`（Ubuntu、macOS、Windows latest、Windows 2022）全部 success；`Robot Servo FRACAS and Taxonomy Validation` Run `48996921788` 的 validate、Windows capability probe、macOS directory-fsync portability 全部 success。
- validate job 中正式步骤 `Test resumable thermal profile bootstrap replicate cache and checkpoint`（step 42）success；`Smoke-test resuming completed bootstrap precision checkpoint`（step 47）success。
- 本轮未在本地执行 pytest/unittest；验证结论来自上述 GitHub Actions。

## 后续
- 查询 CI 并核对新测试正式步骤结果。
- 进一步审查输出路径已存在时的语义，以及 checkpoint 是否需要保存输出身份/摘要；先定义消费者需要的保证，再决定是否扩展 schema。
- 保持 V1.0 冻结基线 23 个一级章节 / 269 个二级任务；01.01 进行中，01.02 未启动；只在 `main` 工作。
