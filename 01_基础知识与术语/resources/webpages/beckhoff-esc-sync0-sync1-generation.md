# Beckhoff ESC：SYNC0 / SYNC1 事件生成资料摘要

- 官方资料：Beckhoff *EtherCAT Slave Controller – Hardware Data Sheet, Section I – Technology*, Version 2.5, dated 2025-07-28.
- 官方PDF：https://download.beckhoff.com/download/document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_v2.5.pdf
- 访问日期：2026-12-06。
- 相关位置：Chapter 9.2 “SyncSignals and LatchSignals”；§9.2.3 “SyncSignal generation”，尤其 §9.2.3.5 “SYNC[3:1] generation”。

## 核对要点

- **SYNC0**：在循环生成配置中，ESC 根据 Start Time 启动同步事件输出，周期由 SYNC0 Cycle Time 寄存器设置；也支持单次生成和确认式中断等模式。SYNC0 与 SYNC1 不是两个同义标签，而是两个可分别配置的同步事件输出。
- **SYNC1 派生关系（Beckhoff ESC 实现）**：SYNC1/SYNC2/SYNC3 属于 derived SyncSignals，依赖 SYNC0，可在 SYNC0 脉冲之后按预设时间偏移生成。每路派生信号的时间偏移由各自 SYNC[n] Cycle Time 寄存器配置；SYNC1 只是手册示例，SYNC2/SYNC3 按同样方式配置。
- 当 SYNC1 Cycle Time 为 0 时，SYNC1 reflects SYNC0；因此 SYNC1 不应在所有配置下被描述为必然与 SYNC0 错开的独立周期脉冲。
- 手册图示了 SYNC1 Cycle Time 小于、等于、大于 SYNC0 Cycle Time 以及等于两倍 SYNC0 周期时的时序关系。要区分 SYNC0 的重复周期和 SYNC1 相对 SYNC0 的相位/时间偏移设置，避免把 SYNC1 Cycle Time 不加限定地解释为“SYNC1独立重复周期”。
- 初始化涉及 DC Sync Out 单元启用、Sync/Latch PDI 引脚配置、脉冲宽度、Sync Unit 的 ECAT/PDI 分配、SYNC0/SYNC1 时间配置和未来 Start Time。配置行为必须依据所用 ESC/ESI 和主站，不应直接套用于任意设备。

## 能力和工程边界

- 本文 Section I 是 Beckhoff ESC 家族技术说明，文件开篇明确提醒：通用章节可能列出某个具体 ESC 并未实现的功能；应检查 Section III 的具体型号能力、已实现寄存器、配置与引脚信息。
- SYNC/LATCH 信号存在引脚复用限制；ETG.2200另说明在使用 LATCH0/LATCH1 功能时不能同时使用共享的 SYNC0/SYNC1 中断引脚配置。核对具体芯片/板级引脚复用。
- SYNC 事件只提供硬件时间基准/触发信号，不证明设备内部 ADC、编码器锁存、固件控制任务或 PWM 更新一定在同一时刻完成。需要依据设备手册和可观测测点确认实际应用消费时刻。
- 本摘要是对官方公开资料的自有技术归纳，不是手册复制件；未保存受版权保护的PDF全文。

## 来源映射

- SRC-01-0563：Beckhoff ESC Technology v2.5，提供厂商ESC实现级的 SYNC0/SYNC1 生成机制和实现限制。
- SRC-01-0156：ETG.2200 V3.2.3，提供DC SYNC0/SYNC1事件作为从站应用同步触发方式的规范/实现指南层概览。
- SRC-01-0175：IgH EtherCAT Master 1.6.13 API，提供主站对SYNC0/SYNC1周期/因子和shift的配置接口语义。
- SRC-01-0158：Beckhoff AX5000/TwinCAT产品资料，提供驱动任务和Sync1应用时序的产品案例。

核验等级：E2（Beckhoff官方技术手册；通用术语应结合ETG资料和具体从站能力确认）。
