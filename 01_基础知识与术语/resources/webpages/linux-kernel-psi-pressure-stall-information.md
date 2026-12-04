# Linux Kernel：Pressure Stall Information (PSI)

- 来源：Linux kernel documentation, PSI - Pressure Stall Information。
- URL：https://docs.kernel.org/accounting/psi.html
- 访问日期：2026-12-04
- 核验要点：/proc/pressure/cpu、memory、io 提供 some/full stall、avg10/avg60/avg300 和累计 stall 时间；支持按阈值/窗口注册 poll/select/epoll 触发器，也支持 cgroup 级 PSI。
- 本项目应用：作为 CPU、内存和 I/O 争用的辅助趋势指标，与伺服任务 deadline/执行时间相关联。
- 适用边界：PSI 不是 EtherCAT 或伺服专用时序指标；窗口化资源压力不能替代逐周期硬阈值监测。
