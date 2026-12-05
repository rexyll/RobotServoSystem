# Linux perf：性能计数与采样分析摘要

- 官方资料：https://kernel.org/doc/html/latest/admin-guide/workload-tracing.html；https://github.com/torvalds/linux/blob/master/tools/perf/Documentation/perf-record.txt
- 发布/版本：Linux 内核在线文档及主线源码文档；本次访问日期：2026-12-05。
- 核验对象：Linux 内核 perf/perf_events 工具链。
- 关键内容：perf 基于内核 perf_events 接口，可进行硬件/软件事件计数、采样、调用链采集和报告分析；常见工作流包括 perf stat、perf record、perf report、perf annotate。调用链可使用 frame pointer 或 DWARF 等回溯方式，具体可用性取决于架构、内核、工具和构建信息。
- 伺服系统映射：用于分析控制进程 CPU 周期、指令数、缓存行为、上下文切换、系统调用、IRQ/调度事件和热点函数；将性能数据与线程、CPU亲和性、调度策略、负载、内核版本及目标构建绑定。
- 适用边界：采样是统计性观测，可能存在采样偏差、事件复用、权限限制和硬件事件差异；VM、普通Linux和目标实时平台不可直接互相外推。perf 本身有观测开销；热点占比不等于最坏执行时间（WCET），平均值/分位数也不能单独证明硬实时截止期。
- 核验等级：E1（Linux 内核官方文档/源码）。
