# OpenTelemetry：日志、指标、追踪与上下文关联

- 官方资料：https://opentelemetry.io/docs/concepts/context-propagation/；https://opentelemetry.io/docs/specs/otel/logs/；https://opentelemetry.io/docs/concepts/semantic-conventions/
- 版本：在线规范与文档；访问日期：2026-12-05。
- 核心内容：OpenTelemetry定义统一的遥测数据模型和API/SDK/Collector生态，覆盖 traces、metrics、logs 等信号；上下文传播可跨进程和服务传递 TraceId/SpanId 等关联信息；语义约定提供统一属性命名；日志可携带TraceId、SpanId和Resource信息以关联追踪及来源。
- 伺服系统映射：将机器人控制进程、运动规划服务、驱动通信服务、设备管理和远程运维组件的事件关联到同一任务/操作上下文；在多进程或网络服务之间传播关联标识。
- 边界：OpenTelemetry不是实时控制总线，也不保证确定性时延；遥测导出不应阻塞硬实时线程。高频控制环不应无评估地创建span或输出日志。上下文传播与遥测导出是不同机制，采集链路需考虑丢失、缓冲和安全。
- 核验等级：E1（OpenTelemetry官方文档/规范）。
