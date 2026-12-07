# 机器人 OT 网络分区、工业 DMZ 与零信任来源摘要

访问日期：2026-12-07。只记录官方来源元数据、URL、版本状态和摘要；未复制受版权保护的完整文件。

## SRC-01-0880 — CISA及美国政府伙伴：Adapting Zero Trust Principles to Operational Technology
- 公告：https://content.govdelivery.com/accounts/USDHSCISA/bulletins/4151784
- 指南入口：https://www.cisa.gov/resources-tools/resources/adapting-zero-trust-principles-operational-technology
- 发布：2026-04-29。联合机构包括CISA、DoW、DOE、FBI、DOS。
- 摘要：面向OT所有者/运营者和ZT实践者，讨论OT约束、遗留系统、供应链、身份与访问控制，以及Zones/Conduits；强调谨慎适配，不能扰乱任务关键运行。
- 核验：CISA官方公告；页面指出指南提供OT场景下ZT实施的实践指导。

## SRC-01-0881 — NSA：Hardening DoW Critical OT Environments with Zero Trust Principles
- 公告：https://www.nsa.gov/Press-Room/Press-Releases-Statements/Press-Release-View/Article/4621936/nsa-releases-zero-trust-guidance-for-protecting-operational-technology-systems/
- PDF入口：https://media.defense.gov/2026/Oct/08/200XXXXXXX/-1/-1/0/CSI_HARDENING_DOW_CRITICAL_OT_ENVIRONMENTS_WITH_ZERO_TRUST_PRINCIPLES.PDF
- 发布：2026-10-08。主要面向NSS、DoW和DIB，但可供OT管理与技术团队参考。
- 摘要：强调假设可能已被入侵、持续验证用户/设备/工作流/通信，降低未授权访问、横向移动和持久化风险。正式实施需以实际PDF和适用范围为准。
- 注意：本记录保存官方公告链接；PDF路径需从公告的“Read the report”链接确认后再归档，当前不声称已下载/核验PDF正文。

## SRC-01-0882 — NIST SP 800-207：Zero Trust Architecture
- 官方页面：https://www.nist.gov/publications/zero-trust-architecture
- DOI：https://doi.org/10.6028/NIST.SP.800-207
- 发布：2020-08-10，Final。
- 摘要：ZT将防护重点从静态网络边界转向用户、资产和资源；不因网络位置或资产归属授予隐式信任；会话建立前对主体与设备执行独立认证和授权。
- OT应用边界：SP 800-207是通用ZT架构，不是机器人OT即插即用配置指南；结合NIST SP 800-82 Rev.3和CISA 2026 OT专门指南进行风险适配。

## SRC-01-0883 — NIST SP 800-82 Rev.3：Guide to Operational Technology Security（复用既有来源SRC-01-0853/0860）
- 官方页面：https://csrc.nist.gov/pubs/sp/800/82/r3/final
- PDF：https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf
- 发布：2023-09-28，Final。
- 摘要：第5章介绍OT纵深防御、网络分层、IT/OT隔离、DMZ、Zone/Conduit、跨区流量映射与安全设备；明确架构要考虑日常运营、安全和响应能力。第6章包含网络分段与隔离控制建议。
- 版本注意：Rev.4 IPD于2026-09-21发布、评论期于2026-11-30结束，截至本轮仍是Initial Public Draft，不应写成Final（复用SRC-01-0854）。

## 既有标准来源复用
- IEC 62443-3-2:2020：系统风险评估、Zones/Conduits与目标安全等级；复用既有sources.md登记。
- IEC 62443-3-3:2013：系统安全要求与安全等级能力；复用既有来源。
- IEC 62443-2-1:2024、IEC 62443-2-4:2023：资产所有者安全计划与服务商要求；复用既有来源。
- 不在本轮复制标准全文；具体条款需使用合法取得的标准版本逐条核对。
