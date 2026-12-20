# 56.477 来源摘要：A/B 正交状态 Gray-code 合法转移与不可信区间隔离

## SRC-01-1429 — Microchip Technology, Interfacing Quadrature Encoder using CCL with TCA/TCB
- Application Note AN2434, DS00002434C, 2018.
- https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ApplicationNotes/ApplicationNotes/Interf-Quad-Encoder-CCL-w-TCA-TCB-DS00002434C.pdf
- 用途：A/B 两通道正交相位、四个 Gray 状态、每个增量只改变一位、x4 counts/cycle。
- 限制：本专题不实现 Microchip CCL/TCA/TCB 外设配置，也不把其相位顺序设为通用机械正方向。

## SRC-01-1430 — STMicroelectronics, STM32G4 timers: Encoder interface mode and encoder error detection
- Training material, revision 1.0.
- https://www.st.com/content/ccc/resource/training/technical/product_training/group0/2f/ec/a2/2a/74/48/4c/67/STM32G4-WDG_TIMERS-General_Purpose_Timer_GPTIM/files/STM32G4-WDG_TIMERS-General_Purpose_Timer_GPTIM.pdf
- 用途：forbidden diagonal transition（例如 01→10）及 quadrature transition-error detection 背景。
- 限制：不移植 STM32 定时器中断、索引错误或特定计数行为。

## SRC-01-1431 — Beckhoff Automation, EL5122 2 Channel Incremental Encoder Interface, 5 V single-ended (TTL, Open Collector)
- Documentation Version 1.0, 2021-02-04.
- https://download.beckhoff.com/download/Document/io/ethercat-terminals/el5122_en.pdf
- 用途：产品级 plausibility check 检测不符合 A/B 90°相位关系的跃迁，并将相关数据标为 invalid 的实例。
- 限制：不复制 EL5122 对象字典、错误码、PDO 状态或安全响应；不将单一设备行为推广为 EtherCAT 通用规范。

## 补充来源 — KEYENCE, Reading Rotary Encoders
- https://www.keyence.com/ss/general/embedded-software/peripheral-drivers/rotary-encoder-implementation.jsp
- 用途：说明 A/B 相位先后与方向的关系、不同安装/接线可能反转正方向，以及 16 种前态/后态组合的转移表方法。
- 限制：本专题不实现机械触点去抖，也不以旋钮应用取代伺服编码器器件规格。
