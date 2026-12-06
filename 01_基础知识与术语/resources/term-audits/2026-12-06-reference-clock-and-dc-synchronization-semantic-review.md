# 参考时钟（Reference Clock）与分布式时钟同步（DC Synchronization）语义复核（2026-12-06）

## 1. 审查对象

复核RBS-TERM-0957、1036两条“参考时钟”重复记录，以及RBS-TERM-0261“分布式时钟同步”和已归一的RBS-TERM-0148“分布式时钟”之间的概念边界。对照01.01正文56.87.12～56.87.15及51.8/51.9中关于时钟域、传播延迟、漂移、DC同步偏差和多轴反馈时间对齐的内容。

## 2. 核心结论：三个不同层级

| 概念层级 | 术语ID | 应表达的对象 | 不应混同 |
|---|---|---|---|
| 时钟体系/机制 | RBS-TERM-0148 | EtherCAT DC-capable ESC本地时钟构成的逻辑同步体系，可提供共同DC System Time和SYNC/LATCH等硬件事件 | 不能将其限定为某一个参考时钟，也不等同于主站执行的同步过程 |
| 基准时钟实体 | RBS-TERM-0957 | 被选定作为其他DC时钟同步基准的一个DC时钟，通常位于DC-capable EtherCAT SubDevice/ESC | 不等同于主机OS时钟、PC墙上时钟、UTC或PTP/NTP上层时间源 |
| 同步过程 | RBS-TERM-0261 | 主站建立并维持DC时钟一致性的初始化和运行期操作，包括传播延迟测量、偏移补偿、漂移补偿 | 不等同于DC时钟体系本身、单个参考时钟或SYNC0/SYNC1事件本身 |

## 3. 参考时钟（0957 / 1036）审查

### 3.1 原记录比较

| 术语ID | 原定义 | 原来源 | 发现 |
|---|---|---|---|
| 0957 | DC系统中作为同步基准的时钟 | SRC-01-0458～0463 | 定义方向正确，但适用范围混入Linux实时任务/定时器；来源中仅Beckhoff/ETG DC资料直接支持Reference Clock |
| 1036 | DC网络中作为其他节点时间同步基准的时钟 | SRC-01-0486～0492 | 与0957语义完全重叠；来源包括ETG DC、ETG.2200、IgH API、Beckhoff DC、Linux PREEMPT_RT、PROFINET IRT及ETG协议海报，不能全部用来定义EtherCAT Reference Clock |

### 3.2 推荐主条目定义（已写入0957）

“在EtherCAT Distributed Clocks（DC）网络中，被选定作为其他支持DC的本地时钟同步基准的一个DC时钟，通常由拓扑中第一个启用DC的SubDevice提供。主站可在启动时设置其初始时间，并按实现将其他DC从站及主站本地时钟同步到该时间基准；具体参考时钟选择可受主站配置和外部同步方案影响。”

定义边界：
- “通常由第一个DC-capable从站提供”是典型选择规则，不应写成不可变硬性规则。主站可能支持潜在参考时钟选择或外部同步相关配置，须记录实际选中节点。
- 参考时钟通常在支持DC的EtherCAT从站ESC中；主站软件时钟可以被其同步，主机PC/OS时钟也可能在启动时提供初始时间，但它们不因此成为同一概念。
- DC Reference Clock并不天然等同UTC/全球时间。若需全球时间戳，应另行建立DC时间与UTC/PTP/NTP上层时间源的同步映射和误差界。

### 3.3 来源适用性

- 直接依据：SRC-01-0155（ETG DC技术概览）、SRC-01-0157/0492（EtherCAT Device Protocol Poster）、SRC-01-0460/0489（Beckhoff DC参考时钟和本地同步说明）。
- 实现/API补充：SRC-01-0488（IgH EtherCAT Master 1.6 API，包含reference_clock_time及相关同步接口）。
- SRC-01-0490（Linux PREEMPT_RT）只适用于主机实时调度背景；SRC-01-0491（PROFINET IRT）属于另一种工业以太网同步域，不作为EtherCAT Reference Clock直接定义证据。

## 4. 分布式时钟同步（0261）审查

### 4.1 原定义问题

原定义“利用网络节点的本地时钟与参考时钟建立共同时间基准，并通过同步事件触发从站应用采样/输出的机制”将两种不同活动合并：
1. 将各DC本地时钟对齐到参考时钟的时间同步过程；
2. 各ESC使用已建立的DC时间产生SYNC0/SYNC1或Latch等事件。

SYNC0/SYNC1是时钟对齐后可用的时间事件/中断，不等同于偏移、传播延迟和漂移补偿过程。因此0261应保留为独立过程术语，但修改定义边界。

### 4.2 推荐主定义（已写入0261）

“EtherCAT DC网络中，主站建立并持续维持各支持DC的从站本地时钟相对于选定参考时钟保持一致的过程。初始化阶段测量拓扑传播延迟并计算各节点时钟偏移，进行偏移补偿；运行期间通过同步数据报周期性校正本地时钟频率偏差和时间漂移。按主站实现，还可建立主站本地时钟与DC System Time之间的同步或映射关系。”

过程分解：
1. 传播延迟测量：记录帧在ESC各端口的接收时间戳，并结合拓扑计算从参考时钟到各节点的路径延迟。
2. 偏移补偿：校正各节点因上电起始时间和拓扑传播延迟造成的本地时间差。
3. 漂移补偿：运行期周期性比较参考时钟和本地时钟，补偿不同晶振/PLL频率偏差。
4. 主站时钟耦合：按具体主站/系统实现，设置参考时钟初值或让主站本地时钟跟随DC；与UTC/外部时间源的耦合是更高层时间域映射。

### 4.3 来源适用性

- 直接机制来源：SRC-01-0155、SRC-01-0156（ETG.2200 V3.2.3）、SRC-01-0157、SRC-01-0460、SRC-01-0489、SRC-01-0492。
- 主站API实现来源：SRC-01-0488（IgH API）。
- ETG.2200 V3.2.3将Free Run、SM-event和DC/SYNC0/SYNC1区分为不同从站应用同步模式；DC是ESC基于DC时间产生同步事件，所有DC时钟对齐至参考DC时钟。
- Beckhoff将传播延迟测量、偏移补偿、漂移补偿分开说明；拓扑传播路径和主站与DC时间的耦合不能混为单一时钟偏移。

## 5. 版本和来源核验

- ETG.2200 V3.2.3：官方文档封面显示版本V3.2.3，日期06.03.2026；第4.4.7节和其后DC说明描述Free Run/SM-event/DC同步、参考时钟、传播延迟、漂移补偿和偏移补偿。
- Beckhoff EtherCAT Distributed Clocks在线说明：指出DC是分布式本地时钟的逻辑网络；被选定的EtherCAT从站参考时钟代表DC System Time，其他从站时钟及控制器时钟同步到它；通常由拓扑中第一个支持DC的从站担任参考时钟。
- Beckhoff local synchronization说明：指出参考时钟通常是从站时钟而非主站时钟；所有DC-capable本地时钟同步到同一DC时间，但DC System Time不必等于UTC/世界时间。
- Beckhoff ESC技术数据手册v2.5（2025-07-28）：把传播延迟测量、偏移补偿、控制环状态复位和漂移补偿分项说明；具体ESC支持功能需检查对应型号功能表。
- IgH EtherCAT Master 1.6 API：用于实现侧reference_clock_time、sync_reference_clock和sync_slave_clocks等接口的映射，不代表目标主机实时调度一定达标。

## 6. 碰撞处置结果（已实施）

| 术语ID | 处理结果 | CSV状态 | 说明 |
|---|---|---|---|
| 0957 | 保留为唯一活动“参考时钟”主条目 | 资料映射已核验 | 完善定义、范围、别名和来源映射，限定为EtherCAT DC Reference Clock |
| 1036 | 保留旧ID，历史映射至0957 | 历史映射（非首选条目） | 原定义、scope、来源和版本记录保留；Linux PREEMPT_RT/PROFINET IRT来源仅作历史上下文，不作Reference Clock直接定义依据 |
| 0261 | 保留为独立过程术语 | 已核验工程定义 | 修改英文名为Distributed Clock Synchronization；清除误用缩写DC；将定义限于初始化及运行期同步过程 |
| 0148 | 保留为DC体系主条目 | 已核验工程定义 | 与0957/0261建立related_terms关联，不并入这两个概念 |

历史ID映射台账新增1036 → 0957；旧ID未删除或重新编号。当前未发现任何其他术语的related_terms引用1036，因此无需迁移入向关系。1036自身旧related_terms为空；历史行改为只关联0957。

## 7. 正文与关系检查

- 01.01正文56.87.12～56.87.15已分别论述DC机制、参考时钟、传播延迟、主站任务耦合和控制精度边界；51.8/51.9也区分时钟漂移、相位偏差、多轴反馈时间对齐。
- 本轮只检查到正文自然语言层面的参考时钟/分布式时钟同步阐述；未发现目标ID 0957/1036/0261在正文中被显式引用，不做机械替换。
- 0148相关术语新增0957关系；0957相关术语关联0148和0261；0261相关术语关联0148、0957以及命令更新时间、周期抖动、命令缓冲区、多轴同步和同步相位偏移。
- 1036的旧ID关系引用全部确认无残留；历史行仍在CSV中保留来源追溯。

## 8. 本轮机器检查

- 全局术语CSV：1205条记录、14列；ID唯一且连续。
- 所有source_id均能在sources.md解析；所有related_terms均能解析到现存term_id。
- 参考时钟主条目仅保留0957为活动首选；1036为历史映射记录。
- 分布式时钟同步0261保持活动状态，与0148、0957概念区分。
- 历史ID台账累计6条映射（SBOM 3条、分布式时钟2条、参考时钟1条）。
- 01.01仍在进行中；本轮不推进到01.02。

## 9. 审查限制

本轮核对了ETG.2200 V3.2.3在线可检索文档内容、Beckhoff公开技术文档、Beckhoff ESC技术数据手册v2.5和仓库归档资料；没有对所有厂商主站潜在参考时钟选举规则或每种ESC实现做设备级测试。具体参考时钟选择、主站时间耦合和DC支持范围必须按目标主站、拓扑、ESC/ESI及设备手册确认。参考时钟和同步过程证据等级维持E2。

## 10. 归档参考资料

- ETG.2200 V3.2.3：https://www.ethercat.org/download/documents/ETG2200_V3i2i3_G_R_EtherCATImplementationGuide.pdf
- Beckhoff EtherCAT Distributed Clocks：https://infosys.beckhoff.com/content/1033/ethercatsystem/2469118347.html
- Beckhoff Requirement 1: local synchronization：https://infosys.beckhoff.com/content/1033/el6685/2481002251.html
- Beckhoff ESC Technology v2.5：https://download.beckhoff.com/download/Document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_v2.5.pdf
- EtherCAT Device Protocol Poster：https://www.ethercat.org/download/documents/EtherCAT_Device_Protocol_Poster.pdf
- IgH EtherCAT Master 1.6 API：https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
- 本地摘要：resources/webpages/ethercat-reference-clock-selection-and-dc-sync-process.md
