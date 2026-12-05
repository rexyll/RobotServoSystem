# ODVA EtherNet/IP、CIP Motion与CIP Sync摘要

- 官方资料：https://www.odva.org/publication_download/ethernet-ip-technology-overview/；https://www.odva.org/technology-standards/key-technologies/ethernet-ip/
- 来源编号：SRC-01-0473；访问日期：2026-12-05。

## 消息类型

EtherNet/IP基于标准Ethernet和TCP/IP/UDP/IP承载CIP。显式消息主要用于请求响应、配置和诊断；隐式I/O连接用于周期控制数据，并支持Producer/Consumer模型。

## 运动与同步

CIP Motion提供运动控制扩展，CIP Sync用于设备时钟同步。是否具备高性能多轴运动能力取决于控制器、驱动器、连接资源、同步配置和产品认证。普通EtherNet/IP I/O能力不代表CIP Motion能力。