# Linux PREEMPT_RT：实时内核工作机制

- 来源：Linux kernel documentation, “Theory of operation”
- URL：https://docs.kernel.org/core-api/real-time/theory.html
- 获取日期：2026-12-04
- 关键内容：PREEMPT_RT 将大量内核执行上下文纳入调度控制，使用可睡眠锁/优先级继承和线程化中断，降低高优先级实时线程从可运行到实际执行的延迟。
- 工程解释：SCHED_FIFO 的优先级语义、锁竞争和 IRQ 线程优先级必须联合分析；启用 PREEMPT_RT 不等于任意硬件/负载下自动获得硬实时证明。
- 适用边界：内核实时机制说明，不是机器人伺服应用的 WCET 或端到端时延验收标准。
- 关联来源：SRC-01-0178。
