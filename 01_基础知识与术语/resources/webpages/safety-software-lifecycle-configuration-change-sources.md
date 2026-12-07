# 安全相关软件生命周期、配置管理、固件变更与周期性测试：官方资料摘要（56.148）

核验日期：2026-12-07。只保留标准/厂商官方网页、手册版本元数据和简要摘要；受版权保护标准及厂商手册不复制或再分发。

## SRC-01-0842 — IEC 61508-3:2010, Functional safety — Software requirements

官方页面：https://webstore.iec.ch/en/publication/5517

- IEC 官方页面介绍 Part 3 适用于安全相关系统中的软件及开发/配置安全相关系统的软件工具。
- 涉及软件安全功能及系统性能力的规范、软件安全生命周期阶段与活动、用于避免/控制软件故障的措施与技术、系统安全验证所需的软件信息、软件维护和修改要求。
- 对开发/设计工具、语言转换器、测试/调试工具、配置管理工具等支持工具亦有要求。
- 本页面标识出版物为 IEC 61508-3:2010；具体项目应另行核验当地采标、适用版本和修订状态，不将通用摘要当作条款符合性证明。
- 核验等级 E1（IEC 官方目录）。

## SRC-01-0843 — Siemens, SIMATIC Safety — Configuring and Programming, V21, “Acceptance of Changes”

官方页面：https://docs.tia.siemens.cloud/r/en-us/v21/simatic-safety-configuring-and-programming/system-acceptance/acceptance-of-changes?contentId=5EQmml7TSpt9HT~~Um730w

- 官方页面元数据：Version V21，2025-11。
- 说明变更验收要检查整个安全相关项目数据，包括 Safety program 和安全相关硬件配置；通过影响分析确定需验证和批准的范围。
- 变更定位需考虑安全程序块/指令/F-system blocks、F-I/O 安全参数、硬件配置结构、安全通信等。
- 变化可能影响未直接修改的安全相关项目数据；需要验证并接受受影响范围。
- Collective F-SW/F-HW/通信签名有助于定位变更，但不能替代对未包含字段、摘要和实际接线/配置的审查。
- 仅适用于相应 SIMATIC Safety 版本与设备范围，非所有 Safety PLC 通用流程。
- 核验等级 E1（Siemens 官方在线手册）。

## SRC-01-0844 — Siemens, S7-1500/ET 200MP Manual Collection V20, “Overview of Testing the Safety Program”

官方页面：https://docs.tia.siemens.cloud/r/simatic_s7_1500_et_200mp_manual_collection_enus_20/comprehensive-information/technology-function-manuals/simatic-safety-configuring-and-programming/compiling-and-commissioning-a-safety-program/testing-the-safety-program/overview-of-testing-the-safety-program?contentId=w0ILer~~0ElzGT0Z_pOabw

- 官方页面元数据：Version V20，2025-06。
- 创建安全程序后，需要按自动化任务进行完整功能测试；此前已完整测试的程序变更后，需要测试变更本身以及未变更部分未受影响的证据范围。
- F-I/O 配置和安全相关 CPU-CPU 通信变更需要在硬件配置保存/下载、安全程序编译/下载后开展对应测试。
- 仅适用于手册中列出的 Siemens Safety 平台。
- 核验等级 E1（Siemens 官方在线手册）。

## SRC-01-0845 — Beckhoff, EL6910 TwinSAFE Logic Terminal Operating Instructions, Version 2.5.0, 2024-12-18

官方PDF：https://download.beckhoff.com/download/Document/automation/twinsafe/el6910_en.pdf

- 下载向导展示在线与本地计算的 Safe Logic Data、Mapping Data、Parameter Data CRC，并要求人工确认数据一致。
- 同一界面明确提醒：正确功能仍需手动测试；CRC 相等只证明特定数据集的识别/一致性，不证明安全应用功能本身正确。
- 项目下载、激活和设备序列号确认均按对应产品手册/授权流程执行。
- 仅代表 EL6910/TwinSAFE Version 2.5.0，不向其他安全控制器产品推广。
- 核验等级 E1（Beckhoff 官方产品手册）。

## SRC-01-0846 — ABB, Functional safety and SafeMove for OmniCore, RobotWare 7.20, 3HAC066559-001 Revision U

官方PDF：https://library.e.abb.com/public/e8370b4f5de84f6888513fc4d637ea15/3HAC066559%20AM%20Functional%20safety%20and%20SafeMove%20for%20OmniCore-en.pdf

- 手册追溯信息：Workspace 25-3 Version a23，Checked in 2025-11-05，RobotWare 7.20，Revision U。
- 6.20 要求修改安全配置后投产前验证；配置报告包含 checksum，受保护组可分别跟踪 checksum；修改项应验证相应功能。
- 需要核对 SafeMove 报告与安全总线参数、I/O 设置和信号一致；经过安全技术人员验证并签署报告后，配置置为 Validated；责任安全用户批准后设置 Locked。
- 手册还描述多机器人 MultiMove 限制、检查和配置锁定的产品专用边界；不是其他控制器配置流程。
- 核验等级 E1（ABB 官方应用手册）。

## 沿用标准/来源

- 沿用 SRC-01-0836 IEC 62061:2021+AMD1:2024+AMD2:2026 CSV（Edition 2.2）。2026 版目录列出参数化、security 引用、周期性测试、软件/验证独立性等更新。
- 沿用 SRC-01-0839 IEC 61800-5-2:2016+AMD1:2026 CSV（Edition 2.1），针对 PDS(SR) 设计、集成和验证，纳入安全参数化和测试要求。
- 沿用 SRC-01-0840 ISO 13849-1:2023 与 SRC-01-0841 ISO 13849-2:2012/FDIS 状态审查。
- 受版权保护的标准/厂商手册未复制；以上来源为官方链接、版本信息和短摘要。
