# 56.298 — checkpoint 恢复完成与结果文件发布之间的跨进程故障窗口

**状态：COMPLETED**

## 完成内容

- 审查生产 CLI 的 checkpoint 完成保存与结果 JSON 原子发布顺序。
- 复用 `test_cli_output_directory_fsync_failure_releases_lock_and_completed_checkpoint_can_retry`，补强首进程失败与第二个独立进程恢复的状态断言。
- 首个 CLI 的结果 JSON 在 output parent-directory fsync EIO 后已经可见；对应 checkpoint 保持 COMPLETED / resume_count=0。
- 第二个 CLI 进程成功恢复并重新发布结果，最终 COMPLETED / resume_count=1。
- 新增业务结果稳定投影相等断言，忽略 elapsed time 与缓存命中诊断字段。
- 新增完整 replicate_cache 相等、attempt record 数量不变断言；retry simulation counter 不存在，确认重试没有重新执行 bootstrap simulations。
- 记录 macOS `/var` 与 `/private/var` 路径规范化差异，并将测试预期改为 `Path.resolve()`，未改生产逻辑。

## 关键结果

- Linux checkpoint regression suite **110/110**；新增 output-directory fsync failure retry 测试为 `ok`。
- FRACAS workflow [49080713732](https://github.com/rexyll/RobotServoSystem/actions/runs/49080713732)：Linux validate、macOS directory fsync portability、Windows dir_fd capability probe 三个 jobs 全部 success。
- POSIX / Win32 prototype workflow [49080713737](https://github.com/rexyll/RobotServoSystem/actions/runs/49080713737)：Linux、macOS、Windows 2022、Windows latest 四个 jobs 全部 success。

## 主要提交

- 故障窗口与语义断言：`c3f6963c0a659059e11f19e8647ff9535b6723ed`
- macOS canonical path 断言修正：`c806992b6453be9adc921c14445e244760007229`

## 不变项与限制

未修改生产逻辑、checkpoint v2、lock metadata v1、flock、durability policy、默认 interval=5、算法、CLI 参数或 Taskplan 原始内容。实验为 hosted-runner POSIX userspace EIO 注入，不是 crash/power-loss durability 测试。V1.0 冻结基线 23/269 不变，只使用 main。

研究游标：56.298 完成；01.01 继续进行中，01.02 未启动。
