# EtherCAT SYNC0 / SYNC1 术语碰撞语义复核与治理

- 日期：2026-12-06
- 审查对象：RBS-TERM-0959 / 1039（SYNC0）；RBS-TERM-0960 / 1040（SYNC1）
- 决策：分别保留 0959 为 SYNC0 活动主条目、0960 为 SYNC1 活动主条目；1039→0959、1040→0960。SYNC0 与 SYNC1 是不同事件信号，绝不互相合并。
- 证据边界：ETG 官方从站实现指南、Beckhoff ESC 官方技术手册、IgH EtherCAT Master API 与 Beckhoff AX5000 产品资料；未执行实际 ESC 寄存器测试、示波器测试、驱动器 HIL 或机器人实机验收。

## 1. 原始记录与碰撞确认

| 碰撞组 | 活动候选 | 后批候选 | 原始差异 |
|---|---|---|---|
| SYNC0 | RBS-TERM-0959 | RBS-TERM-1039 | 同一 SYNC0 DC 同步事件，来源批次和范围说明不同 |
| SYNC1 | RBS-TERM-0960 | RBS-TERM-1040 | 同一 SYNC1 DC 同步事件，来源批次和范围说明不同 |

两组都是同一信号术语在重复导入批次中重复记录，不是两个不同硬件信号。主条目采用较早建立且已存在的 0959/0960，后续 ID 作为历史映射保留。旧行不删除、不改号。

## 2. 两个信号的技术边界

### 2.1 SYNC0（RBS-TERM-0959）

SYNC0 是支持 EtherCAT Distributed Clocks 的 ESC 按 DC 时间和配置生成的同步事件/中断/输出。ETG.2200 V3.2.3 §4.4.7 将 DC 同步描述为 ESC 按 DC timer 产生事件，并以额外中断信号触发从站应用；Beckhoff ESC Technology v2.5 §9.2.3 说明同步单元可配置 Start Time、SYNC0 Cycle Time 和脉冲模式。

因此，主定义采用“按配置产生的基础 DC 同步事件”表述；不宣称它在每个产品上必然输出到外部引脚、必然触发 ADC，或直接决定驱动器内部控制环的采样/更新时刻。

### 2.2 SYNC1（RBS-TERM-0960）

SYNC1 是另一条同步事件/输出，不能当作 SYNC0 的别名或同义词。它与 SYNC0 的具体关系是 ESC 实现问题：

- ETG.2200 V3.2.3 将 DC（SYNC0/SYNC1）作为从站应用同步触发机制的一类。
- Beckhoff ESC Technology v2.5 §9.2.3.5 说明其 SYNC1/SYNC2/SYNC3 为依赖 SYNC0 的派生 SyncSignals，可以按各自寄存器配置相对 SYNC0 的时序；SYNC1 为示例，SYNC2/SYNC3 使用相同方式。
- 在该 Beckhoff ESC 实现中，SYNC1 Cycle Time=0 时 SYNC1 reflects SYNC0；非零时可按配置在 SYNC0 脉冲之后产生。该设置不能不加限定地称为 SYNC1 独立重复周期，必须区分 SYNC0 周期与派生信号相对 SYNC0 的时间偏移。
- Beckhoff AX5000/SyncManager 文档示例显示，可用 SYNC1 对输入锁存 Start Latch 或输出驱动 Start Driving Outputs 做时序偏移。该使用方式属于具体设备/从站应用能力，不可推广为所有 EtherCAT 驱动器必有。

因此，主条目定义同时表达“第二路事件”和“具体时序取决于 ESC/ESI/固件”；Beckhoff 派生关系、寄存器行为和移位应用作为厂商实现示例，不作为跨厂商强制定义。

### 2.3 二者与 DC、主站任务和从站应用的关系

需要区分：
1. Distributed Clocks：从站 ESC 的本地时钟及同步机制。
2. SYNC0/SYNC1：基于 DC 时间产生的事件/中断/输出。
3. 主站任务：准备 PDO、处理反馈和调用主站 API 的主机任务。
4. 从站应用任务：由 ESC 事件触发或经本地调度执行的数据复制、输入采样、计算及输出动作。
5. 机械反馈和执行响应：还受 ADC、编码器、滤波、固件执行和 PWM 等内部延迟影响。

SYNC 事件对齐不等于所有内部动作同时发生；主站任务迟到也可能造成帧数据错过预期锁存窗口。必须分别观测事件触发、PDO 帧到达、Input Latch、Outputs Valid 和控制环实际消费时间。

## 3. 直接来源与来源等级

| 来源 ID | 资料 | 在本次审查中的作用 |
|---|---|---|
| SRC-01-0156 | ETG.2200 EtherCAT Implementation Guide V3.2.3，2026-03-06 Release | DC SYNC0/SYNC1 事件作为从站应用同步触发方式的直接依据 |
| SRC-01-0157 | EtherCAT Device Protocol Poster | DC、SYNC/LATCH、从站同步功能的协议概览 |
| SRC-01-0175 | IgH EtherCAT Master 1.6.13 Application Interface | 主站配置 SYNC0/SYNC1 周期/因子、shift 和 DC 时间的 API 语义 |
| SRC-01-0158 | Beckhoff AX5000 Information System | NC/PLC 任务与 Sync1 同步消费时序的产品案例；限 AX5000/TwinCAT 语境 |
| SRC-01-0563 | Beckhoff ESC Hardware Data Sheet Section I – Technology v2.5，2025-07-28 | SYNC0/派生 SYNC1 的生成方式、寄存器和设备能力边界 |

新增 SRC-01-0563，来源摘要保存在 `resources/webpages/beckhoff-esc-sync0-sync1-generation.md`。手册为受版权保护的官方 PDF，本项目只保存自有要点摘要，不镜像 PDF 全文。

### 3.1 原始来源列表的纠正和保留

0959 原来源 SRC-01-0458～0463 混入 Linux PREEMPT_RT、Linux 定时器和 cyclictest 等主机实时调度资料；这些不是 SYNC0 信号的直接定义来源。1039 原来源 SRC-01-0486～0492 混合 EtherCAT/DC、IgH、Linux PREEMPT_RT 和 PROFINET IRT 等背景资料，其中 0490 已在前一轮审查标注为重复的 Linux PREEMPT_RT 登记、0491 为 PROFINET IRT。两条历史记录仍完整保留原来源字段，但活动定义只采用与 DC/SYNC 事件直接相关的 ETG、Beckhoff 和 IgH 来源。

## 4. ID、关系与迁移决定

- RBS-TERM-0959：保留为 SYNC0 唯一活动主条目；更新定义、scope、source IDs、证据等级和相关术语。
- RBS-TERM-1039：保留旧 ID 和原始元数据，状态改为“历史映射（非首选条目）”，映射至 0959。
- RBS-TERM-0960：保留为 SYNC1 唯一活动主条目；更新定义、scope、source IDs、证据等级和相关术语。
- RBS-TERM-1040：保留旧 ID 和原始元数据，状态改为“历史映射（非首选条目）”，映射至 0960。
- 两对旧行的 related_terms 原来均为空；扫描全库未发现其他词条对 1039 或 1040 的入向引用，故没有遗留关联需要迁移。
- 两条活动主条目现在互相建立 related_terms 关联，并分别关联 DC（0148）、分布式时钟同步（0261）与同步相位偏移（0289）。这种互相关联表达技术关联，不表示同义。
- 术语主条目与历史映射均不删除、不重新编号。

## 5. 已更新的文件

- `resources/datasets/robot-servo-terminology.csv`
- `resources/datasets/terminology-id-mapping.csv`
- `resources/sources.md`：新增 SRC-01-0563
- `resources/webpages/beckhoff-esc-sync0-sync1-generation.md`
- `01.01_基本概念与定义.md`：更新 51.7 和 56.87.14
- `README.md`、根 `Taskplan.md`、当日日志
- 全局碰撞清单追加第 21 节

## 6. 验证与限制

**实际验证结果：**
- 术语 CSV：1,205 条数据行、14 列；ID 唯一且连续；所有数据行列数一致。
- 历史映射台账：41 条历史映射、15 列；legacy ID 唯一，所有 canonical target 均存在。
- 活动术语 1,164 条；历史映射行 41 条。活动中文首选词重复组 52 组，英文首选词重复组 48 组（英文大小写敏感）。
- source_id 未解析引用 0；related_terms 未解析目标 0。
- 活动条目对历史 ID 1039/1040 的引用均为 0；映射目标分别为 0959 和 0960。
- 0959 与 0960 状态均为唯一活动主条目，且存在双向 related_terms 关联。
- 专项报告、SRC-01-0563 来源摘要、01.01 正文、章节 README、根 Taskplan、当日日志及全局碰撞清单均已回读确认。

本轮是公开文档核验与知识库治理，没有对任何 ESC 的 DC 寄存器进行在线读写，没有用示波器验证 SYNC0/SYNC1 波形，没有连接真实伺服驱动器，也没有进行 EtherCAT HIL 或机器人实机测试。不能据此宣称具体设备支持 SYNC1、特定引脚复用状态、准确相位、输入锁存或输出生效时序；这些均须按型号与固件逐项确认。

## 7. 官方参考链接

- ETG.2200 V3.2.3： https://www.ethercat.org/download/documents/ETG2200_V3i2i3_G_R_EtherCATImplementationGuide.pdf
- ETG.2200 官方版本目录： https://www.ethercat.org/ETG2200/
- Beckhoff ESC Technology v2.5： https://download.beckhoff.com/download/document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_v2.5.pdf
- Beckhoff EtherCAT synchronization modes： https://infosys.beckhoff.com/content/1033/ethercatsystem/2469122443.html
- IgH EtherCAT Master 1.6.13 API： https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
