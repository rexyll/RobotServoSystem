# Linux ftrace：实时唤醒延迟与事件时间线

- 来源：Linux kernel documentation, “ftrace - Function Tracer”
- URL：https://docs.kernel.org/trace/ftrace.html
- 获取日期：2026-12-04
- 关键内容：wakeup_rt 用于捕获实时任务唤醒到执行之间的调度延迟，并强调实时系统关注长尾/最坏观测延迟，而非只看平均值。
- 工程解释：结合 sched、IRQ、软中断和应用 tracepoint 重建异常时间线；trace 开销、缓冲区溢出和事件丢失必须进入实验记录。
- 适用边界：内核追踪诊断工具说明，不代表无扰动测量或应用端到端时延证明。
- 关联来源：SRC-01-0180。
