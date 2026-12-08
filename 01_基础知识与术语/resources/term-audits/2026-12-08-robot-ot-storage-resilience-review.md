# 术语与证据边界审查：机器人 OT 存储韧性（56.169）

日期：2026-12-08

## 术语对齐

| 术语 | 本专题用法 | 不应混淆 |
|---|---|---|
| `SQLITE_FULL` | SQLite尝试扩展数据库超出页数/存储边界时返回的容量错误码 | 不等同实际文件系统ENOSPC或硬件写入失败 |
| `max_page_count` | 每个数据库文件最大页数的运行时上限 | 不等同磁盘分区容量、容器quota或inode配额 |
| WAL checkpoint | 把WAL中的页面推进到主数据库文件的过程 | 不等同“清理/删除队列消息”，也不保证WAL在有长读事务时归零 |
| `busy / log / checkpointed` | `wal_checkpoint`返回的三项结果 | busy为是否遇到阻塞；log/checkpointed为WAL日志帧及已回写帧，不是字节数或耗时 |
| `integrity_check` | SQLite页面/记录/索引等结构一致性检查 | 不覆盖外键检查、应用级业务完整性或备份可恢复性 |
| Online Backup API | SQLite一致性数据库副本能力 | 不自动提供异地保存、不可变保留、加密/密钥管理或灾难恢复流程 |
| Restore validation | 将备份恢复到独立目标并校验完整性/数据指纹 | 不等同系统服务恢复、OT Collector恢复或功能安全再验证 |

## 本轮证据审查

- 容量故障使用SQLite `max_page_count=20`触发`SQLITE_FULL`；宿主机磁盘填充尝试标记为false。临时数据库已提交行数与查询行数一致，integrity_check=`ok`。
- reader固定一个旧快照，之后writer追加64行。PASSIVE checkpoint返回busy/log/checkpointed=`0/78/14`；释放reader后TRUNCATE checkpoint返回`0/0/0`，本次观测的WAL文件大小从321392字节到0字节。具体帧数/字节数依SQLite版本、页大小和数据集变化。
- SQLite Python Online Backup API复制50条SYNTHETIC数据，备份integrity_check=`ok`。对单独复制文件的16字节SQLite magic header覆写后，检测到`file is not a database`；没有改变已校验备份。恢复目标行数50、完整性`ok`，备份SHA-256前后相同。
- 演示全局标记`network_calls=0`、`control_write_count=0`、`host_disk_fill_attempted=false`、`production_storage_claim=false`。

## 禁止外推

本专题没有模拟真实文件系统ENOSPC、inode/quota耗尽、磁盘只读、`SQLITE_IOERR`、文件系统崩溃、内核崩溃、突然断电、SSD/HDD控制器缓存掉电、WAL文件部分损坏或多主机共享。损坏注入只针对副本文件头，不是任意数据页损坏。没有部署OpenTelemetry Collector/bbolt file_storage、Kafka/RabbitMQ、数据库集群、异地备份服务或机器人实体设备。

## 对生产实施的待验证项

1. 在专用隔离测试卷或块设备上，以管理员批准的容量边界验证真正的ENOSPC和inode耗尽；禁止对操作系统根卷或运行中的机器人存储卷做填盘实验。
2. 监测DB、WAL、备份目录的字节/页数/增长速率，文件系统剩余空间、inode、quota、只读状态、SQLite错误码、checkpoint帧差与耗时、最长读事务、备份最近成功时间与恢复演练时间。
3. 定义报警、限流/背压/采样降级、保留策略和磁盘预留空间；任何监测/日志链路不得阻塞伺服周期或改变控制设定值、安全功能及执行器状态。
4. 将备份副本放到独立故障域；验证访问控制、加密、密钥恢复、不可变保留、异地复制和端到端恢复流程；记录RPO/RTO与恢复后重新验收责任人。
5. 若采用OTel Collector file_storage，核对确切发行版、扩展状态、bbolt文件上限、目录权限、compaction、升级迁移与队列语义，执行目标版本专项测试。

结论：本轮测试证明有限的软件级故障路径及报告审计可复现，证据等级为SYNTHETIC；不得据此宣称生产磁盘满恢复、灾备、掉电耐久或安全完整性达标。
