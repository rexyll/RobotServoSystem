# 机器人OT监测平台PoC验证与接口契约来源摘要

- 检索/核对日期：2026-12-08
- 用途：56.163 PoC计划、合成事件封套、接口适配器契约、端到端测试与安全门禁。
- 说明：本文件登记官方链接、范围与摘要；未保存受限标准全文、厂商私有手册或凭据。

## SRC-01-0910 — OpenTelemetry Protocol Specification 1.12.0

- 官方链接：https://opentelemetry.io/docs/specs/otlp/
- 版本：OTLP Specification 1.12.0；核对日期2026-12-08。
- 官方页面状态：Trace、Metric、Log信号为Stable；Profiles信号为Development。
- 关键用途：参考OTLP在gRPC/HTTP传输下的Export请求响应、部分成功、大小限制和错误处理。
- 重要边界：规范说明确认机制面向单个client/server节点对；多跳管线的端到端交付保证不在OTLP单跳ACK范围内。平台必须自行设计持久化、幂等、去重、重放和端到端证据。
- 本地归档：本摘要；不保存协议全文。
- 核验：E1，OpenTelemetry官方在线规范。

## SRC-01-0911 — OpenTelemetry Semantic Conventions for Events

- 官方链接：https://opentelemetry.io/docs/specs/semconv/general/events/
- 页面核对版本导航：Semantic conventions 1.45.0；页面状态Development；核对日期2026-12-08。
- 关键用途：事件名称应稳定标识事件结构；区分事件发生Timestamp与观察/接收ObservedTimestamp；事件属性应可过滤、分组、聚合和关联。
- 重要边界：该事件语义页面当前标记Development，不能当作稳定的强制标准；本专题借鉴其设计思想并单独定义机器人OT封套。
- 本地归档：本摘要。
- 核验：E1，OpenTelemetry官方在线规范页面状态。

## SRC-01-0912 — JSON Schema Specification

- 官方链接：https://json-schema.org/specification
- 当前规范：Draft 2020-12；页面指出2019-09为前一版本。
- 关键用途：描述事件JSON对象、必需字段、枚举、常量、类型和附加属性限制。
- 本地应用：resources/schemas/robot-ot-canonical-event-v1.schema.json引用Draft 2020-12元Schema。
- 重要边界：JSON Schema只定义结构约束；日期时间格式、跨字段时序逻辑、幂等性、资产授权和数据质量业务规则仍需额外验证。本项目当前核心审核器使用Python标准库逻辑检查，不依赖第三方JSON Schema运行时。
- 本地归档：本摘要和本项目自定义Schema。
- 核验：E1，JSON Schema官方规范页面。

## SRC-01-0913 — OPC Unified Architecture Part 4: Services

- 官方链接：https://reference.opcfoundation.org/specs/OPC-10000-4/full
- 在线版本导航：v1.05.07；核对日期2026-12-08。
- 关键用途：Read服务用于读取Node属性；MonitoredItems与Subscriptions用于订阅变量变化和事件通知。为只读采集适配器定义Read/订阅范围提供规范依据。
- 安全边界：协议具备写服务/方法调用等其他能力，不意味着监控客户端应请求这些能力。必须使用最小权限、明确NodeId白名单、身份验证、服务端授权与审计；在本PoC中只记录契约，不连接OPC UA Server。
- 本地归档：本摘要；不保存规范全文。
- 核验：E1，OPC Foundation在线规范页面。

## SRC-01-0914 — NIST SP 800-115 Technical Guide to Information Security Testing and Assessment

- 官方链接：https://csrc.nist.gov/pubs/sp/800/115/final
- 发布日期：2008-09；Final。
- 关键用途：支持安全测试计划、测试范围、授权对象、排除清单、后果/事件处理和结果分析等治理结构。
- 重要边界：该文档为通用信息安全测试指导且发布时间较早，不是机器人OT/功能安全规范，不能替代NIST SP 800-82 Rev.3、现行适用标准、工厂测试授权、变更审批和独立安全评审。
- 本地归档：本摘要；不复制完整PDF。
- 核验：E1，NIST官方出版物目录。

## 复用既有来源

- SRC-01-0905 — OASIS MQTT Version 5.0：QoS、会话状态和消息/会话过期。特别注意QoS不是端到端业务恰好一次保证。
- SRC-01-0883 — NIST SP 800-82 Rev.3：OT系统的性能、可靠性、安全及风险约束。
- SRC-01-0903/0904 — OpenTelemetry Collector架构与Agent-to-Gateway部署模式：供平台数据流和Collector层参考。
- SRC-01-0906 — OPC UA Part 2 Security Model：应用身份、证书和信任检查。
- SRC-01-0907/0908/0909 — Kafka安全、OpenSearch Security Analytics与InfluxDB 3 Retention/Downsampler：未来真实后端PoC的候选技术参考，不代表本轮已部署。
- 56.153至56.162中已登记的OT资产、日志、时间完整性、监测治理、数据质量和平台部署来源按原编号复用。
