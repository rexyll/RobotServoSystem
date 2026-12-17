# Transactional Outbox 与幂等消费来源摘要（56.432）

获取日期：2026-12-17

## SRC-01-1234 — AWS Prescriptive Guidance: Transactional outbox pattern
https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html
用于说明本地业务数据与 outbox 事件必须同事务提交；relay 将事件发往 broker；消息可能重复，因此 consumer 应跟踪已处理消息并实现幂等；事件顺序需要显式保证。

## SRC-01-1235 — Azure Architecture Center: Transactional Outbox
https://learn.microsoft.com/en-us/azure/architecture/databases/guide/transactional-out-box-cosmos
用于补充 outbox 保存业务事件、独立 worker 发布、at-least-once 交付和顺序处理要求。文档也指出实现细节依赖存储和消息系统。

## SRC-01-1236 — AWS Well-Architected: Make mutating operations idempotent
https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/rel_prevent_interaction_failure_idempotent.html
用于稳定幂等 token 在消费者链路传递、下游也需承担幂等职责的原则。

## SRC-01-1237 — AWS Builder Center: Implementing the Transactional Outbox Pattern on AWS
https://builder.aws.com/content/3LwLUSKVt7SWMEt2WrQQL3pY086/implementing-the-transactional-outbox-pattern-on-aws-solving-the-dual-write-problem
用于发布成功后、本地标记成功前发生崩溃会导致重复发布的故障窗口说明。作为辅助工程解释，核心模式以 AWS Prescriptive Guidance 官方架构指导为主。

来源仅保留摘要和 URL，不复制原文。消息系统实际交付语义必须以所选 broker 产品、配置和版本文档为准；这些通用模式资料不构成机器人设备协议或功能安全规范。
