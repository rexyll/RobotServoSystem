# Beckhoff EtherCAT：SyncManager与PDO Assignment资料摘要

> 核验日期：2026-12-06。下述内容是Beckhoff工程文档中的从站配置说明/实例，不构成所有厂商从站的固定映射表。

## 官方来源

- **SRC-01-0555 — Detailed description of Process Data tab**  
  https://infosys.beckhoff.com/content/1033/ps2001-2420-1001/10834607243.html
- **SRC-01-0482 — PDO Assignment and CoE object mapping**  
  https://infosys.beckhoff.com/content/1033/el252x/1858080267.html
- **SRC-01-0167 — EPP1111 CoE objects**  
  https://download.beckhoff.com/download/document/io/ethercat-box/epp1111en.pdf

## SyncManager常见方向

对具有Mailbox的设备，Beckhoff文档示例中：
- SM0作为Mailbox输出（MbxOut）；
- SM1作为Mailbox输入（MbxIn）；
- SM2用于输出过程数据；
- SM3用于输入过程数据。

该编号和方向是常见设备架构示例。最终必须按具体从站的ESC能力、ESI/SII、在线对象、Mailbox长度和产品手册核验。

## PDO与Assignment方向

- 对输出SM选择时显示对应RxPDO；对输入SM选择时显示对应TxPDO。
- RxPDO/TxPDO方向以从站为参照；通常主站写入从站的控制/目标数据是RxPDO，从站返回主站的状态/反馈数据是TxPDO。
- 0x1C12是RxPDO Assignment，表项指定采用哪些RxPDO Mapping对象；0x1C13是TxPDO Assignment，指定采用哪些TxPDO Mapping对象。
- 0x1600系列通常用于RxPDO Mapping；0x1A00系列通常用于TxPDO Mapping。范围与对象是否读写、固定/可选、是否可下载均依设备。
- PDO Mapping定义一个PDO内部包含哪些对象字典字段、位长度与顺序；PDO Assignment定义哪些PDO Mapping对象分配给SM；SM管理ESC缓冲区/数据访问；三者职责不能混淆。
- Beckhoff文档指出某些PDO assignment/configuration的下载功能是可选的，并非所有从站均支持同样方式的运行时配置。

## 工程应用建议

配置后应回读在线对象字典/Assignment/Mapping，核对SM通道方向、数据长度、过程映像偏移和设备固件。不能只根据GUI列表或ESI静态声明认定映射已生效。
