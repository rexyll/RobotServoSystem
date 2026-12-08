# 56.163 机器人OT监测平台PoC术语与边界审查

核对日期：2026-12-08

| 术语 | 本项目用法 | 审查提醒 |
|---|---|---|
| PoC | 验证架构假设与接口契约的概念验证 | 不是生产部署、试点投产或验收认证 |
| Synthetic | 可重现的生成数据 | 每条记录必须有SYNTHETIC来源和synthetic证据等级 |
| OTLP | OpenTelemetry Protocol | 1.12.0的Trace/Metric/Log为Stable；Profiles为Development；单跳ACK不等于全链路交付 |
| Semantic Conventions | 遥测属性/事件命名约定 | Event语义页面状态Development；机器人事件Schema单独版本化 |
| JSON Schema 2020-12 | JSON结构验证语言 | 不负责权限、安全、业务语义或时序完整性 |
| MQTT QoS | 单条消息传递质量等级 | 不能替代端到端持久化、幂等、去重和回放机制 |
| OPC UA Read | 读取Node属性 | Read-only适配器仍需Node白名单、证书、用户授权及负载评估 |
| MonitoredItem / Subscription | 监控变量变化和事件通知 | 队列长度、Lifetime、Publishing间隔和断线重连需按服务器实现PoC验证 |
| observed_at | 观察/接收时间 | 不得覆盖occurred_at；时钟质量应独立记录 |
| event_id | 事件幂等键 | 重试/回放保持稳定，不能在每次重发时重新生成 |
| Partial / Rejected | 部分可用/拒收质量状态 | 不能将坏数据静默转成正常值或零 |
| Backpressure | 对下游变慢/队列上限的反馈机制 | 必须定义有界缓存、拒绝/丢弃和恢复策略 |
| SIL / HIL | 软件/硬件在环测试级别 | 本专题只到离线脚本/进程内模拟，不是设备SIL/HIL，更不是真实伺服测试 |
| 故障注入 | 有授权范围的受控扰动 | 本轮仅注入合成文件和内存状态，禁止真实网络和设备注入 |

审查结论：
- 本专题统一采用“离线模拟/合成数据”描述，不将事件封套称为OpenTelemetry标准模型或厂家协议规范。
- OTLP与MQTT的单跳/单链路语义必须与端到端交付能力分开验证。
- OPC UA存在比Read/订阅更广的服务集，适配器的安全性来自最小权限、服务端授权和显式白名单，而不是“支持OPC UA”本身。
- 当前模拟器不测试真实TLS、证书、MQTT Broker会话、OPC UA服务器队列、数据库恢复或生产吞吐。
- 不形成产品适用性、功能安全、网络安全合规或生产可用性结论。
