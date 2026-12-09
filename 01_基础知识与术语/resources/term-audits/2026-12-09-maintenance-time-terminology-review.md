# 维修时间、修复时间与恢复时间术语语义审查（56.195）

日期：2026-12-09
范围：RBS-TERM-0182、0183、0185、0186、0325～0330及新增1414～1418。
状态：术语裁决、资料登记、正文和历史审查勘误完成；未运行新的GitHub Actions CI。

## 1. 主要裁决

采用IEC 60050-192:2015作为机器人伺服知识库的跨行业默认dependability词汇：
- RBS-TERM-0185：MTTR = Mean Time To Restoration（平均恢复时间），条目192-07-23。
- RBS-TERM-1414：MRT = Mean Repair Time（平均维修时间），条目192-07-21。
- IEC 192-07-19的repair time包含故障定位、故障纠正和功能检查，并排除技术、行政及物流延迟。
- IEC不推荐把MTTR展开为Mean Time To Repair或Mean Time To Recovery；旧工程资料中的使用必须保留来源限定。

ISO/TR 12489:2013和ISO 14224:2016在石油、石化和天然气数据/安全系统语境中采用独立的缩写配置：
- RBS-TERM-1415 MART：Mean Active Repair Time，平均主动维修时间。
- RBS-TERM-1416 MRT：Mean Overall Repairing Time，平均整体修复时间。
- RBS-TERM-1417 MTTR：Mean Time To Repair，平均维修时间。
- RBS-TERM-1418 MTTRes：Mean Time To Restoration，平均恢复时间。

1414与1416、0185与1417分别是同缩写异义的来源限定条目；不可将它们并成一个无范围词条。

## 2. 时间线边界

按ISO/TR 12489时间链定义：
- t0：故障实际发生。
- t1：故障被检测/发现。
- t2：维修准备完成、开始维修。
- t3：有效主动维修结束。
- t4：设备通过规定检查并被认定可重新投入运行。

在该口径下，MFDT=t1−t0；ISO MRT覆盖t1至t4，即维修前准备/等待、有效维修和维修后至可用前区间；MTTRes覆盖t0至t4，且可表达为MFDT+MRT；MART是有效主动维修区间期望（由t2至t3定义）。事件分段必须互斥或明确重叠关系；并行维修采用关键路径而不是简单相加。

IEC术语另有严格定义：repair time由fault localization、fault correction和function checkout构成，排除technical、administrative、logistic delay；MRT是该repair time的期望。IEC MTTR则是time to restoration的期望。IEC MRT不能用ISO整体维修时间的t1至t4公式代替。

## 3. 现有条目修订

- 0182 Availability：移除Inherent/Operational availability作为同义别名；Ai/Aa/Ao通过0326/0327/0328保持独立类型。
- 0185 MTTR：保留IEC恢复时间规范定义，移除Mean time to repair作为无条件同义别名；增加1417/1418交叉链接和缩写冲突说明。
- 0186 MDT：明确这是按状态边界统计的down time，不等于主动维修时间、MTTR或MTTRes；添加ISO 14224设备down-time口径提示。
- 0325 MACMT：保留为本库项目工程指标，移除将Active repair time/MART列为直接别名；必须提供明确事件边界。
- 0326 Ai、0327 Aa、0328 Ao：修订备注，要求区分维修/恢复时间、计划维护、物流和行政延迟；公式不因缩写相同即可跨来源移植。
- 0330 MLD：明确与MART、整体修复和完整停机分段统计，不得重复计时。
- 没有历史重复term_id需要合并；不更新terminology-id-mapping.csv，不删除或重编号旧ID。

## 4. 旧审查记录勘误

56.110第3节原表格将主动纠正维修时间总和/维修次数标为MTTR。按本轮口径，该统计应解释为项目MACMT或明确边界的主动纠正性维修时长，而不是IEC默认MTTR。原始现场事件时间戳没有重新计算；如果起止事件未留存，不能声称其符合某个标准定义。

## 5. 来源及验证限制

- SRC-01-0091：IEC 60050-192:2015通用词汇。
- SRC-01-1008：ISO/TR 12489:2013的时间链与MART/MRT/MTTR/MTTRes行业定义。
- SRC-01-1009：IEC TS 61400-26-4:2024的IEC术语交叉应用示例；风电范围不外推。
- SRC-01-0260：ISO 14224:2016数据采集/交换框架，适用石油、天然气和石化设备。
- SRC-01-0210 / SRC-01-0606：NASA可用性分类及常见MTTR工程用法。

标准目录/公开条目和摘要不替代有合法访问权的正式标准全文；ISO来源仅用于明确的行业术语配置，不构成机器人伺服规范。本轮未取得真实故障维修时间戳，未估算MTTR/MRT/MART/MTTRes/MDT/MTBF/Ai/Aa/Ao；未执行可靠性试验或HIL/实机验证；未运行新的CI。