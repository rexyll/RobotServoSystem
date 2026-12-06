# Linux CPU Isolation：调度域、IRQ、cpuset分区与Housekeeping

> 核验日期：2026-12-06。资料用于机器人伺服实时线程部署和Linux多核干扰治理；不是目标控制器实时性或功能安全保证。

## 1. 官方资料

- CPU Isolation：[Linux Kernel Documentation — CPU Isolation](https://docs.kernel.org/admin-guide/cpu-isolation.html)，SRC-01-0509。
- cpuset / cgroup v2：[Control Group v2 — cpuset](https://docs.kernel.org/admin-guide/cgroup-v2.html)，SRC-01-0551。
- Housekeeping：[Linux Kernel Documentation — Housekeeping](https://docs.kernel.org/core-api/housekeeping.html)，SRC-01-0552。
- IRQ路由：[SMP IRQ affinity](https://docs.kernel.org/core-api/irq/irq-affinity.html)，SRC-01-0550（仅用于IRQ子机制边界）。

## 2. CPU Isolation是多层机制集合

CPU isolation的目标是减少指定CPU受到的非目标内核活动和普通工作负载干扰。Linux内核文档涉及的机制层次包括：

- **调度域隔离**：将CPU从普通调度域负载均衡中移出；未显式设置亲和性的普通任务不会因此自动使用该CPU。传统`isolcpus=domain`在启动时配置，灵活性低于可运行时调整的cpuset分区。
- **IRQ隔离/路由**：可通过IRQ affinity及相关启动参数安排中断投递CPU。对managed IRQ的隔离选项属于尽力而为，不应假设所有设备中断均可强制迁出。
- **Full Dynticks（`nohz_full`）**：在满足运行条件时减少隔离CPU上的周期调度tick；其生效受CPU上工作负载数量、内核进入频率及其他条件限制，不等于关闭所有中断或内核活动。
- **RCU callback卸载与其他内核工作迁移**：`rcu_nocbs`、workqueue/kthread迁移和housekeeping安排分别作用于不同内核工作类别，不能把一个参数视为完整隔离开关。

这些机制互相关联但并不相互替代；需要根据目标内核版本、CPU拓扑、驱动和设备IRQ行为检查实际效果。

## 3. cgroup v2 cpuset isolated partition

- `cpuset.cpus`表示请求分配给该cpuset的CPU；其有效集合受父级约束及在线CPU状态影响。
- `cpuset.cpus.effective`用于读取实际可供该cpuset任务使用的CPU集合。配置文件中写入的请求值不能替代对effective值的读取。
- `cpuset.cpus.partition`区分`member`、`root`和`isolated`等状态。`isolated`表示隔离分区根，不参与调度域负载均衡，并从unbound workqueues中排除。
- `cpuset.cpus.exclusive.effective`用于核对分区实际独占分配到的CPU集合。它表示cpuset资源分配属性，不代表物理CPU缓存、内存带宽、SMI、DMA或固件活动也被独占。
- 分区可能因父子层级、CPU在线状态、exclusive CPU配置等约束变为invalid；不能仅凭写入配置就宣称隔离成功，必须回读partition状态和effective集合。

## 4. Housekeeping CPU

隔离CPU后，内核仍需执行计时、RCU、内存回收、统计、工作队列和其他系统维护任务。Housekeeping CPU承担被迁移或集中处理的这类工作；Linux内核文档要求至少保留一个online housekeeping CPU。具体工作掩码随隔离类型和启动/运行时配置变化。

机器人控制器部署应结合NUMA拓扑和后台负载规划housekeeping容量，避免所有系统维护工作挤压到一个过载CPU。实时CPU数量不是越多越好。

## 5. 与相邻概念的边界

| 概念 | 控制对象/范围 | 与CPU Isolation的关系 |
|---|---|---|
| CPU affinity（RBS-TERM-0964） | 任务/线程可运行CPU集合 | 线程放置约束，不等于系统隔离 |
| IRQ affinity（RBS-TERM-1136） | 指定IRQ的允许投递CPU集合 | IRQ隔离/路由的一项配置机制 |
| Isolated Scheduling Domain（RBS-TERM-1131） | 调度域负载均衡拓扑 | CPU隔离的调度域子机制 |
| CPU Partition（RBS-TERM-1132） | cpuset/cgroup资源划分及隔离分区 | 可实现运行时调度域隔离，不覆盖所有系统噪声 |
| Housekeeping CPU（RBS-TERM-1128） | 承担被迁移内核/系统工作的CPU | 隔离方案必须保留的配套角色 |
| Multicore Interference（RBS-TERM-1133） | 共享缓存、互连、内存带宽、I/O等资源竞争 | affinity和CPU隔离均不能自动消除 |

## 6. 机器人伺服实时部署核对清单

1. 分别列出控制周期线程、反馈采集、EtherCAT主站/PDO处理、ROS executor、异步硬件组件、网卡IRQ/NAPI、日志、网络管理及housekeeping任务。
2. 对控制线程按TID读取实际CPU affinity；对cpuset读取`cpuset.cpus.effective`、`cpuset.cpus.exclusive.effective`和`cpuset.cpus.partition`状态。
3. 对每条关键IRQ核对/proc/interrupts、smp_affinity_list、managed IRQ属性、IRQ线程TID/优先级及NAPI/softirq路径。
4. 核对`isolcpus`、`nohz_full`、`rcu_nocbs`、workqueue、kthread和RCU配置分别作用的范围；记录至少一个在线housekeeping CPU及其实际负载。
5. 同时检查NUMA、SMT、共享缓存、内存带宽、设备DMA、CPU频率/C-state和固件SMI等残余干扰源。
6. 在目标CPU、内核、网卡/驱动和实际多轴负载下测量尾延迟、周期偏差和IRQ分布；保存内核版本、启动参数、cgroup状态、线程/IRQ布局和测试原始数据。

本次完成官方公开资料核验、术语定义与文档同步；没有在真实伺服硬件、机器人实机或HIL上执行CPU隔离A/B测试，也不据此宣称硬实时或安全认证结论。
