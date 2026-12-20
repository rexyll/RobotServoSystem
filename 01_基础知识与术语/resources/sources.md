

## 56.466 新增来源（2026-12-20）
- **SRC-01-1397 — Yamada & Fujimoto (2019), two-inertia system with backlash using load-side encoder.** https://doi.org/10.1541/ieejjia.8.75。用于两惯量、回差与负载侧编码器背景，不实现论文控制方法。
- **SRC-01-1398 — Weigand et al. (2021), Flatness Based Control of an Industrial Robot Joint Using Secondary Encoders.** https://doi.org/10.1016/j.rcim.2020.102039。用于柔性关节、回差与次级编码器背景，不复现控制器。
- **SRC-01-1399 — Mesmer et al. (2022), Robust design of independent joint control of industrial robots with secondary encoders.** https://doi.org/10.1016/j.rcim.2021.102232。用于次级编码器与关节柔顺性背景，不提供通用参数。
- **SRC-01-1400 — Yaskawa, Direct Drive Servo Technology, WP.MTN.16.** https://www.yaskawa.com/delegate/getAttachment?cmd=documents&documentId=WP.MTN.16&documentName=WP.MTN.16.pdf。用于传动回差/刚度影响双编码器差异的厂商背景，不作为通用参数依据。

 
## 56.466 新增来源（2026-12-20）
- **SRC-01-1397 — Servotecnica, Dual loop: Advanced Control Techniques for Real World Drivetrains.** https://us.servotecnica.com/en/dual-loop-advanced-control-techniques-for-real-world-drivetrains/。页面发布日期：2018-01-26；访问日期：2026-12-20。用于 drivetrain compliance/backlash/friction/wear 及 motor velocity inner loop、load position outer loop、双环相位/带宽折衷的行业应用背景。摘要归档：resources/references/servo-dual-encoder-dynamic-residuals-56-466.md。
- **SRC-01-1398 — Tang et al., Combining Load and Motor Encoders to Compensate Nonlinear Disturbances for High Precision Tracking Control of Gear-Driven Gimbal, Sensors, 18(3), 754, 2018.** https://doi.org/10.3390/s18030754；开放全文：https://www.mdpi.com/1424-8220/18/3/754。出版日期：2018-03-02；访问日期：2026-12-20。用于双编码器 motor/load rate deviation 检测传动动态扰动，以及 backlash/flexibility/hysteresis/friction 研究背景；不移植其补偿算法和实验效果。摘要归档：同上。
- **SRC-01-1399 — Mesmer et al., Robust design of independent joint control of industrial robots with secondary encoders, Robotics and Computer-Integrated Manufacturing, 73, 2022, Article 102232.** https://doi.org/10.1016/j.rcim.2021.102232；出版方：https://www.sciencedirect.com/science/article/abs/pii/S0736584521001149。出版日期：2022-02；访问日期：2026-12-20。用于关节侧次级编码器、传动链弹性识别以及双环带宽/增益裕度权衡研究背景。摘要归档：同上。
- **SRC-01-1400 — Robust Servo Control System Design for Two Flexibly Linked Masses, Control Engineering Practice, 5(7), 1997, pp. 951–961.** https://doi.org/10.1016/S0967-0661(97)00082-8；ScienceDirect：https://www.sciencedirect.com/science/article/pii/S0967066197000828。出版年份：1997；访问日期：2026-12-20。用于两惯量柔性连接伺服系统的内速度环/外位置环、扭转振动与扰动抑制背景；不移植论文控制设计。摘要归档：同上。
