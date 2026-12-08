# Robot OT Collector file_storage 隔离预生产卷与快照准入来源摘要

获取/核验日期：2026-12-08。沿用本章来源登记表；新增 SRC-01-0953～0955，并复用 SRC-01-0946、0949。

## SRC-01-0953 — NIST SP 1339, OT Backup Quick Start Guide
URL: https://csrc.nist.gov/pubs/sp/1339/final
出版日期：2026-06-17；访问日期：2026-12-08。

- NIST 将 OT 备份管理与变更管理联系起来，强调定期创建备份、测试备份并在恢复演练中复核。
- 用于制定目标环境的盘点、审批、恢复演练与复核流程。
- 该指南不指定本项目的某个 CSI/文件系统/云存储兼容清单；项目需在真实目标环境记录证据。

## SRC-01-0954 — Kubernetes CSI external-snapshotter / Volume Group Snapshot
URL: https://github.com/kubernetes-csi/external-snapshotter
补充设计背景：https://kubernetes.io/blog/2023/05/08/kubernetes-1-27-volume-group-snapshot-alpha/
访问日期：2026-12-08。

- Kubernetes VolumeSnapshot API 由 snapshot CRDs/controller 和 CSI driver 共同实现；目标集群、控制器、CSI driver 和存储后端能力必须分别核对。
- 卷组快照的设计背景指出，多卷应用的分开快照可能跨越不同时间点；应用暂停后逐个快照可以保持应用一致性窗口，组快照则针对多卷同一时间点语义。
- 具体 API 版本、卷组快照稳定性、provider 支持和恢复能力均应以目标集群及 driver 版本为准；不得将某一 Kubernetes 版本/driver 的支持推断为目标环境支持。

## SRC-01-0955 — etcd-io/bbolt README: Database Backups
URL: https://github.com/etcd-io/bbolt

- bbolt 文档说明可在只读事务中使用 Tx.WriteTo() 输出一致性数据库视图。
- 这只说明 bbolt 数据库 API 的能力；不代表 OpenTelemetry Collector File Storage Extension 暴露了该 API 作为通用在线备份接口。
- 本任务禁止据此推定可直接复制活跃 Collector 的 bbolt 目录；应使用经 Collector/供应商支持的停机/快照/备份机制，并用恢复演练证明。

## 复用来源

- SRC-01-0946 — NIST SP 800-82 Rev.3：OT 系统必须结合可靠性、性能、安全、恢复影响与安全投运责任制定测试边界。
- SRC-01-0949 — OpenTelemetry Collector Contrib File Storage Extension：本地文件目录、bbolt、权限、fsync、容量和扩展稳定性须按固定发行版本核验。
- SRC-01-0945 — NIST SP 800-53 Rev.5：备份、备用存储地点与控制措施的组织裁剪背景。

来源范围仅为架构/流程设计参考。现场兼容性、应用一致性、跨卷时点、实际RPO/RTO和故障域隔离必须在目标环境收集并审批证据。
