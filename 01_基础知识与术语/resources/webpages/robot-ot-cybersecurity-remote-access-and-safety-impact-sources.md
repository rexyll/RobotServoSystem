# OT 网络安全、远程维护、漏洞补丁和功能安全交叉影响：官方资料摘要（56.149）

核验日期：2026-12-07。仅登记官方目录、公开指南和元数据/短摘要，不复制受版权保护标准全文。

## SRC-01-0847 — IEC 62443-2-1:2024, Security program requirements for IACS asset owners

官方页面：https://webstore.iec.ch/en/publication/62883

- Edition 2.0，2024-08-07 发布。
- 规定 IACS 资产所有者/运营者在系统运行阶段的安全计划政策和程序要求。
- 明确承认 IACS 生命周期可能超过二十年，遗留系统或已停止支持的软硬件可能不具备全部技术控制能力；资产所有者需采用政策/程序和补偿性安全措施管理。
- 不是设备必须具备每项技术功能的产品标准；用于运营治理和资产责任。
- 核验等级 E1（IEC 官方目录）。

## SRC-01-0848 — IEC 62443-2-4:2023, Security program requirements for IACS service providers

官方页面：https://webstore.iec.ch/en/publication/67631

- Edition 2.0，2023-12-15 发布。
- 规定 IACS 服务提供商在自动化解决方案集成和维护期间可向资产所有者提供的安全相关流程；允许按环境和行业建立 profile。
- 把服务提供商、资产所有者和产品供应商的安全职责放在共同治理框架下。
- 与 IEC 62443-2-1 资产所有者安全计划相关；部分服务/安全程序要求关联 3-3/4-2 安全能力。
- 核验等级 E1（IEC 官方目录）。

## SRC-01-0849 — IEC 62443-3-2:2020, Security risk assessment for system design

官方页面：https://webstore.iec.ch/en/publication/30727

- Edition 1.0，2020-06-24 发布。
- 要求定义 IACS system under consideration（SUC）、划分 zones/conduits、逐区/通道评估风险、确定目标安全等级 SL-T 并记录安全需求。
- 本知识库用它作为机器人/伺服 OT 资产边界和网络信任分区的主要方法来源；不预置某个 SL-T 数值。
- 核验等级 E1（IEC 官方目录）。

## SRC-01-0850 — IEC 62443-3-3:2013, System security requirements and security levels

官方页面：https://webstore.iec.ch/en/publication/7033

- Edition 1.0，2013-08-07 发布，官方合并目录包含 2014-04 勘误。
- 给出控制系统层技术安全要求，与 IEC 62443-1-1 七项 foundational requirements 对应；结合 zones/conduits 和具体系统目标制定 SL-T。
- 该文件涉及系统能力 SL-C(control system)；不得把能力等级当作风险评估所得的目标等级或实测达成等级。
- 核验等级 E1（IEC 官方目录）。

## SRC-01-0851 — IEC 62443-4-1:2018, Secure product development lifecycle requirements

官方页面：https://webstore.iec.ch/en/publication/33615

- IEC 62443-4-1:2018。
- 规定 IACS 产品安全开发生命周期流程要求：安全需求定义、安全设计、安全实现、验证/确认、缺陷管理、补丁管理和产品终止。
- 可用于硬件、软件、固件新产品及既有产品的维护/退役流程。
- 产品供应商过程要求不等于资产所有者的现场网络架构或应用安全认证。
- 核验等级 E1（IEC 官方目录）。

## SRC-01-0852 — IEC 62443-4-2:2019, Technical security requirements for IACS components

官方页面：https://webstore.iec.ch/en/publication/34421

- IEC 62443-4-2:2019；官方页面显示版本包括 2022-08 勘误。
- 定义 IACS 组件技术安全要求，涵盖身份认证、使用控制、系统完整性、数据机密性、受限数据流、及时响应事件和资源可用性等基础要求。
- 目标是组件能力安全等级 SL-C(component)；该文件范围不确定系统 SL-T 或部署后的 SL-A。
- 不可从组件 SL-C 自动推定机器人整机安全/网络安全等级。
- 核验等级 E1（IEC 官方目录）。

## SRC-01-0853 — NIST SP 800-82 Rev.3, Guide to Operational Technology (OT) Security

官方页面：https://csrc.nist.gov/pubs/sp/800/82/r3/final  
PDF：https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf

- 2023-09-28 发布的最终版。
- 指南目标是在 OT 独特的性能、可靠性和安全要求约束下管理 OT 安全风险。
- 明确指出信息安全风险评估应考虑安全评估结果；安全评估人员应理解数字威胁/物理影响；安全措施若影响安全功能必须评估。
- 远程访问建议包括受控接入点、会话监控、访问断开/禁用、时间限制、加密保护和必要的命令认证；OT 可按风险使用程序性补偿控制。
- 补丁需充分测试（如离线系统测试），开展回归测试；若延迟，建立系统化、可问责、可记录的补偿措施。
- 核验等级 E1（NIST 官方最终出版物）。

## SRC-01-0854 — NIST SP 800-82 Rev.4 Initial Public Draft

官方页面：https://csrc.nist.gov/pubs/sp/800/82/r4/ipd

- Initial Public Draft 于 2026-09-21 发布，公众意见截止日为 2026-11-30。
- 截至 2026-12-07，NIST 出版物目录仍标记 Rev.4 为 Draft；不能把它当作 Final 或已经替代 Rev.3。
- 草案更新包括按 NIST CSF 2.0 重组、扩大 OT 资产管理/网络监测/检测、管理面保护和零信任架构内容。
- 本知识库将其作为发展中的草案趋势参考；规范性/正式项目依据仍以适用的已发布标准和 NIST SP 800-82 Rev.3 等正式出版物为准。
- 核验等级 E1（NIST 官方生命周期状态）。

## SRC-01-0855 — CISA/CPNI, Configuring and Managing Remote Access for Industrial Control Systems

官方PDF：https://www.cisa.gov/sites/default/files/recommended_practices/RP_Managing_Remote_Access_S508NC.pdf

- 文件封面日期 2010-11，由 CPNI 发布并通过 CISA 官方站点提供。
- 讨论 OT 高可用/功能完整性与远程接入安全之间的冲突，强调不能简单照搬传统 IT 方案；需要按具体 ICS 架构和风险设计，不存在适用于所有系统的单一远程访问方案。
- 属较早期公开指南，引用时必须结合 NIST SP 800-82 Rev.3、最新 CISA 指南和具体产品安全手册，不作为唯一当前控制基线。
- 核验等级 E1（官方托管文件元数据/内容）。

## SRC-01-0856 — DHS Control Systems Security Program, Recommended Practice for Patch Management of Control Systems

官方PDF：https://www.cisa.gov/sites/default/files/2023-01/RP_Patch_Management_S508C.pdf

- 原始文件日期 2008-12，现由 CISA 官方站点托管。
- 强调 ICS 补丁与传统 IT 不同，需要考虑高可用、补丁测试、备份、厂商保修/支持、配置变更控制和跨部门风险决策。
- 属较早期控制系统补丁实践指南；当前项目应优先结合 NIST SP 800-82 Rev.3、IEC 62443-2-1/2-3 和供应商当期建议。
- 核验等级 E1（官方托管文件元数据/内容）。

## SRC-01-0857 — ISA-TR62443-2-3-2015, Patch Management in the IACS Environment

官方页面：https://www.isa.org/products/isa-tr62443-2-3-2015-security-for-industrial

- ISA 官方目录列出该技术报告，用于 IACS 环境补丁管理。
- 作为 IEC/ISA 62443 生态中的补丁管理实践补充，不替代资产风险分析、产品安全公告或功能安全变更/回归验证。
- 当前引用以 ISA 官方目录元数据为准，标准全文不复制。
- 核验等级 E1（ISA 官方目录）。

## 工程结论

1. 网络分区先定义 SUC 和风险，再划分 zones/conduits；不预设 SL-T，也不混淆 SL-T/SL-C/SL-A。
2. FSoE 等功能安全通信机制不等于网络安全身份认证、访问控制、机密性和恶意命令防护。
3. 网络安全措施不能削弱安全功能；分区、VPN、代理、IDS/IPS、加密或补丁引发的时序/通信变化须开展安全影响分析。
4. 远程运维要形成按人/资产/权限/时间窗/会话/操作/撤销的闭环，避免常驻供应商连接。
5. 补丁风险决策不能只看 CVSS；必须核对具体产品版本、暴露、已知利用、物理后果、厂商支持和安全回归。
