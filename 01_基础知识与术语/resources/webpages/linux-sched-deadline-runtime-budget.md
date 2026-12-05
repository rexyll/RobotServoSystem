# Linux SCHED_DEADLINE：runtime预算与截止时间资料摘要

- 官方资料：Linux Kernel Documentation, Deadline Task Scheduling
- 原始链接：https://docs.kernel.org/scheduler/sched-deadline.html
- 访问日期：2026-12-05
- 对应来源：SRC-01-0506

## 核对要点
- SCHED_DEADLINE采用EDF调度思想，并结合Constant Bandwidth Server（CBS）机制。
- runtime表示每个period内允许消耗的CPU运行预算；deadline表示该作业的相对截止时间；period表示预算补充周期。
- runtime耗尽后任务会被节流，直到相应补充时刻。
- 内核在设置策略和参数时执行准入检查；任务配置不一定可被接受。
- 预算参数并不是任务实际WCET，必须基于任务需求和目标平台确定。

## 使用边界
SCHED_DEADLINE的理论语义不自动保证包含设备IRQ、DMA、共享资源、驱动器同步事件和端到端控制链路在内的整机实时性。配置应在目标内核、CPU拓扑和负载下验证。
