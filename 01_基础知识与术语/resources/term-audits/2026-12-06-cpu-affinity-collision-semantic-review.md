# CPU亲和性术语组语义复核与治理报告（2026-12-06）

## 1. 审查范围与结论

审查RBS-TERM-0964、1032、1126，并交叉核对IRQ affinity 1136、CPU isolation 1033/1127、isolated scheduling domain 1131、CPU partition 1132、housekeeping CPU 1128、多核干扰1133、scheduler-domain load balancing 1139及thread scheduling attributes 1141。

| 术语ID | 治理后名称 | 处置 |
|---|---|---|
| RBS-TERM-0964 | CPU亲和性 / CPU affinity | 保留为活动主条目，定义限定为任务/线程可运行CPU集合 |
| RBS-TERM-1032 | 原CPU亲和性 / CPU Affinity | 保留历史ID并映射0964；旧定义中的IRQ部分分流至1136 |
| RBS-TERM-1126 | 原CPU亲和性 / CPU Affinity | 保留历史ID并映射0964 |
| RBS-TERM-1136 | IRQ亲和性 / IRQ affinity | 独立活动概念，补充官方IRQ affinity来源 |

## 2. CPU affinity的定义和有效范围

Linux sched_setaffinity(2)文档说明，线程的CPU affinity mask决定该线程有资格运行的CPU集合；该mask是线程属性，同一进程的线程可以分别设置。若目标线程当前不在mask指定集合中，内核可将其迁移到指定集合中的CPU。

在Linux中，用户请求的mask不一定就是最终有效集合。实际CPU集合受在线CPU及cpuset/cgroup等限制，内核采用允许集合与请求集合的交集。因此本库将CPU affinity定义为任务/线程可被调度器安排运行的逻辑CPU集合，而不是CPU独占或实时执行保证。

ROS 2 Control提供实际工程示例：Controller Manager可配置node的cpu_affinity；异步controller update线程和异步hardware component也可分别配置CPU core ID list。这些是线程/节点CPU放置接口，不能取代Linux运行时TID mask核验。

## 3. 三种机制的边界

### 3.1 任务/线程CPU affinity（0964）

- 对象：任务/线程。
- 含义：限定线程有资格运行的CPU集合，限制可迁移范围。
- Linux测点：按TID读取sched_getaffinity()或pthread_getaffinity_np()结果。
- 限制：mask受online CPU、cpuset/cgroup限制；不代表独占、不排除同核竞争、不保证立即运行。

### 3.2 IRQ affinity（1136）

- 对象：硬件IRQ源/中断投递。
- Linux接口：/proc/irq/IRQ#/smp_affinity使用位掩码；smp_affinity_list使用CPU列表；default_smp_affinity提供非活动IRQ默认掩码。
- 适用边界：描述中断允许投递CPU集合，不是用户态线程的CPU affinity。PREEMPT_RT线程化IRQ还需检查IRQ线程TID/调度优先级；网卡路径可能继续经NAPI/softirq或驱动轮询。

### 3.3 CPU isolation（1127）

- 对象：系统/CPU隔离环境，而不是单条用户线程。
- 机制范围：scheduler-domain isolation、IRQ isolation、Full Dynticks/nohz_full、workqueue/kthread与housekeeping工作迁移等。
- Linux文档指出，隔离CPU后仍需housekeeping CPU承担系统维护；隔离会减少全局负载均衡，并存在资源分配权衡。
- 显式affinity和scheduler-domain isolation相互作用：隔离CPU从普通负载均衡域移出后，任务可能只在显式affined时运行到该CPU。

### 3.4 cpuset/CPU partition（1132）

cpuset/cgroup既可约束任务CPU和内存节点，又能提供isolated partition等调度域配置。它会影响线程affinity mask可生效的集合，但本身不等于单线程affinity API，也不等于全部CPU isolation能力。

## 4. 词条与来源处置

- RBS-TERM-0964保留活动主条目；新增SRC-01-0549（Linux man-pages sched_setaffinity）和SRC-01-0507（ROS 2 Control）作为直接依据，SRC-01-0509仅用于cpuset和CPU isolation边界。
- RBS-TERM-1032原定义将线程和中断可运行CPU集合合写；线程部分映射0964，中断部分分流至1136。原SRC-01-0486～0492保留为EtherCAT DC、ETG、IgH、Beckhoff及PROFINET背景，不作CPU affinity直接定义证据。
- RBS-TERM-1126与0964同义，保留旧ID和SRC-01-0507/0509元数据，映射0964。
- RBS-TERM-1136保持独立IRQ affinity定义，新增SRC-01-0550；SRC-01-0508 PREEMPT_RT和SRC-01-0509 CPU isolation保留为IRQ线程化/隔离背景。
- 原RBS-TERM-0964的SRC-01-0458/0459/0460/0461/0462/0463是PREEMPT_RT、DC、绝对等待和cyclictest背景，不是CPU affinity直接定义证据；历史保留情况记录在词条notes与本报告。

新增来源：
- SRC-01-0549 — Linux man-pages sched_setaffinity(2) / sched_getaffinity(2)。
- SRC-01-0550 — Linux Kernel SMP IRQ affinity。

本地资料摘要：resources/webpages/linux-thread-cpu-affinity-vs-irq-affinity-cpu-isolation.md。

## 5. 正文同步

01.01正文更新56.87.19、56.87.20、56.96.11：区分线程CPU affinity、IRQ affinity和系统级CPU isolation；补充Linux的线程级mask、cpuset/cgroup有效集合约束及IRQ的smp_affinity接口。56.96.12～56.96.16中cpuset分区、隔离启动参数、housekeeping、共享缓存和NUMA边界保持独立。

## 6. 一致性验证与范围限制

- CSV：1205条数据记录、14列，ID唯一且连续。
- 历史ID映射新增1032→0964与1126→0964。
- 历史映射预期累计13条，活动术语1192条。
- 全部source_id缺失0条，related_terms无效目标0条；当前活动首选词重复组统计（去除首尾空格，英文大小写敏感）：中文74组、英文65组。
- 本轮仅完成公开资料核验与知识库治理，未在真实伺服硬件/机器人/HIL执行CPU绑核、IRQ重映射、CPU隔离或实时性能A/B测试。

## 7. 后续工作

下一组高风险候选可考虑CPU隔离RBS-TERM-1033/1127。需进一步判断1033是否为泛化定义、1127是否覆盖更明确的Linux调度域/IRQ/housekeeping层次；应保留CPU isolation与CPU affinity的分层。01.01内部研究游标仍为56.101；01.01未验收，不进入01.02。
