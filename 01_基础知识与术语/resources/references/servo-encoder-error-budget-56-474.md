# 56.474 来源摘要：M/T 估速量化误差预算与候选准入

## SRC-01-1423 — Pop, Incremental Encoder Speed Acquisition Using an STM32 Microcontroller and NI ELVIS
- Sensors, 2022, 22(14), 5127. https://doi.org/10.3390/s22145127
- 用途：M 法计数时间窗和一计数量化速度误差；T 法高频计时器时间量化及测量误差随周期变化的背景。
- 限制：文中硬件、采样频率和实验设置不是通用伺服门限。

## SRC-01-1424 — Savaresi, Centurioni, Formentin and Savaresi, On Speed Estimation from Incremental Encoders with Tunable Error Bounds
- IFAC-PapersOnLine, 54(14), 2021, pp. 179–184. https://doi.org/10.1016/j.ifacol.2021.10.349
- 用途：速度估计误差可调界及切换式估计方法的研究背景。
- 限制：本专题只对已有 M/T 估计器给出的区间做量化子预算检查，不复现论文算法或其误差保证。

## SRC-01-1425 — Kavanagh, Performance analysis and compensation of M/T-type digital tachometers
- IEEE Transactions on Instrumentation and Measurement, 50(4), 965–970, 2001. https://doi.org/10.1109/19.948308
- 用途：指出真实编码器边沿非理想性会引入单纯计数/时间量化误差之外的偏置和 RMS 误差。
- 限制：本专题不实现论文的传感器误差统计建模或补偿方法。

## SRC-01-1426 — Anuchin, Dianov and Briz, Synchronous constant elapsed time speed estimation using incremental encoders
- IEEE/ASME Transactions on Mechatronics, 24(4), 1893–1901, 2019. https://doi.org/10.1109/TMECH.2019.2928950
- 用途：事件驱动恒定消逝时间测速的异步抖动问题及同步、按需读取方案背景。
- 限制：本专题不复现 CET 算法，也不声称处理真实采样抖动、实时调度或控制闭环。
