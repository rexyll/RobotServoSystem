# 56.129 多轴实时控制确定性调度与端到端延迟：来源摘要

访问日期：2026-12-06。引用时需核对实际内核、IgH、ROS 2发行版和驱动器版本。

## SRC-01-0742 — Linux Kernel Documentation, “Theory of operation” (PREEMPT_RT)
URL: https://docs.kernel.org/core-api/real-time/theory.html
PREEMPT_RT通过更可抢占的锁实现、rtmutex优先级继承和线程化中断，将大部分内核执行上下文交由调度器管理，减少高优先级任务可运行到实际执行之间的延迟。仍存在不可任意抢占的关键路径，且系统是否满足任务截止时间必须另外分析。
核验等级E1（Linux内核官方文档）。

## SRC-01-0743 — IgH EtherCAT Master 1.7.0, “EtherCAT Application Interface”: ecrt_master_application_time()
URL: https://docs.etherlab.org/ethercat/1.7/doxygen/group__ApplicationInterface.html
API文档说明应用时间由应用周期性设置，不由master自行递增；用于计算从站SYNC0/1相位，建议在实时周期中固定位置调用，文档建议在周期计算开始处调用以避免随执行时间变化而产生相位偏差。时间基准定义为自2000-01-01起的纳秒数。引用时需核对项目实际IgH版本（本资料为1.7.0，旧版接口/实现应核对对应版本）。
核验等级E1（IgH官方API文档）。

## SRC-01-0744 — ros2_control, “Controller Manager” (Rolling/master)
URL: https://control.ros.org/master/doc/ros2_control/controller_manager/doc/userdoc.html
描述controller manager实时循环read、update、write，SCHED_FIFO线程、优先级/CPU亲和性、执行时间与周期性诊断及overrun管理。页面标注为开发版本；具体行为必须按部署发行版和代码版本核验。
核验等级E1（ROS 2 Control官方文档）。

## SRC-01-0745 — ros2_control, “Running Controllers Asynchronously”
URL: https://github.com/ros-controls/ros2_control/blob/master/controller_manager/doc/running_controllers_asynchronously.rst
说明异步控制器可以在独立线程执行update，避免长update直接拖慢主循环；若上一次update未完成时下一次触发到达，旧结果会被复用并产生missed update cycles告警。异步模式必须额外分析数据新鲜度、结果代次、截止时间和旧结果复用语义。
核验等级E1（ROS 2 Control官方仓库文档）。

## SRC-01-0746 — “Response-time analysis for fixed-priority systems with a write-back cache”, Real-Time Systems
URL: https://doi.org/10.1007/s11241-018-9305-z
研究论文回顾固定优先级可抢占任务的响应时间分析，给出约束截止时间任务的固定点迭代，并讨论缓存写回/抢占相关开销对执行时间模型的影响。本文引用其经典RTA背景和WCET模型边界，不把论文中的特定系统假设直接移植为机器人平台保证。
核验等级E1（同行评审期刊论文元数据/公开作者稿）。

## SRC-01-0747 — Davis & Burns, “Response Time Upper Bounds for Fixed Priority Real-Time Systems”
URL: https://www-users.york.ac.uk/~rd17/papers/ResponseTimeUpperBound3.0.pdf
讨论固定优先级系统中考虑任意截止时间、释放抖动和阻塞的响应时间上界。适合说明阻塞/抖动扩展分析；具体公式需按任务模型、调度方式和假设选择。
核验等级E1（York Real-Time Systems Research Group作者公开论文）。

## SRC-01-0748 — Linux Kernel Documentation, “Scheduler preemption”
URL: https://docs.kernel.org/next/scheduler/sched-preemption.html
说明内核抢占模型、调度请求的兑现时机和PREEMPT_RT实时任务行为边界。可用于解释普通内核抢占模型和RT任务之间差异。
核验等级E1（Linux内核官方文档）。

## 适用边界

- PREEMPT_RT改善内核可抢占性，不等于目标控制任务的WCET/WCRT已经证明。
- EtherCAT DC提供从站时钟和SYNC相位基础，不等于主站任务完成、帧及时发出或PWM已生效。
- ROS 2 Control异步执行是框架能力，不自动保证旧结果适用于当前闭环。
- RTA公式只对其任务模型假设有效；多核、自挂起、复杂资源协议和分布式总线需要扩展分析。
- 实测最大值和高分位数是实验观察，不自动成为严格最坏时间上界。
