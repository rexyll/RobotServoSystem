# Linux perf 与性能剖析边界

- 来源：Linux kernel documentation, “Discovering Linux kernel subsystems used by a workload” and “Perf events and tool security”
- URLs：
  - https://docs.kernel.org/admin-guide/workload-tracing.html
  - https://docs.kernel.org/admin-guide/perf-security.html
- 获取日期：2026-12-04
- 关键内容：perf record/report/annotate 可用于采集和分析性能事件、调用热点及硬件计数器；采集权限、缓冲区和系统开销也需要管理。
- 工程解释：perf 适合定位 CPU 周期、缓存和调用热点，不直接测量 deadline 是否满足或 EtherCAT DC 锁存时序；应在诊断阶段使用并记录采样配置。
- 关联来源：SRC-01-0183。
