# 任务释放抖动与计划释放至首次执行延迟：资料摘要

> 获取日期：2026-12-06。本摘要用于机器人伺服实时任务术语治理；不是实时性保证或目标硬件测量报告。

## 1. 实时调度模型中的任务释放抖动

- 论文：Ching-Chi Lin, Mario Günzel, Junjie Shi, Tristan Taylan Seidl, Kuan-Hsun Chen, Jian-Jia Chen, *Eliminating Timing Anomalies in Scheduling Periodic Segmented Self-Suspending Tasks with Release Jitter*，arXiv:2409.09061v1（2024-09-02）。
- 页面：[arXiv记录](https://arxiv.org/abs/2409.09061)；[PDF全文](https://ris.utwente.nl/ws/portalfiles/portal/467530001/2409.09061v1.pdf)。
- §II-B把作业实际释放时刻与预期释放时刻的差定义为release jitter，并以任务级maximum release jitter描述上界。其迟到释放模型中，作业的实际释放时刻位于预期释放时刻至预期释放时刻加最大释放抖动的区间。
- 该模型特别区分job release和job第一个计算片段实际开始执行；释放后的调度等待/抢占不能自动并入release jitter。
- 适用边界：实时调度理论中的periodic job模型，论文为学术预印本，不是行业标准。对于机器人应用，应明确job实际release事件是何时发生（如进入ready queue/具备可调度资格），不能直接拿用户态第一次执行时间戳冒充release时刻。

## 2. ABB/CODESYS的监控统计口径

- 文档：[ABB Help — Definitions of Jitter and Latency](https://en.help.plc.abb.com/AB270/cds_task_configuration_jitter_definitions.html)。
- 文档区分periodic jitter、latency和release jitter。其latency定义为task invocation到actual start of its release的延迟；其release jitter监控值为观测latency最大值与最小值之差：\(J_r=L_{\max}-L_{\min}\)。
- 这个定义强调任务触发延迟随样本变化的范围。若所有样本都有相同固定offset，则该范围为零，虽然平均触发相位可能不是零。
- 适用边界：ABB/CODESYS特定任务配置/监控实现的术语与计算口径。不可不加说明地将该峰峰值跨度与调度分析中的单作业释放偏差、正向最大释放上界互换。

## 3. Linux实时诊断工具能测什么

- Linux内核文档：[rtla timerlat](https://docs.kernel.org/tools/rtla/rtla-timerlat.html)。
- timerlat tracer为每个CPU安排周期线程；观测并报告timer IRQ handler和Thread handler处的timer latency，适用于拆分定时器中断到达延迟与线程响应延迟。
- 既有SRC-01-0505（rt-tests cyclictest）用于周期线程唤醒延迟测试；SRC-01-0180（ftrace wakeup_rt）和SRC-01-0182/SRC-01-0504（rtla/timerlat/osnoise）可帮助诊断中断、唤醒和OS噪声路径。
- 这些工具并不自动提供应用任务真实进入ready queue的时间戳，也不自动覆盖EtherCAT帧发送、从站锁存、驱动内部采样及端到端闭环延迟。

## 4. 本知识库采用的操作定义和测量分层

设任务实例k的预期释放时刻为\(e_k\)，应用任务实际release/ready时刻为\(a_k\)，首次真正开始执行时刻为\(s_k\)。

- **任务释放抖动**：\(\delta_k=a_k-e_k\)。调度分析可使用\(J_{\max}\)作为允许迟到释放的最大上界；模型假设须写明是否允许早到。
- **计划释放至首次执行延迟**：\(L_k=s_k-e_k\)。若同时测得\(a_k\)，可分解为释放偏差\(D_k=a_k-e_k\)和ready后调度等待\(W_k=s_k-a_k\)，即\(L_k=D_k+W_k\)。
- 如果未测量\(a_k\)，只能报告总的计划释放至首次执行延迟，不能声称已经把release jitter和调度等待分开。
- ABB/CODESYS的\(L_{\max}-L_{\min}\)作为一种明确标注的观测峰峰值统计口径保留，不与逐job偏差或最大迟到上界混称。
- 在相同参考网格和事件定义下，任务release时刻偏差是一般周期事件时刻偏差的特例；但release jitter重点服务于任务调度/可调度性分析。

## 5. 对机器人伺服测试的建议测点

至少在预期定时到期、timer IRQ、任务/job进入ready队列、线程首次执行、控制计算结束、PDO准备完成、主站发送、从站SYNC/锁存和反馈采样等事件处定义时间戳。报告注明CPU、线程TID、调度策略/优先级、IRQ亲和性、时钟源、时间戳位置、负载和trace开销。若ready事件不可观测，应保守报告\(L_k=s_k-e_k\)，不要推断其分解项。

本次仅完成公开资料核对和术语治理；未对真实伺服硬件执行release jitter、timer latency或端到端实时性测试。
