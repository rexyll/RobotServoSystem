# 机器人OT PoC持久化队列、WAL与崩溃恢复来源摘要

获取/核对日期：2026-12-08
适用专题：56.168 机器人OT PoC故障注入、进程重启恢复与队列持久化验证

## SRC-01-0927 — SQLite Write-Ahead Logging (WAL)

- 官方资料：https://www.sqlite.org/wal.html
- 获取日期：2026-12-08；SQLite官方在线文档。
- 关键内容：WAL模式将已提交事务追加到WAL文件，COMMIT记录标记事务提交；后续checkpoint再将WAL事务回写主数据库。SQLite默认会在WAL达到阈值时自动checkpoint。WAL提高读写并行，但仍只有一个WAL writer；wal-index使用共享内存，因此WAL数据库的多进程访问要求位于同一主机，不能把WAL数据库放在网络文件系统上。
- 本项目用途：以单机SQLite WAL作为小型可持久化队列原型，验证提交、进程退出、重新打开数据库与checkpoint/WAL相关概念。
- 边界：SQLite WAL不是分布式消息队列；不能多个主机共享同一个WAL数据库文件。生产环境需明确本地盘、文件系统、磁盘容量、备份和checkpoint策略。

## SRC-01-0928 — SQLite PRAGMA synchronous

- 官方资料：https://www.sqlite.org/pragma.html#pragma_synchronous
- 获取日期：2026-12-08；SQLite官方在线文档。
- 关键内容：在WAL模式下，synchronous=FULL会在每次事务提交后同步WAL，以增强对系统崩溃/断电情形的提交持久性；synchronous=NORMAL在多数事务提交时不额外同步，因此事务在应用崩溃时仍可保留，但系统崩溃或断电可能回滚最近提交。SQLite同时依赖VFS、文件系统和硬件对sync请求的真实实现。
- 本项目用途：明确设置和检查PRAGMA journal_mode=WAL、PRAGMA synchronous=FULL（数值2）；验证报告只记录配置与进程崩溃试验。
- 边界：读取PRAGMA值不等同于测试介质真实fsync、掉电保护、设备写缓存、文件系统屏障或控制器行为。本专题没有断电、内核panic或硬件故障试验。不能把SQLite文档中的同步模式描述直接扩张为特定目标设备的端到端掉电持久性保证。

## SRC-01-0929 — OpenTelemetry Collector Resiliency

- 官方资料：https://opentelemetry.io/docs/collector/resiliency/
- 获取日期：2026-12-08；OpenTelemetry官方在线文档。
- 关键内容：Collector内存发送队列在进程崩溃/终止时会丢失；持久化队列可使用file_storage/WAL等机制提高重启恢复能力，但磁盘故障、磁盘满、队列容量耗尽、网络不可用超过重试时限、消息队列本身故障和错误配置仍可能导致数据丢失。
- 本项目用途：作为后续真实Collector集成测试设计依据，要求分别验证内存队列与持久化队列、出口重试、容量/磁盘告警及后端恢复。
- 边界：当前工具未部署Collector或发送任何OTLP；本地SQLite测试不等价于OpenTelemetry Collector行为。

## SRC-01-0930 — OpenTelemetry Collector File Storage Extension

- 上游官方仓库说明：https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/extension/storage/filestorage/README.md
- 获取日期：2026-12-08；上游contrib/main持续更新页面。该扩展状态标示为Beta，实际采用时须核对目标Collector发行版、扩展版本、兼容性和维护状态。
- 关键内容：File Storage Extension将状态保存在本地文件系统，基于bbolt数据库；导出队列通过sending_queue.storage关联file_storage。目录需可读写并需规划大小、权限、fsync、压缩/compaction和备份/清理。
- 本项目用途：建立SQLite原型与OTel file_storage的概念映射：本地持久化队列、消费者重试、重启恢复及磁盘生命周期管理。
- 边界：SQLite不是bbolt；本项目lease/token/ack模型并非Collector内部队列格式，也不能替代其版本化配置和真实Collector测试。

## 方法映射与故障语义

- 入队事务未提交就进程退出：消息不应被当作已接受；事务回滚后检查数据库完整性。
- 入队已提交后进程退出：重启后应可查到pending消息。
- 领取/lease提交后处理进程退出：lease过期后重新入队/领取，可能再次投递。
- 下游副作用完成但ACK尚未提交时退出：消息可能重投；需要稳定事件ID/幂等消费、去重表、事务性inbox/outbox或下游原生幂等契约。
- ACK提交后退出：若ACK状态持久化，重启后不得再次领取该消息。
- at-least-once意味着存在重复投递可能；不能仅因本地demo里的sink使用唯一键就宣称任意外部副作用恰好一次。
- os._exit只模拟用户态进程突然终止，不等价于内核panic、OS崩溃、断电、磁盘控制器失效或文件系统损坏。
- SQLite WAL适用于同主机共享内存和单writer模型；跨主机、多节点HA/复制和高吞吐多消费者场景需要独立消息代理/队列架构评估。
