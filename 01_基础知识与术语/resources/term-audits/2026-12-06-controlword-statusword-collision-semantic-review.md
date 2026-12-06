# CiA 402 Controlword / Statusword 术语碰撞语义审查与治理

- 日期：2026-12-06
- 章节：01 基础知识与术语 / 01.01 基本概念与定义
- 研究游标：56.101（保持不变）
- 审查对象：RBS-TERM-0093、0094、1056、1057
- 结果：两对同义重复记录归一；保留两个独立的活动概念，不将控制请求与状态反馈合并。

## 1. 语义判定

| 概念 | 活动主条目 | 历史ID | 标准对象 | 判定 |
|---|---|---|---|---|
| 控制字 / Controlword | RBS-TERM-0093 | RBS-TERM-1056 | CiA 402 0x6040 | 同义重复，0093保留 |
| 状态字 / Statusword | RBS-TERM-0094 | RBS-TERM-1057 | CiA 402 0x6041 | 同义重复，0094保留 |

0093与1056都描述主站写入的CiA 402控制字对象；0094与1057都描述驱动器回报的状态字对象。两对候选定义、对象索引和职责相同，范围差异仅是后续新增条目写得更接近具体使能序列，而未形成不同层级或独立对象。故按同义重复处理。

Controlword与Statusword彼此**不是**同义词：前者是命令/请求输入，后者是设备状态反馈。两者共同参与PDS FSA，但必须保留为两个独立条目。

## 2. 词条治理

- RBS-TERM-0093保留为唯一活动Controlword条目，增强定义，明确0x6040为16位对象、请求状态转换及控制功能、状态转换受设备内部/外部条件影响。
- RBS-TERM-0094保留为唯一活动Statusword条目，增强定义，明确0x6041为16位状态反馈、包含FSA状态和设备定义的附加标志。
- RBS-TERM-1056保留原始ID、原定义、scope、来源ID和版本信息，状态改为“历史映射（非首选条目）”，映射到0093。
- RBS-TERM-1057保留原始ID、原定义、scope、来源ID和版本信息，状态改为“历史映射（非首选条目）”，映射到0094。
- 检查CSV的related_terms入向引用：没有其他条目引用1056或1057；无需迁移入向关联。历史行仅增加指向对应主条目的映射关系。
- 不修改RBS-TERM-0095 CiA 402 drive state machine、0087 Drive mode of operation、0270 Modes of Operation Display及EtherCAT ESM条目；通过主条目关联表达边界，不把状态机、控制/状态字和运行模式合并。

## 3. 对象语义与实现边界

### 3.1 Controlword（0x6040）

主站/控制器写入驱动器的16位控制字段。它向CiA 402 PDS FSA提出状态转换请求，也可能承载模式专用或产品扩展控制位。常见控制动作涉及Switch on、Enable voltage、Quick stop、Enable operation和Fault reset。

控制字写入成功不代表设备已经完成状态转换。实际结果取决于当前FSA状态、驱动器内部准备条件、故障、外部使能/安全输入、制动器时序和设备参数。必须读取Statusword观察真实状态。

### 3.2 Statusword（0x6041）

驱动器回报给主站/控制器的16位状态字段。核心用途是报告PDS FSA状态；还可能包含Warning、Remote、Internal limit active、Drive follows command value、计数器、模式专用等附加标志。

解码时应区分FSA状态编码与附加状态位，按适用CiA版次和产品手册使用掩码/值判定；不能将完整16位寄存器与单一固定常量比较作为唯一状态判断。

### 3.3 位定义不能跨产品机械复制

TI AM263PX Industrial Communications SDK 2026示例列出bit0～3为常见状态控制、bit4～6为模式专用、bit7为Fault reset。Beckhoff AX8xxx对象页则将bit5～6用于Output cycle counter、bit8用于Halt；Beckhoff EL72x1页面又对部分位采用不同定义或保留安排。这些资料用于说明常见语义和产品差异，不构成对所有驱动器的统一位分配声明。

最终实现须核对：
- CiA 402适用版次、设备类别和可选功能；
- 具体驱动器型号、固件及对象字典；
- EDS/ESI、PDO Mapping/Assignment和在线对象值；
- 设备手册对保留位、厂商位、模式位、计数器位和复位边沿条件的说明。

### 3.4 PDO方向与层级边界

CiA 402常见默认过程数据方向是驱动器接收Controlword（RPDO/RxPDO），驱动器发送Statusword（TPDO/TxPDO）。Beckhoff AX8xxx对象页也列出Receive/Transmit PDO方向，但实际PDO映射和可配置性以设备为准。

Controlword/Statusword属于CiA 402驱动功能接口；PDS FSA是驱动内部功能状态机；EtherCAT ESM的INIT/PRE-OP/SAFE-OP/OP是通信状态机；0x6060/0x6061是运行模式请求/显示；0x6064/0x606C/0x6077等是实际位置/速度/转矩对象。这些概念相关但不可互换。

Quick stop是配置文件定义的驱动停止请求/行为，不代表安全额定功能；不得把Controlword普通命令、通信中断或Quick stop当成STO或急停的替代品。

## 4. 来源核验

- SRC-01-0047 / SRC-01-0530：CiA官方CiA 402系列概述。明确状态由有限状态自动机描述，控制字触发状态变化，状态字指示当前状态；控制字/状态字和命令/实际值通常映射至相应RPDO/TPDO。公开概述不替代受控规范全文。
- SRC-01-0051：Beckhoff ET9300及Quick stop对象资料，支撑FSA与Quick stop边界。
- SRC-01-0493：ABB FECA-01官方用户手册，作为ABB产品实现及使能状态转换示例。
- SRC-01-0494：TI AM243x SDK 09.02.00.09官方示例，作为嵌入式CiA 402示例。
- SRC-01-0495：Festo CMMT-ST 2025-07m官方软件/现场总线手册，作为产品FSA、控制字及状态字示例。
- SRC-01-0556：TI AM263PX SDK 2026官方示例，交叉核对0x6040/0x6041、常见FSA状态与控制位。
- SRC-01-0557：Beckhoff AX8xxx和EL72x1官方对象资料，交叉核对UINT16、PDO方向、附加状态位及产品间位定义差异。

## 5. 验证结果

- CSV：1,205条数据记录、14列；RBS-TERM-0001～1205唯一且连续。
- 历史ID映射台账：累计26条；与CSV历史映射状态行数一致。
- 活动术语：1,179条。
- 活动首选词重复组（中文去除首尾空格；英文大小写敏感）：中文66组、英文62组。
- source_id引用目标均存在；related_terms目标均存在。
- 1056/1057历史ID没有残留入向related_terms引用；每条历史记录只保留指向其对应主条目的出向映射。
- 更新01.01正文46.7、章节README、全局碰撞盘点、根Taskplan和当日日志。

## 6. 证据边界与未完成事项

本轮是公开资料交叉核验和知识库术语治理。未连接真实伺服驱动器，未采集0x6040/0x6041在线对象值，未执行状态机自动化测试、故障复位测试、PDO方向实测或HIL/实机验证。位表、对象可访问性和转换条件仍需对具体采购型号/固件逐项核对。01.01研究游标56.101不变，01.01未验收，不进入01.02。
