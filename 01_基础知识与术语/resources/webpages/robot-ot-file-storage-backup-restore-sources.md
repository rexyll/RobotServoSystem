# Robot OT Collector file_storage 停机备份与恢复验证来源摘要

获取/核验日期：2026-12-08。以下来源沿用本章来源登记表现有编号，不新增来源 ID。

## SRC-01-0949 — OpenTelemetry Collector Contrib File Storage Extension
URL: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/extension/storage/filestorage/README.md

- file_storage 使用本地文件系统目录及 bbolt 持久化队列状态。
- 文件目录、权限、挂载点、fsync 和数据库生命周期都属于部署与恢复边界。
- 组件当前 Beta；字段、稳定性和实现行为必须按固定 Collector 发行版核验。
- 本任务的停止后静态目录复制不是上游对在线备份/快照一致性的承诺。

## SRC-01-0945 — NIST SP 800-53 Rev.5
URL: https://csrc.nist.gov/CSRC/media/Projects/risk-management/800-53%20Downloads/800-53r5/SP_800-53_v5_1-derived-OSCAL.pdf

- CP-9 等备份控制以及 CP-6 等备用存储地点控制可用于组织备份要求的裁剪。
- CI 临时目录副本没有建立独立存储地点、独立身份域或不可变保护，不能据此声明满足组织备份控制。

## SRC-01-0948 — CISA/MS-ISAC Ransomware Guide
URL: https://www.cisa.gov/sites/default/files/publications/CISA_MS-ISAC_Ransomware%20Guide_S508C.pdf

- 备份隔离、访问控制和定期恢复测试是恢复韧性的重要组成。
- 文件复制成功不等于恢复已验证；必须执行恢复并确认数据完整性和服务可用性。

## SRC-01-0946 — NIST SP 800-82 Rev.3
URL: https://csrc.nist.gov/pubs/sp/800/82/r3/final

- OT 环境必须把性能、可靠性、安全和物理过程影响纳入测试计划。
- 本 CI 只对临时软件环境执行，不得扩展表述为 OT 现场恢复演练。

## SRC-01-0952 — OpenTelemetry Collector Contrib v0.166.0
URL: https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.166.0

- 固定发行版本，以防浮动标签造成不可复现结果。
- CI 发行物校验、配置 validate 和目录恢复 smoke 仅覆盖 Linux amd64 与固定测试参数。
