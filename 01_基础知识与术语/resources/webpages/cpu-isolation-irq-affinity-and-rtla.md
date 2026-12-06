# CPU 隔离、中断亲和性与 Linux 实时延迟测量：来源摘要

- 归档日期：2026-12-06
- 对应专题：56.130
- 本文件为公开文档摘要；原始链接保留以便复核。未归档受版权或动态版本限制的完整网页副本。

## 1. Linux Kernel — CPU Isolation
URL：https://docs.kernel.org/admin-guide/cpu-isolation.html

CPU isolation 有 scheduler domain、IRQ、Full Dynticks 等层次。cgroup v2 cpuset isolated partition 是可调节接口；isolcpus=domain 是较不灵活的启动参数。IRQ isolation 通过 /proc/irq/*/smp_affinity、irqaffinity= 和 isolcpus=managed_irq 等机制组合。nohz_full 有单一用户态任务等约束，频繁进入内核会带来额外开销。还需检查 SMT、page fault、CPU frequency、deep C-state 和固件中断。必须保留足够 housekeeping CPU。

## 2. Linux Kernel — cgroup v2 cpuset
URL：https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html

cpuset.cpus.partition=isolated 将分区 CPU 从调度负载均衡中隔离，并排除 unbound workqueues。分区可能进入 invalid/degraded 状态，必须核验。多 CPU partition 中任务仍应合理分布并绑定。仅设置 cpuset.cpus 不等于创建 isolated partition。

## 3. Linux Kernel — Affinity managed interrupts
URL：https://www.kernel.org/doc/html/latest/core-api/irq/managed_irq.html

managed IRQ affinity 由内核管理，不能通过普通用户态 /proc 接口自由修改。isolcpus=managed_irq 仅在自动 affinity mask 同时包含未隔离在线 CPU 时尽力避让；若 mask 只包含 isolated CPU 则不起作用。MSI-X 向量和队列关联由设备驱动申请与配置。

## 4. Linux Kernel — SMP IRQ affinity
URL：https://kernel.org/doc/html/v5.19/core-api/irq/irq-affinity.html

smp_affinity 是位掩码，smp_affinity_list 是 CPU 列表；default_smp_affinity 作用于尚未激活的 IRQ；不允许把所有 CPU 都从一个 IRQ 的 affinity 中移除；若 IRQ controller/driver 不支持 affinity，设置可能不生效。该页面为 v5.19 文档，部署时需核对目标内核版本。

## 5. Linux Kernel — rtla
URL：https://docs.kernel.org/tools/rtla/rtla.html

rtla 利用内核 tracing 能力分析 Linux 实时属性，包含 hwnoise、osnoise 和 timerlat，帮助定位实时延迟与噪声来源。

## 6. Linux Kernel — rtla timerlat
URL：https://www.kernel.org/doc/html/latest/tools/rtla/rtla-timerlat-top.html

timerlat tracer 为每个 CPU 启动内核线程，周期性唤醒并测量 timer IRQ handler 和线程 handler 延迟，可结合 osnoise tracepoint。测量结果不等于任务 WCET/WCRT。

## 7. Linux Kernel — rtla osnoise
URL：https://docs.kernel.org/tools/rtla/rtla-osnoise.html

osnoise tracer 的 per-CPU 线程在抢占、softirq 和 IRQ 开启时测量时间间隔，统计操作系统噪声与干扰源。tracer 本身会消耗资源，必须记录参数和 CPU 集合。

## 8. Ubuntu Server — CPU affinity, NUMA placement, and isolation
URL：https://ubuntu.com/server/docs/explanation/performance/perf-tune-affinity-numa/

CPU pinning 只限制工作负载在哪里运行，不会阻止其他任务运行在相同 CPU。isolcpus=domain 从常规调度域移除 CPU，但其他具有匹配 affinity 的任务仍可能运行其上。需要动态隔离时考虑 cgroup v2 cpuset partitions；NUMA placement 应结合实际拓扑验证。

## 9. 证据限制

Linux kernel 官方文档是内核接口与机制的主要依据。页面参数和行为会随内核版本、配置选项、CPU 架构和驱动实现变化；落地前必须锁定目标内核版本。本专题无目标主机和 NIC 实测数据，所有布局均为候选设计。
