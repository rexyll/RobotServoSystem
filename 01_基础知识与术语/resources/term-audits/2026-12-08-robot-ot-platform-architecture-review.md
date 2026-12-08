# 术语与技术边界审查：56.162（2026-12-08）

- Edge Collector：靠近OT数据源的采集/缓存组件；不是实时控制执行组件。
- Gateway Collector：DMZ或管理平台侧的汇聚、过滤、规范化和出口代理。
- Message Broker：消息代理，解耦发布者和订阅者；不天然保证端到端无丢失/无重复。
- OTLP：OpenTelemetry Protocol，用于遥测信号传输；不是现场控制协议。
- QoS：消息协议交付服务等级；QoS语义范围受客户端/Broker/消费者配置限制。
- SecureChannel/TrustList：OPC UA的安全通道和证书信任清单。
- Schema Registry：管理事件/消息结构版本与兼容策略的组件/服务。
- Event ID/idempotency：稳定事件标识与幂等处理，确保缓存重放、消息重复时可去重。
- RPO/RTO：恢复点目标/恢复时间目标，须由业务影响分析和批准确定。
- Data watermark：事件时间已处理进度边界，用于判断积压和迟到事件。

## 选型防误区
1. OTel Collector Receiver/Processor/Exporter模式不等于所有OT协议均原生支持；实际协议要核对发行版、扩展和第三方组件维护状态。
2. Agent-to-Gateway的Agent不应默认装入驱动器/PLC/安全控制器或实时主机。
3. MQTT QoS、Kafka确认和数据库写入成功不等于端到端恰好一次；设计event_id、幂等写入、去重和重放审计。
4. OPC UA证书信任不等于节点读取权限；必须另审阅节点/方法访问授权和读取负载。
5. Kafka、Kubernetes、SIEM、时序库是可选组件，选型由需求/规模/团队维护能力驱动，不把技术复杂度当成熟度。
6. InfluxDB retention策略的“不可查询”与底层介质物理擦除不同；需审核备份、归档和物理删除策略。
7. 平台HA不等于证据完整或RPO=0；须开展实测恢复、去重、乱序和数据质量核验。
8. 本轮未采购、部署或在机器人生产网络中执行测试；参考架构不是生产批准。
