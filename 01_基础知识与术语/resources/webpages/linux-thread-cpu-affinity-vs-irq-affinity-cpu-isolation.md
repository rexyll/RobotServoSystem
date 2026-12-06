# Linux任务/线程CPU亲和性、IRQ亲和性与CPU隔离边界

> 核验日期：2026-12-06。资料用于机器人伺服实时线程部署和Linux多核调度术语归一，不构成目标硬件实时性保证。

## 1. 任务/线程CPU亲和性（CPU affinity）

- 官方接口文档：[sched_setaffinity(2)](https://man7.org/linux/man-pages/man2/sched_setaffinity.2.html)。
- Linux线程的CPU affinity mask描述该线程有资格运行的CPU集合；sched_setaffinity()和sched_getaffinity()分别设置和读取指定线程的掩码。
- affinity是per-thread属性，同一进程中的线程可分别设置；如果目标线程当前不在掩码指定集合中运行，内核会将其迁移到允许集合中的CPU。
- 实际有效CPU集合会受物理存在/在线CPU及cpuset cgroup或cpuset机制限制，实际集合是这些约束相交后的结果。
- 此配置限制线程的可运行CPU集合/迁移范围，不代表目标CPU资源独占，也不保证线程立即获得CPU执行时间；同核其他任务、中断、固件和共享缓存/内存带宽仍可能造成干扰。

## 2. ROS 2 Control中的线程亲和性配置

- 官方文档：[Controller Manager — ROS 2 Control Rolling](https://control.ros.org/rolling/doc/ros2_control/controller_manager/doc/userdoc.html)；[Running Controllers Asynchronously](https://control.ros.org/rolling/doc/ros2_control/controller_manager/doc/running_controllers_asynchronously.html)。
- Controller Manager可配置节点的cpu_affinity，将其绑定到单个CPU或一组CPU；异步控制器可以单独配置cpu_affinity CPU core ID list，空列表意味着线程可在任意CPU上运行。
- 硬件组件异步执行也可配置线程affinity、调度策略和优先级；具体参数与语义随ROS 2 Control发行版而变化。
- 部署配置应区分Controller Manager主线程、异步控制器线程和hardware component线程，并在启动后按实际TID读取affinity mask核对，而不只检查YAML参数。

## 3. IRQ亲和性（IRQ affinity）

- 官方文档：[SMP IRQ affinity — Linux Kernel](https://docs.kernel.org/core-api/irq/irq-affinity.html)。
- /proc/irq/IRQ#/smp_affinity使用位掩码设置允许处理该IRQ的CPU；smp_affinity_list使用CPU列表。/proc/irq/default_smp_affinity用于尚未激活IRQ的默认掩码。
- IRQ affinity控制的是中断源的投递/处理CPU集合，不是任务线程调度器的CPU affinity mask。PREEMPT_RT环境下还需区分硬IRQ top-half与线程化IRQ handler；网卡还可能涉及NAPI/softirq或驱动轮询路径。
- 具体IRQ是否支持修改、managed IRQ限制、驱动行为和实际处理CPU需结合内核、IRQ controller、驱动和设备核验。

## 4. CPU隔离（CPU isolation）

- 官方文档：[CPU Isolation — Linux Kernel](https://docs.kernel.org/admin-guide/cpu-isolation.html)。
- CPU isolation是减少指定CPU受到非目标内核活动/噪声干扰的一组系统级机制，涉及scheduler domain isolation、IRQ isolation、Full Dynticks/nohz_full和housekeeping工作迁移等，不是单条线程affinity设置。
- scheduler-domain isolation将CPU移出普通负载均衡域；若任务未显式affined，不会自动迁入/迁出该CPU。IRQ隔离则要通过IRQ路由、启动参数等单独安排。
- 隔离存在权衡：必须留有housekeeping CPU处理系统维护工作；负载可能集中到剩余CPU；内核入口、页故障、共享缓存、内存带宽、SMI和DMA也不一定消失。

## 5. cpuset/CPU partition的中间层

- cpuset/cgroup既可约束线程或进程组可使用的CPU与内存节点，又可支持isolated partition调度域配置；它不是单纯的线程affinity API，也不等同于CPU isolation完整方案。
- 实际allowed mask受sched_setaffinity请求与cpuset/cgroup等系统约束交集影响。部署报告应同时归档线程的requested/effective mask与cpuset配置。

## 6. 机器人伺服实时部署核对清单

1. 将控制周期线程、反馈采集线程、PDO处理线程、ROS executor、日志/网络管理服务和系统housekeeping工作分别列入CPU布局表。
2. 对每个实际线程TID调用pthread_getaffinity_np()或sched_getaffinity()读取有效mask；记录线程创建/继承关系，避免只检查进程PID。
3. 对EtherCAT网卡MSI/MSI-X、定时器和其他关键IRQ检查/proc/interrupts、smp_affinity_list、IRQ线程TID/优先级及NAPI/softirq路径。
4. CPU隔离配置应同时检查cpuset partition、scheduler domain、IRQ、workqueue、kthread、RCU和housekeeping布局；不可把单独的isolcpus参数当作完全隔离。
5. 亲和性配置后需观察线程迁移、每核runqueue、CPU利用率、IRQ分布和实时线程尾延迟；绑定到单核可能降低迁核成本，也可能因负载集中而使核过载。
6. CPU affinity、IRQ affinity和CPU isolation均不是功能安全措施，也不能单独证明端到端硬实时性；最终必须在目标CPU、内核、网卡/驱动和实际负载条件下测量。

本次完成公开资料和术语边界核验，没有对真实伺服硬件、机器人实机或HIL实施CPU绑定/IRQ重映射/CPU隔离A/B测试。
