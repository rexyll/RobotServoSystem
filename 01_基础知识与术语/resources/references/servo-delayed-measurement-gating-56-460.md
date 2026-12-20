# 56.460 来源摘要：延迟/乱序反馈的残差门控与历史状态重放

## SRC-01-1376 — MathWorks, Sensor Fusion and Tracking Toolbox User's Guide, R2025b
- PDF：https://www.mathworks.com/help/pdf_doc/fusion/fusion_ug.pdf
- 访问日期：2026-12-20。
- 相关章节：Chapter 4, “Introduction to Out-of-Sequence Measurement Handling”, printed pages 4-23–4-28。
- 用途：定义传感器测量时刻与跟踪器接收/处理时刻不同所形成的 OOSM；说明忽略 OOSM、报告错误、retrodiction/retro-correction 以及历史状态保留窗口等策略。产品工具箱行为作为工程参考，不表示本项目实现 MATLAB 算法。

## SRC-01-1377 — Besada-Portas, Lopez-Orozco, Lanillos and de la Cruz, Localization of Non-Linearly Modeled Autonomous Mobile Robots Using Out-of-Sequence Measurements, Sensors, 12(3), 2012, pp. 2487–2518
- 开放全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC3376572/
- DOI：https://doi.org/10.3390/s120302487
- 访问日期：2026-12-20。
- 相关内容：机器人定位中传感器预处理和通信延迟造成的 OOSM；丢弃、等待、回溯并重算、OOS 专用滤波等策略的比较，以及实现选择取决于运动/传感器模型与 OOS 模式。
- 本项目不复制论文滤波方程或性能数字。

## SRC-01-1378 — Koch et al., Relative multiplicative extended Kalman filter for observable GPS-denied navigation, The International Journal of Robotics Research, 39(9), 2020
- 出版方页面：https://journals.sagepub.com/doi/10.1177/0278364920903094
- DOI：https://doi.org/10.1177/0278364920903094
- 首次在线发表：2020-06-23；访问日期：2026-12-20。
- 相关内容：延迟视觉里程计消息应按图像采集时间使用；系统维护一段时间的状态/输入历史并在历史时刻更新后重新向前传播，以保持时间一致性。此处仅作为机器人状态估计系统结构背景。
