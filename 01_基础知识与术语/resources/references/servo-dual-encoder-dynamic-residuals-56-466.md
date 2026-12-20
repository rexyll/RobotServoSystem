# 56.466 来源摘要：双编码器动态位置/速度/加速度残差与换向特征

## SRC-01-1397 — Servotecnica, Dual loop: Advanced Control Techniques for Real World Drivetrains
- 页面：https://us.servotecnica.com/en/dual-loop-advanced-control-techniques-for-real-world-drivetrains/
- 页面发布日期：2018-01-26；访问日期：2026-12-20。
- 相关位置：机械传动误差、双反馈架构、Standard Dual Loop。
- 用途：说明 drivetrain compliance、backlash、friction、wear 等影响负载位置；标准 dual-loop 可将电机侧速度反馈置于内环、负载侧位置反馈用于外环；两环之间存在相位差和带宽折衷。行业白皮书不提供跨设备通用参数。

## SRC-01-1398 — Tang et al., Combining Load and Motor Encoders to Compensate Nonlinear Disturbances for High Precision Tracking Control of Gear-Driven Gimbal, Sensors, 18(3), 754, 2018
- DOI：https://doi.org/10.3390/s18030754
- 开放全文：https://www.mdpi.com/1424-8220/18/3/754
- 出版日期：2018-03-02；访问日期：2026-12-20。
- 相关位置：Abstract / Introduction / rate deviation between motor and load.
- 用途：双编码器计算 motor/load rate deviation 以较快暴露 gear-driven system 中的动态扰动；文中还讨论 backlash、flexibility、hysteresis 和 friction。本文具体 gimbal 实验与补偿方案不直接推广为机器人伺服控制器。

## SRC-01-1399 — Mesmer, Neubauer, Lechler and Verl, Robust design of independent joint control of industrial robots with secondary encoders, Robotics and Computer-Integrated Manufacturing, 73, 2022, Article 102232
- DOI：https://doi.org/10.1016/j.rcim.2021.102232
- 出版社页面：https://www.sciencedirect.com/science/article/abs/pii/S0736584521001149
- 出版日期：2022-02；访问日期：2026-12-20。
- 相关内容：关节侧次级编码器反馈、传动链弹性、关节弹性识别、速度环带宽与位置环增益裕度权衡。
- 用途：支撑动态双编码器诊断应考虑关节弹性及内外环动态，而不能用刚体比例换算解释所有残差。论文的 KUKA 实验不是本项目实机验证。

## SRC-01-1400 — Robust Servo Control System Design for Two Flexibly Linked Masses, Control Engineering Practice, 5(7), 1997, pp. 951–961
- DOI：https://doi.org/10.1016/S0967-0661(97)00082-8
- ScienceDirect：https://www.sciencedirect.com/science/article/pii/S0967066197000828
- 出版年份：1997；访问日期：2026-12-20。
- 用途：两惯量、柔性连接伺服系统的内速度环/外位置环、扭转振动抑制和扰动抑制研究背景。模型结构不直接移植到本专题的残差分类器。
