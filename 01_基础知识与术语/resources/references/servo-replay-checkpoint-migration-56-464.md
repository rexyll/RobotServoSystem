# 56.464 来源摘要：检查点 schema v1→v2 显式迁移

## SRC-01-1389 — Protocol Buffers, Language Guide (proto3): Updating a Message Type
- 页面：https://protobuf.dev/programming-guides/proto3/
- 访问日期：2026-12-20。
- 相关主题：Updating a Message Type / Backwards-compatibility issues。
- 用途：说明 Protobuf schema 演进需要遵守协议特定的字段编号、可选字段和类型规则；不应将一种 wire format 的兼容规则直接推广到 JSON 或其他快照格式。
- 本专题使用该资料作为协议兼容性设计对照，不使用 Protobuf 编码。

## SRC-01-1390 — Protocol Buffers, Proto Best Practices
- 页面：https://protobuf.dev/programming-guides/dos-donts/
- 访问日期：2026-12-20。
- 相关主题：Do not re-use a tag number；Reserve tag numbers for deleted fields；客户端/服务器不同步更新的风险。
- 用途：说明版本演进应考虑旧数据、回滚和不同版本 reader/writer 并存；本专题据此采用显式版本和明确迁移 ID，而非假设所有部署同步升级。

## SRC-01-1391 — JSON Schema, Understanding JSON Schema: Object
- 页面：https://json-schema.org/understanding-json-schema/reference/object
- 访问日期：2026-12-20。
- 相关主题：Required Properties / Additional Properties。
- 用途：用于理解显式 required 字段和 additionalProperties=false 的严格对象 schema 策略；本专题在 Python 中实现等价的固定字段检查，不引入 JSON Schema runtime。
