# ISO 14224:2016 — 可靠性与维护数据分类

- 官方页面：https://www.iso.org/standard/64076.html
- 版本：第三版，2016-09；官方目录显示 2022 年复审确认现行。
- 数据分类：设备数据、失效数据、维护数据，支持可靠性、可用性和维护分析及跨组织数据交换。
- 适用边界：石油、天然气和石化行业；明确不覆盖实验室试验数据与制造数据。
- 本节使用：借鉴数据分类思想，不视为机器人伺服系统全域强制规范。
- 访问日期：2026-12-04。

## 56.195术语补充（2026-12-09）

ISO/TR 12489:2013及ISO 14224:2016的维修时间术语进一步区分MART（mean active repair time）、MRT（mean overall repairing time）、MTTR（mean time to repair）和MTTRes（mean time to restoration）。ISO/TR 12489将MTTRes拆为故障检测、维修前准备/等待、有效维修、维修后至重新可用前时间，并给出MTTRes=MFDT+MRT的关系（各时间分段必须按同一事件时间线定义）。这些术语来自石油、石化和天然气行业数据/安全系统方法；机器人伺服系统只能在采集边界吻合时借鉴，不能把缩写作为跨行业通用同义词。详情见resources/webpages/mean-repair-restoration-times-sources-2026.md。