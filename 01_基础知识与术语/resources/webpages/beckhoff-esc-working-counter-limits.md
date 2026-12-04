# Beckhoff ESC Technology：WKC 计数规则及边界

- 来源 ID：SRC-01-0170
- 官方资料：https://download.beckhoff.com/download/Document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_v2.5.pdf
- 访问日期：2026-12-04

## 本项目核验摘录

- 每个 EtherCAT datagram 末尾含 16 位 WKC。
- 成功读操作 +1；成功写操作 +1；读写命令成功读 +1、成功写 +2，二者都成功 +3。
- ESC 硬件根据数据报访问结果增加计数；主站比较实际 WKC 与按命令/拓扑计算的期望值。
- 多字节数据报只要至少一个 byte/bit 成功读写，WKC 就可能按命令增加；因此 WKC 不能证明多字节数据中的每个字段均正确。

## 工程边界

WKC 只证明相应 datagram 的计数条件满足，不证明 PDO 语义、数据新鲜度、应用任务消费、CiA 402 使能或电机运动结果。
