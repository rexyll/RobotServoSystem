# 56.168 持久化队列与崩溃恢复术语审查

审查日期：2026-12-08

| 术语 | 本专题口径 | 不可混淆概念 | 证据边界 |
|---|---|---|---|
| SQLite WAL | 同一主机文件数据库的write-ahead log模式 | 分布式消息代理/多主复制 | wal-index依赖同机共享内存；单writer |
| synchronous=FULL | SQLite WAL每次事务commit后额外同步WAL | 硬件掉电保护已被实测 | 真实持久性仍依赖VFS、OS、文件系统、设备及写缓存行为 |
| pending | 已入队、未领取状态 | 未提交事务中的临时行 | 事务未提交不能作为消息已接受 |
| leased | 消费者已领取并获得lease token | 业务副作用已完成 | 过期后可重新投递 |
| ACK | 消费端确认并将消息状态提交为acked | 外部业务副作用与ACK原子提交 | 二者跨资源时通常存在重复窗口 |
| at-least-once | 故障后可能重投，不应静默丢失已提交队列记录 | exactly-once | 可能有重复，消费者必须幂等 |
| idempotency key | 以稳定event_id抑制重复可见副作用 | 传输层恰好一次 | 当前只在模拟sink的SQLite主键中验证 |
| inbox/outbox | 业务数据库内通过持久收件/发件记录协调事务与消息处理 | 通用跨系统分布式原子事务 | 仍需定义唯一键、清理策略、重试和错误处理 |
| lease token fencing | 旧worker的过期token不得确认新worker重领的消息 | 单纯的lease时间戳 | 需要令牌随机唯一、ACK时校验 |
| WAL checkpoint | 把WAL中的已提交页回写主数据库 | transaction commit本身 | 二者不同；checkpoint可能影响延迟与WAL大小 |
| process crash test | os._exit后由新进程打开同一DB | kernel panic/断电/硬件故障 | 本专题不模拟电源与存储层故障 |
| persistent queue | 队列状态跨进程重启保存 | 容量无限/永久可靠 | 仍会受磁盘损坏、磁盘满、队列溢出、备份/恢复策略影响 |

## 审查结论

1. 测试只对单机SQLite WAL模型作结论，不声称实现分布式消息代理能力。
2. 未提交消息在事务崩溃后缺席；已提交消息必须在重启后仍可查到。
3. 领取之后崩溃允许lease过期重投；下游副作用与ACK之间存在at-least-once重复窗口。
4. 模拟sink以event_id为唯一键，因此验证的是“重复尝试但同一模拟sink只产生一个收据”，不是端到端exactly-once。
5. ACK事务提交后再进程退出，消息应保持acked且不能再次领取。
6. SQLite FULL、WAL和integrity_check是软件配置/一致性证据；不等于目标存储介质掉电持久性认证。
7. OTel Collector file_storage、MQTT/Kafka或其他消息代理的真实恢复行为须在独立测试环境按其实际版本/配置另行验证。
8. 不在生产机器人控制器或伺服闭环进程内执行故障注入；任何真实现场恢复测试都需授权、风险评估、旁路/安全态验证及可回滚方案。
