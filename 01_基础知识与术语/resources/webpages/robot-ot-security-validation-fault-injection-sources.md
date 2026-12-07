# 56.155 官方来源摘要

访问日期：2026-12-07。仅保存元数据、URL和摘要，不复制标准/指南全文。

## SRC-01-0884 — NIST SP 800-115
- 标题：Technical Guide to Information Security Testing and Assessment
- 官方页面：https://csrc.nist.gov/pubs/sp/800/115/final
- DOI：https://doi.org/10.6028/NIST.SP.800-115
- 发布：2008-09-30，Final。
- 摘要：提供技术安全测试和评估的规划、执行、结果分析与缓解建议。通用测试方法用于OT时必须结合安全、可靠性、实时性、设备支持和授权范围裁剪。
- 本地状态：仅本摘要；不复制完整出版物。

## SRC-01-0885 — NIST SP 800-160 Vol.2 Rev.1
- 标题：Developing Cyber-Resilient Systems: A Systems Security Engineering Approach
- 官方页面：https://csrc.nist.gov/pubs/sp/800/160/v2/r1/final
- DOI：https://doi.org/10.6028/NIST.SP.800-160v2r1
- 发布：2021-12-09，Final。
- 摘要：网络韧性工程旨在使系统能够预期、承受、恢复和适应不利条件、压力、攻击或妥协，可用于定义机器人OT故障降级策略、恢复目标和验证证据。
- 本地状态：仅本摘要；不复制完整出版物。

## 复用既有来源
- SRC-01-0883：NIST SP 800-82 Rev.3 Final（2023-09-28），见既有网络分区来源摘要。建议先在离线环境验证扫描工具对OT组件/通信的影响。
- SRC-01-0854：NIST SP 800-82 Rev.4 Initial Public Draft（2026-09-21），仍是草案。
- SRC-01-0880：CISA及伙伴《Adapting Zero Trust Principles to Operational Technology》（2026-04-29），提醒不了解设备时主动扫描可能使遗留设备离线。

## 参考原则
1. NIST SP 800-82 Rev.3是OT安全主依据；SP 800-115只提供通用测试方法。
2. 主动扫描、渗透测试和故障注入优先在离线/SIL/隔离硬件台开展。
3. 现场测试须书面授权、明确范围、维护窗口、停止条件、回退和安全观察员。
