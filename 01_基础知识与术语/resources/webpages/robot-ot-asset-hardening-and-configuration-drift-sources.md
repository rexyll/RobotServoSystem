# 机器人 OT 资产加固与配置漂移监测：来源摘要

获取/核验日期：2026-12-07。本文是来源索引和工程摘要，不是标准全文。受版权保护的标准仅保存官方链接、版本状态和允许的短摘要。

## SRC-01-0868 — NIST SP 800-128
- 官方链接：https://csrc.nist.gov/pubs/sp/800/128/upd1/final
- DOI：https://doi.org/10.6028/NIST.SP.800-128
- 状态：Final；2011年发布，包含截至2019-10-10的更新。
- 摘要：安全配置管理强调配置基线、变更控制、持续监测和审计；应用于机器人OT时增加实时性、可用性与功能安全影响评估。
- 边界：通用信息系统指南，不能替代IEC 62443、设备厂商安全手册或机器人功能安全验证。

## SRC-01-0869 — CIS Critical Security Controls v8.1
- 官方链接：https://www.cisecurity.org/controls/v8-1
- 发布信息：CIS v8.1于2024-06发布；官方页面将v8.1列为当前版本。
- 摘要：Control 4、5、12分别为安全配置、账户管理和网络基础设施治理提供通用检查起点。
- 边界：不是机器人OT专用基准；不得把通用CIS Benchmark参数直接套用到PLC、伺服驱动器、Safety PLC或EtherCAT实时网络。

## SRC-01-0870 — OPC UA Part 2: Security Model
- 官方链接：https://reference.opcfoundation.org/specs/OPC-10000-2/4
- 页面标识：访问时页面显示OPC UA Specification v1.05.06。
- 摘要：SecureChannel可按协商策略提供消息签名、加密和应用身份认证；TrustList管理受信任证书/CA，并需考虑CRL、有效期、吊销和受控更新。用户身份认证、应用身份认证与授权是不同层次。
- 边界：能力取决于协议版本、SecurityPolicy、MessageSecurityMode、产品实现和部署配置；启用OPC UA不意味着自动安全。

## SRC-01-0871 — Modbus Security Protocol
- 官方链接：https://www.modbus.org/modbus-specifications
- 摘要：Modbus Organization说明Modbus Security将TLS与传统Modbus结合，使用X.509v3证书认证客户端/服务器并保护消息完整性；官方说明端口为802。
- 边界：必须区分Modbus Security与传统Modbus TCP/串行通信。现场支持情况、证书管理能力、TLS终止点和遗留设备兼容性须按具体产品核验。

## SRC-01-0872 — EtherCAT Technology Group: EtherCAT & Cybersecurity
- 官方链接：https://www.ethercat.org/en/cybersecurity.html
- 摘要：ETG介绍EtherCAT安全方案、ETG.1800 EtherCAT Security Profile及相关认证主张。
- 证据边界：涉及IEC 62443-3-3 Security Level、UL评估或更高等级扩展的说法，须核对证书持有人、产品型号、固件版本、范围、评估机构和有效期；不可推广为所有EtherCAT设备或整套机器人系统均已认证。

## 版本与交叉引用
- NIST SP 800-82 Rev.3 Final（2023-09-28）及Rev.4 Initial Public Draft（2026-09-21）已登记为SRC-01-0853/0854；截至2026-12-07，Rev.4仍标记Draft，本专题使用Rev.3作为已发布基线。
- IEC 62443-2-1、2-4、3-2、3-3、4-1、4-2已登记为SRC-01-0847～0852，本专题不重复登记。
- 正式应用前应再次核对来源版本、产品适用范围和司法辖区。
