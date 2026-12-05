# Linux实时任务组调度与CPU带宽

- 对应来源：SRC-01-0511
- 原始链接：https://docs.kernel.org/scheduler/sched-rt-group.html
- 访问日期：2026-12-05

## 核对要点
- CONFIG_RT_GROUP_SCHED启用后，可通过任务组为实时任务分配CPU带宽。
- sched_rt_period_us与sched_rt_runtime_us定义全局周期与可用运行时间预算。
- 任务组预算需满足全局可用带宽约束。
- 文档警告参数过小可能使系统不稳定或难以取得进展。

## 使用边界
实时组带宽是调度资源约束，不是任务WCET或截止时间保证。应核对内核配置、cgroup层级、全局预算及系统恢复能力，不要照搬其他发行版的参数值。