# 分布式时钟（Distributed Clocks）术语碰撞组语义与来源映射复核（2026-12-06）

## 1. 审查对象与范围

复核RBS-TERM-0148、0285、0956三条中文首选词均为“分布式时钟”、英文首选词均为“Distributed Clocks”的记录。同步检查相邻概念RBS-TERM-0261“分布式时钟同步”、RBS-TERM-0957/1036“参考时钟”，并对照01.01正文56.87.12～56.87.15、51.8/51.9相关内容。

## 2. 三条候选记录对比

| 术语ID | 定义要点 | 现有来源 | 来源适用性 | 结论 |
|---|---|---|---|---|
| 0148 | 分布式设备本地时钟对齐、传播延迟补偿、建立共同时间基准 | SRC-01-0075（ETG.2200从站实现指南） | 直接支持从站同步与DC事件；条目状态已核验，最早建立该概念 | 保留为主条目候选，补充reference clock、offset、propagation delay和drift correction边界 |
| 0285 | EtherCAT从站ESC本地时钟同步，并可由SYNC0/SYNC1触发事件 | SRC-01-0169（ETG.2200 V3.2.2）；SRC-01-0173（IgH 1.6.13 API） | 两个来源均与DC/主站同步API直接相关；定义更偏实现细节 | 同一概念的实现侧表达，历史映射到0148；实现信息和来源并入主条目 |
| 0956 | EtherCAT多个从站本地时钟同步 | SRC-01-0458～0463 | 0460 Beckhoff DC、0461 ETG DC直接相关；0458/0459是Linux实时内核机制，0462是clock_nanosleep，0463是cyclictest，均不能单独定义EtherCAT DC | 同一概念的简化重复记录，历史映射到0148；主条目吸收0460/0461，其他来源保留为主机时序背景，不作为DC定义证据 |

## 3. 官方资料与版本核验

### 3.1 Beckhoff：EtherCAT Distributed Clocks
- 官方页面：https://infosys.beckhoff.com/content/1033/ethercatsystem/2469118347.html
- 本地归档摘要：resources/webpages/ethercat-distributed-clocks-sync-and-task-coupling.md
- 页面说明Distributed Clocks是由分布式本地时钟构成的逻辑网络；支持DC的从站ESC包含本地时钟；系统选择一个从站作为reference clock，主站周期性同步其他从站时钟。
- 传播路径和拓扑延迟必须纳入偏移校正；独立时钟源会产生长期漂移，因此主站还需执行drift correction。
- ESC依设备实现可提供SYNC事件、同步输入采样、输出信号和精确时间戳/latch能力。
- 具体同步精度及功能需按ESC和设备实现判断，不能将厂商示例的精度无条件泛化为所有设备保证值。

### 3.2 Beckhoff：Requirement 1 — local synchronization
- 官方页面：https://infosys.beckhoff.com/content/1033/ethercatsystem/2481002251.html
- 该资料指出reference clock通常位于支持DC的从站，主站通过同步数据报使其他从站及主站时钟与之保持同步；本地DC硬件时钟通常位于ASIC/FPGA ESC。
- DC时间基准不等同于UTC或PC墙上时钟；长时间运行可能存在频率偏差/漂移。若需要全球时间戳，应另行处理DC与外部时间基准之间的同步。

### 3.3 ETG.2200 Implementation Guide当前版本状态
- 官方目录：https://www.ethercat.org/ETG2200/；https://www.ethercat.org/downloads/
- 仓库既有来源SRC-01-0156引用ETG.2200 V3.2.3，官方目录核验其发布日期为2026-03-06、状态为Release。
- V3.2.3第4.4.7节（仓库归档摘要）区分Free Run、SM-event和DC（SYNC0/SYNC1）同步方式；具体设备行为仍需结合ESC、固件、ESI和产品手册。
- SRC-01-0169仍保留为V3.2.2历史版资料，不应误写为当前最新版本。

### 3.4 IgH EtherCAT Master API
- 官方API：https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
- SRC-01-0173用于ecrt_master_application_time()、ecrt_master_sync_reference_clock()、ecrt_master_sync_slave_clocks()等API语义及实现映射。
- 主站API调用和Linux实时任务能否按期运行是两个问题；API说明不能证明目标平台调度截止期得到保证。

## 4. 概念边界

| 概念 | 定义层级 | 不应混同的对象 |
|---|---|---|
| 分布式时钟（0148） | EtherCAT网络中的DC本地时钟体系与时间基准机制 | Linux主机单调时钟、墙上时钟、UTC、PTP；也不等于完整控制链端到端精度 |
| 分布式时钟同步（0261） | 使DC本地时钟与参考时钟保持同步的操作/过程，以及相关SYNC事件配置 | 与DC时钟体系本身有关联，但不是同一个术语层级；暂保留独立条目 |
| 参考时钟（0957/1036） | DC网络中被选为同步基准的单个时钟 | 不是整个Distributed Clocks系统；应在后续单独审查0957/1036重复记录 |
| 主站实时任务周期/唤醒延迟（0458/0459/0462/0463） | 操作系统主机上的调度、定时等待和唤醒延迟 | 不等同于从站ESC本地DC时钟同步精度 |
| SYNC0/SYNC1 | ESC基于DC时间触发的同步事件/中断 | 不自动等同于驱动器内部ADC采样、电流环中断或PWM更新时刻 |

01.01正文56.87.12～56.87.15已明确区分DC同步、主站任务调度、帧到达时序、驱动内部采样和机械响应；本轮检查未发现上述三个术语ID的显式正文引用，无需机械替换正文。

## 5. 推荐主条目定义

建议以RBS-TERM-0148为唯一首选条目，定义为：

“EtherCAT中由支持Distributed Clocks功能的ESC本地时钟构成的同步体系。主站选择一个DC时钟作为参考时钟，通过同步数据报、时钟偏移校正、传播延迟测量/补偿和时钟漂移校正，使支持DC的从站本地时钟与参考时钟保持同步；按设备实现还可在设定时刻产生SYNC0/SYNC1同步事件，支持同步采样、输出和时间戳/latch等功能。”

适用范围：EtherCAT主站、支持DC的从站ESC、伺服驱动器、多轴运动控制、同步I/O与同步采样。

定义边界：DC仅作用于支持该功能且由主站正确配置/管理的时钟节点；不保证Linux主站任务按时运行、PDO一定在锁存窗口前到达、驱动器内部ADC/电流环/PWM与SYNC事件同相，也不保证机械轴动态响应一致。具体功能、精度、时间宽度、周期范围和拓扑变化后的重同步行为以ESC、ESI、主站和产品手册为准。

## 6. 碰撞处置结果（建议执行）

| 术语ID | 处理 | 说明 |
|---|---|---|
| 0148 | 保留为唯一主条目 | 保留最早ID和已有工程定义核验状态；补齐ETG、Beckhoff和IgH来源，增强定义与边界 |
| 0285 | 历史映射至0148 | 保留旧ID、原定义、原范围及SRC-01-0169/0173追溯信息；将其出向关联迁移到0148 |
| 0956 | 历史映射至0148 | 保留旧ID、原定义、范围和SRC-01-0458～0463；只有0460/0461作为DC直接定义依据并入主条目，Linux调度/定时器/cyclictest来源作为背景而非定义证据 |

新增历史ID映射台账记录，保留旧出向关系和入向引用；所有指向0285/0956的关联将重定向至0148。来源登记不删除，避免破坏其在Linux实时调度、任务周期、DC同步和其他术语中的有效用途。

## 7. 来源归属建议

- 0148主条目直接定义依据：SRC-01-0075、0155、0156、0157、0460、0461。
- 实现/API补充依据：SRC-01-0169（ETG.2200 V3.2.2历史版）、SRC-01-0173（IgH 1.6.13 API）、SRC-01-0158（AX5000/TwinCAT产品实现案例）。
- SRC-01-0458/0459/0462/0463仅作为Linux实时调度和主机定时行为的边界/对照资料，不应用来定义EtherCAT DC。

## 8. 审查限制

本轮核对了ETG官方版本下载目录、Beckhoff公开在线技术说明、仓库已归档的ETG.2200 V3.2.3摘要、ETG.2200 V3.2.2摘要和IgH API摘要。没有逐页核读受版权保护的ETG.2200全文，也没有对所有具体从站ESC的能力作设备级验证。因此定义采用机制层表述，不把单一厂商精度数字写为通用保证；主条目证据等级建议保持E2。

## 9. 后续工作

1. 执行0148/0285/0956主从条目归一和历史映射，保持0261“分布式时钟同步”及0957/1036“参考时钟”独立，后续另行复核。
2. 更新全局碰撞盘点的活动记录统计；历史快照计数不覆盖。
3. 后续单独复核“参考时钟”RBS-TERM-0957/1036，检查两条定义、来源和适用范围；不可与“分布式时钟”合并。
4. 继续下一组全局碰撞候选，01.01未验收前不进入01.02。

## 10. 参考网页

- Beckhoff EtherCAT Distributed Clocks：https://infosys.beckhoff.com/content/1033/ethercatsystem/2469118347.html
- Beckhoff Requirement 1: local synchronization：https://infosys.beckhoff.com/content/1033/ethercatsystem/2481002251.html
- ETG.2200官方目录：https://www.ethercat.org/ETG2200/
- ETG.2200 V3.2.3 PDF：https://www.ethercat.org/download/documents/ETG2200_V3i2i3_G_R_EtherCATImplementationGuide.pdf
- IgH EtherCAT Master 1.6.13 API：https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
