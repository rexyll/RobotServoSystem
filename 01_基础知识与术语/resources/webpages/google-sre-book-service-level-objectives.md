# Google SRE Book：Service Level Objectives

- 来源：https://sre.google/sre-book/service-level-objectives/
- 访问日期：2026-12-04
- 核验要点：区分 SLI（对服务表现的量化指标）、SLO（由 SLI 衡量的目标值/范围）及 SLA（含后果/承诺的协议语境）；SLI 可采用成功请求率、延迟阈值内请求率等事件比值，也可按窗口聚合。
- 本项目应用：将“请求”映射为控制周期、命令事务或机器人任务时，必须重新定义好事件、总事件、服务边界和采样时钟。
- 适用边界：书中 IT 服务示例不构成实时控制标准；统计 SLO 不能证明每周期 deadline 或 WCET。
