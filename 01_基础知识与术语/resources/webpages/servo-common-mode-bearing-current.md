# PWM 伺服驱动器共模电压与轴承电流：公开资料摘要

获取/核对日期：2026-12-06  
关联研究：01.01 / 56.114  
本文件为公开来源的技术摘要，不替代原厂手册或标准全文。

## SRC-01-0638 — IEC TS 60034-25:2022

- 发布者：International Electrotechnical Commission (IEC)
- 标题：Rotating electrical machines — Part 25: AC electrical machines used in power drive systems — Application guide
- 版本：Edition 4.0，发布日期 2022-06-27；IEC 目录显示稳定日期 2026。
- 官方链接：https://webstore.iec.ch/en/publication/66456
- 相关范围：描述用于变流器供电的 AC 电机性能、变流器接口参数和相互作用、作为 PDS 一部分的安装指导；第 4 版修订包含 shaft currents 章节。
- 使用边界：作为产品系列级标准背景；本知识库未保存标准全文，必须根据组织购买权限及适用标准版本查阅。不得用此标准目录简介代替具体条款或合格评估。

## SRC-01-0639 — Siemens SINAMICS Low Voltage Engineering Manual

- 发布者：Siemens AG
- 标题：SINAMICS — Low Voltage Engineering Manual
- 版本：V6.6，2020-02；覆盖 G130、G150、S120 Chassis、S120 Cabinet Modules、S150 等。
- 官方 PDF：https://cache.industry.siemens.com/dl/files/185/83180185/att_1023081/v1/SINAMICS_Engineering_manual_V6.6_February_2020_external-e.pdf
- 相关章节：1.9.4，印刷页 140–147（PDF 页面约 142–148）。
- 主要内容：电机绕组/机壳/转子/轴承寄生电容模型；EDM 型轴承放电、循环轴承电流、转子轴接地电流三类机制；简化 BVR 电容模型；保护接地和高频等电位网络；屏蔽电缆和 360°端接；非驱动端绝缘轴承；共模滤波器与 dv/dt/正弦波滤波器的不同作用；轴接地刷的适用限制。
- 使用边界：对大型 SINAMICS 驱动/电机组合给出的机座高度、功率范围、必需措施和产品选件不得推广为小型机器人关节电机的普适规则。

## SRC-01-0640 — ABB Technical Guide No. 5

- 发布者：ABB
- 标题：Bearing currents in modern AC drive systems
- 版本：Technical Guide No.5，Rev C，2011-04-27，文档号 3AFE64230247。
- 官方 PDF：https://library.e.abb.com/public/b4fca370c59c4b7cb4a917d74e7b5b22/ABB_Technical_guide_No5_RevC.pdf
- 相关章节：第 2 章（生成轴承电流）、第 3 章（降低高频轴承电流损伤）及测量章节。
- 主要内容：共模回路、高频电流脉冲、循环电流、轴接地电流和电容放电电流；电机机壳、轴、齿轮箱和负载之间的回流路径；高频等电位连接和测量限制。
- 使用边界：出版较早，适合作为机理和系统路径背景；实际滤波器、线缆和接地措施应以当前驱动器/电机手册为准。

## SRC-01-0641 — Danfoss iC7-Automation Frequency Converters Design Guide

- 发布者：Danfoss A/S
- 标题：iC7-Automation Frequency Converters Design Guide
- 版本：1.3-1260 A，2023-05，文档号 AJ319739940640en-000301 / 136R0269。
- 官方 PDF：https://files.danfoss.com/download/Drives/M0027101_AJ319739940640en-000301_iC7_Automation_Frequency_Converters_1.3-1260A_DG.pdf
- 相关章节：7.4.3（共模滤波器）、11.4.4（轴承电流）。
- 主要内容：高频共模滤波器用于降低共模电流和接地网络中的高频电流；描述驱动器共模电压、轴承电流行为、电缆/电机/接地拓扑依赖和部分转子对地电流测量限制。
- 使用边界：针对 Danfoss iC7 产品系列及其应用指南；不得将其测量估算、适用功率范围或过滤器选件当成所有机器人伺服的通用数据。

## SRC-01-0642 — ABB Low Voltage Process Performance Motors Catalog

- 发布者：ABB
- 标题：Low voltage — Process performance cast iron motors
- 版本：Catalog October 2025，文档号 9AKK105944 EN。
- 官方 PDF：https://library.e.abb.com/public/5b6a9a6942b248669d2ea09e16b134ac/9AKK105944%20ABB%20Low%20voltage%20Process%20performance%20motors_10-2025.pdf
- 相关章节：第 6 章 Bearing currents；第 7 章 Earthing and cabling。
- 主要内容：按 ABB Process performance 电机功率/机座尺寸和驱动组合给出绝缘非驱动端轴承、共模滤波器等预防措施；说明对称同心 PE 和 360°屏蔽端接要求。
- 使用边界：只作为 ABB 特定电机系列及驱动组合的工程示例。目录功率/机座阈值不是机器人伺服电机的普适阈值。

## 交叉核验要点

1. IEC TS 60034-25:2022 是变流器供电 AC 电机的应用指南，且第 4 版明确更新 shaft currents 章节。
2. Siemens 与 ABB 的技术资料将 bearing currents 作为电机、驱动器、电缆、PE/HF bonding、传动链共同形成的系统问题分析。
3. EDM、循环电流和转子接地电流的机理与路径不同，不能假定一种滤波器/绝缘件同时解决所有问题。
4. 共模滤波器主要针对高频共模电流；Siemens 手册明确指出其磁芯滤波对电压诱发 EDM 电流几乎无效。
5. 轴接地刷会改变电流路径；若目标负载/减速器接地更低阻，可能将电流导向下游轴承。
6. 工业大功率电机的机座/功率阈值必须限制在原厂产品范围内。机器人关节的尺寸、轴承布局与机械回流路径不同。

## 资料保存状态

本轮归档了本地技术摘要、来源元数据和核验结论。原厂标准/手册 PDF 未复制进仓库：标准全文受购买/版权许可约束，厂商 PDF 的再分发许可未在本轮逐一确认；保留官方 URL、版本、获取日期和摘要以供后续从原厂页面核对。
