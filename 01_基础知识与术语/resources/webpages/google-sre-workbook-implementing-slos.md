# Google SRE Workbook：Implementing SLOs

- 来源：https://sre.google/workbook/implementing-slos/
- 访问日期：2026-12-04
- 核验要点：SLI 设计以服务实际表现为中心，常见表达为 good events / total events；SLO 需要迭代，并考虑服务依赖与用户体验。
- 本项目应用：为单轴、轴组、控制器、通信域和整机任务分别定义 SLI/SLO，端到端 SLI 在真实服务边界测量，下层指标用于诊断。
- 适用边界：不能把 HTTP 请求成功率直接类比为伺服周期成功率；控制周期的 deadline、连续违约和安全约束必须另行定义。
