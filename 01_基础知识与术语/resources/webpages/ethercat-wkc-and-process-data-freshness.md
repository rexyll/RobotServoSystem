# EtherCAT WKC、过程数据访问与watchdog资料摘要

## 来源
- SRC-01-0584：EtherCAT Technology Group, *EtherCAT Diagnosis for Users*（2018），https://www.ethercat.org/download/documents/ethercat_diagnosis_for_users.pdf
- SRC-01-0585：Beckhoff, *EtherCAT ESC Datasheet, Section I – Technology*, v2.5，https://download.beckhoff.com/download/document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_v2.5.pdf

## 核心内容
ETG诊断资料说明每个EtherCAT datagram携带16位WKC，主站按expected WKC判断访问是否符合预期；WKC错误时相关输入数据应被丢弃，不应直接发布给控制应用。WKC本质上是数字化的正确/不正确状态，不足以区分断链、从站复位、非OP状态等具体根因。

Beckhoff ESC技术资料进一步说明WKC由ESC按datagram访问成功规则递增；读、写及读写命令的增量不同。多字节datagram中，WKC不能证明每一个字节均已成功访问，因此不能把WKC当作逐字段完整性或设备采样计数。

## 工程边界
- expected WKC须按datagram命令、寻址及读写语义计算。
- WKC正确只证明对应访问按协议规则成功，不证明驱动器应用已更新新的反馈样本。
- WKC异常应结合从站状态、AL状态、链路诊断、datagram配置和PDO有效性进一步定位。
- 聚合PDO/多轴数据需额外的设备级样本序号、时间戳、有效位或分段诊断。

## 适用范围
用于56.107中WKC能力边界、异常输入数据处理和通信诊断分层；不作为驱动器内部采样同步或反馈新鲜度的直接证明。
