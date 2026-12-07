# 56.149 OT 网络安全与功能安全交叉影响术语审查

日期：2026-12-07

| 术语 | 本专题使用口径 | 防止混淆 |
|---|---|---|
| IACS / OT | 工业自动化与控制系统/与物理过程交互的运营技术 | 不仅是办公室 IT，也不限于单台 PLC |
| SUC | System Under Consideration，本次网络安全风险评估定义的系统边界 | 不等同整个工厂或一个 VLAN |
| Zone | 按共同安全要求/风险特征划分的资产与功能集合 | VLAN 本身不自动成为经风险分析的 zone |
| Conduit | 在 zones 之间承载规定通信流的受控通道 | 不等同一条物理网线或任意路由链路 |
| SL-T | 某 zone/conduit 或系统范围的目标安全等级 | 不等于组件的 SL-C，也不等于现场 SL-A |
| SL-C | 系统/组件在特定标准模型下具备的安全能力等级 | 不可从产品能力直接推定部署达到的安全状态 |
| SL-A | 部署后实际达到的安全等级/实现状态 | 必须由配置和评估证据支持 |
| FR / SR / CR | Foundational Requirements / System Requirements / Component Requirements | 不与安全功能或 PL/SIL 混同 |
| SBOM | Software Bill of Materials，软件物料清单 | 不等同漏洞清单；必须与实际版本/依赖对应 |
| CVE | Common Vulnerabilities and Exposures 漏洞记录标识 | 有 CVE 不代表产品/配置必然受影响 |
| CVSS | 漏洞严重性特征评分体系 | 不替代资产暴露、OT影响、物理安全后果和处置决策 |
| CVD | Coordinated Vulnerability Disclosure，协调漏洞披露 | 不鼓励在设备上未经授权自行验证利用 |
| Compensating control | 在原生安全能力缺失/补丁延迟时降低风险的替代措施 | 必须有责任人、有效性证据、复核期限和残余风险批准 |
| Remote session | 由明确身份、目标资产、权限、时间窗口和审计记录限定的远程维护会话 | 不等于永久 VPN/供应商隧道 |
| Jump host / gateway | 位于受控区域、执行访问代理/记录/身份控制的远程接入节点 | 不是“跳板主机存在就安全”的充分条件 |
| Inline security device | 位于控制/安全通信数据路径中转发或过滤流量的安全设备 | 与 SPAN/TAP 等旁路监测不同，可能影响实时性和消息传递 |
| Functional safety impact assessment | 评估网络安全事件/措施对 SRS、安全功能、安全通信及机械安全状态的影响 | 不等同普通 IT 影响分析或渗透测试报告 |

## 治理结论

- 复用既有 FSoE、Black Channel、SRS、PLr/SIL、配置基线和安全变更管理词项；本专题只增加 OT cyber 风险/资产分区/远程会话语义，不新增重复 RBS-TERM ID。
- SL-T、SL-C、SL-A 和 PL/SIL 是不同模型的标签，严禁互换。
- 漏洞情报、CVSS、供应商修复、补偿性控制、风险接受和功能安全再验证应分别保留证据。
- 远程会话批准不等于安全功能变更批准；网络安全风险负责人批准也不能替代功能安全责任人的批准。
