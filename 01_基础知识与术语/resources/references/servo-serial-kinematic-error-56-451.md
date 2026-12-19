# 56.451 来源摘要：串联机器人 DH 参数误差与末端位姿传播

## SRC-01-1336 — Moser, Gordon and Petruska (2021)
- 标题：Unified Parameterization and Calibration of Serial, Parallel, and Hybrid Manipulators.
- 出版物：Robotics 2021, 10(4), 124.
- DOI：https://doi.org/10.3390/robotics10040124
- 官方全文：https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=932032
- 访问日期：2026-12-19。
- 相关内容：以齐次变换和参数化模型描述机器人；构造运动学 Jacobian 与标定 pose-error Jacobian；讨论测量噪声、参数可辨识性与不确定度。本文借鉴其参数 Jacobian 与可辨识性边界，不复用其标定算法。

## SRC-01-1337 — Franaszek and Marvel (2022)
- 标题：Using Full Pose Measurement for Serial Robot Calibration.
- 出版物：Applied Sciences 2022, 12(7), 3680.
- DOI：https://doi.org/10.3390/app12073680
- NIST 全文：https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=933222
- 访问日期：2026-12-19。
- 相关内容：TCP 由齐次变换表示；串联正运动学由各关节变换连乘；DH 参数包含关节零位、连杆扭转角、连杆长度和偏距；完整位姿误差同时包含位置和方向，二者量纲不同；外部测量坐标注册与内部参数误差可能耦合。

## SRC-01-1338 — Fast Kinematic Re-Calibration for Industrial Robot Arms (2022)
- 论文全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC8952642/
- 访问日期：2026-12-19。
- 相关内容：串联机器人几何再标定包含建模、测量、参数识别与补偿等不同阶段；联合考虑关节零位与连杆长度变化。本文仅覆盖已知参数扰动的前向传播，不执行参数识别或补偿。

## SRC-01-1339 — Kim, Cook and Oh (2009)
- 标题：Identification and Compensation of a Robot Kinematic Parameter for Positioning Accuracy Improvement.
- 出版物：Robotica, Cambridge University Press.
- DOI 页面：https://www.cambridge.org/core/journals/robotica/article/abs/identification-and-compensation-of-a-robot-kinematic-parameter-for-positioning-accuracy-improvement/DF751CEF46F12D60D0E9530DC3200D76
- 访问日期：2026-12-19。
- 相关内容：参数识别使用迭代最小二乘与奇异值分解，并指出传统 DH 在近似平行关节轴情况下可能不适用。用于说明 DH 表示和参数辨识存在结构性边界，不据此宣称本模型可解决奇异/冗余问题。
