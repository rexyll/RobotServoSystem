# 56.297 — checkpoint replace 后异常状态识别与 CLI 恢复语义

**状态：COMPLETED**

## 完成内容

- 审阅生产 `_save_checkpoint_atomic_at()`、`_load_or_create_checkpoint()` 和 CLI 完成/恢复路径，确认 replace 与 parent-directory fsync 是不同的提交阶段。
- 强化既有 `test_checkpoint_directory_fsync_failure_leaves_visible_commit_and_cli_can_resume`。
- 在首次 CLI 失败后快照完整 `replicate_cache` 与 attempt record 数量。
- 新增 fresh-process recovery 强断言：第二个进程恢复成功后，cache 全对象一致、attempt record 数量不变，且 bootstrap cache reuse 指标大于零。
- 保留既有断言：首进程非零退出、完成 checkpoint 可见、输出未发布、锁可重新获取；新进程成功、resume_count=1、最终 COMPLETED 并发布结果。

## 当前结论

- parent-directory fsync 在 replace 后失败时，非零 CLI 退出不能解释成 checkpoint 没有提交。
- 新进程须在锁保护下重新加载并验证当前可见 checkpoint；不能简单恢复旧内存快照或删除当前目标文件。
- 对已完成 workload，cache 完整相等与 attempt record 数量不变，提供了避免重复计算的强回归证据。
- 目录项 crash durability 仍未被 EIO 注入实验确认；新进程成功读取不是断电持久性证明。

## 提交

- 测试补丁：`68552af1bea0299fe4ddb70a985a5466fa3f1df7`

## 限制与不变项

未修改生产逻辑、checkpoint v2、lock metadata v1、flock、durability policy、默认 interval=5、算法或 CLI 参数。EIO 注入不是 SIGKILL、kernel panic 或 power-loss 测试。V1.0 冻结基线 23/269 不变，仅 main 分支。

## CI 验收

- Run [49079802078](https://github.com/rexyll/RobotServoSystem/actions/runs/49079802078)：Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 三个 jobs 全部 success。
- checkpoint regression suite **110/110**；新增 `test_checkpoint_directory_fsync_failure_leaves_visible_commit_and_cli_can_resume` 明确通过；snapshot helper 7/7、interval helper 7/7。
- Run [49079802063](https://github.com/rexyll/RobotServoSystem/actions/runs/49079802063)：Linux/macOS POSIX checkpoint suites 与 Windows 2022/latest HANDLE prototype jobs 全部 success。

## 主要提交

- 测试补丁：`68552af1bea0299fe4ddb70a985a5466fa3f1df7`
- 报告、数据、方法、模板、流程图和 README：`cca24b2b8cfc91c46657c7a17fb31e8475191077`

研究游标：56.297 完成；下一步可进入 checkpoint 恢复语义与输出发布之间的跨进程幂等/故障窗口核验。
