# 56.182 来源摘要：机器人 OT 证据保管链、可信时间与密钥生命周期

获取日期：2026-12-09。只保存官方规范/供应商资料的引用和摘要，不转载受版权限制的完整标准。

## SRC-01-0976 — RFC 5816: ESSCertIDv2 Update for RFC 3161
- URL：https://datatracker.ietf.org/doc/html/rfc5816
- 发布：2010-04；访问：2026-12-09。
- 摘要：RFC 5816更新RFC 3161，允许通过ESSCertIDv2指定TSA签名证书摘要，并可采用SHA-1以外算法。验签端仍需按证书路径、策略和token message imprint等条件验证时间戳。nonce是RFC 3161请求中的可选字段；只有请求携带nonce时，响应token才必须匹配该nonce。
- 核验：E1，IETF RFC。

## SRC-01-0977 — Sigstore timestamps and Rekor transparency log
- URLs：https://docs.sigstore.dev/cosign/verifying/timestamps/ ；https://docs.sigstore.dev/logging/overview/ ；https://docs.sigstore.dev/logging/cli/ ；https://docs.sigstore.dev/about/security/
- 访问：2026-12-09。
- 摘要：Sigstore可使用RFC 3161 TSA时间戳或Rekor收录时间来验证短期签名证书在签署时有效。Rekor v1 integratedTime来自服务内部时钟，不能等同独立TSA签名；Rekor v2使用与Rekor分离的TSA路径。Rekor验证应保留entry/inclusion proof、签名checkpoint、consistency proof（原文或SHA-256）和独立witness proof；不能只记录consistency_verified布尔值。透明日志应由独立witness持续监控其append-only一致性。
- 核验：E1，Sigstore官方文档及项目安全模型。

## SRC-01-0978 — NIST SP 800-57 Part 1 Rev.5, Recommendation for Key Management: General
- URL：https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final
- 发布：2020-05；访问：2026-12-09。
- 摘要：NIST将密钥管理生命周期划分为pre-operational、operational、post-operational、destroyed四阶段；密钥状态只能前向推进。密钥元数据（持有人/系统身份、用途、保护等级、状态和使用期限）对密钥选择、验证与审计至关重要。项目生命周期状态机使用更细粒度事件表达这些阶段，不主张是NIST规范逐字段数据模型。
- 核验：E1，NIST官方出版物。
