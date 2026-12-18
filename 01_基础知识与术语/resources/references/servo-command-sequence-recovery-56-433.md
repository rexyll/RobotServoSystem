# 56.433 参考来源摘要

访问日期：2026-12-18。

## SRC-01-1238 — AWS Prescriptive Guidance: Transactional outbox pattern
https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html

AWS 指出 outbox relay 可能产生重复事件，消费者应幂等处理；通知顺序应与业务更新顺序一致。用于支持按 aggregate/axis 分区与顺序发布设计，不定义伺服设备 wire protocol。

## SRC-01-1239 — RabbitMQ: Queues / Message ordering
https://www.rabbitmq.com/docs/queues
https://www.rabbitmq.com/docs/semantics

RabbitMQ queue 为 FIFO，但多 channel/connection 发布会并发交错；priority、多个 active consumers 与 requeue/redelivery 可能改变消费者观察到的顺序。说明 broker FIFO 是有条件的，不等于端到端设备执行顺序。

## SRC-01-1240 — RabbitMQ: Consumer acknowledgements and publisher confirms
https://www.rabbitmq.com/docs/confirms

Publisher confirms 与 consumer acknowledgements 是彼此独立的机制；confirm 可异步到达，应用不应依赖其回执顺序推断消息顺序。用于区分 broker 接收确认、consumer 处理确认和设备执行确认。

## SRC-01-1241 — Apache Kafka Protocol: Partitioning and bootstrapping
https://kafka.apache.org/protocol/

Kafka partition 是有序 commit log，offset 在 partition 内递增；生产者需明确将相关消息路由到同一 partition。用于对比顺序保证的分区作用域，不能推广为跨 partition 全局顺序。

## 证据分级与限制

以上为 E1 官方产品/架构文档，说明消息系统各自的顺序与确认语义。它们不定义伺服驱动器命令序号、boot epoch、last accepted/last completed 反馈或物理动作恢复协议。相关设计必须以具体驱动器与总线 profile 的厂商文档为准。本专题模型与测试是应用层研究假设，不构成标准符合性或 HIL 证据。
