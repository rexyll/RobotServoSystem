# 机器人 OT 安全监控、集中日志与时间完整性：来源摘要

资料核验日期：2026-12-07。仅保存官方链接、版本、适用范围和摘要，不复制受版权保护的标准全文。

## SRC-01-0873 — ASD ACSC/CISA/FBI/NSA及国际伙伴，《Best Practices for Event Logging and Threat Detection》
- 官方公告：https://content.govdelivery.com/accounts/USDHSCISA/bulletins/3b05f74
- 官方指南PDF：https://www.ic3.gov/CSA/2024/240822.pdf
- 发布日期：2024-08-21（公告于2024-08-22发送）。
- 摘要：面向企业和OT网络的事件日志与威胁检测建议。核心因素包括批准的日志策略、集中日志访问与关联、安全存储/完整性和威胁检测策略。日志应包含准确时间戳、事件类型、设备标识、会话/事务ID、源/目的地址、适用的用户/命令及唯一事件ID。OT设备常受CPU/内存限制，过量日志可能影响运行；可由网络传感器或带外通信补足。OT日志优先关注安全/服务关键设备、互联网暴露设备及网络边界可达设备。集中存储和受控访问应防止未经授权修改/删除；指南推荐TLS 1.3及日志传输/存储完整性保护。
- 本地文件：本摘要；未复制PDF全文。

## SRC-01-0874 — NIST SP 800-137, Information Security Continuous Monitoring
- 官方链接：https://csrc.nist.gov/pubs/sp/800/137/final
- DOI：https://doi.org/10.6028/NIST.SP.800-137
- 日期/状态：2011-09-30 Final。
- 摘要：组织化持续监测策略，持续了解资产、威胁/漏洞和安全控制有效性，使风险决策与组织风险容忍度保持一致。
- 边界：出版物面向联邦信息系统和组织；本知识库仅借鉴持续监测治理方法，OT约束以NIST SP 800-82 Rev.3和具体设备安全手册为优先。

## SRC-01-0875 — IETF RFC 8633, Network Time Protocol Best Current Practices
- 官方链接：https://datatracker.ietf.org/doc/rfc8633/
- 发布日期：2019-07；IETF列为Best Current Practice (BCP 223)。
- 摘要：NTP基础设施安全、稳定和准确运行最佳实践。
- 边界：不替代OT特定的时钟精度、同步冗余、保持能力或安全影响验证。

## SRC-01-0876 — IETF RFC 8915, Network Time Security (NTS) for NTP
- 官方链接：https://datatracker.ietf.org/doc/html/rfc8915
- 发布日期：2020-09；Proposed Standard。
- 摘要：NTS通过TLS执行NTS-KE初始认证和密钥建立，再利用NTP扩展字段和AEAD为NTP客户端/服务器模式提供加密认证保护。
- 边界：仅支持NTS的时间服务器和客户端才能使用；不等同于所有NTP部署已认证，也不直接规定工业PTP或EtherCAT Distributed Clocks安全。

## SRC-01-0877 — MITRE ATT&CK for ICS v20.1
- 当前版本页：https://attack.mitre.org/resources/versions/
- 更新说明：https://attack.mitre.org/resources/updates/
- 获取日期：2026-12-07；当前版本页列为v20.1（2026-10-13起）。
- 摘要：用于将OT威胁行为映射到检测策略与分析逻辑。v20更新ICS Detection Strategies的资产与平台上下文。
- 版本边界：MITRE在ATT&CK v18（2025-10）已弃用Data Sources对象，保留页面仅供参考；新检测方案应引用Detection Strategies、Analytics和Data Components。

## SRC-01-0878 — IETF RFC 5425 / RFC 9662, Secure Syslog
- RFC 5425：https://datatracker.ietf.org/doc/rfc5425/
- RFC 9662：https://www.rfc-editor.org/rfc/rfc9662.html
- 摘要：RFC 5425描述syslog over TLS；RFC 9662（2024-10，Standards Track）更新RFC 5425/6012密码套件要求，建议支持TLS 1.3并在可用时优先协商TLS 1.3。
- 边界：Syslog over TLS只保护传输通道；不能单独证明源事件真实、接收端安全、日志未被删除或解析后语义正确。

## SRC-01-0879 — OPC Foundation, OPC UA Part 4: Services, Auditing
- 官方规范：https://reference.opcfoundation.org/specs/OPC-10000-4/full
- 获取日期：2026-12-07；访问时官方页面显示v1.05.07。
- 摘要：若OPC UA Server维护审计日志，应通过Event Messages提供审计条目，Audit Event包含Audit Record Id；该ID可支持客户端/服务端跨日志关联。实际可用事件类型和字段取决于服务器实现及配置。
- 边界：不能假设所有OPC UA产品都启用或完整实现审计；需核对具体产品版本和服务器配置。

## 已复用来源与特别边界
- NIST SP 800-82 Rev.3 Final（2023-09-28）已登记为SRC-01-0853/0860。本专题复用其OT网络监控、被动监听、网络行为基线和时间同步建议：统一时间有利于事件关联与运动控制；若存在时间篡改风险，可评估认证NTP或带认证TLV的安全PTP。EtherCAT Distributed Clocks与PTP/NTP属于不同时间机制，不能混为一谈。
- NIST SP 800-82 Rev.4 Initial Public Draft（2026-09-21）已登记为SRC-01-0854；截至本次核验仍为Draft，不作为Final要求。
- 本轮不宣称实际部署SIEM、NDR、时间服务器、PTP认证、NTS、OPC UA审计或真实攻击检测。
