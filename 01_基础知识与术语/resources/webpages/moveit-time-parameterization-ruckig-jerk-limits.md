# MoveIt 时间参数化与 Ruckig jerk 限制

- MoveIt 官方教程：https://moveit.picknik.ai/main/doc/examples/time_parameterization/time_parameterization_tutorial.html
- Ruckig 论文：https://arxiv.org/abs/2105.04830
- MoveIt Ruckig API：https://moveit.picknik.ai/main/api/html/classtrajectory__processing_1_1RuckigSmoothing.html
- 获取日期：2026-12-04

## 核验摘要

MoveIt 文档说明运动规划通常先产生不含时间信息的运动学路径，再通过时间参数化计算时间戳、速度和加速度。文档指出 TOTG 会拟合路径段并重新采样路点，结果可能在给定容差内偏离原路径，因此可能需要额外碰撞检查。Ruckig 可用于后续 jerk 限制平滑。

Berscheid 与 Kröger 的 Ruckig 论文研究多自由度系统在任意目标状态下满足速度、加速度和 jerk 约束的在线轨迹生成。

## 工程边界

时间参数化或 jerk 平滑之后，必须重新检查几何碰撞、关节动态限值及目标驱动器能力。MoveIt 的配置值不是目标机器人实际能力的自动证明。
