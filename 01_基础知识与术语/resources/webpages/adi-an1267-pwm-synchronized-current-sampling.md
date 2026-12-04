# Analog Devices AN-1267 — Motor Control Feedback Sample Timing Using the ADSP-CM408F ADC Controller

- 发布者：Analog Devices
- 资料编号：AN-1267
- 官方 URL：https://www.analog.com/en/resources/app-notes/an-1267.html
- 获取日期：2026-12-04
- 核验等级：E1（厂商应用笔记）
- 归档：官方链接与摘要，不复制全文。

## 核验要点
- 通过 PWM 同步脉冲触发 ADC 事件计时器，采样时刻由硬件事件配置决定，避免软件调度延迟直接影响采样触发。
- 可在 PWM 周期内配置多个采样事件；多相电流可配置同步采样，或按事件顺序采样。
- ADC 转换完成后还有 DMA 传输和 IRQ 通知延迟；应用程序可用数据时刻晚于物理采样时刻。
- 文档给出采样时刻偏移及转换/DMA/IRQ 时间示例，所有数值仅适用于该器件配置。

## 用途
支撑第 51 节 PWM 同步采样、采样相位、ADC 转换延迟和数据可用时刻的区分。
