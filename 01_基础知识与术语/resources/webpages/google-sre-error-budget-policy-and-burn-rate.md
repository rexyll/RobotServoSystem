# Google SRE Workbook：Error Budget Policy 与 Alerting on SLOs

- 来源：https://sre.google/workbook/error-budget-policy/；https://sre.google/workbook/alerting-on-slos/
- 访问日期：2026-12-04
- 核验要点：错误预算是 SLO 允许的未达标额度（常见表达为 1-SLO）；burn rate 描述预算消耗速度；预算耗尽可触发发布冻结、可靠性优先和事件复盘。
- 本项目应用：将预算用于非安全的软件/参数/配置变更治理，按短、长窗口监控消耗率并绑定事件、配置指纹和复测证据。
- 适用边界：Google 示例中的时间窗和百分比仅是特定服务政策。安全相关失效、硬 deadline miss、设备保护和安全状态转换不得以错误预算抵销或延迟处置。
