# 56.470 来源摘要：增量编码器 M/T/MT 速度估计

## SRC-01-1412 — Accurate FPGA-Based Velocity Measurement with an Incremental Encoder by a Fast Generalized Divisionless MT-Type Algorithm
- Sensors, 2018, 18(10), 3250. https://www.mdpi.com/1424-8220/18/10/3250
- DOI: 10.3390/s18103250
- 用途：M 法固定窗口计数的低速量化问题；MT 方法利用采样相位和最近边沿信息。
- 限制：不复现论文 FPGA divisionless algorithm，也不宣称简化选择器具有相同性能。

## SRC-01-1413 — Incremental Encoder Speed Acquisition Using an STM32 Microcontroller and NI ELVIS
- Sensors, 2022, 22(14), 5127. https://www.mdpi.com/1424-8220/22/14/5127
- DOI: 10.3390/s22145127
- 用途：M/T 分辨率限制、timer tick 对周期测量误差的影响、MT 估计背景。
- 限制：STM32/NI ELVIS 实验参数不是通用阈值。

## SRC-01-1414 — Velocity and acceleration estimation for optical incremental encoders
- Mechatronics, 2010, 20(1), 20–26. https://www.sciencedirect.com/science/article/pii/S0957415809001214
- DOI: 10.1016/j.mechatronics.2009.06.010
- 用途：边沿事件时间戳和量化误差背景；不复现论文拟合算法。

## SRC-01-1415 — Texas Instruments, TMS320F2833x Digital Signal Controller Reference Guide
- https://www.ti.com/lit/ug/sprufb0b/sprufb0b.pdf
- 用途：eQEP 速度测量方法的器件实现背景；具体数值仅适用于相应器件配置。
