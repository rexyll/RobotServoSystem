# 机器人OT监测PoC Soak资源观测与环境控制来源摘要

获取/核对日期：2026-12-08
适用专题：56.167 机器人OT监测PoC基准测试环境控制、Soak测试与资源退化分析

## SRC-01-0924 — Linux Kernel PSI: Pressure Stall Information

- 官方资料：https://www.kernel.org/doc/html/v6.6/accounting/psi.html
- 版本页面：Linux kernel v6.6 documentation；文档标注2018-04。
- 关键内容：系统级CPU、内存、I/O压力可从`/proc/pressure/{cpu,memory,io}`读取，提供some/full的avg10/avg60/avg300和累计total微秒值。`some`表示至少有任务因资源争用停滞的时间比例；`full`表示所有非空闲任务同时停滞的时间比例。系统级CPU full的含义存在特殊限制，文档说明CPU full在系统级未定义。
- 本项目用途：把PSI作为CPU、内存和I/O资源压力的辅助观测线索，按运行前后采样，不在基准计时窗口内读取。
- 边界：PSI是压力/停滞观测，不是CPU利用率、单线程等待时间、进程专属压力、机器人伺服周期抖动或性能SLO。avg10/60/300是滚动窗口，短时Soak需同时保存total增量和观测时间才能解释自定义窗口；本工具目前只记录快照，不实现PSI触发器。

## SRC-01-0925 — Linux Kernel Control Group v2

- 官方资料：https://docs.kernel.org/admin-guide/cgroup-v2.html
- 版本页面：Linux kernel在线官方文档；获取日期2026-12-08。
- 关键内容：cgroup v2以层级方式组织进程并分配/限制资源。CPU控制器的`cpu.stat`包含usage/user/system时间及在带宽控制启用时的nr_periods、nr_throttled、throttled_usec等字段；内存控制器有memory.current、memory.peak、memory.events等接口；I/O统计使用io.stat。
- 本项目用途：读取当前进程所属cgroup v2的CPU统计/节流、内存当前/峰值/事件、I/O统计与配置限额（如cpu.max、memory.max、cpuset有效集合），辅助判断是否受容器配额或资源争用影响。
- 边界：当前容器namespace内可见路径/值不必然等于宿主机全局设置；cgroup可能包含同组其他进程或子组。官方文档对cpu.stat中CFS带宽节流字段说明为非层级统计，只计当前cgroup自身带宽限制造成的节流；cpu.stat.local则报告当前组runqueue实际节流时间，可能包含从祖先cgroup继承的带宽限制影响。本项目两种字段并列采集，不简单相加。仍应结合层级限额解释配额影响，不能仅读取单个cgroup文件覆盖全部祖先约束。缺失文件记为null，不把不可见解释成无限资源或零使用。

## SRC-01-0926 — Linux Kernel /proc Filesystem

- 官方资料：https://docs.kernel.org/filesystems/proc.html
- 版本页面：Linux kernel在线官方文档；获取日期2026-12-08。
- 关键内容：`/proc/self/status`提供VmRSS、VmHWM、RssAnon、RssFile、RssShmem、VmSwap等进程内存字段；`/proc/self/io`提供rchar/wchar、syscr/syscw、read_bytes/write_bytes/cancelled_write_bytes等进程I/O计数。
- 本项目用途：补充Python tracemalloc之外的进程RSS/高水位和I/O计数。进程自身的/proc/self通常可无额外权限读取。
- 边界：内核文档指出RSS相关统计在SMP下异步维护，可能不够精确；需要高精度瞬时分析时应考虑更昂贵的smaps类采集，并评估观测开销。rchar/wchar包含应用读写字符口径，不等于实际块设备I/O；read_bytes/write_bytes也有其内核记账语义和限制。Soak趋势只能作为调查线索，不得单凭RSS上升断言内存泄漏。

## 方法映射

- 56.167资源快照是best-effort、只读、非侵入式：不向/sysfs、/proc控制接口或cgroup控制文件写入。
- 读取发生在每个基准批次的计时窗口之外；读取本身仍会消耗CPU和I/O，因此长时间高频采样也必须控制频率。
- 主机PSI与当前cgroup PSI分开登记；当前cgroup内多进程共享范围需记录。
- RSS、tracemalloc、cgroup memory.current、memory.peak是不同口径，不得互相替代或相加。
- CPU频率/温度、NUMA、BIOS电源管理、虚拟化宿主争用、存储设备健康与网络路径仍需要实验室记录或独立采集；本工具不主动固定/改变它们。
- 本项目CI使用极短合成负载，仅验证数据结构和审计逻辑，不代表任何Soak时长、目标平台容量或生产环境稳定性。
