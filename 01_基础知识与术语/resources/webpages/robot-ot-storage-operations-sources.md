# 机器人 OT 持久化队列容量规划与运维控制：官方资料摘要（56.170）

获取/核对日期：2026-12-08。当前页面在线内容可能随软件版本变化；部署时应保存实际组件版本、配置、指标元数据与promtool验证结果。

## 1. SQLite WAL管理与自动checkpoint

- SQLite官方WAL文档：https://www.sqlite.org/wal.html（SRC-01-0927复用）
- SQLite默认在WAL累计约1000页时触发自动checkpoint；该阈值可通过编译时选项或运行时配置调整，且checkpoint可能在触发提交事务的线程内执行。应用可以在空闲时段或独立线程/进程安排checkpoint，但必须分析读者快照、写入延迟和同步语义。
- 正常checkpoint通常回收/复用WAL空间，不一定把WAL文件物理截断。长读事务可引起checkpoint starvation，阻止完整reset，使WAL持续增长。应同时观察WAL字节、WAL帧/已回写帧、读事务年龄、checkpoint busy/耗时与文件系统余量，不以单一WAL字节阈值判断损坏。

## 2. SQLite删除、空间复用与VACUUM

- VACUUM：https://www.sqlite.org/lang_vacuum.html（SRC-01-0936）
- PRAGMA auto_vacuum：https://www.sqlite.org/pragma.html#pragma_auto_vacuum（SRC-01-0937）
- DELETE默认将页面标记为可重用，并不保证数据库主文件立即缩小。VACUUM会重建数据库以回收空闲页，但通常需要最多约两倍原数据库文件大小的可用磁盘空间，并是较重的写操作；有活动事务时可能失败。WAL模式还需考虑checkpoint和读写锁竞争。
- incremental/full auto-vacuum需要数据库在建表前准备相应元数据；incremental模式需显式执行incremental_vacuum，且可能带来碎片。已存在数据库切换模式可能需要VACUUM重组。应在离线维护窗口、空间足够且有备份时评估，不可放入伺服控制周期或普通入队路径。
- 因此，运维方案必须将DB logical page reuse、实际数据库文件字节数、freelist、WAL复用/截断和文件系统free bytes分开计量。

## 3. 文件系统可用空间与inode

- Python官方OS接口：https://docs.python.org/3/library/os.html#os.statvfs（SRC-01-0938）
- Unix `os.statvfs()`可报告文件系统块总量/空闲量、非特权用户可用块及文件项/inode总量与可用量（例如f_bavail、f_favail）。监测应用写入权限对应的可用字节和inode比仅看df的表面空闲量更接近实际写入边界。
- 容器volume、项目quota、用户quota、薄置备存储和云盘限制可能与底层文件系统总量不同，必须单独采集运行服务实际可写目录视角、volume/quota指标、只读挂载状态与写入错误。statvfs单点读数不是容量承诺，也不能反映异步写失败或后端存储故障。

## 4. OpenTelemetry Collector队列与背压指标

- Internal telemetry：https://opentelemetry.io/docs/collector/internal-telemetry/（SRC-01-0939）
- Scaling：https://opentelemetry.io/docs/collector/scaling/（SRC-01-0940）
- Exporter helper queue configuration：https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/exporterhelper/README.md（SRC-01-0941）
- 当前文档描述的常见内部指标包括`otelcol_exporter_queue_capacity`和`otelcol_exporter_queue_size`；以及`otelcol_exporter_enqueue_failed_spans`、`...metric_points`、`...log_records`、receiver accepted/refused、exporter send-failed等。确切指标名/稳定级别须按Collector发行版、版本、verbosity和Prometheus exporter设置核验。
- queue_size/capacity的单位取决于queue sizer：可能按requests/batches、items或bytes；不得把batch计数直接当作磁盘字节。队列满时可能拒绝/丢弃新数据，持久化存储写失败也会导致无法enqueue；阻塞型overflow选项可能使调用方等待队列空位。机器人采集侧应把持久化/网络操作隔离到非实时线程，并对阻塞、降级、采样与丢弃全部记数。
- OpenTelemetry Collector Scaling文档对60–70%队列使用率给出扩缩容参考提示；该建议针对Collector扩缩容判定，不构成本项目磁盘容量、机器人伺服安全或通用告警阈值。应依据批准SLO、实测峰值/持续服务率和保留目标确定项目阈值。

## 5. Prometheus告警治理

- Alerting rules：https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/（SRC-01-0942）
- Recording rules：https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/（SRC-01-0943）
- Prometheus告警规则支持表达式、`for`持续时间、`keep_firing_for`、labels与annotations；Alertmanager负责通知聚合、抑制、静默和路由。可用`promtool check rules`做规则语法检查。
- 本仓库的YAML是示例指标契约：`RobotOTStorageFilesystemFreeBytes`等名称不是标准Exporter默认导出指标；需以实际Exporter/应用仪表化映射。示例阈值和持续时间是占位值，不是行业通用阈值。生产规则需加入缺数/采集失效告警、分区/租户标签、告警抑制、runbook链接和人工责任。
 
## 6. Capacity与恢复排空模型

公式使用输入：
- 每日事件数：`average_eps × 86400`。
- 保留数据：`每日事件数 × retention_days × avg_event_bytes × storage_amplification`。
- 中断积压：`peak_eps × maximum_outage_seconds × backlog_margin × avg_event_bytes × storage_amplification`。
- 规划DB：保守地将保留数据与额外中断积压相加；若两者实际重叠，只有经事件生命周期模型证明后才可扣除。
- 预留空间：规划DB + WAL reserve + backup staging copies + maintenance temporary space + OS/运营保留。
- 文件系统容量：`protected_storage_bytes / target_volume_utilization`。storage_amplification、峰值EPS、事件大小、WAL高水位、备份副本、VACUUM临时空间、预留量与目标利用率都必须来自目标环境实测/经批准假设。
- 恢复排空：`backlog_events / (recovery_service_eps - continuing_ingress_eps)`。恢复服务率不高于持续新流入时，积压不会自然归零；单纯扩队列只延后溢出。

## 本专题仿真边界

本轮只运行确定性数值模型、内存对象保留策略和告警规则文本审计；没有使用宿主机真实statvfs填入结论，没有写入/清理真实日志卷，没有部署Prometheus/Alertmanager或OTel Collector。真实容量、服务率、quota/volume及SLO必须由目标环境确认。
