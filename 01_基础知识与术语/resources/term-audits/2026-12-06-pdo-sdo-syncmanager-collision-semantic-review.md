# PDO / SDO / SyncManager及相关术语碰撞审查与治理报告（2026-12-06）

## 1. 审查范围与总结果

审查并治理以下8组同义/近义重复记录，所有旧ID均保留，不删除或重新编号：

| 概念组 | 活动主条目 | 历史映射ID |
|---|---|---|
| Object Dictionary | RBS-TERM-0272 | RBS-TERM-1006 |
| Process Data Object / PDO | RBS-TERM-0274 | RBS-TERM-0970、RBS-TERM-1009 |
| RxPDO / Receive PDO | RBS-TERM-0971 | RBS-TERM-1011 |
| TxPDO / Transmit PDO | RBS-TERM-0972 | RBS-TERM-1012 |
| Service Data Object / SDO | RBS-TERM-0273 | RBS-TERM-0976、RBS-TERM-1010 |
| SyncManager | RBS-TERM-0283 | RBS-TERM-0973 |
| FMMU | RBS-TERM-0284 | RBS-TERM-0974 |
| CoE | RBS-TERM-0975 | RBS-TERM-1018 |

本轮新增历史ID映射10条，历史映射累计24条；活动术语1,181条。术语CSV仍为1,205条数据记录、14列，RBS-TERM-0001～1205保持唯一且连续。

## 2. 主要语义边界

### 2.1 Object Dictionary 与跨协议对象模型

RBS-TERM-0272保留为CANopen / EtherCAT CoE对象字典主条目。对象通常按16-bit Index、8-bit Sub-index组织，并具有数据类型、访问属性和对象语义。原RBS-TERM-1006把CIP与PROFINET也直接纳入同一对象字典范围，边界过宽：CIP Object Model采用Class/Instance/Attribute结构，PROFINET参数访问需区分Record Data与slot/subslot/index。相关跨协议对象模型应分别建模，不能静默套用CANopen OD术语。

### 2.2 PDO：CANopen通信对象与EtherCAT CoE过程数据通道

PDO统一由RBS-TERM-0274承载，但正文区分两种底层传输语境：

- CANopen CC PDO是高优先级控制/状态数据通信对象；一个PDO由单个CAN CC帧承载，应用数据最多8 byte。其通信参数记录描述COB-ID/触发属性，映射参数记录描述PDO载荷中的对象字典字段。触发可为事件/定时、远程请求、与SYNC相关的同步周期或同步非周期方式。
- EtherCAT CoE沿用CANopen对象/映射语义；PDO Mapping与Assignment描述从站过程数据的组织方式，但实际周期过程数据经EtherCAT过程数据通道交换，不是每个周期通过SDO mailbox传输。

CANopen CC的8-byte帧限制不能推广为CANopen FD或EtherCAT PDO数据长度；不同协议的帧、数据报及过程映像容量需分别核验。

### 2.3 PDO Mapping、PDO Assignment与通信参数并不重复

保留以下独立概念：
- RBS-TERM-0275 PDO Mapping：描述一个PDO内部映射哪些对象字典字段、Sub-index、位长度和顺序。
- RBS-TERM-0276 PDO Assignment：描述哪些PDO Mapping对象被分配到从站接收/发送过程数据通道；EtherCAT CoE常见对象为0x1C12（RxPDO Assignment）和0x1C13（TxPDO Assignment）。
- RBS-TERM-1013 PDO Communication Parameter：描述PDO通信标识/COB-ID与触发/计时属性。
- RBS-TERM-1014 PDO Mapping Parameter：对象字典中描述PDO映射字段布局的参数记录。

其中0x1400–0x15FF、0x1800–0x19FF是CANopen CC常见Rx/Tx PDO communication parameter对象区域；0x1600–0x17FF和0x1A00–0x1BFF是常见Rx/Tx PDO mapping区域。具体对象、范围及是否可读写或动态修改依profile、设备和固件。

### 2.4 RxPDO / TxPDO方向

RBS-TERM-0971定义RxPDO；RBS-TERM-0972定义TxPDO。Receive/Transmit方向以设备/从站为参照：
- RxPDO：从站接收自主站/网络发送方的数据，在常见EtherCAT伺服拓扑中通常对应主站写入驱动器的控制字和目标值。
- TxPDO：从站发送到主站的数据，在常见EtherCAT伺服拓扑中通常对应驱动器返回的状态字和实际值。

不能按主站变量名称倒置方向，也不能将主站的Input/Output和从站Rx/Tx混用。

### 2.5 SDO、CoE与Mailbox的层级

RBS-TERM-0273为SDO主条目。SDO是client/server对象字典访问服务；EtherCAT CoE通过Mailbox承载相应SDO对象访问。CoE是EtherCAT上的CAN应用协议，Mailbox是承载非周期服务的通道，SDO是对象读写服务，三者不是同义词。

CiA官方页面描述CANopen CC SDO的expedited、segmented/normal和block变体：expedited用于不超过4 byte的小数据；segmented将长数据分段（页面给出的单段应用数据最多7 byte）；block transfer按块确认，页面示例最多127个segment一块。这些帧/段规则属于CANopen CC语境，不自动适用于EtherCAT CoE mailbox。Complete Access与各传输变体的支持仍取决于对象、设备和主站实现。

RBS-TERM-0982 Mailbox Communication继续独立保留；它是通道/承载机制，依从站能力可承载CoE、FoE、SoE、EoE等服务，不等同于SDO。

### 2.6 SyncManager与FMMU

RBS-TERM-0283为SyncManager主条目，定义为EtherCAT ESC中管理主站与本地PDI对共享DPRAM缓冲区访问一致性/握手的机制。Mailbox模式与过程数据buffered模式承担不同通道用途。具有Mailbox的设备常见SM0/SM1用于Mailbox输出/输入，SM2/SM3常见用于输出/输入过程数据；这是常见架构示例，不是所有ESC/从站的固定硬编码表，最终需依据ESC能力、ESI/SII、在线对象和设备手册核对。

RBS-TERM-0284为FMMU主条目，定义逻辑过程数据地址到从站ESC本地物理地址区域的映射。FMMU不定义PDO内部对象字段，也不替代SM缓冲区访问管理。

### 2.7 IgH 1.6 API工程边界

IgH EtherCAT Master 1.6 API文档明确：
- ecrt_slave_config_pdos()及相关PDO配置API用于配置SyncManager、PDO Assignment和PDO Mapping；
- PDO entry应在master activate前的非实时配置上下文注册；
- ecrt_slave_config_sdo()用于添加配置阶段普通SDO下载；
- PDO Assignment对象0x1C10–0x1C2F与PDO Mapping对象0x1600–0x17FF、0x1A00–0x1BFF，不应通过通用ecrt_slave_config_sdo()重复配置，应使用ecrt_slave_config_pdos()及相关API。

这是IgH 1.6的具体API使用规则，不应不加版本核验地推广到其他主站。

## 3. 明确保留的相邻术语

以下术语相关但不是重复项，保留原ID与独立定义：
- RBS-TERM-0275 PDO Mapping、0276 PDO Assignment；
- RBS-TERM-1013 PDO Communication Parameter、1014 PDO Mapping Parameter；
- RBS-TERM-1015 Expedited Transfer、1016 Segmented Transfer、1017 Block Transfer；
- RBS-TERM-0982 Mailbox Communication；
- RBS-TERM-1019 Domain Process Image；
- RBS-TERM-1007 Index、1008 Sub-index。

上述术语已补充与主条目的related_terms关系，不进行合并。

## 4. 来源与资料归档

新增来源：
- SRC-01-0553：CiA CANopen PDO protocol（官方页面）。
- SRC-01-0554：CiA CANopen SDO protocol（官方页面）。
- SRC-01-0555：Beckhoff Detailed description of Process Data tab（官方产品文档）。

同时细化SRC-01-0481 IgH EtherCAT Master 1.6 API说明。资料摘要已归档：
- resources/webpages/cia-pdo-sdo-mapping.md
- resources/webpages/beckhoff-coe-pdo-assignment.md
- resources/webpages/igh-ethercat-1.6-pdo-domain-sdo.md
- resources/webpages/cia301-object-dictionary-sdo-pdo-overview-2026.md

来源网页用于定义和产品/主站实现交叉核验，不替代CiA/ETG规范全文、实际设备手册和目标固件验证。

## 5. 一致性验证与证据限制

- CSV：1,205条记录、14列，ID唯一且连续。
- 新增历史映射10条，历史映射累计24条；映射台账24条与CSV历史映射状态记录数一致。
- 活动术语1,181条；活动中文首选词重复组67组、英文首选词重复组64组（首尾空格去除；英文大小写敏感）。
- 全部source_id均可在sources.md解析；全部related_terms目标均存在。
- 历史行原始ID、定义、scope和原source_id均保留；所有入向related_terms已重定向至主条目。
- 本轮完成公开资料研究、词条治理及文档更新；未对真实伺服驱动器实施在线重映射、Mailbox/SDO访问压力测试、PDO周期锁存/HIL或实机性能验收。
- 01.01研究游标保持56.101；未验收01.01，未进入01.02。
