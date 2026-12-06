# 传播延迟补偿（Propagation Delay Compensation）术语碰撞语义复核与治理（2026-12-06）

## 1. 审查对象与结论

审查RBS-TERM-0958与RBS-TERM-1037。两条记录的中文首选词相同，原定义分别描述“时钟同步信号在拓扑中的传播延迟测量/校正”和“网络拓扑节点间传输路径时延测量/补偿”。结合范围、定义及EtherCAT DC上下文，判断为同一概念的重复录入（类别A），不是不同的网络延迟概念。

保留RBS-TERM-0958为唯一活动主条目；RBS-TERM-1037保留原始ID、定义、scope、source IDs、source clause及source version，状态改为“历史映射（非首选条目）”，映射到0958。未删除、未重新编号。

## 2. 统一概念边界

统一定义为：

> EtherCAT Distributed Clocks（DC）同步中，对参考时钟到各支持DC从站ESC的拓扑路径传播延迟进行测量、计算并补偿的过程。路径延迟包含沿途ESC/PHY的处理或转发延迟及链路电缆传播延迟；主站依据拓扑、从站接收时间戳和适用的ESC延迟参数，计算各从站相对于参考时钟的System Time Delay。

此处的propagation delay不是泛指IP/TCP网络往返时延、EtherCAT一帧端到端应用延迟或Linux任务调度迟延；本条目范围限定于EtherCAT DC参考时钟至各从站时钟的物理/拓扑传播路径。

## 3. 来源核验

### 3.1 直接技术依据

- **SRC-01-0563 — Beckhoff ESC Hardware Data Sheet Section I – Technology v2.5（2025-07-28）**：§9.1.1将同步过程分为传播延迟测量、参考时钟System Time偏移补偿、控制环复位和运行期漂移补偿；§9.1.2详述传播延迟测量。主站触发Receive Time Port 0采样，各ESC记录测量帧在各端口的本地接收时间戳，主站读取后结合拓扑计算路径延迟，并写入System Time Delay寄存器0x0928:0x092B。§9.1.2还描述同一ESC端口时间差、ESC处理/转发延迟和线缆传播延迟的关系。
- **SRC-01-0460 — Beckhoff EtherCAT Distributed Clocks**：支持DC参考时钟、从站本地时钟、传播延迟测量/补偿与偏移/漂移校正的基本关系。
- **SRC-01-0461 — EtherCAT Technology Group, EtherCAT Technology: Distributed Clocks**：说明传播延迟必须针对各SubDevice测量和补偿；网络启动时或按设计在运行期间进行。

同一份Beckhoff ESC v2.5 PDF已以SRC-01-0563支持前一轮SYNC0/SYNC1治理，本轮复用该来源ID并扩充来源摘要，不新建重复来源ID。

### 3.2 历史来源字段处置

0958原来源SRC-01-0458/0459/0462/0463主要为Linux PREEMPT_RT、Linux绝对定时和cyclictest资料，不是EtherCAT拓扑传播延迟的直接定义证据；SRC-01-0460/0461为直接机制来源。

1037原来源SRC-01-0486～0492保留在其历史行中，用于既有来源追溯。活动主条目不再把这整组来源视为传播延迟的独立直接证据：0486与ETG技术概述重复登记，0487是ETG实现指南背景，0488是IgH应用接口/主站同步API，0489是Beckhoff DC背景，0490是与0458相同URL的Linux PREEMPT_RT重复登记，0491属于PROFINET IRT同步域，0492为EtherCAT协议海报概览。它们的历史信息不删除，但不替代SRC-01-0563的ESC测量依据。

## 4. 必须区分的技术量

| 技术量/步骤 | 物理含义 | 不应混同 |
|---|---|---|
| Propagation delay | 参考时钟至目标从站的路径延迟，包含ESC/PHY处理或转发及线缆传播 | 主站任务调度抖动、端到端应用响应时间 |
| System Time Offset | 某从站本地时间与共同System Time之间的偏差；Beckhoff示例寄存器0x0920:0x0927 | 拓扑路径传播延迟 |
| Drift compensation | 运行期间校正参考时钟与本地时钟频率差/长期漂移 | 一次性的拓扑延迟测量 |
| SYNC0/SYNC1 | ESC基于DC时间产生的从站应用同步事件 | 传播延迟本身或主站任务完成时刻 |

传播延迟用于描述路径和设置System Time Delay；偏移补偿解决初始本地时间差；漂移补偿解决运行期频率差。它们在DC同步流程中相关，但不能折算成同一测量值。

## 5. ESC测量算法的关键限制

1. 手册说明传播延迟测量不要求各从站时钟先同步。由于不同从站的本地时钟尚未同步，其原始时间戳不能直接跨从站相减；应使用同一个ESC不同端口接收时间的差值，并结合拓扑和对应ESC的处理/转发延迟参数。
2. Beckhoff v2.5列出的Receive Time Port 0～3及0x0918:0x091F等寄存器，以及0x0928:0x092B System Time Delay，均属于该ESC资料的实现说明；目标设备是否实现这些寄存器/功能必须核对具体型号。
3. 部分ESC的时间戳锁存触发依赖对Port 0的广播写入；对这种实现，环网上仍有其他帧在途可能导致时间戳不对应同一测量帧。应按该型号手册保证测量时机，不能把“测量前清空环网”写成所有ESC的通用要求。
4. ET1200的0x0936接收时间锁存模式和反向/转发方向测量限制是特定型号实现；ESC20等其他产品限制也须按型号资料确认。
5. Section I/II是Beckhoff ESC系列通用章节，手册明确提醒其中某些功能或寄存器可能未在具体芯片实现；必须查对应型号Section III、寄存器表、ESI及修订版。
6. 拓扑、布线、从站替换、环网/冗余连接和ESC/PHY型号变化后，应重新评估传播延迟测量和补偿结果。

## 6. 术语、关系及ID映射处置

- **RBS-TERM-0958**：保留为唯一活动“传播延迟补偿 / Propagation-delay compensation”主条目；范围聚焦EtherCAT DC拓扑路径延迟。
- **RBS-TERM-1037**：保留原ID和来源元数据，标记历史映射并映射至0958。
- 0958相关术语设置为0148（Distributed Clocks体系）、0261（DC同步过程）和0957（DC参考时钟）。
- 0148、0261和0957相应增加对0958的related_terms引用，形成可追溯关联。历史行1037仅关联canonical 0958。
- 全库扫描未发现其他活动术语的related_terms引用1037，故无需将入向引用迁移至0958；原1037 related_terms为空。

## 7. 已更新文件

- resources/datasets/robot-servo-terminology.csv
- resources/datasets/terminology-id-mapping.csv
- resources/sources.md：扩充既有SRC-01-0563，复用该PDF来源ID
- resources/webpages/beckhoff-esc-propagation-delay-measurement.md
- 01.01_基本概念与定义.md：更新56.87.13、56.91.11
- README.md、根Taskplan.md、当日日志
- 全局术语碰撞清单追加第22节

## 8. 验证结果

- 术语CSV：1205条数据记录、14列；ID唯一连续（0001–1205）。
- 历史ID映射台账：42条；legacy ID唯一，所有canonical target存在。
- 活动术语：1163条；活动中文首选词重复组51组，英文首选词重复组48组（英文大小写敏感，精确比较）。
- source_id未解析引用：0；related_terms未解析目标：0。
- 活动术语对旧ID1037的残留引用：0；映射目标存在性：通过。
- 0958为活动主条目；1037状态：历史映射（非首选条目）。

## 9. 限制

本轮核对的是公开ETG/Beckhoff文档与仓库已有来源记录，详细测量算法和寄存器地址主要来自Beckhoff ESC Technology v2.5。没有对目标ESC在线读取0x0900、0x0920、0x0928或0x0936；没有实际执行传播延迟测量、环网/冗余方向测试、示波器时间差测量、EtherCAT HIL或机器人实机验收。因此，本次结论是术语定义和厂商公开实现文档的核验，不是目标硬件能力确认。

## 10. 官方参考资料

- Beckhoff ESC Technology v2.5 (2025-07-28)：https://download.beckhoff.com/download/document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_v2.5.pdf
- Beckhoff EtherCAT Distributed Clocks：https://infosys.beckhoff.com/content/1033/ethercatsystem/2469118347.html
- ETG EtherCAT Technology – Distributed Clocks：https://www.ethercat.org/en/technology.html
