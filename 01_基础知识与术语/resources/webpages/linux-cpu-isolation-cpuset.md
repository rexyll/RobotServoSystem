# Linux CPU Isolation：cpuset与隔离调度域

- 对应来源：SRC-01-0509
- 原始链接：https://docs.kernel.org/next/admin-guide/cpu-isolation.html
- 访问日期：2026-12-05

## 核对要点
- CPU隔离包含不同层次，调度域隔离可使CPU退出普通负载均衡域。
- 内核文档介绍cgroup v2 cpuset isolated partitions，并讨论IRQ隔离。
- 隔离会减少全局负载均衡，需为housekeeping工作和系统服务保留CPU资源。
- isolcpus启动参数与运行时cpuset接口具有不同灵活性。

## 使用边界
next文档可能超前于部署内核。CPU隔离不是完全资源独占；必须核验IRQ、workqueue、kthread、RCU、SMI、共享缓存和内存带宽等残余干扰。