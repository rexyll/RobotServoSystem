# 实时任务响应时间：实际释放至完成的测量边界

访问/核对日期：2026-12-06

## 核心定义

对任务τ的第k个作业，实际释放/到达并具备进入就绪队列资格的时刻为a_k，完成时刻为f_k：

`R_k = f_k - a_k`

最坏情况响应时间（WCRT）是在声明的任务模型、调度策略、硬件平台、执行时间/到达约束和合法调度序列下，所有相关作业响应时间的上界。

## 与预定释放的区别

预定/期望释放时刻e_k并不必然等于运行时作业真正进入可调度状态的时刻a_k。二者偏差`δ_k = a_k - e_k`属于任务释放抖动。计划释放至完成总时延`L_k = f_k - e_k = δ_k + R_k`可作为工程预算或观测指标，但必须明确命名，不能不加限定地称为作业响应时间。

## 测量注意事项

- 按同一job ID/实例序号关联实际释放与完成事件。
- 区分预定释放、实际释放/READY、首次执行、抢占/阻塞、自挂起和完成。
- Linux线程wakeup、调度器READY和首次执行不必然等同应用层作业release；用户态队列任务尤其需要应用插桩。
- 若实际释放不可观测，应记录代理测点及语义误差。
- 有限时长实测最大值不构成WCRT证明；WCRT需要在明确模型与假设下进行分析或证明。

## 来源

1. Real-Time Systems论文：Response-time analysis for fixed-priority systems with a write-back cache，DOI https://doi.org/10.1007/s11241-018-9305-z。论文定义WCRT为作业从release到completion的最长时间，并与deadline比较；结论限于论文模型。
2. Linux kernel ftrace：https://docs.kernel.org/trace/ftrace.html。用于理解wakeup_rt等内核跟踪点，不单独定义应用层作业释放事件。
3. Linux PREEMPT_RT theory：https://docs.kernel.org/core-api/real-time/theory.html。用于解释实时调度与抢占机制，不构成目标系统WCRT保证。

本摘要为技术归纳，不复制论文全文。没有开展目标机器人/伺服实时任务的WCRT测量或证明。
