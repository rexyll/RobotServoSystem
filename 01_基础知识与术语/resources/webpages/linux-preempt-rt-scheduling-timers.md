# Linux PREEMPT_RT：实时抢占、锁与线程化中断

- 官方资料：
  - SRC-01-0458 — Linux Kernel Documentation, [Theory of operation](https://docs.kernel.org/core-api/real-time/theory.html)
  - SRC-01-0459 — Linux Kernel Documentation, [How realtime kernels differ](https://docs.kernel.org/core-api/real-time/differences.html)
- 访问日期：2026-12-06。
- 核心机制：PREEMPT_RT将Linux内核转化为实时抢占配置。官方文档指出，它将部分传统自旋锁语义转换为可睡眠、支持优先级继承的实现（PREEMPT_RT下的`spinlock_t`基于`rtmutex`），并强制线程化大多数中断处理，使大部分内核执行上下文由调度器管理、可被高优先级任务抢占，从而减少高优先级任务变为可运行后等待CPU执行的延迟。
- 不应表述为“整个内核绝对可抢占”或“零延迟”。入口代码、调度器、低层中断处理等仍保留受限不可抢占路径；`raw_spinlock_t`维持传统的不可睡眠/受限语义，部分IRQ也可能通过标志保留硬中断处理。
- 与调度策略的边界：PREEMPT_RT是内核实时抢占机制/配置；`SCHED_FIFO`、`SCHED_RR`是任务调度策略。二者相互配合但不是同义词。PREEMPT_RT本身不为任意用户态应用提供无条件硬实时截止期保证。
- 相关概念边界：
  - 线程化中断（RBS-TERM-1129）是PREEMPT_RT中的重要机制之一，不等于整个PREEMPT_RT体系。
  - CPU亲和性（RBS-TERM-0964）限定任务/线程可运行的CPU集合；CPU隔离（RBS-TERM-1127）是更广泛的干扰治理配置。二者均不能替代PREEMPT_RT。
  - EtherCAT DC同步、网卡/总线时间戳和用户态周期任务调度是不同时间域/层次，不能由PREEMPT_RT的启用状态直接推断。
- 工程核查：需记录目标内核版本与配置、架构支持、驱动的IRQ上下文适配、IRQ线程优先级、CPU/IRQ亲和性、SMT/NUMA/电源管理和虚拟化状态，并在目标硬件与真实负载下测量调度延迟、截止期违约及长尾样本。仅凭内核标识或`uname`输出不能作为实时性验收结论。
- 来源去重说明：SRC-01-0490与SRC-01-0458的URL完全相同，均指向`theory.html`；0490已保留为历史重复来源登记，不作为独立证据计数。PREEMPT_RT定义直接依据为SRC-01-0458和SRC-01-0459。
- 核验等级：E1（Linux内核官方文档）。
