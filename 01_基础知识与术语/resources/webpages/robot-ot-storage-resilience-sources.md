# 机器人 OT 持久化队列存储韧性：官方资料摘要（56.169）

获取与核对日期：2026-12-08。以下摘要用于建立SQLite本地PoC的验证依据；部署时必须按运行时SQLite版本、Python版本、Collector发行版和实际存储介质重新核对。

## 1. SQLite WAL 与 checkpoint

- 官方文档：https://www.sqlite.org/wal.html （SRC-01-0927，复用）
- checkpoint API：https://www.sqlite.org/c3ref/wal_checkpoint_v2.html
- PRAGMA文档：https://www.sqlite.org/pragma.html#pragma_wal_checkpoint
- WAL将提交记录追加到`-wal`文件；checkpoint负责将WAL中的页面回写主数据库。长期读事务可能限制可回写的帧，导致WAL不能完整回收。WAL模式仍遵循单writer约束，且wal-index依赖同机共享内存，不能把WAL数据库放到网络文件系统供多主机共享。
- `PRAGMA wal_checkpoint`返回`busy`、`log`、`checkpointed`三项。PASSIVE不等待读写者结束，会尽可能推进；FULL会等待写者结束且读者使用最新快照；RESTART还会等待旧读者不再使用WAL；TRUNCATE在成功时进一步把WAL文件截断为零字节。checkpoint策略应按业务时延与读写负载选择，不能只凭WAL文件当前大小判断数据库损坏。
- 本次合成用例在读事务保持期间观察到`PASSIVE`返回`[0, 78, 14]`，即78个日志帧中14个已回写；释放reader后`TRUNCATE`返回`[0, 0, 0]`且WAL文件大小为0。该结果仅是此SQLite构建和该临时数据集的观察值，不是固定预期的行业基准。

## 2. SQLite容量上限与 SQLITE_FULL

- 官方限制说明：https://www.sqlite.org/limits.html#max_page_count （SRC-01-0932）
- PRAGMA：https://www.sqlite.org/pragma.html#pragma_max_page_count
- `max_page_count`设定数据库文件最大页数；当新增数据需要使数据库超过该限制时，SQLite可返回`SQLITE_FULL`。该机制能在一次性临时数据库内形成可控且有界的数据库容量故障，不需要向宿主机写满真实文件系统。
- `SQLITE_FULL`不等价于所有实际磁盘故障：文件系统ENOSPC、inode耗尽、用户/容器quota、只读挂载、存储设备I/O错误、目录权限失败、WAL增长受限等仍需在目标环境与独立隔离盘/专用测试卷验证。本次没有实施真实磁盘填充、fallocate、分区操作或volume quota修改。
- 示例运行值：`max_page_count=20`，实际达到20页后第17次尝试插入触发数据库容量异常（成功提交16行），`PRAGMA integrity_check`仍返回`ok`。此数值只用于CI复现，不代表生产容量或应急余量。

## 3. 完整性检查与损坏分类

- 官方PRAGMA文档：https://www.sqlite.org/pragma.html#pragma_integrity_check （SRC-01-0933）
- `PRAGMA integrity_check`检查数据库低层格式及一致性问题，包括记录格式、页面、索引、唯一约束和freelist等；通过时返回单行`ok`。它不检查外键约束错误，外键问题要另用`PRAGMA foreign_key_check`。
- `PRAGMA quick_check`速度更快，但不检查UNIQUE约束及索引内容与表内容一致性；重要备份验收和恢复验证应使用完整`integrity_check`，并按需要增加`foreign_key_check`、业务行数/主键/事件ID范围核对。
- 本专题只在备份的临时副本中覆写SQLite 16字节文件头标记，验证文件不能作为数据库打开。该注入是“文件格式/头标记损坏可被识别”的窄场景，不代表任意页面损坏、bit rot、部分写入、控制器缓存或介质故障覆盖率。

## 4. 在线备份与恢复

- SQLite Online Backup API：https://www.sqlite.org/backup.html、https://www.sqlite.org/c3ref/backup_finish.html （SRC-01-0934）
- Python `sqlite3.Connection.backup`文档：https://docs.python.org/3/library/sqlite3.html （SRC-01-0935）
- SQLite Online Backup API允许把一个数据库复制到另一个数据库；Python `Connection.backup(target)`封装了该能力，官方文档说明可在其他客户端并发访问数据库时使用。备份目标应与生产源文件分离，并在目标上独立做完整性、数据量和校验和核验。
- 本专题创建含50条合成事件的源库，通过`Connection.backup`生成备份；对备份计算SHA-256，在备份副本上注入格式损坏，再从未变更备份恢复到新的数据库。恢复库完整性检查通过，行数50与样例event_id一致，原备份SHA-256前后相同。
- 本地备份成功不等于灾备体系合格。生产方案还必须定义RPO/RTO、备份频率、保留周期、异地/离线/不可变副本、访问控制、加密与密钥托管、备份目录/文件权限、恢复演练责任人、版本兼容性及恢复后功能安全重新验证。未做这些现场或跨域验证。

## 5. OpenTelemetry Collector 的适用边界

- Collector Resiliency：https://opentelemetry.io/docs/collector/resiliency/ （SRC-01-0929，复用）
- File Storage Extension：https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/extension/storage/filestorage/README.md （SRC-01-0930，复用；上游页面当前标示Beta）
- Collector的sending queue持久化实现和生命周期属于Collector发行版/配置项，不能用本地SQLite示例替代。实际部署需核对扩展是否包含在对应distribution、存储目录权限、单文件上限/队列容量、磁盘增长与compaction、重启行为和版本升级兼容性。

## 本次结论

此专题建立了`SQLITE_FULL`页数上限、WAL reader pinning/checkpoint、SQLite在线备份、SHA-256核对、损坏副本隔离和恢复完整性验证。它只证明CI/本机软件模型在指定合成条件下表现符合断言；不证明实际文件系统ENOSPC、掉电安全、任意介质损坏、分布式队列、Collector/bbolt、网络恢复或生产灾备达标。
