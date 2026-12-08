# 56.162 机器人OT持续监测平台架构选型与系统集成——来源摘要

核验日期：2026-12-08。只保存官方元数据和方法摘要，不转载标准/产品文档全文。

## SRC-01-0903 — OpenTelemetry Collector Architecture
- 官方文档：https://opentelemetry.io/docs/collector/architecture/
- 摘要：Collector以Receiver、Processor、Exporter构建可组合数据管道，支持logs/metrics/traces并可将数据导出到一个或多个后端。适用于平台统一遥测接入和规范化；不是OT现场主动采集权限的授权依据。
- 核验：官方项目文档（E1网页元数据/架构摘要）；文档为在线维护版本，部署时需锁定Collector发行版和组件兼容性。

## SRC-01-0904 — OpenTelemetry Collector Agent-to-Gateway Deployment Pattern
- 官方文档：https://opentelemetry.io/docs/collector/deploy/other/agent-to-gateway/
- 摘要：Agent承担本机/近源轻量采集，Gateway负责集中处理、批处理、重试和后端出口。官方说明建议关注Memory Limiter和Batch等处理器；复杂双层模式也增加运维成本。机器人控制器不应因该模式而默认安装Agent。
- 核验：OpenTelemetry官方项目文档（E1）；按2026-12-08页面核验，版本在线演进。

## SRC-01-0905 — OASIS MQTT Version 5.0
- 标准：https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html
- 组织：OASIS；MQTT v5.0标准文本。
- 摘要：规范MQTT会话状态、QoS、遗嘱消息、会话过期和消息过期等机制。Broker配置需按消息时效、离线会话、持久化、重复处理和设备能力设计；协议QoS不自动保证全管道端到端恰好一次。
- 核验：OASIS官方标准（E1）。

## SRC-01-0906 — OPC UA Part 2: Security Model, Application Authentication
- 官方参考：https://reference.opcfoundation.org/specs/OPC-10000-2/4.10
- 摘要：OPC UA应用实例证书用于应用身份识别；接收方基于TrustLists验证证书是否可信。实施需纳入证书管理、信任/吊销/轮换和设备兼容性。该认证机制不能替代对读取节点/方法的授权审查。
- 核验：OPC Foundation官方规范在线参考（E1）。

## SRC-01-0907 — Apache Kafka Security (4.4)
- 官方文档：https://kafka.apache.org/44/security/
- 摘要：Kafka安全配置涵盖客户端/代理认证、TLS加密、SASL和ACL授权，集群内部通信也需保护。部署时应锁定版本并验证客户端、Connect及Streams组件安全配置；Kafka为可选事件流层，不是默认前提。
- 核验：Apache Kafka官方文档；页面标注2026-10-22修改（E1）。

## SRC-01-0908 — OpenSearch Security Analytics
- 官方文档：https://docs.opensearch.org/latest/security-analytics/
- 摘要：Security Analytics可分析来自主机、网络设备和云服务的日志，匹配检测规则并生成告警；适合日志/SIEM方向的候选能力参考。产品版本、索引生命周期、权限、告警与规模须在实际环境PoC核验。
- 核验：OpenSearch官方文档（E1）。

## SRC-01-0909 — InfluxDB 3 Core Retention and Downsampling
- 数据保留：https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/
- Downsampler：https://docs.influxdata.com/influxdb3/core/plugins/library/official/downsampler/
- 摘要：InfluxDB 3 Core文档描述Retention的查询/过期行为及Downsampler的时间窗口聚合能力。需明确数据实际删除时间、存储介质、备份和法律保留策略；不要把“不可查询”误解为底层数据已经物理删除。该来源只作为时序存储候选文档，不构成产品选型或性能保证。
- 核验：InfluxData官方产品文档（E1）；核验时按3 Core文档，不混用1.x/2.x旧版配置语义。

## 复用既有来源
- SRC-01-0883：NIST SP 800-82 Rev.3 Final，OT性能/可靠性/安全约束。
- SRC-01-0902：CISA等多国机构《Foundations for OT Cybersecurity: Asset Inventory Guidance for Owners and Operators》，OT资产管理和监测治理。
- SRC-01-0901：NIST SP 800-137A，持续监测项目评估。
- SRC-01-0873～0879：56.153中日志、检测、时间完整性与协议审计资料。
- SRC-01-0900：NIST SP 800-53A Rev.5控制评估程序。

## 选型使用限制
官方文档说明组件机制/能力，并不构成对特定机器人产品的兼容性承诺。采购与生产部署前须验证版本、授权、供应商支持、性能、漏洞状态、数据驻留、退出方案和运维成本。
