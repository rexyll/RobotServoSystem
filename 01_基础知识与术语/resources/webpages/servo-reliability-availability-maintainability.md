# 机器人伺服可靠性、可用性与维修数据资料摘要（56.110）

访问日期：2026-12-06。本文整理公开标准目录及技术资料，不替代适用标准正式文本。

## SRC-01-0596 — IEC 60300-1:2024, Dependability management
https://webstore.iec.ch/en/publication/66489

IEC 60300-1:2024从生命周期角度说明可信性/可靠性管理，覆盖硬件、软件、数据、流程、设施、材料和人员等系统要素。可作为机器人伺服可靠性活动纳入需求、设计、采购、运行、维护和退役流程的管理框架。

## SRC-01-0597 — IEC 60300-3-1:2003, Analysis techniques for dependability
https://webstore.iec.ch/en/publication/1294
补充技术委员会目录：https://tc56.iec.ch/dependability-standards/

该部分提供常用可信性分析技术概览，说明方法选择、数据输入、条件、优缺点。IEC TC56页面列出第三版工作正在推进；本项目记录已发布的2003版目录信息和访问日期，不将修订草案当作已发布标准。可用于选择可靠性框图、故障树、状态模型及数据分析方法。

## SRC-01-0598 — IEC 60300-3-2:2004, Collection of dependability data from the field
https://webstore.iec.ch/en/publication/1301

给出现场可靠性、可维修性、可用性和维修保障数据采集及呈现的指导，强调把现场经验反馈纳入可信性过程。适合指导伺服系统对故障、暴露时间、维修措施和停机原因建立统一记录。

## SRC-01-0599 — IEC 60300-3-4:2022, Specification of dependability requirements
https://webstore.iec.ch/en/publication/59797

提供可靠性、可维修性、维修保障性和可用性定量/定性需求的规格化指导，并涉及供需双方如何确认要求可实现。用于将MTBF、MTTR、可用性和维修响应目标写成带条件的验收要求，而不是孤立宣传数字。

## SRC-01-0600 — IEC 60300-3-10:2025, Maintainability and maintenance
https://webstore.iec.ch/en/publication/65334

2025年第二版指南涵盖可维修性/维修特性、与可靠性/可用性/维修保障的关系、维护计划全生命周期实施、验证维护要求的技术以及维护数据管理。可用于伺服设备可维修性设计、换件流程、维护资源和数据闭环。

## SRC-01-0601 — IEC 61709:2017, Reference conditions for failure rates and stress models for conversion
https://webstore.iec.ch/en/publication/28554

提供电气元件失效率参考条件与应力换算模型，帮助将参考条件数据转换至不同使用条件。标准本身不提供所有元件的基础失效率；预测仍依赖失效率数据来源、部件适用范围、应力条件和假设。

## SRC-01-0602 — IEC TR 63162:2025, Electric components — Reliability — Failure rates at reference conditions
https://webstore.iec.ch/en/publication/63563

2025年发布，提供按IEC 61709参考条件给出的通用电气元件失效率。报告说明应结合来源选择、假设与局限使用，并由IEC 61709模型换算到实际应力环境。不能据此直接得到整台伺服驱动器或机器人机械系统MTBF。

## SRC-01-0603 — ISO 14224:2016, Collection and exchange of reliability and maintenance data for equipment
https://www.iso.org/standard/64076.html

ISO 14224:2016规定石油、天然气和石化行业设备全寿命周期可靠性与维修数据采集、交换的分类和数据质量原则，包含设备、故障、维修活动和停机数据。机器人知识库可借鉴其数据模型思路，但其行业范围不是工业机器人专用标准。

## SRC-01-0604 — NIST Engineering Statistics Handbook, Constant repair rate (HPP/exponential) model
https://www.itl.nist.gov/div898/handbook/apr/section4/apr451.htm

介绍HPP/指数模型下MTBF点估计、失效率估计、基于卡方分布的置信区间和零故障试验的单侧MTBF下限。用于避免将“零故障”报告成无限MTBF，并要求统计时保留测试暴露时间和置信水平。

## SRC-01-0605 — NIST Engineering Statistics Handbook, Weibull reliability model
https://www.itl.nist.gov/div898/handbook/apr/section1/apr162.htm

给出Weibull分布的可靠度、失效率、均值和参数定义。形状参数决定失效率随时间变化趋势；应用时应基于实际失效数据检验分布适用性，并处理删失样本。

## SRC-01-0606 — NASA Reliability-Centered Maintenance Guide / Availability guidance
https://extapps.ksc.nasa.gov/Reliability/Documents/NASA_RCM_Guide.pdf
补充：https://extapps.ksc.nasa.gov/Reliability/Documents/Availability_What_is_it.pdf

NASA资料区分固有可用性、达成可用性和运行可用性；运行可用性会纳入维护/保障环境中的停机与延迟。维修时间应区分主动维修与诊断、备件交付、人员/维修资源等待、恢复和验证等环节。用于伺服整机维护保障和MTTR/MDT/Ao口径设计。

## 使用边界
- 参考失效率模型用于设计早期估算/比较，不能替代目标设备的现场暴露量和维修数据。
- 指数模型只在常失效率/HPP假设适用时使用；磨损/早期失效应考虑Weibull或其他机理模型。
- 机器人系统级可靠性必须按任务成功路径建模，明确轴间耦合、公共资源与共因失效。
- 本轮无目标设备真实MTBF、MTTR、Ao、Weibull参数或寿命测试结果。

## 56.195 补充：维修时间与恢复时间缩写口径

IEC 60050-192:2015将MTTR用于Mean Time To Restoration，将MRT用于Mean Repair Time；其repair time（192-07-19）由故障定位、故障纠正和功能检查组成，并排除技术、行政及物流延迟。IEC TS 61400-26-4:2024在风电可靠性指标语境中引用同一词汇条目，作为跨行业使用示例（SRC-01-1009）。

ISO/TR 12489:2013和ISO 14224:2016的石油天然气行业数据模型则区分MART（平均主动维修时间）、MRT（平均整体修复时间）、MTTR（平均维修时间）及MTTRes（平均恢复时间）。其中MTTRes包含故障检测、维修准备/等待、有效维修和重新可用前时间；其缩写约定不能与IEC的MTTR互换（SRC-01-1008、SRC-01-0260）。

NASA Availability说明用于展示另一常见工程用法：其固有可用性示例把MTTR称为mean time to repair/mean corrective maintenance time，且Ai/Aa/Ao对停机分类范围不同（SRC-01-0210）。因此数据字典必须同时记录来源标准、指标全称、起止事件、计入/排除的时间段和设备up/down定义。

以上仅为标准术语与数据模型交叉审查；未取得目标机器人伺服故障/维修事件数据，未估算任何实际MTTR、MRT、MART、MTTRes、MDT或可用性数值。