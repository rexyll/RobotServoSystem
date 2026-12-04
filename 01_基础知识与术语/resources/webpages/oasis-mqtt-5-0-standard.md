# OASIS MQTT Version 5.0

- 来源：SRC-01-0317
- 官方链接：https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html
- 核验日期：2026-12-04

MQTT 5.0 是客户端/服务器发布订阅消息传输协议，适合设备遥测、异步生产事件和边缘到平台数据交换。工程上应增加业务事件 ID、幂等消费者、序号、时间语义、ACL、TLS、重试和对账。

限制：QoS 不等于跨系统事务或端到端 exactly-once；不用于伺服硬实时周期指令闭环。