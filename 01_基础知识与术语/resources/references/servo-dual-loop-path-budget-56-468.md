# 56.468 来源摘要：双编码器双环反馈路径预算

## SRC-01-1405 — maxon Support, EPOS4: Dual loop control
- URL: https://support.maxongroup.com/hc/en-us/articles/360012314820-EPOS4-Dual-loop-control
- 作者/日期：Jürgen Wagenbach；2024-08-29；访问日期：2026-12-20。
- 相关段落：Basics about Dual loop control、Configuration、Evaluation and tuning（页面行 27–69）。
- 用途：EPOS4 参考实现将负载侧编码器用于 main loop、电机侧编码器用于 auxiliary loop，并提到 current control loop 以及导出 drivetrain Bode 图供专家分析。
- 限制：这是 EPOS4 产品结构说明，不代表所有品牌/控制器内部实现一致；文中分辨率建议也不直接转为本模型通用阈值。

## SRC-01-1406 — Servotecnica, Dual loop: Advanced Control Techniques for Real World Drivetrains
- URL: https://us.servotecnica.com/en/dual-loop-advanced-control-techniques-for-real-world-drivetrains/
- 页面日期：2018-01-26；访问日期：2026-12-20。
- 相关段落：Standard Dual Loop（页面行 124–128）。
- 用途：解释标准 dual-loop 参考结构中电机侧速度反馈用于增加阻尼/稳定作用，负载侧 P/I 位置反馈闭合位置环，速度前馈用于补偿主辅环之间的相位差。
- 限制：行业白皮书描述的控制结构/相位补偿方法不是跨设备通用实现，不能据此推导目标驱动器参数。

## SRC-01-1407 — INFRANOR, XtrapulsPacHP User Guide, issue 1.2.8.100.b, June 2025
- URL: https://infranor.com/wp-content/Downloads/Products/Servo-drives/XtrapulsPacHP/Manuals/PacHP_User_en_1.2.8.100.b.pdf
- 文档日期：2025-06；访问日期：2026-12-20。
- 相关章节：2.4.3.4 Servo loop sampling rate；印刷页 24，PDF 第 24 页。
- 用途：该产品手册明确说明采样率对环路时延/稳定性和最大带宽的影响，并为目标带宽给出产品专用的采样率倍数建议；同时强调传感器延迟、分辨率、机械弹性/回差/摩擦和机械共振也会限制带宽。
- 限制：本专题只把“采样率与带宽需要联合考虑”作为来源背景，不把 5–10 倍规则作为所有驱动器的固定门槛，也不进行实机 autotuning。
