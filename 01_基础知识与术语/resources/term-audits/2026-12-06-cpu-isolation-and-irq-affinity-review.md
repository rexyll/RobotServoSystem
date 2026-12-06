# 术语与证据审查：CPU 隔离与 IRQ 亲和性

- 日期：2026-12-06
- 对应研究：56.130
- 审查对象：RBS-TERM-1350～1358

| 概念 | 可以表达 | 不能单独证明 |
|---|---|---|
| CPU affinity | 线程允许运行的 CPU 集合 | CPU 独占、无迁移、无干扰 |
| CPU isolation | 部分调度/工作队列/IRQ/定时器干扰被限制 | 完全无噪声、deadline 满足 |
| IRQ affinity | IRQ 允许的 CPU 集合 | NAPI/softirq/驱动线程都在同一 CPU |
| managed IRQ avoidance | 有 housekeeping 候选 CPU 时尽力避让 | 所有 MSI-X IRQ 必然离开 isolated CPU |
| NO_HZ_FULL | 满足约束时停止调度 tick | 不发生 IRQ、syscall、异常和 kernel entry |
| RCU offload | 回调处理从指定 CPU 转移 | RCU 无成本、无跨核干扰 |
| NUMA locality | 拓扑局部性候选优化 | 所有工作负载都降低延迟 |
| SMT sibling | 共享物理核心资源的逻辑线程关系 | 两个逻辑 CPU 等同两个物理核心 |

## 关键风险与控制

1. Housekeeping 容量不足：隔离越多，剩余 CPU 越容易承受中断、RCU、workqueue、日志和存储压力。
2. IRQ 误判：只看 smp_affinity_list 不足以确认实际位置；同时检查 effective_affinity_list、/proc/interrupts、softirq/NAPI 和 trace。
3. Managed IRQ 不可控：用户态写入可能不被允许；isolcpus=managed_irq 仅 best effort。
4. NO_HZ_FULL 不适配：高频控制线程可能频繁进入内核；比较启用前后的 IRQ latency、thread latency 和 E2E jitter。
5. 优先级反转：高优先级线程可能等待低优先级资源持有者；锁协议和最长临界区进入阻塞分析。
6. SMT/NUMA 隐性干扰：结合拓扑和压力测试，不能仅根据逻辑 CPU 编号规划。
7. 测试偏差：timerlat/osnoise 是特定负载下观测工具；最大观测值不能直接作为 WCET/WCRT 数学上界。

## 最低验收要求

记录 BIOS/固件、CPU 型号、内核版本、内核配置、启动参数；保存 lscpu、NUMA、NIC PCIe node、IRQ vector、线程 TID/affinity；记录 cpuset partition 状态与 CPU exclusive mask；分别测试基线、绑核、IRQ 调整、cpuset 隔离、NUMA/SMT 和 full-dynticks；关联 timerlat/osnoise、调度 trace、IRQ 计数、EtherCAT 周期、WKC、控制任务 overrun；报告最大观测值、分位数、样本数、测试时间、压力模型和失败事件。

结论：本轮术语可作为工程术语收录，但证据等级不应提升为产品验证。目标 CPU/IRQ 布局、优先级、NUMA 绑定和延迟阈值仍待目标硬件确认。
