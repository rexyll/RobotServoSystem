# 术语与验收口径审查：机器人 OT 生产准入与恢复演练（56.171）

日期：2026-12-08

## 核心指标定义

| 指标 | 计算/判断 | 必须避免的混淆 |
|---|---|---|
| Target RPO | 组织批准的最大可接受数据恢复时间点差距，按数据类别区分 | 不能用数据库checkpoint周期或备份频率直接等同RPO |
| Actual RPO | outage start − latest verified recoverable durable event timestamp | 事件产生时间与已持久化/可恢复时间不相同 |
| Target RTO | 关键业务服务最大不可用时间 | 不等同OS进程启动时间或Pod Ready时间 |
| Actual RTO | usable service restored − outage start | 需由服务健康、端到端业务检查及责任人确认恢复 |
| MTD | 最大可容忍业务中断时间 | RTO应满足业务中断上限；RTO通常短于MTD |
| Backlog drain time | steady state/backlog cleared − service restored | 不应计入RTO而隐藏，也不能假定服务恢复即积压清空 |
| Duplicate replay | 同一事件被再次投递/消费的次数或数量 | 不等同重复下游业务副作用 |
| Unrecoverable event / loss | 经范围核对后确认无法恢复的事件数量 | 不得与过滤、采样、拒收、重复重放混为一项 |
| Sequence gap | 依据稳定序号/分区/来源统计的缺失序列 | 单一全局序号可能不适合多来源并发 |
| Reconstitution | 恢复后将系统重建/重新构成到已知、批准状态 | 不只是服务启动或文件拷贝 |

## 时间测量约束

- 使用带时区的UTC时间戳；生产时钟源、同步状态、最大偏差和跳变告警必须可证明。
- outage start是服务开始不可用的客观时间，需记录探针与业务端证据；incident detected/declared时间作为单独的响应指标。
- latest recoverable event必须有可验证的durable commit/backup/replica证明，且不可晚于故障时间。
- service restored必须达到批准的最低服务等级，并验证端到端数据路径与必要安全状态；仅仅Collector进程running或TCP端口开放不算。
- steady state/backlog drained单独定义：队列年龄、积压量、吞吐、拒绝/错误/序号缺口回到批准范围，并保持指定观察窗口。

## 恢复演练等级

1. TABLETOP：仅验证职责、决策、联络、风险和Runbook理解，不声称实测RTO/RPO。
2. SYNTHETIC / OFFLINE_LAB：临时数据库和仿真工作负载，测量代码流程和规则，证据分类明确为synthetic。
3. ISOLATED_STAGING：真实部署版本/配置，在隔离环境恢复测试；可测量产品组件层目标，但仍非生产切换承诺。
4. CONTROLLED_LAB：有正式批准的实验设备与模拟控制网络；必须先做安全影响分析。
5. AUTHORIZED_PRODUCTION_DRILL：仅限经工厂负责人、OT系统所有者、安全/功能安全责任人批准的受控演练；明确工单、维护窗口、回退、停止条件和责任人。

## 生产准入门禁

- 缺失任一必需门禁、critical gate失败或关键证据/签字不完整 -> NO_GO。
- 关键门禁不得通过风险豁免跳过。
- 非关键门禁可在有风险所有者、补偿控制、审批人和明确到期日时给出CONDITIONAL_GO。
- 所有必需门禁通过也只构成release board的GO建议；自动化工具永不产生production_release_authorized=true。
- 生产证据必须来自实际生产等价配置/环境并可追溯；本CI中的synthetic://证据引用不能替代现场证据。
- 运维交付包括主要/备份责任人、24x7值班路径、供应商支持、权限/恢复密钥托管、Dashboard/告警、备份位置、已知限制、开放风险、培训证据与签收记录。

## 安全与风险边界

- 不能在伺服控制线程、机器人安全控制系统或实际产线未经批准的状态下做中断/磁盘填满/网络隔离/服务停止演练。
- 恢复后要证明配置、版本、身份、网络分区、数据保留、检测规则与功能安全相关状态仍处于批准基线。
- 不允许仅为满足RTO而自动绕过STO、急停、区域/速度监控或其他安全功能；安全恢复验收由有权责任人批准。
- 生产上线前需明确RPO/RTO目标的业务所有者、OT所有者、系统所有者和审批人；若技术能力无法满足目标，登记差距、期限和正式风险接受，不得将测试通过状态覆盖该差距。

结论：本专题工具输出是合成规则/测量口径演示，不是实际工厂灾备演练或生产放行授权。
