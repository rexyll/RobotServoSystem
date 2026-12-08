# 机器人 OT 生产准入、RPO/RTO 与恢复演练：官方资料摘要（56.171）

核对日期：2026-12-08。每个具体生产系统仍需以组织政策、合同、适用法规、目标产品版本和经批准的业务影响分析（BIA）确定指标和控制要求。

## 1. NIST SP 800-34 Rev.1：应急规划、RTO、RPO 与 MTD

- 官方页面：https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final（SRC-01-0944）
- 官方全文PDF：https://nvlpubs.nist.gov/nistpubs/legacy/sp/nistspecialpublication800-34r1.pdf
- NIST将RTO定义为系统资源可保持不可用而尚未对任务/业务过程造成不可接受影响的最长时间；RPO是中断后业务数据可恢复到的故障前时间点；MTD是业务过程可容忍总中断时间。RTO通常必须短于MTD，且恢复后重新处理积压的时间也需纳入业务恢复安排。
- 本专题进一步把“关键服务可用时间”与“积压完全排空时间”分开报告，避免用队列排空掩盖RTO，也不把系统启动成功误当成业务服务已经恢复。

## 2. NIST SP 800-53 Rev.5：应急计划与演练控制

- 官方控制目录来源：https://csrc.nist.gov/CSRC/media/Projects/risk-management/800-53%20Downloads/800-53r5/SP_800-53_v5_1-derived-OSCAL.pdf（SRC-01-0945）
- CP-2要求识别关键任务/业务功能、恢复目标、恢复优先级、指标、角色责任、替代运行方式、全量恢复以及计划审批/维护；同时把演练与事件响应协调并吸收经验。
- CP-4要求按定义的频率、范围、角色和场景测试应急计划，并通过演练结果改进计划；其增强项包括完整恢复与系统重新构成（full recovery and reconstitution）。
- CP-6及相关控制关注备用存储地点和恢复资料的可访问性；CP-9/CP-10系列分别涉及系统备份以及系统恢复/重新构成。需依组织选定控制基线、控制增强项和适用性说明裁剪。
- NIST控制项是组织/系统级风险控制参考，不自动等于某个机器人项目必须执行的法律要求或认证条款。

## 3. NIST SP 800-82 Rev.3：OT独有约束

- 官方页面：https://csrc.nist.gov/pubs/sp/800/82/r3/final（SRC-01-0946）
- NIST明确将OT的性能、可靠性与安全要求作为安全指南的独特约束。本专题将恢复演练按SYNTHETIC、离线实验室、隔离预生产环境和经授权现场演练分级，要求先进行变更、安全影响、控制路径和现场批准审查。
- OT安全恢复不是单纯把数据库文件复制回来；应验证恢复后服务、依赖、配置、网络分区、监控与安全状态，并由授权责任人宣布恢复完成。

## 4. CISA ICS incident response：恢复与重新投运

- CISA官方资料：https://www.cisa.gov/sites/default/files/2023-01/final-RP_ics_cybersecurity_incident_response_100609.pdf（SRC-01-0947）
- ICS恢复要考虑持续运行要求、临时降级/隔离状态、备用设备、恢复后的功能测试及有权宣布系统完全恢复的责任人。CISA特别建议预先建立应急计划、维护备份系统并定期测试切换/恢复过程。
- 本专题要求恢复后执行组件检查、数据完整性/事件范围核对、队列重放去重、监控/告警确认和系统/OT安全代表的return-to-service签字；恢复演练必须事先授权，不能在生产网络/设备上擅自执行故障注入。

## 5. CISA Ransomware Guide：离线备份与恢复核验

- CISA/ MS-ISAC官方指南：https://www.cisa.gov/sites/default/files/publications/CISA_MS-ISAC_Ransomware%20Guide_S508C.pdf（SRC-01-0948）
- 建议保持离线、加密备份并定期测试恢复；备份副本不应始终可被被备份主机/网络访问。恢复后需避免将受感染系统重新接入干净环境，并记录教训以改进后续演练。
- 本专题将备份可恢复性、访问隔离和恢复后的清洁验证纳入生产准入；实际备份保护强度与隔离设计需按系统风险评估。

## 6. OpenTelemetry Collector Resiliency（复用）

- 官方文档：https://opentelemetry.io/docs/collector/resiliency/（SRC-01-0929复用）
- Collector队列持久化不能掩盖磁盘满、存储故障、重试窗口耗尽或队列溢出导致的数据丢失；生产验收需实际核对目标发行版和配置。56.168～56.170的SQLite/策略模拟不替代真实Collector file_storage/bbolt集成。

## 7. 本专题的测量口径

- RPO actual = outage_start_timestamp − latest_verified_recoverable_event_timestamp。后者应基于可验证的持久提交记录/备份/复制状态，不能只用事件产生时间。
- RTO actual = service_restored_timestamp − outage_start_timestamp。服务恢复应满足批准的最低业务服务水平及可观测健康条件；不能把进程启动、端口开放或UI可访问当作服务恢复。
- Backlog drain actual = steady_state_timestamp − service_restored_timestamp。另报告backlog清零/回归基线的吞吐、错误率、数据年龄和持续输入速率。
- 还需独立报告unrecoverable events、sequence gaps、duplicate replay deliveries、duplicate downstream side effects、恢复过程写错误/重试和恢复后完整性检查。duplicate deliveries并不自动等于重复业务副作用；两者必须分开。
- 所有时间戳带UTC offset，需有经验证的时钟来源和误差预算；时间偏差会直接污染RPO/RTO测量。
