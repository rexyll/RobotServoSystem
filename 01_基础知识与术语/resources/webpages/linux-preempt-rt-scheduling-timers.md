# Linux PREEMPT_RT：实时调度、线程化中断与定时器

- 官方资料：https://docs.kernel.org/core-api/real-time/theory.html；https://docs.kernel.org/core-api/real-time/differences.html
- 访问日期：2026-12-05。
- 核心内容：PREEMPT_RT通过提高内核可抢占性、线程化中断及优先级继承相关锁机制，缩短高优先级任务的调度响应路径。它并不消除所有不可抢占区，也不自动保证用户态任务满足截止期。定时器和中断的执行上下文在PREEMPT_RT下与非RT内核存在差异。
- 工程映射：应把IRQ线程、EtherCAT主站线程、控制线程、非实时日志线程分别观测；核查线程优先级、CPU亲和性、IRQ亲和性和优先级反转；不能仅凭uname中的PREEMPT_RT标识认定目标应用满足实时指标。
- 限制：实际延迟依赖内核版本、硬件平台、驱动、固件、BIOS/UEFI、电源管理和负载；必须在目标部署环境测量。
- 核验等级：E1（Linux kernel官方文档）。
