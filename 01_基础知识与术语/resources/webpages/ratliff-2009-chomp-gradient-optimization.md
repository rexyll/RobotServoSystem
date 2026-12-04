# Ratliff 等（2009）：CHOMP 梯度优化方法

- 论文：CHOMP: Gradient Optimization Techniques for Efficient Motion Planning
- DOI：https://doi.org/10.1109/ROBOT.2009.5152817
- CMU：https://publications.ri.cmu.edu/chomp-gradient-optimization-techniques-for-efficient-motion-planning
- IEEE：https://ieeexplore.ieee.org/abstract/document/5152817/
- 获取日期：2026-12-04

## 核验摘要

论文提出协变梯度连续路径改进方法，优化高阶平滑性与避障目标；可处理某些初始碰撞路径，不要求所有初始轨迹均已无碰撞。

## 工程边界

优化问题非凸，收敛到局部驻点不等于全局最优，也不等于已证明连续无碰撞。结果依赖初值、距离场、梯度、目标权重和数值离散。
