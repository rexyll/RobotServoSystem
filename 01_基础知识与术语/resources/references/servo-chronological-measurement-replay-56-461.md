# 56.461 来源摘要：基于历史事件日志的延迟反馈确定性重放

## SRC-01-1379 — MathWorks, Sensor Fusion and Tracking Toolbox User's Guide, R2025b
- PDF：https://www.mathworks.com/help/pdf_doc/fusion/fusion_ug.pdf
- 访问日期：2026-12-20。
- 相关章节：Chapter 4, “Introduction to Out-of-Sequence Measurement Handling”, printed pages 4-23–4-28。
- 用途：说明 OOSM 的测量时间和接收/处理时间差异，以及基于历史状态的 retrodiction/retro-correction。作为历史回放策略参考，不代表本实现复制其 tracker 算法。

## SRC-01-1380 — Besada-Portas, Lopez-Orozco, Lanillos and de la Cruz, Localization of Non-Linearly Modeled Autonomous Mobile Robots Using Out-of-Sequence Measurements, Sensors, 12(3), 2012, pp. 2487–2518
- 开放全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC3376572/
- DOI：https://doi.org/10.3390/s120302487
- 访问日期：2026-12-20。
- 相关内容：机器人定位对延迟/乱序测量的处理路线；按测量时间回退并重算的计算/内存成本；算法应与具体动态和传感器模型匹配。
- 用途：支撑“要保存历史并按正确事件时间重新传播”的系统架构边界。

## SRC-01-1381 — Saho and Masugi, Performance analysis of α-β-γ tracking filters using position and velocity measurements, EURASIP Journal on Advances in Signal Processing, 2015, Article 35
- 页面：https://link.springer.com/article/10.1186/s13634-015-0220-3
- DOI：https://doi.org/10.1186/s13634-015-0220-3
- 出版日期：2015-04-09；访问日期：2026-12-20。
- 相关内容：α-β-γ 预测/校正结构、恒加速度假设、滤波增益与预测/平滑误差之间的设计权衡。作为固定增益跟踪滤波器背景，不将其三状态 α-β-γ 结果等同于本专题的一维 α-β 实现。

## SRC-01-1382 — Radar Basics, Alpha-Beta Filter
- 页面：https://www.radartutorial.eu/10.processing/en/sp60.en.html
- 访问日期：2026-12-20。
- 相关内容：常速度 α-β 预测、残差定义，以及位置/速度 fixed-gain 校正公式；同时讨论增益对噪声敏感性与机动响应的影响。
- 作为公式入门参考，增益设计仍需结合系统模型和权威技术资料验证。
