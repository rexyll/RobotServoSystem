# Checkpoint 多次恢复确定性审计记录

- 案例 ID：
- 输入案例 SHA-256：
- 随机种子：
- replicate schedule：
- checkpoint interval（本任务显式值 5）：
- 测试环境 / Python 版本：
- checkpoint 文件路径：

## 崩溃与恢复边界

| 阶段 | 进程行为 | 磁盘已提交 attempt 数 | resume_count | 结果文件 |
|---|---|---:|---:|---|
| 第一次异常退出 | 第 7 条后退出 | 5 | 0 | 不存在 |
| 第二次异常退出 | 恢复后第 12 条退出 | 10 | 1 | 不存在 |
| 最终恢复 | 完成 20 条 | 20 | 2 | 已发布 |

## 与不中断基线对照

- [ ] attempt_records 完全一致
- [ ] RNG state 完全一致
- [ ] observed fit 完全一致
- [ ] bootstrap 统计量数量一致
- [ ] checkpoint 最终状态为 COMPLETED
- [ ] 最终结果文件已发布

## 限制

只记录本机 POSIX 进程退出/恢复结果；不推断掉电持久性、跨平台随机数一致性、NFS/SMB、HIL 或实机能力。
