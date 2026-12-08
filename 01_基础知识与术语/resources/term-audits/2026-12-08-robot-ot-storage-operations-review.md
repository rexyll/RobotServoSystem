# 术语与运维策略审查：机器人 OT 存储容量、保留、背压与告警（56.170）

日期：2026-12-08

## 术语定义与边界

| 术语 | 本项目定义/口径 | 常见误区 |
|---|---|---|
| Average EPS / Peak EPS | 分别定义持续平均事件速率和设计峰值事件速率，单位event/s | 平均EPS不能代替峰值或突发长度 |
| Storage amplification | 序列化payload之外，考虑数据库索引/页利用率/WAL/元数据等的经验放大系数 | 不可用某个通用常数代替目标数据库实测 |
| Retention storage | 按事件速率、平均事件字节、放大和保留天数估算的保留存储 | 不等于在线队列必须存储的所有事件量 |
| Outage backlog | 峰值EPS×中断窗口×margin形成的未送达积压 | 若与保留量重叠，容量公式会重复计算；扣除重叠必须有生命周期证据 |
| Protected storage | DB、WAL、备份暂存、维护临时空间、OS余量的合计 | 不只是SQLite主文件大小 |
| Queue usage ratio | 当前队列容量占用/容量上限 | OTel queue可能按batch/item/bytes计量，不能无转换与文件系统字节互换 |
| Backpressure | 在上游/存储/后端超负荷时有界控制流入速率、采样、拒收或暂停可选工作 | 不能把无限等待/阻塞放到伺服或安全控制线程 |
| Priority reserve | 给fault/audit类记录在逻辑队列预算中预留的容量 | 单一文件/同一volume中的逻辑保留并不保证物理空间可写；要有隔离故障域才可提供更强保证 |
| Archive / retention / delete | 归档验证、在线保留和到期清理是不同阶段 | 不应先删源数据再确认归档成功 |
| Drain rate | 恢复期间服务输出速率减去持续输入速率 | 净排空速率≤0时无法清空积压 |

## 本轮模型验证

- 容量模型将保留数据与最长中断积压保守相加，再计入WAL reserve、备份暂存、VACUUM/维护临时空间、OS余量，并按目标卷利用率反算卷容量。
- 排空模型以backlog/(recovery service−continuing ingress)计算。恢复服务率≤持续流入时返回infeasible，不产生虚假有限时间。
- 资源状态拆分正常、warning、critical、emergency；缺少关键文件系统/队列指标时输出OBSERVABILITY_DEGRADED，而不是把缺失值当0。
- WARNING执行批量telemetry采样；critical暂停可选导出/拒绝非关键数据；emergency拒绝非关键入队。fault/audit通过逻辑保留预算；保留预算耗尽时结果明确UNPERSISTED_PRIORITY_ESCALATION，不将未写入事件标记为已持久化。
- retention只删除过期且ACKed、非legal-hold的记录；pending/leased/hold项保留。若可删除范围不足以回到预算，结果over_budget=true，转人工处置。
- 每个入队动作均non-blocking模拟；network_calls=0、control_write_count=0、producer_blocking_count=0。

## 生产实施安全边界

- 对伺服控制/安全相关事件，不应由本地OT监测磁盘队列作为唯一或安全额定记录路径。逻辑priority reserve不是安全认证，也不等于物理独立存储。
- 控制环线程不得等待磁盘、SQLite锁、WAL checkpoint、压缩/归档或远端Exporter；采集与落盘运行在经过实时性预算评估的非实时任务/进程。
- 发生存储故障时不自动改变电机使能、控制模式、STO/SS1或机器人动作；以独立、已验证的本地告警和批准的运维/安全程序处置。
- 无法持久化故障/审计事件时必须设置单独、低依赖的告警路径和计数；不能谎称写入成功，也不能无限重试引发I/O风暴。
- 删除事件前必须确认外部归档完成并校验hash、事件范围和可恢复性；保留策略受合同、合规、事故调查和组织策略决定，本专题不设法定保留期限。
- SQLite DELETE只释放可重用页，主文件通常不自动缩小；VACUUM可能需要最多约2倍原数据库文件大小的空闲空间，应在维护窗口执行并计入容量预算。
- Prometheus指标和告警规则需对实际版本/Exporters做名字/单位映射与promtool校验；告警阈值需经批准，不得直接把样例值作为现场运维SLO。

结论：56.170提供可配置容量/背压/保留/排空策略模型、监测指标契约、告警示例和运维验收检查表。该证据只属于SYNTHETIC政策模型，不是实际卷容量测试、Prometheus运行验证、Collector数据丢弃验证或机器人实时控制验证。
