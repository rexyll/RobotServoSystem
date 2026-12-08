# 术语与证据边界审查：56.174 Collector file_storage 隔离预生产卷与快照准入

审查日期：2026-12-08

## 核心术语

- crash-consistent snapshot：某一存储时点的崩溃一致性副本；不自动等价于应用已完成事务/业务暂停。
- application-consistent snapshot：由可验证的应用静默/有序停止或受支持的应用备份机制建立，并以证据确认快照窗口覆盖应用相关状态。
- quiesce window：应用暂停/停止开始至恢复运行之间，覆盖所有相关快照创建时刻的时间窗口。
- volume group snapshot：对一组卷按存储平台支持的同一时点语义执行快照；必须核对 CSI driver、控制器和 provider 支持。
- restore target：恢复验证使用的新卷/隔离卷；不应覆盖源卷或挂接到生产控制路径。
- failure domain：可能由同一故障/身份/管理权限/安全事件同时影响的资源边界；不同目录路径并不能证明故障域隔离。
- duplicate delivery 与 duplicate side effect：分别表示重复投递与重复业务副作用，必须分开计数。

## 本轮明确禁止的推断

1. Snapshot API 返回 ready-to-use 不能单独证明 application consistency。
2. CSI 支持 VolumeSnapshot 不等于具体 driver/provider 支持组快照、应用暂停或跨区域恢复。
3. bbolt 的 Tx.WriteTo() API 文档不等于 Collector file_storage 提供通用在线备份接口。
4. 一个不同目录/不同 PVC 名称不等于不同存储账号、身份域、删除管理域或独立故障域。
5. CI 的模板和合成审计通过不代表真实目标卷、文件系统、fsync、快照、权限、容量或 RPO/RTO 通过。
6. RPO/RTO 必须与事先批准的目标、可信时间戳和恢复可用性定义对应；队列排空时间另行记录。
7. 真实 OT/生产现场的存储故障注入必须有正式变更与 OT/功能安全审批、维护窗口、停止/回退和 return-to-service 授权。

## 审计规则评价

本专题审计器只检查CSV模式、必需用例覆盖及合成规则样本；不执行任何存储/网络/快照操作。独立故障域维度属于项目级保守筛查规则，仍需要组织风险评估与责任人批准，不是标准符合性或安全认证。
