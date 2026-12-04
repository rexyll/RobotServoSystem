# Linux perf：性能计数器与回归测试参考

- 来源：Linux kernel documentation, Discovering Linux kernel subsystems used by a workload。
- URL：https://docs.kernel.org/admin-guide/workload-tracing.html
- 补充：perf stat 文档 https://kernel.googlesource.com/pub/scm/linux/kernel/git/stable/linux-stable/%2B/master/tools/perf/Documentation/perf-stat.txt
- 访问日期：2026-12-04
- 核验要点：perf/perf_events 用于 CPU 硬件/软件事件分析；perf bench 包含多线程内核微基准，可用于评估内核变更对相关工作负载的性能影响；perf stat 支持重复运行并报告平均值/标准差，--null 可用于评估 perf stat 自身开销。高频 interval 输出可能有较高开销。
- 本项目应用：将 perf 作为系统资源和内核路径诊断/回归的辅助证据，结合逐周期伺服测量判断变更影响。
- 适用边界：perf bench 并非 EtherCAT/伺服端到端测试；硬件计数器、采样和系统级采集可能扰动被测系统，需记录版本、权限和采集配置。
