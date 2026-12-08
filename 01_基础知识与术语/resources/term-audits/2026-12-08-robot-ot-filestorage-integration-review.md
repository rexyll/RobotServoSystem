# 2026-12-08 机器人 OT file_storage / bbolt 集成术语审查

## 核验结论

| 术语 | 本文口径 | 常见误读与纠正 |
|---|---|---|
| File Storage Extension | Collector 本地状态存储扩展 | 不是数据库集群、消息代理或独立备份服务 |
| bbolt | 当前 file_storage 文档描述的嵌入式 key/value 数据库实现 | 不应把内部文件格式当稳定公共 API |
| Persistent sending queue | exporter helper 将队列状态写入 storage extension | 不代表无限容量、无限重试或跨节点 HA |
| WAL | 有助于持久化与恢复的日志机制 | 不表示文件系统/磁盘控制器/断电场景零丢失 |
| Beta | 上游组件稳定性级别 | 不得描述为 Stable 或生产支持保证 |
| max_size | 单个 bbolt DB 文件的最大大小设置 | 不是 storage directory/volume 总额 |
| fsync | 对数据库写入执行同步刷新 | 有 I/O 性能成本，目标介质仍需验证 |
| recreate | 部分损坏/panic 时隔离损坏 DB 并新建数据库 | 服务可继续启动不代表队列数据无损恢复 |
| compaction | 回收 bbolt 已分配但不再有效使用的空间 | 需要临时空间和资源评估 |
| queue_size / sizer | 按 requests、items 或 bytes 解释队列容量 | 不能与 max_size 或磁盘字节数混用 |
| SIGKILL smoke | 测试 Collector 用户态进程突然终止后的同目录恢复 | 不等价于断电、内核崩溃、存储丢失或生产容灾 |
| at-least-once | 失败重试可能导致重复投递 | 不等价于 exactly-once；需 event ID 幂等和副作用对账 |

## 证据分级

- E1：OpenTelemetry 官方组件 README、Exporter Helper 配置文档、Collector Resiliency 文档和官方发行页。
- I1：本仓库 GitHub Actions 在固定 Contrib v0.166.0 二进制上执行的 validate/重启 smoke；仅限软件级证据。
- S1：隔离预生产目标卷、磁盘、网络、负载、备份与恢复演练（本轮未执行）。
- P1：生产/实体机器人现场批准与验收（本项目未执行）。

## 尚未验证
- 无真实生产卷、文件系统、fsync/cache/快照语义验证。
- 无断电、内核崩溃、物理磁盘故障、真实 ENOSPC/inode/quota/IOERR 注入。
- 无跨节点切换、备份隔离/不可变性、真实生产 RPO/RTO。
- 无真实机器人 OT 数据、驱动器或伺服控制路径接入。
