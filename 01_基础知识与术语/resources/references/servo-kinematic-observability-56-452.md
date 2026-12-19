# 56.452 来源摘要：串联机器人标定参数可观测性与姿态选择

## SRC-01-1340 — Borm and Meng (1991)
- 标题：Determination of Optimal Measurement Configurations for Robot Calibration Based on Observability Measure.
- 出版物：The International Journal of Robotics Research, 10(1), 1991.
- DOI：https://doi.org/10.1177/027836499101000106
- 官方出版方页面：https://journals.sagepub.com/doi/10.1177/027836499101000106
- 访问日期：2026-12-19。
- 相关内容：根据参数误差模型的可观测性选择机器人测量姿态，降低参数估计对测量与建模误差的敏感度。

## SRC-01-1341 — Gayral and Daney (2014)
- 标题：A Sufficient Condition for Parameter Identifiability in Robotic Calibration.
- 出版物：Computational Kinematics, Mechanisms and Machine Science 15, Springer, 2014.
- DOI：https://doi.org/10.1007/978-94-007-7214-4_15
- 作者公开论文：https://www.iri.upc.edu/workshops/ck2013/papers/24.pdf
- 访问日期：2026-12-19。
- 相关内容：讨论校准参数可辨识的数学条件、传感器误差和测量噪声，以及以最小奇异值为基础的 observability index；支持必须把噪声与精度目标纳入可观测性判断。

## SRC-01-1342 — Nahvi, Hollerbach and Hayward (1996)
- 标题：Calibration of a Parallel Robot Using Multiple Kinematic Closed Loops / observability-index discussion source.
- 公开论文：https://users.cs.utah.edu/~jmh/Papers/Nahvi_ICRA96.pdf
- 访问日期：2026-12-19。
- 相关内容：使用识别 Jacobian 的 SVD、参数和任务变量尺度化以及多种可观测性指标讨论姿态选择；说明不尺度化时不同单位会影响条件数和指标解释。

## SRC-01-1343 — Wang et al. (2018)
- 标题：A Universal Index and an Improved PSO Algorithm for Optimal Pose Selection in Kinematic Calibration of a Novel Surgical Robot.
- 出版物：Robotics and Computer-Integrated Manufacturing, 50, 2018, pp. 90–101.
- DOI：https://doi.org/10.1016/j.rcim.2017.09.004
- 出版方页面：https://www.sciencedirect.com/science/article/pii/S0736584517301692
- 访问日期：2026-12-19。
- 相关内容：以 observability index 优化机器人标定测量配置，并通过仿真和实验展示姿态选择对参数辨识的影响。

## SRC-01-1344 — Use of a Force-Torque Sensor for Self-Calibration of a 6-DOF Medical Robot (2016)
- 公开全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC4934224/
- 出版方页面：https://www.mdpi.com/1424-8220/16/6/798
- 访问日期：2026-12-19。
- 相关内容：从大量候选配置中基于识别 Jacobian 奇异值和 DETMAX 思路选择标定姿态，并把未参与标定的姿态用于验证；本文只借鉴姿态设计与独立验证集的原则，不复现其传感器或优化实现。
