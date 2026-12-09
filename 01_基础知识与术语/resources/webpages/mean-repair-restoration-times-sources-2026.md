# 维修时间、维修活动时间与恢复时间术语来源摘要（56.195）

访问日期：2026-12-09。本页区分IEC通用dependability词汇、ISO石油天然气行业数据模型及NASA可用性工程说明，不替代适用标准正式文本。

## IEC 60050-192:2015 — Dependability
官方目录：https://webstore.iec.ch/en/publication/21886

- 192-07-19 repair time：故障定位、故障纠正和功能检查所用时间；排除技术、行政和物流延迟。
- 192-07-21 mean repair time (MRT)：repair time的期望值。
- 192-07-23 mean time to restoration (MTTR)：恢复时间的期望值；IEC不推荐把该MTTR展开为mean time to repair或mean time to recovery。

本库采用IEC作为跨行业默认词汇，因此RBS-TERM-0185保留MTTR=平均恢复时间，RBS-TERM-1414表达IEC MRT。

## SRC-01-1008 — ISO/TR 12489:2013
官方标准页：https://www.iso.org/standard/51456.html
官方OBP：https://www.iso.org/obp/ui?_escaped_fragment_=iso%3Astd%3Aiso%3Atr%3A12489%3Aed-1%3Av1%3Aen

ISO官方页面显示该技术报告于2013-11发布，适用石油、石化和天然气行业安全系统可靠性建模。其第3.1.31～3.1.34条分别描述MTTR（该行业语境的mean time to repair）、MTTRes（mean time to restoration）、MRT（mean overall repairing time）和MART（mean active repair time）。该报告范围仅限上述行业安全系统；这里只借鉴时间片段建模和缩写消歧原则，不将其视为伺服设备专用要求。

## ISO 14224:2016
官方目录：https://www.iso.org/standard/64076.html

ISO 14224面向石油、天然气和石化行业可靠性及维护数据采集/交换。其术语结构采用MART、MRT、MTTR和MTTRes等细分；数据字段可借鉴，但行业范围不可外推。

## SRC-01-1009 — IEC TS 61400-26-4:2024
官方目录：https://webstore.iec.ch/en/publication/27760

该IEC技术规范于2024-08-08发布，面向风电可靠性指标术语和信息类别。公开条目把MRT与MTTR分别追溯至IEC 60050-192的192-07-21及192-07-23，用作IEC通用术语在另一工程行业的交叉印证。风电范围和数据方法不外推至机器人伺服。

## NASA Availability guidance
https://extapps.ksc.nasa.gov/Reliability/Documents/Availability_What_is_it.pdf

NASA资料区分固有可用性、达成可用性和运行可用性。其示例中的MTTR按mean time to repair/mean corrective maintenance time使用，与IEC默认MTTR=mean time to restoration的缩写展开不同。

## 机器人伺服系统使用规则

1. 任何故障/维修数据至少记录故障发生、发现、维修准备开始、主动维修开始/结束、功能验证结束、重新可用/重新投产时间戳。
2. 指标记录同时保存term_id、来源标准/版次/条款、英文全称、缩写、统计对象、起止事件、计入/排除时间段、up/down判据、时钟域和缺失值处理。
3. 不允许自动把MTTR、MRT、MART、MTTRes、MACMT、MDT互相转换；只有证明事件边界一致后才能建立显式转换关系。
4. 对并行维修任务，使用关键路径或互斥时间区间计算设备实际down time，避免简单累加导致重复计时。
5. ISO 14224及ISO/TR 12489属于石油、石化和天然气行业资料，应用于机器人伺服时应标为跨行业方法参考。
6. 本轮没有真实机器人/伺服事件时间戳，不提供任何目标设备MTTR、MRT、MART、MTTRes、MDT或Ai/Aa/Ao实测值。