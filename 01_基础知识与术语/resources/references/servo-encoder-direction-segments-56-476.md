# 56.476 来源摘要：编码器方向反转与 T 法单调事件分段

## SRC-01-1427 — Vazquez-Gutierrez, O'Sullivan and Kavanagh, Evaluation of three optical-encoder-based speed estimation methods for motion control
- The Journal of Engineering, 2019, Issue 17, pp. 4069–4073. First published 2019-04-30.
- DOI: https://doi.org/10.1049/joe.2018.8058
- 页面：https://ietresearch.onlinelibrary.wiley.com/doi/full/10.1049/joe.2018.8058
- 用途：正交编码器 A/B 相位关系提供方向信息；脉冲计数和边沿时间方法按测量区间估速。
- 限制：论文中的闭环实现和测试结果不作为本离线分段器的性能证明。

## SRC-01-1428 — Sensoray, Introduction to Incremental Encoders
- Technical application note. https://www.sensoray.com/support/appnotes/encoders.htm
- 用途：说明单通道脉冲不能单独判断方向，A/B 正交相位关系可区分前后运动；同步上/下计数差除以时间得到的是区间平均速度。
- 限制：接口入门说明不是编码器解码器的电气/时序认证标准。

## SRC-01-1423 — Pop, Incremental Encoder Speed Acquisition Using an STM32 Microcontroller and NI ELVIS
- Sensors, 2022, 22(14), 5127. https://doi.org/10.3390/s22145127
- 用途：参考方向反转下的 index 对称处理，以及基于 2-bit Gray code 识别非法转移的编码器接口背景。
- 限制：本专题不复现 STM32 定时器固件、索引复位或硬件错误中断。
