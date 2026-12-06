# CPU隔离术语碰撞语义复核与治理报告（2026-12-06）

## 1. 审查范围与结论

审查RBS-TERM-1033与RBS-TERM-1127两条“CPU隔离 / CPU Isolation”记录，并交叉核对CPU affinity 0964、Housekeeping CPU 1128、Isolated Scheduling Domain 1131、CPU Partition 1132、Multicore Interference 1133、IRQ affinity 1136、Scheduler Domain Load Balancing 1139和Thread Scheduling Attributes 1141。

| 术语ID | 治理后名称 | 处置 |
|---|---|---|
| RBS-TERM-1127 | CPU隔离 / CPU Isolation | 保留为唯一活动主条目，定义Linux多层系统级干扰治理机制 |
| RBS-TERM-1033 | 原CPU隔离 / CPU Isolation | 保留历史ID，映射至1127；原始定义/范围/来源仍在CSV与映射台账追溯 |
| RBS-TERM-1131 | 隔离调度域 / Isolated Scheduling Domain | 继续作为调度域负载均衡隔离的窄概念，不与总概念合并 |
| RBS-TERM-1132 | CPU分区 / CPU Partition | 继续表示cpuset/cgroup CPU资源与分区属性 |
| RBS-TERM-1128 | Housekeeping CPU | 继续表示承担系统维护工作的CPU角色 |
| RBS-TERM-1136 | IRQ亲和性 / IRQ affinity | 继续表示特定IRQ允许投递的CPU集合 |
| RBS-TERM-0964 | CPU亲和性 / CPU affinity | 继续表示任务/线程可运行CPU集合，不等于系统隔离 |

本次历史映射后，术语CSV仍为1,205条数据记录、14列；活动记录1,191条，历史映射14条。活动首选词精确重复组统计（中文去除首尾空格；英文去除首尾空格且大小写敏感）为中文73组、英文64组。

## 2. CPU Isolation的概念边界

Linux CPU isolation不是单一亲和性掩码，而是减少指定CPU受到非目标工作负载和内核噪声影响的系统级机制集合。主要层次包括：

1. **调度域隔离**：将CPU移出普通scheduler-domain load balancing。传统`isolcpus=domain`在启动时配置；运行时可调整的cgroup v2 cpuset isolated partition通常更灵活。
2. **IRQ隔离/路由**：通过IRQ路由、默认亲和性或具体IRQ的smp_affinity设置安排中断处理CPU。managed IRQ相关隔离参数属于best-effort，不代表所有managed IRQ都能迁出。
3. **Full Dynticks（nohz_full）**：在满足内核和工作负载条件时减少周期tick，不表示CPU上没有任何中断或内核活动。
4. **RCU与其他内核工作迁移**：RCU callback、workqueue、kthread等由不同机制和掩码管理，必须分别核验。
5. **Housekeeping**：被迁出的内核维护工作仍需CPU执行，至少保留一个online housekeeping CPU，并按NUMA/系统负载规划容量。

CPU隔离不等于完全无噪声、物理资源独占、硬实时保证或功能安全功能。共享缓存、互连、内存带宽、SMT、DMA及固件SMI等影响不会因设置一个isolated cpuset自动消失。

## 3. cgroup v2 cpuset isolated partition的核验点

依据Linux Kernel Documentation Control Group v2：

- `cpuset.cpus`是请求的CPU集合，受父级配置和在线CPU状态约束。
- `cpuset.cpus.effective`是当前真正可分配给该cpuset任务的CPU集合，不能用请求值代替有效值。
- `cpuset.cpus.partition`包括member、root和isolated等状态。isolated partition root不参与调度域负载均衡，并从unbound workqueues中排除。
- `cpuset.cpus.exclusive.effective`用于检查实际独占分配的CPU集合；这只表示cpuset资源分配，不代表缓存、内存带宽和其他硬件资源独占。
- 分区状态可能因父子层级、CPU在线状态和exclusive约束而变为invalid或失去预期隔离行为。因此部署报告应保存请求CPU、effective CPU、partition状态和内核版本。

## 4. RBS-TERM-1033旧来源为何不能作为CPU isolation直接证据

1033原引用SRC-01-0486～0492，分别涉及EtherCAT Distributed Clocks、ETG.2200实施指南、IgH EtherCAT Application Interface、Beckhoff DC资料、Linux PREEMPT_RT理论、PROFINET IRT及ETG Device Protocol Poster。这些资料可用于网络时间基准、从站同步事件、主站API、实时调度和通信机制背景，但不直接定义Linux CPU isolation及其调度域/IRQ/tick/housekeeping层次。

因此，保留0486～0492在1033历史记录中的原始来源ID，不将其迁移为1127的直接定义证据。历史条目原始source_id、定义和scope均保留，用以维持来源追溯。

## 5. 主条目1127采用的来源及证据边界

- **SRC-01-0509 — Linux Kernel Documentation, CPU Isolation**：支持隔离层次、调度域/IRQ/Full Dynticks及限制。
- **SRC-01-0551 — Linux Kernel Documentation, Control Group v2 — cpuset**：支持cpuset有效CPU集合、exclusive集合及isolated partition语义。
- **SRC-01-0552 — Linux Kernel Documentation, Housekeeping**：支持被迁移内核工作的housekeeping角色和至少保留一个online housekeeping CPU的要求。
- **SRC-01-0550 — Linux Kernel Documentation, SMP IRQ affinity**：仅支持IRQ affinity这一独立子机制，不把IRQ affinity和CPU isolation当作同义词。

以上均为Linux内核官方文档（E1）。实际使用时须以目标部署内核版本及驱动行为为准，不得把当前文档中描述的能力未经核验地外推到旧内核或特定设备。

## 6. 词条关系与正文同步

- 1127作为CPU Isolation总概念，关联0964、1128、1131、1132、1133、1136、1139和1141。
- 1131仍保留为调度域隔离子机制；1132仍保留为CPU Partition；1128仍保留为Housekeeping CPU；1136仍保留为IRQ affinity。
- 1033保留历史ID并映射1127；未发现其他活动术语通过related_terms引用1033，因此没有额外入向关系迁移。
- 01.01正文更新：56.87/56.96相关段落补充CPU affinity、IRQ affinity、调度域隔离、cpuset isolated partition、nohz_full/RCU和housekeeping边界；新增effective CPU、partition状态及目标内核核验要求。

## 7. 一致性验证与范围限制

- CSV：1,205条数据记录、14列；RBS-TERM-0001～1205 ID唯一且连续。
- 历史ID映射台账：14条，与CSV历史映射状态行数量一致；新增1033 → 1127。
- 全部CSV source_id均可在sources.md中解析；全部related_terms目标均存在。
- 1033的旧source_id保持原样，且没有把EtherCAT DC/PROFINET IRT背景资料伪装成CPU isolation直接证据。
- 本轮仅完成公开资料核验、术语归一和文档同步；未在目标伺服控制器、机器人实机或HIL上执行CPU isolation、IRQ重映射或实时性能A/B测试。
