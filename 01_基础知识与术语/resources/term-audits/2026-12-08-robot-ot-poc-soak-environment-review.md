# 56.167 机器人OT Soak环境与资源术语审查

审查日期：2026-12-08

| 术语/字段 | 本专题口径 | 不可混淆内容 | 证据限制 |
|---|---|---|---|
| VmRSS | Linux进程当前驻留集快照，kB | Python tracemalloc堆分配、cgroup memory.current | RSS统计可能异步/不够精确 |
| VmHWM | 进程生命周期内RSS高水位，kB | 当前RSS | 高水位通常不会随单轮释放而回落 |
| tracemalloc_peak_bytes | 本次测量Python分配峰值，byte | 进程RSS/native分配 | 不覆盖全部native分配 |
| read_bytes/write_bytes | /proc进程I/O记账字段，byte | rchar/wchar和设备物理吞吐 | 内核记账语义有边界 |
| PSI some/full | 资源压力/停滞窗口比例 | CPU利用率、单PID时延、servo jitter | 系统级或cgroup组级口径 |
| cpu.stat throttled_usec | 当前cgroup带宽控制器报告的累计节流时间 | 所有祖先cgroup/整个宿主机节流 | 内核说明该字段不包含祖先cgroup限制引起的节流 |
| cpu.stat.local throttled_usec | 当前cgroup runqueue实际受到的累计节流时间 | 进程独占节流时间 | 可包括祖先cgroup带宽限制继承的节流；与cpu.stat各自保留，不能简单叠加 |
| memory.current | cgroup当前内存用量 | 单个进程RSS、Python对象大小 | 可能包含同组进程及子层级 |
| memory.peak | cgroup记录的峰值内存用量 | 本次单轮RSS峰值 | 生命周期/重置语义不同 |
| OOM事件 | cgroup memory.events中可用的事件计数 | OOM概率、全部宿主机内存故障 | scope受cgroup挂载/层级设置影响 |
| Soak cycle | 固定工作负载参数下的一次进程内基准批次 | 独立主机启动、真实后端持续请求 | 周期间复用同一进程，会保留进程生命周期状态 |
| environment-controlled | 有记录、有授权且关键混杂因素按测试方案受控 | 仅采集环境字段 | 环境指纹不证明硬件/宿主机实际等价 |
| INSUFFICIENT_SAMPLE | 轮数低于配置的筛查下限 | 统计显著性或稳定性失败 | CI 2 cycles/最低10 cycles会按设计显示样本不足 |
| REVIEW_REQUIRED | 需要人工检查趋势/质量/门限/环境 | PASS/STABLE/生产验收 | 工具不提供自动通过状态 |

## 审查结论

1. 资源指标分别保留单位和测量作用域。不得把不同层级或不同内存定义简单相加。
2. 缺失字段保留null；cgroup不存在、权限不足、PSI未启用均不是零资源使用。
3. 采集只在计时区域外发生，仍须考虑采集本身的开销。
4. 当前cgroup可能共享进程；系统PSI不是被测进程独占值。
5. RSS趋势、OOM事件和CPU节流仅作为问题定位线索。cpu.stat的CFS throttled_usec只计本组带宽限制，cpu.stat.local可反映当前runqueue实际节流（含祖先限制影响）；两种口径分别记录，不简单相加。单独一个指标不足以证明内存泄漏或瓶颈归属。
6. CI只验证合成微基准工具的结构/逻辑，绝不能改写成生产平台、伺服实时性或功能安全结论。
7. 本专题工具全部只读，不修改CPU亲和性/频率、调度优先级、cgroup控制器、服务或现场设备状态。
