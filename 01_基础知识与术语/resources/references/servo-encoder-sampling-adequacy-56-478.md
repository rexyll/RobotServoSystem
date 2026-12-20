# 56.478 来源摘要：A/B 正交编码器采样间隔与最大边沿速率

## SRC-01-1432 — National Instruments, 7344/7334 Motion Control Hardware User Manual
- 2001 Edition, Part Number 322504C-01, Section “Encoder Signals”, pp. 5-6–5-7.
- https://neurophysics.ucsd.edu/Manuals/National%20Instruments/Motion%20Control%207344_7334%20Hardware%20Manual.pdf
- 用途：说明 A/B 通道 90°相位、四个相位状态产生四倍线周期计数，以及线数/速度共同决定计数频率的基础。
- 限制：该手册为特定旧型号控制器资料，不作为现代编码器或控制器最大频率标准。

## SRC-01-1433 — Celera Motion / MicroE Systems, Mercury II 5000 Series Encoders Datasheet
- DS-1003, REV181221, pp. 8–9.
- https://www.celeramotion.com/optical-sensors-optical-encoders/wp-content/uploads/sites/2/2019/03/Data_Sheet-Mercury_II_MII5000.pdf
- 用途：产品规格示例明确给出最大 quadrature state changes/s，并把其倒数定义为 dwell time / edge separation。
- 限制：产品系列最高输出频率是型号特定指标，本专题公式不引用该数值作为通用上限。

## SRC-01-1429 — Microchip Technology, Interfacing Quadrature Encoder using CCL with TCA and TCB
- Application Note AN2434, DS00002434C, 2018.
- https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ApplicationNotes/ApplicationNotes/Interf-Quad-Encoder-CCL-w-TCA-TCB-DS00002434C.pdf
- 用途：四个 consecutive Gray state transitions 对应一个 quadrature line cycle，每次仅单 bit 变化；用于 4×状态变化率定义。
- 限制：不移植 Microchip CCL/EVSYS/TCA/TCB 固件实现。
