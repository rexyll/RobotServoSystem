# PREEMPT_RT 术语碰撞语义复核与治理

- 日期：2026-12-06
- 审查对象：RBS-TERM-0961、RBS-TERM-1031
- 决策：保留 RBS-TERM-0961 为唯一活动主条目；RBS-TERM-1031 保留历史 ID 并映射至 0961。
- 证据范围：Linux 内核官方公开文档核验、来源登记去重、术语 CSV/正文及交叉引用治理；未执行目标设备实时性测试。

## 1. 原始记录对照

| 字段 | RBS-TERM-0961 | RBS-TERM-1031 |
|---|---|---|
| 中文首选词 | PREEMPT_RT | PREEMPT_RT |
| 英文首选词 | PREEMPT_RT | PREEMPT_RT |
| 原定义 | 提高 Linux 内核可抢占性并调整中断/锁行为的实时补丁系列 | 提高 Linux 内核可抢占性并将多数中断处理线程化的实时内核补丁/配置体系 |
| 原范围 | 实时 Linux、EtherCAT 主站与多轴同步 | 机器人伺服实时通信、采样和多轴同步 |
| 原来源 | SRC-01-0458～0463 | SRC-01-0486～0492 |
| 原 related_terms | 空 | 空 |

两条记录虽然使用了不同应用范围描述，但都指向同一 Linux 内核 PREEMPT_RT 实时抢占机制/配置；并不存在不同内核机制或两个独立标准术语。因此属于同义重复录入，而不是需要并列保留的两个技术概念。原 ID、原定义、范围与来源元数据仍留在历史词条及映射台账中，以维持可追溯性。

## 2. 主条目选择与统一定义

选择较早建立的 RBS-TERM-0961 作为活动主条目，原因是其 ID 较早、作为全局术语索引中的既有条目已被跨章节使用；没有依据将其替换为后续批次的 1031。

统一定义强调 PREEMPT_RT 是 Linux 内核的实时抢占实现/配置体系。其核心机制包括：
- 通过可睡眠且支持优先级继承的锁机制，减少传统自旋锁路径对抢占的阻塞；PREEMPT_RT 下的 `spinlock_t` 使用基于 `rtmutex` 的实现语义。
- 强制线程化大多数中断处理，使大部分中断处理和其他内核执行上下文转入调度器管理的线程上下文。
- 增加内核可抢占点，降低高优先级任务变为可运行后等待实际执行的调度延迟。

定义同时保留必要的反面边界：不能说整个内核完全没有不可抢占区。入口代码、调度器、低层中断处理等仍需保留受限不可抢占路径；`raw_spinlock_t` 保持传统的低层同步语义，部分中断也可按内核约束保留硬中断处理。

## 3. 直接证据与来源去重

**直接定义依据：**
- SRC-01-0458 — Linux Kernel Documentation, *Theory of operation*：说明 PREEMPT_RT 通过优先级继承感知的锁实现和强制线程化中断，使大部分内核上下文纳入调度器控制，并列出仍需保留的少数关键不可抢占路径。
- SRC-01-0459 — Linux Kernel Documentation, *How realtime kernels differ*：补充 PREEMPT_RT 与非 RT 内核在锁、执行上下文、中断、softirq 等方面的差异。

**SRC-01-0490 的重复登记问题：**

SRC-01-0490 的登记 URL 与 SRC-01-0458 完全相同：
`https://docs.kernel.org/core-api/real-time/theory.html`

二者指向同一份 Linux Kernel Documentation *Theory of operation* 文档。因此 0490 不是第二份独立证据。来源登记保留 SRC-01-0490 作为历史 ID，明确标注它与 0458 同 URL、同文档，不单独计为独立来源；活动主条目只引用 0458 和 0459。

**1031 原来源的边界处理：**

1031 原记录所列 SRC-01-0486～0492 横跨 EtherCAT DC、EtherCAT 实现指南/API、Linux 实时文档、PROFINET IRT 和 EtherCAT 协议海报。它们对机器人实时通信和多轴同步背景有参考价值，但不能整体视为 PREEMPT_RT 的直接定义来源。SRC-01-0490 是其中唯一同 PREEMPT_RT 理论页直接相关的登记，但与 SRC-01-0458 重复；其他来源身份仍保留在历史映射行，不迁入活动主条目作为直接定义证据。

## 4. 相邻概念不合并

| 术语 | ID | 与 PREEMPT_RT 的边界 |
|---|---|---|
| 线程化中断 / Threaded Interrupt | RBS-TERM-1129 | PREEMPT_RT 的重要机制之一，不等于完整内核实时抢占体系 |
| CPU 亲和性 / CPU affinity | RBS-TERM-0964 | 约束任务/线程可运行的逻辑 CPU 集合，不保证 CPU 独占或及时调度 |
| CPU 隔离 / CPU isolation | RBS-TERM-1127 | 对调度域、IRQ、housekeeping 等干扰源的系统级治理，不等于内核抢占机制 |
| SCHED_FIFO / SCHED_RR | 相关 Linux 调度策略 | 用户/内核线程调度策略；可与 PREEMPT_RT 配合，但不是其同义词 |

PREEMPT_RT 不自动等于硬实时保证。实时行为还受内核版本、架构支持、驱动实现、IRQ 线程优先级、CPU/IRQ 放置、固件、BIOS/UEFI、电源管理、SMT/NUMA、虚拟化和应用负载影响；必须在目标平台建立时间戳测点并测量调度延迟、长尾与 deadline miss。

## 5. ID 与关联迁移

- RBS-TERM-0961：保持活动；统一定义和 scope；来源修正为 SRC-01-0458、0459；关联 Threaded Interrupt 1129、CPU affinity 0964、CPU isolation 1127。
- RBS-TERM-1031：原 ID 不变，状态设置为“历史映射（非首选条目）”，映射到 0961；原定义、scope、source_id 与 source_version 元数据保留。
- 0961 和 1031 原 related_terms 均为空；全库扫描没有发现任何条目以 related_terms 指向 0961 或 1031。因此未发生出向或入向关系迁移，也没有活动关联需要重定向。
- 映射表新增 1031 → 0961，保留 1031 的原始来源和定义信息。没有删除记录或重新编号。

## 6. 文档和资源变更

- 术语数据：`resources/datasets/robot-servo-terminology.csv`
- 历史 ID 台账：`resources/datasets/terminology-id-mapping.csv`
- 来源登记：`resources/sources.md`（标记 SRC-01-0490 与 0458 为重复 URL 登记）
- 官方来源摘要：`resources/webpages/linux-preempt-rt-scheduling-timers.md`
- 正文：`01.01_基本概念与定义.md` 第 56.28.6 节
- 章节 README、根 Taskplan、当日日志和全局碰撞清单同步追加治理记录。

## 7. 验证与证据边界

本次完成的验证类型为 CSV 结构、ID 唯一性/连续性、来源引用解析、related_terms 引用解析、历史映射目标解析和文件回读。未运行内核测试、cyclictest、RTLA、目标硬件调度延迟测试、EtherCAT HIL 或机器人实机测试；本报告不能作为任何目标平台实时性验收或硬实时保证。

官方参考：
- https://docs.kernel.org/core-api/real-time/theory.html
- https://docs.kernel.org/core-api/real-time/differences.html
