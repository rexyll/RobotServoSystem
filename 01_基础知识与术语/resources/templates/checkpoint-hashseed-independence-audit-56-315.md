# checkpoint 跨 PYTHONHASHSEED 恢复审计模板（56.315）

- 审计日期：
- Git commit：
- Python 实现/版本：
- OS / 架构：
- 输入案例 SHA-256：
- 测试命令与 CI Run：

## 进程证据

| 阶段 | PYTHONHASHSEED | 退出码 | 已提交 attempt 数 | resume_count | 状态 |
|---|---:|---:|---:|---:|---|
| 首次中断 | 11 | 86 | 5 | 0 | IN_PROGRESS |
| 第二次中断 | 98765 | 87 | 10 | 1 | IN_PROGRESS |
| 完成恢复 | 314159 | 0 | 20 | 2 | COMPLETED |

## 确定性比较

- [ ] 恢复结果与 seed=11 不间断基线 attempt_records 一致
- [ ] 恢复结果与 seed=98765 不间断基线 attempt_records 一致
- [ ] RNG state 一致
- [ ] observed fit 一致
- [ ] bootstrap statistic 数量一致

## 边界

- [ ] 未修改生产 checkpoint schema / 默认 interval / PRNG 算法
- [ ] 未将本机 POSIX 进程测试描述为掉电或硬件验证
